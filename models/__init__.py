from urllib.parse import urlparse

from pymongo import MongoClient
from pymongo.errors import PyMongoError

import config.secrets as secrets
from models.local_store import LocalMongoClient


def _is_local_uri(uri: str) -> bool:
    if uri.strip().lower() == "local":
        return True
    parsed = urlparse(uri)
    host = (parsed.hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"}


def _create_mongo_client():
    uri = secrets.MONGO_URI.strip()
    if uri.lower() == "local":
        print("[VentureUp] Using local JSON database at data/local_db.json")
        return LocalMongoClient()

    timeout_ms = 1000 if _is_local_uri(uri) else 5000
    client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
    if _is_local_uri(uri):
        try:
            client.admin.command("ping")
        except PyMongoError:
            client.close()
            print(
                f"[VentureUp] MongoDB not reachable at {uri}; "
                "using local JSON database at data/local_db.json"
            )
            return LocalMongoClient()
    return client


mongo_client = _create_mongo_client()
user_dbs = mongo_client['USER']
startup_dbs = mongo_client['STARTUP']
