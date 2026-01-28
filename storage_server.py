import shutil, hashlib, json, time
from flask import Flask, request, jsonify, send_file, abort
from flask_cors import CORS
from pathlib import Path

from Scripts.ComputeChecksum import compute_data_checksum
from Scripts.ArtifactIndex import get_artifact_index, reset_sqlite

app = Flask(__name__)
CORS(app)

BASE_DIR = Path("/volume/rhgit/leafscan")  # CephFS mount
#BASE_DIR = Path("./software/leafscan")  # Local mount
OBJECTS_DIR = BASE_DIR / "objects"
OBJECTS_DIR.mkdir(parents=True, exist_ok=True)

def _hash_prefix(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:2]

def object_path(video_id: str, artifact: str, version: str, ext: str):
    prefix = _hash_prefix(video_id)
    return (
        OBJECTS_DIR
        / prefix
        / video_id
        / artifact
        / f"{version}.{ext}"
    )

def latest_path(video_id: str, artifact: str):
    prefix = _hash_prefix(video_id)
    return (
        OBJECTS_DIR
        / prefix
        / video_id
        / artifact
        / "latest"
    )

def sha256_file(path: Path, chunk_size=1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()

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
    try:
        shutil.rmtree(OBJECTS_DIR)
        OBJECTS_DIR.mkdir(parents=True, exist_ok=True)
        reset_sqlite()
        return jsonify({"status": "ok", "message": "Permanent storage cleared"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/exists", methods=["GET"])
def exists_object():
    video_id = request.args.get("video_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")
    checksum = request.args.get("checksum")

    path = object_path(video_id, artifact, version, ext)

    if not path.exists():
        return {"exists": False, "checksum": None}

    if not checksum:
        return {"exists": False, "checksum": None}

    store_checksum = sha256_file(path)
    return {"exists": (store_checksum == checksum), "checksum": store_checksum}

@app.route("/upload", methods=["POST"])
def upload_object():
    entry_id = request.headers.get("X-Video-ID")
    artifact = request.headers.get("X-Artifact")
    ext = request.headers.get("X-ext")

    if not entry_id or not artifact or not ext:
        abort(400, "Missing required headers")

    artifact_root = OBJECTS_DIR / _hash_prefix(entry_id) / entry_id / artifact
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
    key = (entry_id, artifact)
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





'''
@app.route("/upload", methods=["POST"])
def upload_object():
    """
    Upload an object (video or JSON). Handles immutable videos and versioned JSON artifacts.
    Videos are never overwritten. JSON artifacts are saved as a new version
    only if their 'params' or 'results' differ from the latest.
    """

    video_id = request.headers.get("X-Video-ID")
    artifact = request.headers.get("X-Artifact")
    ext = request.headers.get("X-Ext")  # "mp4", "json"

    if not all([video_id, artifact, ext]):
        return {"status": "error", "message": "Missing required headers"}, 400

    artifact_dir = OBJECTS_DIR / _hash_prefix(video_id) / video_id / artifact
    artifact_dir.mkdir(parents=True, exist_ok=True)

    if ext == "mp4":
        # Immutable video: always save if doesn't exist, ignore if exists
        path = artifact_dir / f"{artifact}.{ext}"
        if path.exists():
            return {"status": "ok", "message": "Video already exists"}, 200

        h = hashlib.sha256()
        with open(path, "wb") as f:
            for chunk in request.stream:
                if chunk:
                    f.write(chunk)
                    h.update(chunk)

        return {"status": "ok", "checksum": h.hexdigest(), "version": "v1"}, 201

    elif ext == "json":
        # Load incoming JSON from stream
        raw_bytes = b"".join(chunk for chunk in request.stream if chunk)
        try:
            incoming = json.loads(raw_bytes.decode("utf-8"))
        except Exception as e:
            return {"status": "error", "message": f"Invalid JSON: {e}"}, 400

        # Only consider 'params' and 'results' for checksum
        relevant = {k: incoming.get(k) for k in ["params", "results"]}
        incoming_hash = hashlib.sha256(json.dumps(relevant, sort_keys=True).encode()).hexdigest()

        # Check for latest version
        latest_path = artifact_dir / "latest.json"
        if latest_path.exists():
            try:
                latest_data = json.loads(latest_path.read_bytes())
                latest_relevant = {k: latest_data.get(k) for k in ["params", "results"]}
                latest_hash = hashlib.sha256(
                    json.dumps(latest_relevant, sort_keys=True).encode()
                ).hexdigest()
            except Exception:
                latest_hash = None
        else:
            latest_hash = None

        # Compare checksums
        if incoming_hash == latest_hash:
            return {"status": "ok", "message": "No changes detected"}, 200

        # Determine new version
        existing_versions = [
            f.stem for f in artifact_dir.glob("v*.json") if f.is_file()
        ]
        if existing_versions:
            new_version_num = max(int(v[1:]) for v in existing_versions) + 1
        else:
            new_version_num = 1
        new_version = f"v{new_version_num}"
        version_path = artifact_dir / f"{new_version}.json"

        # Save new version
        version_path.write_bytes(raw_bytes)

        # Update latest
        latest_path.write_bytes(raw_bytes)

        return {
            "status": "ok",
            "version": new_version,
            "checksum": incoming_hash
        }, 201

    else:
        return {"status": "error", "message": f"Unsupported extension {ext}"}, 400
'''


@app.route("/download", methods=["GET"])
def download_object():
    video_id = request.args.get("video_id")
    artifact = request.args.get("artifact")
    version = request.args.get("version", "latest")
    ext = request.args.get("ext")  # optional

    if not video_id or not artifact:
        abort(400, description="Missing video_id or artifact")

    # Resolve path
    if version == "latest":
        path = latest_path(video_id, artifact)
        if not path or not path.exists():
            abort(404)
        return send_file(path.resolve(), as_attachment=True)

    # Explicit version lookup
    artifact_dir = (
        OBJECTS_DIR
        / _hash_prefix(video_id)
        / video_id
        / artifact
    )

    if not artifact_dir.exists():
        abort(404)

    if ext:
        matches = list(artifact_dir.glob(f"{version}.{ext}"))
    else:
        matches = list(artifact_dir.glob(f"{version}.*"))

    if not matches:
        abort(404)

    return send_file(matches[0].resolve(), as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
