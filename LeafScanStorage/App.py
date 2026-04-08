import json, csv, time, re
import shutil, hashlib
from flask import Flask, request, jsonify, send_file, abort
from flask_cors import CORS
from pathlib import Path

from core.middleware.leaf_context import storage_context_middleware
from core.leaf_context import is_dev_request
from core.ComputeChecksum import compute_data_checksum
from core.ArtifactIndex import get_artifact_index, reset_sqlite
from core.PathConfig import PROD_DIR, DEV_DIR, OBJECTS_SUBDIR, HEALTHY_DATASET_DIR, RECONSTRUCTIONS_DIR

from tempfile import NamedTemporaryFile

app = Flask(__name__)
CORS(app)
app.before_request(storage_context_middleware)

def _hash_prefix(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:2]

def get_objects_dir():
    base = DEV_DIR if is_dev_request() else PROD_DIR
    return base / OBJECTS_SUBDIR

def _base_path(level: str, entry_id: str, artifact: str):
    objects_dir = get_objects_dir()
    prefix = _hash_prefix(entry_id)
    return (
        objects_dir
        / level
        / prefix
        / entry_id
        / artifact
    )

def _object_path(level: str, entry_id: str, artifact: str, version: str, ext: str):
    base = _base_path(level, entry_id, artifact)
    return (
        base / f"{version}.{ext}"
    )

def _latest_path(level: str, entry_id: str, artifact: str):
    base = _base_path(level, entry_id, artifact)
    return (
        base / "latest"
    )

