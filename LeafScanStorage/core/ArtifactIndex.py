# storage/artifact_index.py

import os, time, threading
import sqlite3

from core.leaf_context import get_storage_env
from core.PathConfig import PROD_DIR, DEV_DIR

_lock = threading.Lock()
_connections: dict[str, sqlite3.Connection] = {}
_indexes: dict[str, "ArtifactIndex"] = {}

def _isProd(key:str="prod") -> bool:
    return True if key == "prod" else False

def _store_base(key:str="prod"):
    return PROD_DIR if _isProd(key) else DEV_DIR

def _db_path(key:str="prod"):
    base = _store_base(key)
    return base / "artifact_index.sqlite"

def get_artifact_index():
    store = get_storage_env()

    with _lock:
        if store in _indexes:
            return _indexes[store]

        base_dir = _store_base(store)
        db_path = _db_path(store)

        base_dir.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(
            db_path,
            check_same_thread=False
        )
        conn.row_factory = sqlite3.Row

        _init_schema(conn)

        index = ArtifactIndex(conn)

        _connections[store] = conn
        _indexes[store] = index

        return index

def reset_sqlite():
    """
    Reset a store's SQLite database.

    Default = dev store only.
    """
    store = get_storage_env()
    db_path = _db_path(store)

    with _lock:

        # Close connection if open
        conn = _connections.pop(store, None)
        if conn:
            conn.close()

        # Remove cached index
        _indexes.pop(store, None)

        # Delete DB file
        if db_path.exists():
            db_path.unlink()
            print(f"{store.upper()} SQLite database removed.")
        else:
            print(f"No {store} database file found.")

def _init_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS artifacts (
            level TEXT NOT NULL,
            entry_id TEXT NOT NULL,
            artifact TEXT NOT NULL,
            latest_version INTEGER NOT NULL,
            full_checksum TEXT NOT NULL,
            data_checksum TEXT NOT NULL,
            defoliation REAL,
            received_at REAL NOT NULL,
            artifact_dir TEXT NOT NULL,
            PRIMARY KEY (entry_id, artifact)
        )
    """)

    _safe_add_column(conn, "artifacts", "defoliation", "REAL")
    _safe_add_column(conn, "artifacts", "is_healthy", "BOOLEAN")

    conn.commit()

def _safe_add_column(conn, table, column, col_type):
    cur = conn.execute(f"PRAGMA table_info({table})")
    cols = {row["name"] for row in cur.fetchall()}

    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")

class ArtifactIndex:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # -------------------------
    # Query helpers
    # -------------------------

    def _row_to_dict(self, row):
        d = dict(row)

        return {
            "level": d.get("level"),
            "entry_id": d.get("entry_id"),
            "artifact": d.get("artifact"),
            "latest_version": d.get("latest_version"),
            "full_checksum": d.get("full_checksum"),
            "data_checksum": d.get("data_checksum"),
            "defoliation": d.get("defoliation"),
            "is_healthy": d.get("is_healthy"),
            "received_at": d.get("received_at"),
            "artifact_dir": d.get("artifact_dir"),
        }

    def get_latest(self, key):
        '''
        print("\n================ DEBUG get_latest ================")
        print("RAW KEY:", key)
        print("TYPE:", type(key))

        if isinstance(key, (tuple, list)):
            print("LEN:", len(key))
            print("PARTS:", key)
        elif isinstance(key, dict):
            print("DICT KEYS:", list(key.keys()))
            print("DICT VALS:", key)

        print("==================================================\n")
        '''
        level, entry_id, artifact = key  # still let it crash if wrong

        cur = self.conn.execute(
            "SELECT * FROM artifacts WHERE level=? AND entry_id=? AND artifact=?",
            (level, entry_id, artifact),
        )
        row = cur.fetchone()
        return self._row_to_dict(row) if row else None

    # -------------------------
    # Updates
    # -------------------------

    def update_latest(
        self,
        level: str,
        entry_id: str,
        artifact: str,
        version: int,
        full_checksum: str,
        data_checksum: str,
        artifact_dir: str,
        received_at: float | None = None,
        defoliation: float | None = None,
        is_healthy=None, 
    ):
        received_at = received_at or time.time()

        with self.conn:
            self.conn.execute("""
            INSERT INTO artifacts (
                level,
                entry_id,
                artifact,
                latest_version,
                full_checksum,
                data_checksum,
                defoliation,
                is_healthy,
                received_at,
                artifact_dir
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entry_id, artifact)
            DO UPDATE SET
                latest_version=excluded.latest_version,
                full_checksum=excluded.full_checksum,
                data_checksum=excluded.data_checksum,
                defoliation=excluded.defoliation,
                is_healthy=COALESCE(excluded.is_healthy, artifacts.is_healthy),
                received_at=excluded.received_at,
                artifact_dir=excluded.artifact_dir
            """, (
            level,
            entry_id,
            artifact,
            version,
            full_checksum,
            data_checksum,
            defoliation,
            is_healthy, 
            received_at,
            artifact_dir,
            ))
    
    def dump_all(self, limit: int = 50):
        """Return recent index rows for debugging."""
        cur = self.conn.execute("""
            SELECT level, entry_id, artifact, latest_version, data_checksum, received_at
            FROM artifacts
            ORDER BY received_at DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cur.fetchall()]

    def dump_entry(self, entry_id: str):
        cur = self.conn.execute(
            "SELECT * FROM artifacts WHERE entry_id=?",
            (entry_id,),
        )
        return [dict(r) for r in cur.fetchall()]
