import json
import hashlib
from pathlib import Path

from core.leaf_context import is_dev_request
from core.PathConfig import PROD_DIR, DEV_DIR, OBJECTS_SUBDIR


def _hash_prefix(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:2]


def get_objects_dir():
    base = DEV_DIR if is_dev_request() else PROD_DIR
    return base / OBJECTS_SUBDIR


def base_path(level: str, entry_id: str, artifact: str):
    objects_dir = get_objects_dir()
    prefix = _hash_prefix(entry_id)

    return (
        objects_dir
        / level
        / prefix
        / entry_id
        / artifact
    )


def object_path(level, entry_id, artifact, version, ext):
    return base_path(level, entry_id, artifact) / f"{version}.{ext}"


def latest_path(level, entry_id, artifact):
    return base_path(level, entry_id, artifact) / "latest"


def sha256_file(path: Path, chunk_size=1024 * 1024):
    h = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)

    return h.hexdigest()


def load_json(path: Path):
    if not path.exists():
        return None

    with open(path, "r") as f:
        return json.load(f)