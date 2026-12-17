from copy import deepcopy
import json
from pathlib import Path
import threading
import uuid

from pymongo.errors import DuplicateKeyError

_DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "local_db.json"


class _InsertOneResult:
    def __init__(self, inserted_id):
        self.inserted_id = inserted_id


class _UpdateResult:
    def __init__(self, matched_count, modified_count):
        self.matched_count = matched_count
        self.modified_count = modified_count


def _matches(doc: dict, filt: dict | None) -> bool:
    if not filt:
        return True
    return all(doc.get(k) == v for k, v in filt.items())


class LocalCollection:
    """Minimal JSON-persisted subset of a PyMongo collection."""

    def __init__(self, store: "LocalMongoClient", db_name: str, col_name: str):
        self._store = store
        self._db_name = db_name
        self._col_name = col_name

    def find_one(self, filter=None):
        with self._store._lock:
            docs = self._store._get_docs(self._db_name, self._col_name)
            for doc in docs:
                if _matches(doc, filter):
                    return deepcopy(doc)
        return None

    def find(self, filter=None):
        with self._store._lock:
            docs = self._store._get_docs(self._db_name, self._col_name)
            return [deepcopy(doc) for doc in docs if _matches(doc, filter)]

    def insert_one(self, document):
        with self._store._lock:
            docs = self._store._get_docs(self._db_name, self._col_name)
            doc = deepcopy(document)
            if "_id" not in doc:
                doc["_id"] = uuid.uuid4().hex
            if any(existing.get("_id") == doc["_id"] for existing in docs):
                raise DuplicateKeyError(f"E11000 duplicate key error: _id={doc['_id']}")
            docs.append(doc)
            self._store._persist()
            return _InsertOneResult(doc["_id"])

    def update_one(self, filter, update):
        with self._store._lock:
            docs = self._store._get_docs(self._db_name, self._col_name)
            for doc in docs:
                if _matches(doc, filter):
                    if "$set" in update:
                        doc.update(deepcopy(update["$set"]))
                    self._store._persist()
                    return _UpdateResult(1, 1)
            return _UpdateResult(0, 0)


class LocalDatabase:
    def __init__(self, store: "LocalMongoClient", db_name: str):
        self._store = store
        self._db_name = db_name

    def __getitem__(self, col_name: str) -> LocalCollection:
        return LocalCollection(self._store, self._db_name, col_name)


class LocalMongoClient:
    """Thread-safe local JSON fallback mimicking MongoClient['DB']['collection']."""

    def __init__(self, db_path: Path = _DEFAULT_DB_PATH):
        self._db_path = Path(db_path)
        self._lock = threading.RLock()
        self._data: dict[str, dict[str, list[dict]]] = self._load()

    def _load(self) -> dict[str, dict[str, list[dict]]]:
        if not self._db_path.exists():
            return {}
        try:
            raw = self._db_path.read_text(encoding="utf-8")
            return json.loads(raw) if raw.strip() else {}
        except Exception as e:
            print(f"[VentureUp] Warning: failed to read {self._db_path}: {e}")
            return {}

    def _get_docs(self, db_name: str, col_name: str) -> list[dict]:
        db = self._data.setdefault(db_name, {})
        return db.setdefault(col_name, [])

    def _persist(self):
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._db_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp_path.replace(self._db_path)

    def __getitem__(self, db_name: str) -> LocalDatabase:
        return LocalDatabase(self, db_name)

