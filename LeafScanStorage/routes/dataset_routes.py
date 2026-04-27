import csv
from tempfile import NamedTemporaryFile

from flask import Blueprint, request, jsonify, abort, send_file

from core.PathConfig import (
    HEALTHY_DATASET_DIR,
    RECONSTRUCTIONS_DIR
)

from LeafScanStorage.core.storage_helpers import (
    get_objects_dir,
    latest_path,
    load_json
)

dataset_bp = Blueprint("dataset", __name__)


@dataset_bp.route("/download/results", methods=["GET"])
def download_results():
    temp_file = NamedTemporaryFile(
        mode="w",
        delete=False,
        newline="",
        suffix=".csv"
    )

    writer = csv.writer(temp_file)

    writer.writerow([
        "field_id",
        "field_name",
        "plant_id",
        "plant_name",
        "leaf_id",
        "status",
        "original_area",
        "simulated_area",
        "defoliation",
        "last_updated"
    ])

    field_root = get_objects_dir() / "field"

    for prefix_dir in field_root.iterdir():
        if not prefix_dir.is_dir():
            continue

        for field_dir in prefix_dir.iterdir():
            field_id = field_dir.name

            field_manifest = load_json(
                latest_path("field", field_id, "manifest").with_suffix(".json")
            )

            if not field_manifest:
                continue

            for plant_id in field_manifest.get("plants", []):
                plant_manifest = load_json(
                    latest_path("plant", plant_id, "manifest").with_suffix(".json")
                )

                if not plant_manifest:
                    continue

                for leaf_id in plant_manifest.get("leaves", []):
                    defol_json = load_json(
                        latest_path("leaf", leaf_id, "defoliation").with_suffix(".json")
                    )

                    if not defol_json:
                        continue

                    writer.writerow([
                        field_id,
                        field_manifest.get("name"),
                        plant_id,
                        plant_manifest.get("name"),
                        leaf_id,
                        defol_json.get("status"),
                        defol_json.get("params", {}).get("original_area"),
                        defol_json.get("params", {}).get("simulated_area"),
                        defol_json.get("results", {}).get("defoliation"),
                        defol_json.get("last_updated")
                    ])

    temp_file.close()

    return send_file(
        temp_file.name,
        as_attachment=True,
        download_name="leafscan_results.csv",
        mimetype="text/csv"
    )


@dataset_bp.route("/serve_healthy/image", methods=["GET"])
def get_healthy_image():
    leaf_id = request.args.get("leaf_id")

    if not leaf_id or not leaf_id.isdigit():
        abort(400, "Missing leaf_id")

    file_path = (RECONSTRUCTIONS_DIR / f"{leaf_id}.jpg").resolve()

    if not str(file_path).startswith(str(RECONSTRUCTIONS_DIR.resolve())):
        abort(403)

    if not file_path.exists():
        abort(404)

    return send_file(
        file_path,
        as_attachment=False,
        conditional=True
    )


@dataset_bp.route("/serve_healthy/meta", methods=["GET"])
def get_healthy_meta_batch():
    leaf_ids_param = request.args.get("leaf_ids")

    if not leaf_ids_param:
        abort(400, "Missing leaf_ids")

    try:
        leaf_ids = [
            int(x.strip())
            for x in leaf_ids_param.split(",")
        ]
    except ValueError:
        abort(400, "Invalid leaf_ids format")

    geom_csv = HEALTHY_DATASET_DIR / "geom.csv"
    results = {}

    with open(geom_csv, newline="") as csvfile:
        reader = list(csv.DictReader(csvfile))

        for lid in leaf_ids:
            if 0 <= lid < len(reader):
                results[str(lid)] = float(reader[lid]["area"])

    missing = [
        str(lid)
        for lid in leaf_ids
        if str(lid) not in results
    ]

    return jsonify({
        "results": results,
        "missing": missing
    })