def sha256_file(path: Path, chunk_size=1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()

def load_json(path: Path):
    if not path.exists():
        return None
    with open(path, "r") as f:
        return json.load(f)

@app.route("/ping")
def ping():
    print("\n\nHello World!\n\n")
    return {"status": "ok", "msg": "Hello World!"}

@app.route("/reset", methods=["POST"])
def reset_storage():
    """
    ⚠️ TESTING ONLY — Deletes all stored artifacts.
    Disabled in production.
    """
    if not is_dev_request():
        return jsonify({
            "status": "error",
            "message": "Reset allowed only for dev store"
        }), 403

    try:
        objects_dir = get_objects_dir()
        shutil.rmtree(objects_dir)
        objects_dir.mkdir(parents=True, exist_ok=True)
        reset_sqlite()
        return jsonify({"status": "ok", "message": "Permanent storage cleared"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/exists", methods=["GET"])
def exists_object():
    level = request.args.get("level")
    entry_id = request.args.get("entry_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")

    path = _object_path(level, entry_id, artifact, version, ext)

    if not path.exists():
        return {"exists": False, "checksum": None}

    store_checksum = sha256_file(path)
    return {"exists": True, "checksum": store_checksum}

@app.route("/upload", methods=["POST"])
def upload_inference_object():
    level = request.headers.get("X-Level")
    entry_id = request.headers.get("X-Entry-ID")
    artifact = request.headers.get("X-Artifact")
    ext = request.headers.get("X-ext")

    if not level or not entry_id or not artifact or not ext:
        abort(400, "Missing required headers")

    artifact_root = _base_path(level, entry_id, artifact)
    artifact_root.mkdir(parents=True, exist_ok=True)

    tmp_path = artifact_root / "incoming.tmp"

    full_hasher = hashlib.sha256()
    raw_bytes = bytearray()

    # 1️⃣ Stream upload + checksum
    with open(tmp_path, "wb") as f:
        for chunk in request.stream:
            if not chunk:
                continue
            f.write(chunk)
            full_hasher.update(chunk)
            raw_bytes.extend(chunk)

    full_checksum = full_hasher.hexdigest()

    # 2️⃣ Compute data-only checksum
    if ext == "json":
        data_checksum = compute_data_checksum(bytes(raw_bytes))
    else:
        data_checksum = full_checksum

    index = get_artifact_index()
    key = (level, entry_id, artifact)
    existing = index.get_latest(key)

    # 3️⃣ Version decision
    if existing and existing["data_checksum"] == data_checksum:
        # No semantic change
        tmp_path.unlink(missing_ok=True)

        return {
            "status": "ignored",
            "checksum": full_checksum,
            "version": existing["latest_version"]
        }, 200

    # 4️⃣ New version
    new_version = 1 if not existing else existing["latest_version"] + 1
    final_path = artifact_root / f"v{new_version}.{ext}"
    latest_path = artifact_root / f"latest.{ext}"
    tmp_path.rename(final_path)

    shutil.copyfile(final_path, latest_path)

    # 5️⃣ Update index
    index.update_latest(
        level=level,
        entry_id=entry_id,
        artifact=artifact,
        version=new_version,
        full_checksum=full_checksum,
        data_checksum=data_checksum,
        artifact_dir=str(artifact_root),
        received_at=time.time(),
    )

    print("📦 Artifact index snapshot:")
    for row in index.dump_all():
        print(row)

    return {
        "status": "stored",
        "checksum": full_checksum,
        "version": new_version
    }, 201


@app.route("/download", methods=["GET"])
def download_inference_object():
    level = request.args.get("level")
    entry_id = request.args.get("entry_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")  # optional

    if not entry_id or not artifact:
        abort(400, description="Missing entry_id or artifact")

    # Resolve path
    if version == "latest":
        path = _latest_path(level, entry_id, artifact)
        if not path or not path.exists():
            abort(404)
        return send_file(path.resolve(), as_attachment=True)

    # Explicit version lookup
    artifact_dir = _base_path(level, entry_id, artifact)
 
    if not artifact_dir.exists():
        abort(404)

    if ext:
        matches = list(artifact_dir.glob(f"{version}.{ext}"))
    else:
        matches = list(artifact_dir.glob(f"{version}.*"))

    if not matches:
        abort(404)

    return send_file(matches[0].resolve(), as_attachment=True)


@app.route("/download/results", methods=["GET"])
def download_results():

    temp_file = NamedTemporaryFile(mode="w", delete=False, newline="", suffix=".csv")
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

    # Instead of shard scanning — iterate known field shards
    field_root = get_objects_dir() / "field"

    for prefix_dir in field_root.iterdir():
        if not prefix_dir.is_dir():
            continue

        for field_dir in prefix_dir.iterdir():
            field_id = field_dir.name

            field_manifest_path = _latest_path("field", field_id, "manifest").with_suffix(".json")
            field_manifest = load_json(field_manifest_path)
            if not field_manifest:
                continue

            field_name = field_manifest.get("name")
            plant_ids = field_manifest.get("plants", [])

            for plant_id in plant_ids:

                plant_manifest_path = _latest_path("plant", plant_id, "manifest").with_suffix(".json")
                plant_manifest = load_json(plant_manifest_path)
                if not plant_manifest:
                    continue

                plant_name = plant_manifest.get("name")
                leaf_ids = plant_manifest.get("leaves", [])

                for leaf_id in leaf_ids:

                    defol_path = _latest_path("leaf", leaf_id, "defoliation").with_suffix(".json")
                    defol_json = load_json(defol_path)
                    if not defol_json:
                        continue

                    writer.writerow([
                        field_id,
                        field_name,
                        plant_id,
                        plant_name,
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

@app.route("/serve_healthy/image", methods=["GET"])
def get_healthy_image():
    """
    Serve a healthy reconstruction image by leaf_id.

    Example:
    /serve_healthy?leaf_id=006
    → /volume/HealthyDataset/006.jpg
    """
    leaf_id = request.args.get("leaf_id")

    if not leaf_id or not leaf_id.isdigit():
        abort(400, "Missing leaf_id")

    file_path = (RECONSTRUCTIONS_DIR / f"{leaf_id}.jpg").resolve()

    print("Checking file path:", file_path)
    print("Dataset root:", RECONSTRUCTIONS_DIR.resolve())
    print("Exists?", file_path.exists())

    # 🚨 Extra safety: ensure still inside dataset root
    if not str(file_path).startswith(str(RECONSTRUCTIONS_DIR.resolve())):
        abort(403, "Invalid path resolution")

    if not file_path.exists():
        abort(404, f"Leaf {leaf_id} not found")

    return send_file(
        file_path,
        as_attachment=False,
        conditional=True
    )

@app.route("/serve_healthy/meta", methods=["GET"])
def get_healthy_meta_batch():
    """
    Return metadata (area) for multiple healthy leaves.

    Example:
    /serve_healthy/meta?leaf_ids=001,002,006
    """

    leaf_ids_param = request.args.get("leaf_ids")

    if not leaf_ids_param:
        abort(400, "Missing leaf_ids")

    # Parse and validate
    leaf_ids = [lid.strip() for lid in leaf_ids_param.split(",") if lid.strip().isdigit()]

    if not leaf_ids:
        abort(400, "No valid leaf_ids provided")

    results = {}

    # 🔍 Scan CSV once
    with open(HEALTHY_DATASET_DIR, newline="") as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            for leaf_id in leaf_ids:
                if row["leaf_id"].startswith(leaf_id):
                    results[leaf_id] = float(row["area"])

    # Optionally: enforce all IDs found
    missing = [lid for lid in leaf_ids if lid not in results]

    return jsonify({
        "results": results,
        "missing": missing
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
