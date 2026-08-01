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

## 5. What's intentionally missing (and why)

This is a deliberately incomplete slice of a larger system:

| Missing | Why |
|---|---|
| Any AI / LLM integration | Built live in class, Day 1 — that's the point of showing up. |
| The self-healing repair loop | Built live in class, Day 2 — the actual novel part of this project. |
| An `ANTHROPIC_API_KEY` field | There's nothing in this codebase that uses one yet, so there's nothing to protect. |
| A `/ask` API endpoint | Only `/health` and `/schema` exist in `backend/main.py`. Check for yourself — that's not a bug. |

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
