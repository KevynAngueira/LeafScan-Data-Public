import json
from flask import Blueprint, jsonify, render_template, request

from core.ArtifactIndex import get_artifact_index
from modelRetraining.TrainingDatasetManager import TrainingDatasetManager

training_bp = Blueprint("training", __name__)

# -------------------------------------------------
# RETRAINING DASHBOARD
# -------------------------------------------------

@training_bp.route("/training/dashboard", methods=["GET"])
def training_dashboard():
    return render_template("retraining_page.html")

# -------------------------------------------------
# REBUILD TRANING DATASET
# -------------------------------------------------

@training_bp.route("/training/build/full", methods=["POST"])
def build_full():
    mgr = TrainingDatasetManager(get_artifact_index())

    full_version, path = mgr.build_full_dataset()

    return jsonify({
        "status": "ok",
        "full_version": full_version,
        "file": str(path)
    })

@training_bp.route("/training/build/append", methods=["POST"])
def build_append():
    mgr = TrainingDatasetManager(get_artifact_index())

    try:
        full_version, append_version, path = mgr.build_append_dataset()

        return jsonify({
            "status": "ok",
            "full_version": full_version,
            "append_version": append_version,
            "file": str(path)
        })

    except ValueError as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400

# -------------------------------------------------
# DEBUG PRINT TRAINING DATASET
# -------------------------------------------------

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

    full_files = sorted(mgr.full_dir.glob("full_v*.jsonl"))

    if not full_files:
        return jsonify({
            "status": "empty",
            "message": "No full dataset exists yet"
        })

    full_version = int(full_files[-1].stem.split("_v")[1])

    append_files = sorted(
        mgr.append_dir.glob(f"append_f{full_version}_a*.jsonl")
    )

    if not append_files:
        return jsonify({
            "status": "empty",
            "message": "No append datasets yet"
        })

    latest = append_files[-1]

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

@training_bp.route("/training/debug/sqlite/raw", methods=["GET"])
def debug_sqlite_raw():
    index = get_artifact_index()
    conn = index.conn

    limit = int(request.args.get("limit", 50))

    rows = conn.execute("""
        SELECT level, entry_id, artifact, latest_version,
               is_healthy, defoliation, received_at
        FROM artifacts
        ORDER BY received_at DESC
        LIMIT ?
    """, (limit,)).fetchall()

    return jsonify({
        "count": len(rows),
        "rows": [dict(r) for r in rows]
    })

@training_bp.route("/training/debug/sqlite/training", methods=["GET"])
def debug_sqlite_training():
    index = get_artifact_index()
    conn = index.conn

    rows = conn.execute("""
        SELECT level, entry_id, artifact, latest_version,
               is_healthy
        FROM artifacts
        WHERE is_healthy = 1
    """).fetchall()

    return jsonify({
        "count": len(rows),
        "rows": [dict(r) for r in rows[:50]]
    })

@training_bp.route("/training/debug/sqlite/summary", methods=["GET"])
def debug_sqlite_summary():
    index = get_artifact_index()
    conn = index.conn

    total = conn.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]

    healthy = conn.execute("""
        SELECT COUNT(*) FROM artifacts WHERE is_healthy = 1
    """).fetchone()[0]

    null_health = conn.execute("""
        SELECT COUNT(*) FROM artifacts WHERE is_healthy IS NULL
    """).fetchone()[0]

    by_level = conn.execute("""
        SELECT level, COUNT(*) as count
        FROM artifacts
        GROUP BY level
    """).fetchall()

    return jsonify({
        "total_rows": total,
        "healthy_rows": healthy,
        "null_is_healthy": null_health,
        "by_level": [dict(r) for r in by_level]
    })