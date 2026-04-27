from flask import g, has_request_context

DEFAULT_ENV = "prod"
DEFAULT_HEALTH = False

def get_storage_env():
    if has_request_context():
        return getattr(g, "storage_env", DEFAULT_ENV)
    return DEFAULT_ENV

def is_dev_request() -> bool:    
    #return get_storage_env() == "dev"
    return True

def get_is_healthy():
    return getattr(g, "is_healthy", DEFAULT_HEALTH)

def get_leaf_config():
    if has_request_context():
        return getattr(g, "leaf_config", {})
    return {}

def get_full_config():
    return {
        "storage_env": get_storage_env(),
        "is_healthy": get_is_healthy(),
        **get_leaf_config()
    }