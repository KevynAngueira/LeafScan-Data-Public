from flask import g, request

DEFAULT_ENV = "prod"

def storage_context_middleware():
    env = request.headers.get("X-Storage-Env", DEFAULT_ENV)

    # normalize
    env = env.lower()

    if env not in ("prod", "dev"):
        env = DEFAULT_ENV

    g.storage_env = env