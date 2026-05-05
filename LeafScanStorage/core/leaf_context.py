from flask import g, has_request_context

DEFAULT_ENV = "prod"
DEFAULT_HEALTH = None

def get_storage_env():
    if has_request_context():
        return getattr(g, "storage_env", DEFAULT_ENV)
    return DEFAULT_ENV

def get_is_healthy():
    return getattr(g, "is_healthy", DEFAULT_HEALTH)

def get_base_config():
    if has_request_context():
        return getattr(g, "base_config", {})
    return {}

def get_artifact_metadata():
    if has_request_context():
        return getattr(g, "artifact_metadata", {})
    return {}

def get_request_metadata():
    if has_request_context():
        return getattr(g, "request_metadata", {})
    return {}

def get_full_config():
    return {
        "base": get_base_config(),
        "artifact_metadata": get_artifact_metadata(),
        "request_metadata": get_request_metadata()
    }

# ===============================
#  HELPERS
# ===============================

def is_dev_request():
    return get_storage_env() == "dev"

def is_healthy_request():
    return get_is_healthy()