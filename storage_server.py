from flask import Flask, request, jsonify, send_file, abort
from flask_cors import CORS
from pathlib import Path
import shutil
import os
import hashlib

app = Flask(__name__)
CORS(app)

# Base directory for persistent storage
BASE_DIR = Path("/volume/rhgit/leafscan/storage") # DATA NODE
# BASE_DIR = Path("/home/icicle/Server-Permanent/rhgit/test/rhgit/leafscan/storage") # LOCAL SERVER
BASE_DIR.mkdir(parents=True, exist_ok=True)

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
        shutil.rmtree(BASE_DIR)
        BASE_DIR.mkdir(parents=True, exist_ok=True)
        return jsonify({"status": "ok", "message": "Permanent storage cleared"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/exists/<path:filename>")
def exists(filename):
    path = BASE_DIR / filename
    if not path.exists():
        return {"exists": False}

    checksum = request.args.get("checksum")
    if checksum:
        import hashlib
        h = hashlib.sha256()
        with open(path,"rb") as f:
            for c in iter(lambda: f.read(1024*1024), b""):
                h.update(c)
        if h.hexdigest() != checksum:
            return {"exists": False}

    return {"exists": True}

@app.route("/upload/<path:filename>", methods=["POST"])
def upload_file(filename):
    """
    Receive a streamed upload and write directly to disk.
    Designed to work with ComputeNode TeeStream streaming POST.
    """
    target_path = BASE_DIR / filename
    target_path.parent.mkdir(parents=True, exist_ok=True)

    # Stream request body directly to file
    with open(target_path, "wb") as f:
        for chunk in request.stream:
            if chunk:  # skip keep-alive chunks
                f.write(chunk)

    return {"status": "ok", "path": str(target_path)}, 201


@app.route("/download/<path:filename>", methods=["GET"])
def download_file(filename):
    """
    Retrieve a file from the storage.
    """
    target_path = BASE_DIR / filename
    if not target_path.exists():
        abort(404, description="File not found")

    return send_file(target_path, as_attachment=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
