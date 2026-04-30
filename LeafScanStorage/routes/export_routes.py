from flask import Blueprint, jsonify, send_file, render_template, request
from pathlib import Path
import tempfile
import shutil

from core.PathConfig import (
    PROD_DIR,
    DEV_DIR,
    OBJECTS_SUBDIR
)

from core.export_context import resolve_export_storage_env
from services.export_service import rebuild_exports


export_bp = Blueprint("exports", __name__)


@export_bp.route("/exports/page", methods=["GET"])
def export_ui():
    return render_template("exports_page.html")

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


@export_bp.route("/exports/download/latest", methods=["GET"])
def download_latest():
    try:
        storage_env = resolve_export_storage_env()
        mode = request.args.get("mode", "full")

        base_dir = DEV_DIR if storage_env == "dev" else PROD_DIR
        export_dir =  base_dir / "exports"

        if mode == "index":
            csv_path = export_dir / mode / "results.csv"

            if not csv_path.exists():
                # OPTIONAL: rebuild if missing
                rebuild_exports(
                    input_dir=base_dir / OBJECTS_SUBDIR,
                    output_dir=export_dir,
                    mode="index"
                )

            return send_file(
                csv_path,
                as_attachment=True,
                download_name="leafscan_results.csv",
                mimetype="text/csv"
            )

        else:
            zip_path = export_dir / mode /  "exports_full.zip"

            if not zip_path.exists():
                # ✅ Rebuild + regenerate zip
                rebuild_exports(
                    input_dir=base_dir / OBJECTS_SUBDIR,
                    output_dir=export_dir,
                    mode="full"
                )

                shutil.make_archive(
                    str(zip_path).replace(".zip", ""),
                    "zip",
                    export_dir / mode
                )

            return send_file(
                zip_path,
                as_attachment=True,
                download_name="leafscan_export.zip"
            )

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@export_bp.route("/exports/download", methods=["POST"])
def export_download():
    try:
        storage_env = resolve_export_storage_env()
        body = request.get_json(silent=True) or {}

        collector_name = body.get("collector_name")
        last_x_fields = body.get("last_x_fields")
        download_mode = body.get("mode", "full")

        filters = []
        filter_params = {}

        if collector_name:
            filters.append("collector_name")
            filter_params["collector_name"] = collector_name

        if last_x_fields:
            filters.append("last_x_fields")
            filter_params["count"] = int(last_x_fields)

        base_dir = DEV_DIR if storage_env == "dev" else PROD_DIR

        result = rebuild_exports(
            input_dir=base_dir / OBJECTS_SUBDIR,
            output_dir=base_dir / "exports",
            filters=filters,
            filter_params=filter_params,
            mode=download_mode
        )

        export_dir = base_dir / "exports" / download_mode

        # -------------------------
        # ✅ INDEX MODE → return CSV directly
        # -------------------------
        if download_mode == "index":
            csv_path = export_dir / "results.csv"

            if not csv_path.exists():
                raise Exception("Index CSV not found")

            return send_file(
                csv_path,
                as_attachment=True,
                download_name="leafscan_results.csv",
                mimetype="text/csv"
            )

        # -------------------------
        # ✅ FULL MODE → return ZIP
        # -------------------------
        zip_path = export_dir / "exports_full.zip"

        shutil.make_archive(
             str(zip_path).replace(".zip", ""),
            "zip",
            export_dir
        )

        return send_file(
            zip_path,
            as_attachment=True,
            download_name="leafscan_export.zip"
        )

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500