from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend import config, db as db_module
from backend.healer import answer_question
from backend.rate_limit import ask_rate_limit
from backend.schema_inspector import build_schema_profile

app = FastAPI(title="Live MongoDB Explorer (starter)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    ok, message = db_module.check_connection()
    return {"ok": ok, "message": message, "db": config.MONGO_DB}


@app.get("/schema")
def schema():
    ok, message = db_module.check_connection()
    if not ok:
        return {"ok": False, "message": message}

    db = db_module.get_db()
    text, collections = build_schema_profile(db)
    return {
        "ok": True,
        "text": text,
        "collections": [
            {
                "name": c.name,
                "doc_count": c.doc_count,
                "sampled": c.sampled,
                "fields": [
                    {"path": f.path, "types": f.types, "presence_pct": f.presence_pct}
                    for f in c.fields
                ],
            }
            for c in collections
        ],
    }


class AskRequest(BaseModel):
    question: str


@app.post("/ask", dependencies=[Depends(ask_rate_limit)])
def ask(request: AskRequest):
    """Question -> schema -> generated code -> real execution -> repair -> answer.

    Nothing here is specific to the `orders` collection. The schema is read from
    whatever database MONGO_DB points at, so pointing it somewhere else is the
    only change needed to run against a different dataset.
    """
    if not config.ANTHROPIC_API_KEY:
        return {"ok": False, "error": "ANTHROPIC_API_KEY is not set in .env — the AI layer can't run."}

    ok, message = db_module.check_connection()
    if not ok:
        return {"ok": False, "error": message}

    outcome = answer_question(request.question, db_module.get_db())
    return {**outcome, "code": outcome["attempts"][-1]["code"]}
