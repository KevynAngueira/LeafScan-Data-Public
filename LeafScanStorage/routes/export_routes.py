from flask import Blueprint, jsonify, request
from pathlib import Path

from core.PathConfig import (
    PROD_DIR,
    DEV_DIR,
    OBJECTS_SUBDIR
)

from core.export_context import resolve_export_storage_env
from services.export_service import rebuild_exports


export_bp = Blueprint("exports", __name__)


@export_bp.route("/exports/prepare", methods=["POST"])
def prepare_exports():
    try:
        storage_env = resolve_export_storage_env()

        body = request.get_json(silent=True) or {}
        filters = body.get("filters", [])
        filter_params = body.get("filter_params", {})

        base_dir = DEV_DIR if storage_env == "dev" else PROD_DIR

        result = rebuild_exports(
            input_dir=base_dir / OBJECTS_SUBDIR,
            output_dir=base_dir / "exports",
            filters=filters,
            filter_params=filter_params
        )

        return jsonify({
            "status": "success",
            "storage_env": storage_env,
            **result
        })

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500