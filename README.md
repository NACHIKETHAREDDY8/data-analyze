# Live MongoDB Explorer — starter

This is the pre-class starter for the **AI Master Class** two-day session. It connects
to a real, live MongoDB database and infers its schema by sampling actual documents —
collection names, document counts, every field, and what percentage of documents
actually contain each one.

**What this does not do yet:** answer questions. The question box on the page is real
and clickable, but nothing is wired up behind it yet. That's what we build together,
live, on Day 1 — this starter exists so setup and "what does a live database's shape
look like" are already out of the way before class starts.

---

## 1. Get the code

Pick whichever you're more comfortable with.

### Option A — Clone (recommended if you're not planning to push your own changes back)

```bash
git clone https://github.com/srivardhan-kondu/Self-Healing-Data-Analyst--Student-Starter.git
cd Self-Healing-Data-Analyst--Student-Starter
```

### Option B — Fork (recommended if you want your own copy on GitHub to extend later)

1. Open the repo in your browser:
   `https://github.com/srivardhan-kondu/Self-Healing-Data-Analyst--Student-Starter`
2. Click **Fork** (top right) — this creates `github.com/<your-username>/Self-Healing-Data-Analyst--Student-Starter` under your own account.
3. Clone *your fork*, not the original:
   ```bash
   git clone https://github.com/<your-username>/Self-Healing-Data-Analyst--Student-Starter.git
   cd Self-Healing-Data-Analyst--Student-Starter
   ```

Either way, you end up with a folder containing `backend/`, `frontend/`, `scripts/`,
`requirements.txt`, and this README.

---

## 2. Prerequisites

- **Python 3.10+** — check with `python3 --version`.
- **A MongoDB database to point at.** Two options:
  - **Local MongoDB** — install from [mongodb.com/try/download/community](https://www.mongodb.com/try/download/community), or if you have Docker: `docker run -d -p 27017:27017 --name mongo mongo:7`.
  - **MongoDB Atlas (free tier)** — create a free cluster at [mongodb.com/atlas](https://www.mongodb.com/atlas), create a database user, and allow your current IP under Network Access.
- No API keys are needed for this repo. That's not an oversight — see "What's intentionally missing" below.

---

## 3. Setup

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure your database connection
cp .env.example .env
# open .env and set:
#   MONGO_URI=mongodb://localhost:27017        (local)
#   MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net/   (Atlas)
#   MONGO_DB=sales

# 4. Seed a realistic, deliberately messy `orders` collection
python -m scripts.seed_data
```

You should see:

```
Seeded 6000 documents into sales.orders
Collections now in sales: ['orders']
```

## 4. Run it

Two terminals, both with the virtual environment activated:

```bash
# Terminal 1 — backend
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — frontend
streamlit run frontend/app.py
```

Streamlit will print a local URL (usually `http://localhost:8501`). Open it. You should see:

- **Sidebar** — a green "connected" status and your `orders` collection with its
  document count.
- **Schema panel** — every field MongoDB actually contains, sampled from real documents,
  with a percentage next to each one.
- **A field highlighted in amber.** That field is present on fewer than 100% of sampled
  documents — it's genuinely missing from some of your live data, on purpose. Don't
  skip past this. It's the reason this whole project exists — real data drifts, and a
  hand-written script that assumes every document looks the same will crash on it.
  We come back to exactly this field on Day 1.
- **A question box that does nothing yet.** Type something and hit Run — it'll tell you
  straight that nothing is wired up. That's expected.

---

## 5. What was built on top of the starter

The starter shipped with only `/health` and `/schema`. Both class days are now implemented:

| Piece | File | What it does |
|---|---|---|
| Code generator (Day 1) | `backend/agent.py` | Feeds the inferred schema + your question to Claude, gets back pymongo/pandas code. |
| Executor (Day 1) | `backend/executor.py` | Runs that code for real. Returns the answer and chart, or the full traceback — never raises. |
| Self-healing loop (Day 2) | `backend/healer.py` | On a crash, appends the traceback to the same conversation and asks again. Capped at 4 attempts. |
| `POST /ask` | `backend/main.py` | Ties the three together. Returns every attempt, so the UI can show the recovery. |
| Rate limiter | `backend/rate_limit.py` | Caps `POST /ask`. One question can cost up to `MAX_ATTEMPTS` Claude calls, so the endpoint gets a per-caller and a global ceiling. |
| Second database | `scripts/seed_second_db.py` | An unrelated `library` database, to prove none of this is tied to `sales.orders`. |

Set `ANTHROPIC_API_KEY` in `.env` before using the question box.

### Settings worth knowing

| Variable | Default | Effect |
|---|---|---|
| `MAX_ATTEMPTS` | `4` | How many tries the repair loop gets before giving up. |
| `NAIVE_PROMPT` | `false` | When `true`, the model is shown one raw document instead of the measured schema profile, and the drift warnings are dropped from the system prompt. Use it to demonstrate what the schema inspector is buying you. |
| `RATE_LIMIT_ASK_PER_MINUTE` | `6` | Questions one caller (by IP) may ask per minute. `0` disables. |
| `RATE_LIMIT_ASK_GLOBAL_PER_MINUTE` | `30` | Questions all callers together may ask per minute. `0` disables. |
| `RATE_LIMIT_TRUST_FORWARDED` | `false` | Read the caller's IP from `X-Forwarded-For`. Only turn on behind a proxy you control — clients can forge the header and hand themselves a fresh bucket per request. |

Over the limit, `/ask` returns **429** with a `Retry-After` header, and the UI shows how
long to wait. The counters live in process memory, so they're per uvicorn worker; running
multiple workers would need a shared store like Redis.
See [docs/rate-limiting.md](docs/rate-limiting.md) for the full design and its trade-offs.

### Proving it isn't tied to one dataset

```bash
python -m scripts.seed_second_db     # creates a `library` db: books + loans
# set MONGO_DB=library in .env, restart the backend, ask questions
```

Different collections, different field names, different drift (`pages` is `int|str`,
`due_date` missing on 8% of loans). No code changes.

## 6. Worth reading before Day 1

- **`backend/schema_inspector.py`** — the one file worth actually reading ahead of time.
  MongoDB has no fixed schema, so this samples real documents and measures, per field,
  what fraction of documents actually contain it. That measurement is what lets
  everything built on Day 1 and Day 2 work against *any* MongoDB database — not just
  this one's `orders` collection.
- **`backend/main.py`** — small on purpose. Two endpoints. Notice what's not there.
- **`frontend/app.py`** — the UI shell. The `if run and question:` block near the
  bottom is exactly where Day 1's work plugs in.

## 7. Troubleshooting

| Symptom | Likely cause |
|---|---|
| Sidebar shows a red connection error | `MONGO_URI` in `.env` is wrong, MongoDB isn't running, or (for Atlas) your IP isn't allowlisted under Network Access. |
| `ModuleNotFoundError` on startup | Virtual environment isn't activated, or `pip install -r requirements.txt` didn't finish — re-run it. |
| Schema panel says "Schema unavailable" | The backend (`uvicorn`) isn't running, or it's on a different port than the frontend expects — check `API_URL` in `frontend/app.py`. |
| `python -m scripts.seed_data` fails to import `backend` | Run it from the project's root folder (the one containing both `backend/` and `scripts/`), not from inside `scripts/`. |
