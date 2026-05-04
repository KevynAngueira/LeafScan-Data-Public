import json
from flask import g, request

DEFAULT_ENV = "prod"
DEFAULT_HEALTH = False

def normalize_bool(val, default=False):
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() == "true"
    return default

def storage_context_middleware():
    headers = request.headers

    # Parse config blob
    raw_config = headers.get("X-Config", "{}")

    print("====================== Testing Middleware ======================")
    print(raw_config)
    print("====================== Testing Middleware ======================")

    try:
        config = json.loads(raw_config)
    except Exception:
        config = {}

    # Normalize storage env
    env = str(config.get("storage_env", DEFAULT_ENV)).lower()
    if env not in ("prod", "dev"):
        env = DEFAULT_ENV

    # Normalize storage env
    artifact_metadata = config.get("artifact_metadata", {})
    health = normalize_bool(artifact_metadata.get("is_healthy", DEFAULT_HEALTH), DEFAULT_HEALTH)
    artifact_family = artifact_metadata.get("artifact_family", DEFAULT_HEALTH)

    # Store in flask context
    g.storage_env = env
    g.is_healthy = health
    g.leaf_config = config