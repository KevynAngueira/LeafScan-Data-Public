from flask import Blueprint, jsonify, request
from pathlib import Path

from core.PathConfig import (
    PROD_DIR,
    DEV_DIR,
    OBJECTS_SUBDIR
)

from core.leaf_context import is_dev_request
from services.export_service import rebuild_exports


export_bp = Blueprint("exports", __name__)


def get_objects_dir():
    base = DEV_DIR if is_dev_request() else PROD_DIR
    return base / OBJECTS_SUBDIR


def get_exports_dir():
    base = DEV_DIR if is_dev_request() else PROD_DIR
    return base / "exports"


@export_bp.route("/exports/prepare", methods=["POST"])
def prepare_exports():
    try:
        body = request.get_json(silent=True) or {}

        filters = body.get("filters", {})

        result = rebuild_exports(
            input_dir=get_objects_dir(),
            output_dir=get_exports_dir(),
            filters=filters
        )

        return jsonify(result)

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500