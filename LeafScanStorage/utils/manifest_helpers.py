from datetime import datetime
from pathlib import Path
import json


def load_json(path: Path):
    if not path.exists():
        return None

    with open(path, "r") as f:
        return json.load(f)


def unwrap_manifest(raw):
    if not raw:
        return {}, {}

    if "data" in raw and "config" in raw:
        return raw["data"], raw["config"]

    return raw, {}

def collect_field_manifests(input_dir: Path):
    field_root = input_dir / "field"

    results = []

    if not field_root.exists():
        return results

    for shard_dir in field_root.iterdir():
        if not shard_dir.is_dir():
            continue

        for field_dir in shard_dir.iterdir():
            manifest_dir = field_dir / "manifest"

            if not manifest_dir.exists():
                continue

            latest = list(manifest_dir.glob("latest.*"))

            if not latest:
                continue

            manifest_path = latest[0]

            raw = load_json(manifest_path)
            data, config = unwrap_manifest(raw)

            results.append({
                "field_id": field_dir.name,
                "manifest_path": manifest_path,
                "data": data,
                "config": config
            })

    return results