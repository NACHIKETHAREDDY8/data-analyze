"""Infers a schema profile from live MongoDB collections (PRD §6.1).

MongoDB has no schema, so we build one by sampling documents and walking
every field, tracking observed types and how often each field is present.
"""

import datetime
from dataclasses import dataclass, field

from bson import ObjectId

from backend import config

_TYPE_NAMES = {
    ObjectId: "ObjectId",
    str: "str",
    int: "int",
    float: "float",
    bool: "bool",
    datetime.datetime: "date",
    list: "array",
    dict: "object",
    type(None): "null",
}


def _type_name(value) -> str:
    return _TYPE_NAMES.get(type(value), type(value).__name__)


def _walk(doc: dict, prefix: str, field_types: dict, field_counts: dict):
    for key, value in doc.items():
        path = f"{prefix}.{key}" if prefix else key
        field_counts[path] = field_counts.get(path, 0) + 1
        field_types.setdefault(path, set()).add(_type_name(value))
        if isinstance(value, dict):
            _walk(value, path, field_types, field_counts)


@dataclass
class FieldProfile:
    path: str
    types: list
    presence_pct: float


@dataclass
class CollectionProfile:
    name: str
    doc_count: int
    sampled: int
    fields: list = field(default_factory=list)


def _profile_collection(db, name: str) -> CollectionProfile:
    doc_count = db[name].estimated_document_count()
    docs = list(db[name].aggregate([{"$sample": {"size": config.SAMPLE_SIZE}}]))
    sampled = len(docs)

    field_types: dict = {}
    field_counts: dict = {}
    for doc in docs:
        _walk(doc, "", field_types, field_counts)

    fields = []
    for path, count in field_counts.items():
        pct = round(100 * count / sampled, 0) if sampled else 0
        fields.append(FieldProfile(path=path, types=sorted(field_types[path]), presence_pct=pct))
    fields.sort(key=lambda f: (-f.presence_pct, f.path))

    return CollectionProfile(name=name, doc_count=doc_count, sampled=sampled, fields=fields)


def build_naive_profile(db) -> str:
    """What a developer sees when they eyeball one document and start writing.

    Field names only — no types, no presence percentages. This is the baseline
    the real profiler is meant to beat, and it's what NAIVE_PROMPT switches to
    so the generated code makes the same optimistic assumptions a human would.
    """
    lines = []
    for name in db.list_collection_names()[: config.MAX_COLLECTIONS]:
        doc = db[name].find_one()
        if not doc:
            continue
        lines.append(f"collection: {name}")
        lines.append("  a document looks like:")
        for key, value in doc.items():
            lines.append(f"    {key}: {value!r}")
        lines.append("")
    return "\n".join(lines).strip()


def build_schema_profile(db) -> tuple[str, list]:
    """Returns (prompt_text, [CollectionProfile, ...])."""
    names = db.list_collection_names()[: config.MAX_COLLECTIONS]

    collections = [_profile_collection(db, name) for name in names]

    lines = []
    for c in collections:
        lines.append(f"collection: {c.name}  ({c.doc_count} docs)")
        for f in c.fields:
            types_str = "|".join(f.types)
            marker = "    <-- absent in some documents" if f.presence_pct < 100 else ""
            lines.append(f"  {f.path:<15} {types_str:<12} {f.presence_pct:.0f}%{marker}")
        lines.append("")

    return "\n".join(lines).strip(), collections
