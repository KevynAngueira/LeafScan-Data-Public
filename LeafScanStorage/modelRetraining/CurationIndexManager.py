import hashlib
import json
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
            entry_id TEXT PRIMARY KEY,

            snapshot_json TEXT NOT NULL,
            snapshot_hash TEXT NOT NULL,

            snapshot_created_at REAL NOT NULL,

            status TEXT,
            reason TEXT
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

    def rebuild_from_artifacts(self, artifact_conn):
        full_version = int(self._get_meta("full_version", 0)) + 1

        # Find healthy leaves
        leaf_rows = artifact_conn.execute("""
            SELECT entry_id
            FROM artifacts
            WHERE artifact='metadata'
            AND is_healthy=1
        """).fetchall()

        with self.conn:
            self.conn.execute("DELETE FROM curation")

            for leaf in leaf_rows:
                entry_id = leaf["entry_id"]

                artifact_rows = artifact_conn.execute("""
                    SELECT artifact, latest_version
                    FROM artifacts
                    WHERE entry_id=?
                    ORDER BY artifact
                """, (entry_id,)).fetchall()

                snapshot = {
                    r["artifact"]: r["latest_version"]
                    for r in artifact_rows
                }

                snapshot_json = json.dumps(snapshot, sort_keys=True)

                snapshot_hash = hashlib.sha256(
                    snapshot_json.encode()
                ).hexdigest()

                snapshot_created_at = time.time()

                self.conn.execute("""
                    INSERT INTO curation (
                        entry_id,
                        snapshot_json,
                        snapshot_hash,
                        snapshot_created_at,
                        status
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    entry_id,
                    snapshot_json,
                    snapshot_hash,
                    snapshot_created_at,
                    "pending"
                ))

            self._set_meta("full_version", full_version)
            self._set_meta("append_version", 0)

        return full_version, len(leaf_rows)
        

    def append_new(self, artifact_conn):
        full_version = int(self._get_meta("full_version", 0))
        append_version = int(self._get_meta("append_version", 0)) + 1

        leaf_rows = artifact_conn.execute("""
            SELECT entry_id
            FROM artifacts
            WHERE artifact='metadata'
            AND is_healthy=1
        """).fetchall()

        inserted = 0
        with self.conn:
            for leaf in leaf_rows:
                before = self.conn.total_changes
                entry_id = leaf["entry_id"]

                artifact_rows = artifact_conn.execute("""
                    SELECT artifact, latest_version
                    FROM artifacts
                    WHERE entry_id=?
                    ORDER BY artifact
                """, (entry_id,)).fetchall()

                snapshot = {
                    r["artifact"]: r["latest_version"]
                    for r in artifact_rows
                }

                snapshot_json = json.dumps(snapshot, sort_keys=True)

                snapshot_hash = hashlib.sha256(
                    snapshot_json.encode()
                ).hexdigest()

                snapshot_created_at = time.time()

                self.conn.execute("""
                    INSERT OR IGNORE INTO curation (
                        entry_id,
                        snapshot_json,
                        snapshot_hash,
                        snapshot_created_at,
                        status
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    entry_id,
                    snapshot_json,
                    snapshot_hash,
                    snapshot_created_at,
                    "pending"
                ))

                after = self.conn.total_changes
                if after > before:
                    inserted += 1

            self._set_meta("append_version", append_version)

        return full_version, append_version, inserted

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