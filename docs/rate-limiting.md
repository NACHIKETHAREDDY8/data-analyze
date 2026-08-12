# Rate Limiting

How `POST /ask` is protected, and why it is built the way it is.

---

## 1. Why this endpoint needs a limit

The other two endpoints are cheap. `/health` is a ping. `/schema` samples documents
and returns. `/ask` is a different animal:

```
one question
  → schema profile built from live sampling
  → Claude call  (generate code)
  → code executed against the live database
  → on crash: Claude call again, execute again … up to MAX_ATTEMPTS (default 4)
```

So a **single** HTTP request can cost up to four Claude calls and four executions of
model-written code against MongoDB. That has three consequences:

| Risk | What it looks like |
|---|---|
| **Cost** | Each attempt is a real, billed API call with an 8000-token budget. A held-down Run button, a retry loop in a script, or a shared classroom URL turns into real money. |
| **Liveness** | Every in-flight `/ask` holds a threadpool worker for the whole generate→execute→repair cycle. Enough concurrent questions and `/health` and `/schema` stop responding too. |
| **Database load** | The generated code runs real aggregations. Unbounded concurrency means unbounded query load on the live database. |

`MAX_ATTEMPTS` already caps the cost *within* one question — that was the existing
protection, and the comment at the top of [healer.py](../backend/healer.py) says why.
The rate limiter caps the cost *across* questions. Those are different axes, and both
need a ceiling.

---

## 2. The algorithm: sliding window counter

The limiter is in [backend/rate_limit.py](../backend/rate_limit.py). It keeps, per key,
a `deque` of the timestamps of that key's recent hits. On each check it drops timestamps
older than the window, then compares what's left against the limit.

```
window = 60s, limit = 3

t=0s    ●                        deque: [0]                  1/3  allow
t=10s   ● ●                      deque: [0,10]               2/3  allow
t=20s   ● ● ●                    deque: [0,10,20]            3/3  allow
t=25s   ● ● ● ✗                  deque: [0,10,20]            3/3  DENY, retry in 35s
t=61s   ─ ● ● ●                  deque: [10,20,61]           3/3  allow  (t=0 aged out)
        └─ dropped: older than now-60
```

### Why not the simpler alternatives

**Fixed window** (a counter reset every minute) is a few lines shorter, but it leaks
bursts across the boundary: with a 6/min limit, a caller can send 6 requests at 11:59:59
and 6 more at 12:00:00 — 12 requests, 24 potential Claude calls, in one second. For an
endpoint this expensive, that failure mode is the one that matters.

**Token bucket** allows a deliberate burst then refills at a steady rate. That is a good
fit for cheap endpoints where burstiness is normal. Here, burstiness *is* the thing being
prevented, so the extra tuning parameter buys nothing.

**A library** (`slowapi`, `fastapi-limiter`) would mean a new dependency, and in the case
of `fastapi-limiter`, a Redis server. This project's [requirements.txt](../requirements.txt)
is deliberately short and the app is meant to run from a single `uvicorn` command in a
classroom. Thirty lines of standard library is the smaller cost.

Sliding window's known trade-off is memory: it stores one timestamp per hit, rather than a
single integer. At these limits (single-digit hits per key per minute) that is nothing, and
§6 covers how idle keys are reclaimed.

---

## 3. The implementation

### `SlidingWindowLimiter.check()`

```python
def check(self, key: str) -> tuple[bool, float]:
    if self.limit <= 0:
        return True, 0.0                      # limit 0 = disabled

    now = time.monotonic()
    cutoff = now - self.window

    with self._lock:
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= cutoff:     # expire from the left
            hits.popleft()

        if len(hits) >= self.limit:
            retry_after = hits[0] + self.window - now
            return False, max(retry_after, 0.0)

        hits.append(now)                      # record from the right
        ...
        return True, 0.0
```

Four decisions in here are worth naming:

**`time.monotonic()`, not `time.time()`.** Wall-clock time can jump backwards — NTP
corrections, daylight-saving changes, a user fixing the system clock. A backwards jump on
a wall-clock limiter either lets everything through or locks everyone out until the clock
catches up. `monotonic()` only ever moves forward.

**A `deque`, not a list.** Expiry always removes from the front and recording always
appends to the back. `deque.popleft()` is O(1); `list.pop(0)` is O(n) because it shifts
every remaining element.

**A lock.** `/ask` is a `def`, not an `async def`, so FastAPI runs it in a threadpool —
several requests genuinely execute `check()` at the same time on different threads.
Without the lock, two threads can both read `len(hits) == 5` against a limit of 6 and both
append, admitting 7. The critical section is a few microseconds of in-memory work, so the
contention cost is irrelevant.

**Returning `retry_after`, not just a boolean.** The oldest surviving hit is the one whose
expiry frees a slot, so `hits[0] + window - now` is exactly how long the caller must wait.
That number becomes the `Retry-After` header — the difference between a client that can
back off correctly and one that has to guess.

### Two ceilings, not one

```python
_per_client = SlidingWindowLimiter(config.RATE_LIMIT_ASK_PER_MINUTE, 60.0)
_global     = SlidingWindowLimiter(config.RATE_LIMIT_ASK_GLOBAL_PER_MINUTE, 60.0)
```

