import json
import hashlib

EXCLUDE_KEYS = {
    "last_updated",
    "request_timestamp",
}

def strip_noise(obj, exclude_keys):
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if k in exclude_keys:
                continue

            cleaned[k] = strip_noise(v, exclude_keys)

        return cleaned

    elif isinstance(obj, list):
        return [strip_noise(v, exclude_keys) for v in obj]

    else:
        return obj
    
def compute_data_checksum(raw_bytes: bytes) -> str:
    obj = json.loads(raw_bytes)

    cleaned = strip_noise(obj, EXCLUDE_KEYS)

    canonical = json.dumps(
        cleaned,
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(canonical).hexdigest()