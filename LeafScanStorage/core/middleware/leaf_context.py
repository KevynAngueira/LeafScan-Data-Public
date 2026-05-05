import json
from flask import g, request

DEFAULT_ENV = "dev"
DEFAULT_HEALTH = None

def normalize_bool(val, default=None):
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() == "true"
    return default

def storage_context_middleware():
    raw_config = request.headers.get("X-Config", "{}")

    print("====================== RAW CONFIG ======================")
    print(raw_config)
    print("========================================================")

    try:
        config = json.loads(raw_config)
    except Exception:
        config = {}

    # -------------------------
    # Split config properly
    # -------------------------
    base = config.get("base", {})
    artifact_metadata = config.get("artifact_metadata", {})
    request_metadata = config.get("request_metadata", {})

    # -------------------------
    # Normalize env (from base)
    # -------------------------
    env = str(base.get("storage_env", DEFAULT_ENV)).lower()
    if env not in ("prod", "dev"):
        env = DEFAULT_ENV

    # -------------------------
    # Normalize health (from artifact_metadata for now)
    # -------------------------
    health = normalize_bool(
        artifact_metadata.get("is_healthy", DEFAULT_HEALTH),
        DEFAULT_HEALTH
    )

    # -------------------------
    # Store cleanly in context
    # -------------------------
    g.storage_env = env
    g.is_healthy = health

    g.base_config = base
    g.artifact_metadata = artifact_metadata
    g.request_metadata = request_metadata

    print("=== PARSED CONFIG ===")
    print({
        "env": g.storage_env,
        "is_healthy": g.is_healthy,
        "artifact_metadata": g.artifact_metadata,
        "request_metadata": g.request_metadata
    })