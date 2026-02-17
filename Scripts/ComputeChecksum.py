import json
import hashlib

def compute_data_checksum(raw_bytes: bytes, isInference=True) -> str:
    obj = json.loads(raw_bytes)

    if isInference:
        core = {
            "params": obj.get("params"),
            "results": obj.get("results"),
        }
    else:
        core = {
            "id": obj.get("id"),
            "children": obj.get("plants", obj.get("leaves")),
        }

    canonical = json.dumps(
        core,
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(canonical).hexdigest()