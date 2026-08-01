from pymongo import MongoClient
from pymongo.errors import PyMongoError

from backend import config

_client = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client


def get_db():
    return get_client()[config.MONGO_DB]


def check_connection() -> tuple[bool, str]:
    """Returns (ok, message). message names the real cause on failure."""
    try:
        client = get_client()
        client.admin.command("ping")
        return True, f"connected — {config.MONGO_DB} @ {client.address[0]}"
    except PyMongoError as exc:
        return False, f"connection failed: {exc}"
    except Exception as exc:  # noqa: BLE001 - surface the real cause to the UI
        return False, f"connection failed: {exc}"
