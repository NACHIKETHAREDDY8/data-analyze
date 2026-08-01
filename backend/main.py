from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import config, db as db_module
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


# NOTE: there is deliberately no /ask endpoint here yet.
# This is where the AI query layer gets built, live, in class.
