import json
from flask import request
from core.PathConfig import DEV_DIR, PROD_DIR

DEFAULT_ENV = "dev"


def normalize_env(env):
    env = str(env).lower()

    if env not in ("prod", "dev"):
        return DEFAULT_ENV

    return env

def resolve_base_dir():
    env = resolve_path_storage_env()
    return (DEV_DIR if env == "dev" else PROD_DIR)

def resolve_path_storage_env():
    """
    Priority:
    1. JSON body
    2. query params
    3. X-Config header
    4. default
    """

    # -------------------------
    # Body
    # -------------------------
    body = request.get_json(silent=True) or {}

    if "storage_env" in body:
        return normalize_env(body["storage_env"])

    # -------------------------
    # Query params
    # -------------------------
    query_env = request.args.get("storage_env")

    if query_env:
        return normalize_env(query_env)

    # -------------------------
    # X-Config fallback
    # -------------------------
    raw_config = request.headers.get("X-Config")

    if raw_config:
        try:
            config = json.loads(raw_config)

            if "storage_env" in config:
                return normalize_env(
                    config["storage_env"]
                )

        except Exception:
            pass

    # -------------------------
    # Default
    # -------------------------
    return DEFAULT_ENV