A per-caller limit alone bounds what any *one* person can spend, but not the total: twenty
classmates at 6/min each is 120 questions per minute, up to 480 Claude calls. The global
limiter is the ceiling on the bill. The per-client limiter is what keeps one person from
consuming that entire global budget alone. Neither replaces the other.

`ask_rate_limit` checks per-client first, so the common case — one impatient user — gets an
error naming their own limit rather than a confusing "the system is busy".

### Identifying the caller

```python
if config.RATE_LIMIT_TRUST_FORWARDED:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
return request.client.host if request.client else "unknown"
```

`X-Forwarded-For` is set by the client and can say anything. If it were trusted
unconditionally, any caller could send a different fake IP on each request and get a fresh
bucket every time — a rate limiter that reports success while limiting nothing.

It is therefore opt-in via `RATE_LIMIT_TRUST_FORWARDED`, and correct only when the app sits
behind a reverse proxy that *overwrites* the header. Run directly (the default here),
`request.client.host` is the real socket address and is the honest answer.

Note that IP is a rough proxy for identity in either case: users behind one NAT share a
bucket, and one user with a changing IP gets several. With no authentication in this
project, IP is the only signal available. Adding auth later means keying on the user ID
instead — `client_key` is the one function that would change.

### Wiring it in

```python
@app.post("/ask", dependencies=[Depends(ask_rate_limit)])
def ask(request: AskRequest):
```

A route dependency rather than middleware, deliberately: middleware runs on *every*
request and would need path-matching logic to leave `/health` and `/schema` alone. Attached
to the route, it applies exactly where it is written, and it is visible in the route
definition — no reader has to know a middleware exists to know the endpoint is limited.

FastAPI resolves dependencies before the endpoint body, so a rejected request never reaches
`answer_question` and never touches Anthropic or MongoDB. Raising `HTTPException` is what
makes that short-circuit work.

---

## 4. What a rejected request looks like

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 41
Content-Type: application/json

{"detail": "Rate limit reached (6 questions per minute, client). Try again in 41s."}
```

429 is the correct status (RFC 6585), and `Retry-After` is the standard way to say when to
come back — respected by well-behaved HTTP clients automatically.

The frontend previously called `.json()` on every response, so a 429 body — which has no
`attempts` key — fell through to the error branch and displayed *"The repair loop ran out
of attempts"*. That is a misdiagnosis: nothing ran, nothing crashed. [frontend/app.py](../frontend/app.py)
now checks the status code first and shows the wait time as a warning instead.

---

## 5. Configuration

All three knobs are read in [backend/config.py](../backend/config.py) and settable in `.env`:

| Variable | Default | Effect |
|---|---|---|
| `RATE_LIMIT_ASK_PER_MINUTE` | `6` | Questions one caller (by IP) may ask per minute. `0` disables. |
| `RATE_LIMIT_ASK_GLOBAL_PER_MINUTE` | `30` | Questions all callers together may ask per minute. `0` disables. |
| `RATE_LIMIT_TRUST_FORWARDED` | `false` | Read the caller's IP from `X-Forwarded-For`. Only behind a proxy you control. |

**Where the defaults come from.** A question takes roughly 10–60 seconds end to end, so a
human working normally asks well under 6 per minute — the per-client limit is invisible to
real use and only bites on runaway retries. 30/min global is ~120 Claude calls per minute in
the worst case, which is a sane classroom ceiling. Raise them for a bigger audience; set
both to `0` to turn the limiter off entirely for local development.

---

## 6. Known limits of this design

**In-memory, so per-process.** The counters live in a dict inside the app. Run
`uvicorn --workers 4` and each worker gets its own window, making the effective limit 4×
what is configured. Single-worker is how this project runs, and the module docstring says
so. A multi-worker or multi-instance deployment needs shared state — Redis with an atomic
`INCR`/`EXPIRE` or a sorted set — and only `SlidingWindowLimiter` would need replacing.

**Counters reset on restart.** Restarting the backend clears every window. Acceptable here;
a shared store fixes it if it ever isn't.

**Unbounded key growth, handled.** Every distinct IP creates a dict entry. Left alone, a
long-running server exposed to many clients would accumulate them indefinitely. Once the
table passes 1024 keys, `_evict_idle` drops every key whose most recent hit has already
aged out of the window — cheap, and it only runs on the rare admitting call that crosses
the threshold. Dropping a key is always safe: an empty window and a missing window mean the
same thing.

**Limits requests, not concurrency.** Six questions inside one second are admitted if the
window allows, and all six run at once. A semaphore around the execution step would bound
that separately. Not needed at these limits, but it is the natural next control if the
threadpool ever becomes the bottleneck.

---

## 7. How it was verified

Exercised against the real app with `fastapi.testclient.TestClient`, with
`answer_question` stubbed so the check costs no API calls:

| Check | Result |
|---|---|
| Burst past the limit on one key (limit 2) | `[allow, allow, deny]` |
| A second key is unaffected by the first's usage | allowed |
| After the window elapses, the key is admitted again | allowed |
| `limit=0` admits everything (50 consecutive calls) | all allowed |
| 8 × `POST /ask` against the default 6/min | `[200, 200, 200, 200, 200, 200, 429, 429]` |
| Rejected response carries the header and message | `Retry-After: 59`, detail names the limit and scope |
| `GET /health` while `/ask` is limited | `200` — other endpoints untouched |

`rate_limit.reset()` exists for exactly this: clearing both windows between test cases, so
one test's hits don't leak into the next.
