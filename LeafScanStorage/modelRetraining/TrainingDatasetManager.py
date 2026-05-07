import json
from pathlib import Path
import time

from modelRetraining.CurationIndexManager import get_curation_index
from core.path_context import resolve_base_dir

DEBUG_TRAINING = True
DEBUG_TOP_K = 20

class TrainingDatasetManager:
    def __init__(self, index):
        self.index = index
        self.conn = index.conn

        base_dir = resolve_base_dir() / "training_dataset"
        self.base_dir = base_dir
        self.full_dir = base_dir / "full"
        self.append_dir = base_dir / "append"

        self.full_dir.mkdir(parents=True, exist_ok=True)
        self.append_dir.mkdir(parents=True, exist_ok=True)

        self.debug_print_sample()

    # -------------------------------------------------
    # 🔍 DEBUG: Inspect what (level, entry_id, artifact) looks like
    # -------------------------------------------------
    def debug_print_sample(self, limit=10):
        rows = self.conn.execute("""
            SELECT level, entry_id, artifact, latest_version, artifact_dir
            FROM artifacts
            ORDER BY received_at DESC
            LIMIT ?
        """, (limit,)).fetchall()

        print("\n=== SAMPLE ARTIFACT ROWS ===")
        for r in rows:
            print({
                "level": r["level"],
                "entry_id": r["entry_id"],
                "artifact": r["artifact"],
                "version": r["latest_version"],
                #"dir": r["artifact_dir"]
            })

        print("\nInterpretation:")
        print("- level = pipeline stage (defoliation/original_area/etc)")
        print("- entry_id = leaf ID")
        print("- artifact = specific artifact within that stage\n")

    def debug_full_preview(self, k=DEBUG_TOP_K):
        files = sorted(self.full_dir.glob("full_v*.jsonl"))

        if not files:
            print("[DEBUG] No full datasets found")
            return

        latest = files[-1]

        print(f"\n=== FULL DATASET PREVIEW: {latest.name} ===")

        with open(latest) as f:
            for i, line in enumerate(f):
                if i >= k:
                    break
                print(json.loads(line))

    def _debug_print_new_rows(self, rows, label="APPEND"):
        if not DEBUG_TRAINING:
            return

        print(f"\n=== {label} NEW ROWS (top {DEBUG_TOP_K}) ===")

        for i, r in enumerate(rows[:DEBUG_TOP_K]):
            print({
                "level": r["level"],
                "entry_id": r["entry_id"],
                "artifact": r["artifact"],
                "version": r["latest_version"]
            })

    # -------------------------------------------------
    # Helpers
    # -------------------------------------------------
    def _key(self, r):
        return f"{r['level']}|{r['entry_id']}|{r['artifact']}"

    def _get_latest_full_version(self):
        files = list(self.full_dir.glob("full_v*.jsonl"))
        if not files:
            return 0

        return max(int(f.stem.split("_v")[1]) for f in files)

    def _get_next_append_version(self, full_version):
        pattern = f"append_f{full_version}_a*.jsonl"
        files = list(self.append_dir.glob(pattern))

        if not files:
            return 1

        return max(int(f.stem.split("_a")[1]) for f in files) + 1
    
    def _get_curated_rows(self):
        cur_index = get_curation_index()
        cur_conn = cur_index.conn

        curated = cur_conn.execute("""
            SELECT entry_id, snapshot_json, snapshot_hash, snapshot_created_at
            FROM curation
            WHERE status = 'approved'
        """).fetchall()

        results = []

        for c in curated:
            snapshot = json.loads(c["snapshot_json"])

            # Get shared info once
            any_row = self.conn.execute("""
                SELECT level, artifact_dir
                FROM artifacts
                WHERE entry_id = ?
                LIMIT 1
            """, (c["entry_id"],)).fetchone()

            if not any_row:
                continue

            results.append({
                "level": any_row["level"],
                "entry_id": c["entry_id"],

                "snapshot": snapshot,
                "snapshot_hash": c["snapshot_hash"],
                "snapshot_created_at": c["snapshot_created_at"]
            })

        return results

    # -------------------------------------------------
    # MAIN ENTRY POINT
    # -------------------------------------------------
    def build(self, mode="append"):
        if mode == "full":
            return self.build_full_dataset()
        elif mode == "append":
            return self.build_append_dataset()
        else:
            raise ValueError(f"Unknown mode: {mode}")


    def build_from_curation(self):
        cur = get_curation_index()

        full_version = int(cur._get_meta("full_version", 0))
        append_version = int(cur._get_meta("append_version", 0))

        rows = self._get_curated_rows()

        # decide output type
        if append_version == 0:
            # FULL
            path = self.full_dir / f"full_v{full_version}.jsonl"
        else:
            path = self.append_dir / f"append_f{full_version}_a{append_version}.jsonl"

        model_indexed_at = time.time()

        with open(path, "w") as f:
            for r in rows:
                record = {
                    "level": r["level"],
                    "entry_id": r["entry_id"],

                    "snapshot": r["snapshot"],

                    "snapshot_hash": r["snapshot_hash"],

                    "snapshot_created_at": r["snapshot_created_at"],
                    "model_indexed_at": model_indexed_at
                }
                f.write(json.dumps(record) + "\n")

        return {
            "full_version": full_version,
            "append_version": append_version,
            "path": str(path)
        }
    
    def get_latest_model_file(self):
        cur = get_curation_index()

        full_version = int(cur._get_meta("full_version", 0))
        append_version = int(cur._get_meta("append_version", 0))

        if full_version == 0:
            return None

        if append_version == 0:
            path = self.full_dir / f"full_v{full_version}.jsonl"
        else:
            path = self.append_dir / f"append_f{full_version}_a{append_version}.jsonl"

        return path if path.exists() else None