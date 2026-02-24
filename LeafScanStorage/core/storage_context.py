from flask import g, has_request_context

DEFAULT_ENV = "prod"

def get_storage_env():
    if has_request_context():
        return getattr(g, "storage_env", DEFAULT_ENV)
    return DEFAULT_ENV

def is_dev_request() -> bool:
    return get_storage_env() == "dev"