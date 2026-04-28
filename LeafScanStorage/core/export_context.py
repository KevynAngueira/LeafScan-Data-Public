import json
from flask import request

DEFAULT_ENV = "dev"


def normalize_env(env):
    env = str(env).lower()

    if env not in ("prod", "dev"):
        return DEFAULT_ENV

    return env


def resolve_export_storage_env():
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
        print("=============== FOUND IN BODY")
        return normalize_env(body["storage_env"])

    # -------------------------
    # Query params
    # -------------------------
    query_env = request.args.get("storage_env")

    if query_env:
        print("=============== FOUND IN QUERY")
        return normalize_env(query_env)

    # -------------------------
    # X-Config fallback
    # -------------------------
    raw_config = request.headers.get("X-Config")

    if raw_config:
        try:
            config = json.loads(raw_config)

            if "storage_env" in config:
                print("=============== FOUND IN CONFIG")
                return normalize_env(
                    config["storage_env"]
                )

        except Exception:
            pass

    # -------------------------
    # Default
    # -------------------------
    print("=============== NOT FOUND")
    return DEFAULT_ENV