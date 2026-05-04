import json
from flask import Blueprint, jsonify, render_template_string

from core.ArtifactIndex import get_artifact_index
from modelRetraining.TrainingDatasetManager import TrainingDatasetManager

training_bp = Blueprint("training", __name__)

@training_bp.route("/training/dashboard", methods=["GET"])
def training_dashboard():
    return render_template_string("retraining_page.html")

@training_bp.route("/training/debug/full", methods=["GET"])
def debug_full():
    mgr = TrainingDatasetManager(get_artifact_index())

    files = sorted(mgr.full_dir.glob("full_v*.jsonl"))
    if not files:
        return jsonify({"error": "no full dataset"}), 404

    latest = files[-1]

    rows = []
    with open(latest) as f:
        for i, line in enumerate(f):
            if i >= 20:
                break
            rows.append(json.loads(line))

    return jsonify({
        "file": latest.name,
        "rows": rows
    })

@training_bp.route("/training/debug/append", methods=["GET"])
def debug_append():
    mgr = TrainingDatasetManager(get_artifact_index())

    full_version, append_version, path = mgr.build_append_dataset()

    rows = []
    with open(path) as f:
        for i, line in enumerate(f):
            if i >= 20:
                break
            rows.append(json.loads(line))

    return jsonify({
        "full_version": full_version,
        "append_version": append_version,
        "file": str(path),
        "rows": rows
    })