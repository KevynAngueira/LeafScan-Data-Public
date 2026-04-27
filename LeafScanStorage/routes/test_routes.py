from flask import Blueprint

test_bp = Blueprint("health", __name__)


@test_bp.route("/ping")
def ping():
    print("\n\nHello World!\n\n")
    return {
        "status": "ok",
        "msg": "Hello World!"
    }