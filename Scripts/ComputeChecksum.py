import json
import hashlib

def compute_data_checksum(raw_bytes: bytes) -> str:
    obj = json.loads(raw_bytes)

    core = {
        "params": obj.get("params"),
        "results": obj.get("results"),
    }

    canonical = json.dumps(
        core,
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(canonical).hexdigest()