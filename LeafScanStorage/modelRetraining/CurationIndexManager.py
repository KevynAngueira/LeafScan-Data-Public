import sqlite3
import time
from pathlib import Path
from threading import Lock

from core.path_context import resolve_base_dir

_lock = Lock()
_conn = None


def get_curation_index():
    global _conn

    with _lock:
        if _conn:
            return CurationIndexManager(_conn)

        db_path = resolve_base_dir() / "curation.sqlite"
        db_path.parent.mkdir(parents=True, exist_ok=True)

        _conn = sqlite3.connect(db_path, check_same_thread=False)
        _conn.row_factory = sqlite3.Row

        _init_schema(_conn)

        return CurationIndexManager(_conn)


def reset_curation_index():
    global _conn

    db_path = resolve_base_dir() / "curation.sqlite"

    with _lock:
        if _conn:
            _conn.close()
            _conn = None

        if db_path.exists():
            db_path.unlink()
            print("Curation DB reset")


def _init_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS curation (
            entry_id TEXT,
            artifact TEXT,
            data_checksum TEXT,
            status TEXT,                -- pending | approved | rejected
            reason TEXT,
            curated_at REAL,
            PRIMARY KEY (entry_id, artifact)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS curation_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.commit()


class CurationIndexManager:
    def __init__(self, conn):
        self.conn = conn

    # ----------------------------------
    # Helpers
    # ----------------------------------

    def _get_meta(self, key, default=None):
        row = self.conn.execute(
            "SELECT value FROM curation_meta WHERE key=?",
            (key,)
        ).fetchone()
        return row["value"] if row else default


    def _set_meta(self, key, value):
        self.conn.execute("""
            INSERT INTO curation_meta (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, str(value)))

    # ----------------------------------
    # Build / Rebuild
    # ----------------------------------

    def rebuild_from_artifacts(self, rows):
        full_version = int(self._get_meta("full_version", 0)) + 1

        with self.conn:
            self.conn.execute("DELETE FROM curation")

            for r in rows:
                self.conn.execute("""
                    INSERT INTO curation (
                        entry_id, artifact, data_checksum, status, curated_at
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    r["entry_id"],
                    r["artifact"],
                    r["data_checksum"],
                    "pending",
                    time.time()
                ))

            self._set_meta("full_version", full_version)
            self._set_meta("append_version", 0)

        return full_version
    

    def append_new(self, rows):
        full_version = int(self._get_meta("full_version", 0))
        append_version = int(self._get_meta("append_version", 0)) + 1

        with self.conn:
            for r in rows:
                self.conn.execute("""
                    INSERT OR IGNORE INTO curation (
                        entry_id, artifact, data_checksum, status, curated_at
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    r["entry_id"],
                    r["artifact"],
                    r["data_checksum"],
                    "pending",
                    time.time()
                ))

            self._set_meta("append_version", append_version)

        return full_version, append_version

    # ----------------------------------
    # Actions
    # ----------------------------------

    def approve_all(self):
        with self.conn:
            self.conn.execute("""
                UPDATE curation SET status='approved'
                WHERE status='pending'
            """)

    def get_all(self, limit=50):
        rows = self.conn.execute("""
            SELECT * FROM curation
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(r) for r in rows]