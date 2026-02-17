# storage/artifact_index.py

import os, time, threading
import sqlite3

from Scripts.Configs import BASE_DIR

DB_PATH = BASE_DIR / "artifact_index.sqlite"

_lock = threading.Lock()
_conn = None

def get_artifact_index():
    global _conn
    with _lock:
        if _conn is None:
            BASE_DIR.mkdir(parents=True, exist_ok=True)
            _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _init_schema(_conn)
        return ArtifactIndex(_conn)

def reset_sqlite():
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None

        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
            print("SQLite database removed.")
        else:
            print("No database file found to remove.")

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
    conn.commit()


class ArtifactIndex:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # -------------------------
    # Query helpers
    # -------------------------

    def get_latest(self, key):
        level, entry_id, artifact = key
        cur = self.conn.execute(
            "SELECT * FROM artifacts WHERE level=? AND entry_id=? AND artifact=?",
            (level, entry_id, artifact),
        )
        row = cur.fetchone()
        return dict(row) if row else None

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
                    received_at,
                    artifact_dir
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(entry_id, artifact)
                DO UPDATE SET
                    latest_version=excluded.latest_version,
                    full_checksum=excluded.full_checksum,
                    data_checksum=excluded.data_checksum,
                    defoliation=excluded.defoliation,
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
