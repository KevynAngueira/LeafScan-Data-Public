import hashlib
import shutil
import time

from flask import Blueprint, request, jsonify, abort, send_file

from core.leaf_context import is_dev_request
from core.ComputeChecksum import compute_data_checksum
from core.ArtifactIndex import get_artifact_index, reset_sqlite

from core.storage_helpers import (
    get_objects_dir,
    base_path,
    object_path,
    latest_path,
    sha256_file
)

from core.leaf_context import get_is_healthy
from core.PathConfig import DEV_DIR, OBJECTS_SUBDIR

storage_bp = Blueprint("storage", __name__)


@storage_bp.route("/reset", methods=["POST"])
def reset_storage():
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

        return jsonify({
            "status": "ok",
            "message": "Permanent storage cleared"
        })

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@storage_bp.route("/exists", methods=["GET"])
def exists_object():
    level = request.args.get("level")
    entry_id = request.args.get("entry_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")

    path = object_path(level, entry_id, artifact, version, ext)

    if not path.exists():
        return {"exists": False, "checksum": None}

    return {
        "exists": True,
        "checksum": sha256_file(path)
    }


@storage_bp.route("/upload", methods=["POST"])
def upload_inference_object():
    level = request.headers.get("X-Level")
    entry_id = request.headers.get("X-Entry-ID")
    artifact = request.headers.get("X-Artifact")
    ext = request.headers.get("X-ext")

    if not all([level, entry_id, artifact, ext]):
        abort(400, "Missing required headers")

    print("\n=== UPLOAD CALLED ===")
    print({
        "level": level,
        "entry_id": entry_id,
        "artifact": artifact,
        "ext": ext
    })

    artifact_root = base_path(level, entry_id, artifact)
    artifact_root.mkdir(parents=True, exist_ok=True)

    tmp_path = artifact_root / "incoming.tmp"

    full_hasher = hashlib.sha256()
    raw_bytes = bytearray()

    with open(tmp_path, "wb") as f:
        for chunk in request.stream:
            if not chunk:
                continue

            f.write(chunk)
            full_hasher.update(chunk)
            raw_bytes.extend(chunk)

    full_checksum = full_hasher.hexdigest()

    if ext == "json":
        data_checksum = compute_data_checksum(bytes(raw_bytes))
    else:
        data_checksum = full_checksum

    index = get_artifact_index()
    key = (level, entry_id, artifact)
    existing = index.get_latest(key)

    if existing:
        print("Existing entry found:")
        print(existing)

    print("Checksums:")
    print({
        "full_checksum": full_checksum,
        "data_checksum": data_checksum
    })

    if existing and existing["data_checksum"] == data_checksum:
        print("UPLOAD IGNORED (same checksum)")
        tmp_path.unlink(missing_ok=True)

        return {
            "status": "ignored",
            "checksum": full_checksum,
            "version": existing["latest_version"]
        }, 200

    new_version = 1 if not existing else existing["latest_version"] + 1

    final_path = artifact_root / f"v{new_version}.{ext}"
    latest_file = artifact_root / f"latest.{ext}"

    tmp_path.rename(final_path)
    shutil.copyfile(final_path, latest_file)

    print("STORING NEW VERSION:")
    print({
        "new_version": new_version,
        "is_healthy": get_is_healthy()
    })

    index.update_latest(
        level=level,
        entry_id=entry_id,
        artifact=artifact,
        version=new_version,
        full_checksum=full_checksum,
        data_checksum=data_checksum,
        artifact_dir=str(artifact_root),
        received_at=time.time(),
        defoliation=None,
        is_healthy=get_is_healthy()
    )

    row = index.get_latest((level, entry_id, artifact))
    print("POST-WRITE SQLITE ROW:")
    print(row)

    print("SQLITE UPDATED")

    return {
        "status": "stored",
        "checksum": full_checksum,
        "version": new_version
    }, 201


@storage_bp.route("/download", methods=["GET"])
def download_inference_object():
    level = request.args.get("level")
    entry_id = request.args.get("entry_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")

    if not entry_id or not artifact:
        abort(400, "Missing entry_id or artifact")

    if version == "latest":
        path = latest_path(level, entry_id, artifact)

        if not path.exists():
            abort(404)

        return send_file(path.resolve(), as_attachment=True)

    artifact_dir = base_path(level, entry_id, artifact)

    if not artifact_dir.exists():
        abort(404)

    matches = (
        list(artifact_dir.glob(f"{version}.{ext}"))
        if ext
        else list(artifact_dir.glob(f"{version}.*"))
    )

    if not matches:
        abort(404)

    return send_file(matches[0].resolve(), as_attachment=True)