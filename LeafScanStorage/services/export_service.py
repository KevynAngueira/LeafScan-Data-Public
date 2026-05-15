import hashlib
import os
import json
import shutil
import re
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from utils.manifest_helpers import collect_field_manifests
from utils.export_helpers import apply_export_filters


# -----------------------------
# CONFIG
# -----------------------------
PARAM_KEYS = [
    "leafNumber",
    "original_area",
    "simulated_area",
]

RESULT_KEYS = [
    "leaf_matching_defo_result",
    "area_comp_defo_result",
    "area_direct_defo_result",
]


# -----------------------------
# Helpers
# -----------------------------
def make_readable(path: Path):
    for root, dirs, files in os.walk(path):
        for d in dirs:
            os.chmod(Path(root) / d, 0o755)
        for f in files:
            os.chmod(Path(root) / f, 0o644)
    os.chmod(path, 0o755)


def unwrap_manifest(raw: dict):
    if not raw:
        return {}, {}
    if "data" in raw and "config" in raw:
        return raw["data"], raw["config"]
    return raw, {}


def sanitize_name(name: str) -> str:
    name = name.strip()
    name = re.sub(r"[^\w\s-]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name


def load_json(path: Path):
    if not path or not path.exists():
        return None
    with open(path, "r") as f:
        return json.load(f)


def find_entity_dir(objects_dir: Path, level: str, entity_id: str):
    level_dir = objects_dir / level
    if not level_dir.exists():
        return None

    for shard in level_dir.iterdir():
        if shard.is_dir():
            candidate = shard / entity_id
            if candidate.exists():
                return candidate
    return None


def latest_artifact_file(entity_dir: Path, artifact_name: str):
    if not entity_dir:
        return None

    artifact_dir = entity_dir / artifact_name
    if not artifact_dir.exists():
        return None

    matches = list(artifact_dir.glob("latest.*"))
    return matches[0] if matches else None


def copy_latest_artifacts(entity_dir: Path, export_leaf_dir: Path):
    copied_paths = {}

    for artifact_dir in entity_dir.iterdir():
        if not artifact_dir.is_dir():
            continue

        latest_files = list(artifact_dir.glob("latest.*"))
        if not latest_files:
            continue

        src = latest_files[0]
        dst = export_leaf_dir / f"{artifact_dir.name}{src.suffix}"

        shutil.copy2(src, dst)
        copied_paths[artifact_dir.name] = str(dst)

    return copied_paths


def extract_values(source: dict, keys: list):
    if not source:
        return [None] * len(keys)
    return [source.get(k) for k in keys]

def extract_leaf_name(full_name: str):
    if not full_name:
        return None

    parts = [p.strip() for p in full_name.split(">")]
    return parts[-1] if parts else full_name

def build_collision_token(resolved: dict):
    raw = "|".join([
        str(resolved.get("leaf_id")),
        str(resolved.get("collector_id")),
        str(resolved.get("device_id")),
        str(resolved.get("request_timestamp")),
    ])

    return hashlib.sha1(raw.encode()).hexdigest()[:4]

def build_leaf_export_dir(
    plant_export_dir: Path,
    resolved: dict
):

    print(resolved)
    print(resolved["leaf_name"])
    base_name = resolved["leaf_name"]

    candidate = plant_export_dir / base_name

    # Normal case
    if not candidate.exists():
        return candidate

    token = build_collision_token(resolved)

    collision_candidate = (
        plant_export_dir /
        f"{base_name}__{token}"
    )

    # Normal collision case
    if not collision_candidate.exists():
        return collision_candidate

    # Extremely rare fallback
    i = 2

    while True:
        fallback = (
            plant_export_dir /
            f"{base_name}__{token}_{i}"
        )

        if not fallback.exists():
            return fallback

        i += 1

# -----------------------------
# CORE: RESOLVE LEAF DATA
# -----------------------------
def resolve_leaf(objects_dir, leaf_dir, copied_paths=None):
    copied_paths = copied_paths or {}

    defol_path = latest_artifact_file(leaf_dir, "defoliation")
    defol_json = load_json(defol_path) if defol_path else {}

    meta_path = latest_artifact_file(leaf_dir, "metadata")
    meta_json = load_json(meta_path) if meta_path else {}

    config = meta_json.get("config", {})
    artifact_meta = config.get("artifact_metadata", {})
    request_meta = config.get("request_metadata", {})

    full_leaf_name = artifact_meta.get("name")

    return {
        "status": defol_json.get("status"),

        # Core data
        "params": defol_json.get("params", {}),
        "results": defol_json.get("results", {}),

        # Request / artifact metadata
        "request_timestamp": request_meta.get("request_timestamp"),
        "device_id": request_meta.get("device_id"),
        "collector_id": request_meta.get("collector_id"),
        "collector_name": request_meta.get("collector_name"),

        "leaf_id": artifact_meta.get("leaf_id"),
        "leaf_name": extract_leaf_name(full_leaf_name),
        "is_healthy": artifact_meta.get("is_healthy"),

        "last_updated": defol_json.get("last_updated"),
        "artifacts": copied_paths
    }


# -----------------------------
# CORE: ROW BUILDER
# -----------------------------
def build_index_row(context, leaf_id, leaf_index, resolved):
    params = resolved["params"]
    results = resolved["results"]

    row = [
        context["field_id"],
        context["field_name"],

        context["plant_id"],
        context["plant_name"],

        resolved.get("leaf_id") or leaf_id,
        resolved.get("leaf_name"),
        leaf_index,

        resolved["status"],
    ]

    row += extract_values(params, PARAM_KEYS)
    row += extract_values(results, RESULT_KEYS)

    row += [
        resolved.get("is_healthy"),
        resolved.get("device_id"),
        resolved.get("collector_id"),
        resolved.get("collector_name"),
        resolved.get("request_timestamp"),
        context.get("field_last_updated"),
    ]

    return row


# -----------------------------
# LEAF EXPORT
# -----------------------------
def export_leaf(
    objects_dir,
    leaf_id,
    plant_export_dir,
    leaf_index,
    context,
    writer,
    mode="full"
):
    leaf_dir = find_entity_dir(objects_dir, "leaf", leaf_id)
    if not leaf_dir:
        return

    copied_paths = {}

    # Resolve metadata BEFORE deciding directory name
    resolved = resolve_leaf(objects_dir, leaf_dir, copied_paths)

    leaf_export_dir = build_leaf_export_dir(
        plant_export_dir,
        resolved
    )

    # -------------------------
    # INDEX MODE: no copying
    # -------------------------
    if mode == "full":
        leaf_export_dir.mkdir(parents=True, exist_ok=True)
        copied_paths = copy_latest_artifacts(leaf_dir, leaf_export_dir)

    resolved = resolve_leaf(objects_dir, leaf_dir, copied_paths)

    row = build_index_row(context, leaf_id, leaf_index, resolved)
    writer.writerow(row)


# -----------------------------
# PLANT EXPORT
# -----------------------------
def export_plant(objects_dir, plant_id, field_export_dir, context, writer, mode):
    plant_dir = find_entity_dir(objects_dir, "plant", plant_id)
    if not plant_dir:
        return

    manifest_path = latest_artifact_file(plant_dir, "manifest")
    raw_manifest = load_json(manifest_path)
    manifest, manifest_config = unwrap_manifest(raw_manifest)

    plant_name = sanitize_name(manifest.get("name", f"plant_{plant_id}"))

    plant_export_dir = field_export_dir / plant_name
    
    if mode == "full" and manifest_path:
        plant_export_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest_path, plant_export_dir / "plant_manifest.json")

    context.update({
        "plant_id": plant_id,
        "plant_name": plant_name
    })

    for i, leaf_id in enumerate(manifest.get("leaves", []), start=1):
        export_leaf(
            objects_dir,
            leaf_id,
            plant_export_dir,
            i,
            context,
            writer,
            mode
        )


# -----------------------------
# FIELD EXPORT
# -----------------------------
def export_field(objects_dir, field_id, export_root, context, writer, mode):
    field_dir = find_entity_dir(objects_dir, "field", field_id)
    if not field_dir:
        return

    manifest_path = latest_artifact_file(field_dir, "manifest")
    raw_manifest = load_json(manifest_path)
    manifest, manifest_config = unwrap_manifest(raw_manifest)
    meta = manifest_config.get("meta", {})

    field_name = sanitize_name(manifest.get("name", f"field_{field_id}"))

    field_export_dir = export_root / field_name

    if mode == "full" and manifest_path:
        field_export_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(manifest_path, field_export_dir / "field_manifest.json")

    context.update({
        "field_id": field_id,
        "field_name": field_name,
        "field_last_updated": manifest.get("last_updated"),
    })

    for plant_id in manifest.get("plants", []):
        export_plant(
            objects_dir,
            plant_id,
            field_export_dir,
            context,
            writer,
            mode
        )


# -----------------------------
# MAIN ENTRYPOINT
# -----------------------------
def rebuild_exports(
    input_dir: Path,
    output_dir: Path,
    filters=None,
    filter_params=None,
    mode="full"   # "index" | "full"
):
    field_root = input_dir / "field"

    if not field_root.exists():
        raise Exception("No field directory found")

    filters = filters or []
    filter_params = filter_params or []

    with TemporaryDirectory() as tmp:
        temp_export_root = Path(tmp)

        index_dir = temp_export_root / "index" if mode=="full" else temp_export_root
        index_dir.mkdir(parents=True, exist_ok=True)

        csv_path = index_dir / "results.csv"
        csv_file = open(csv_path, "w", newline="")
        writer = csv.writer(csv_file)

        header = [
            "field_id",
            "field_name",
            "plant_id",
            "plant_name",
            "leaf_id",
            "leaf_name",
            "leaf_index",
            "status",
        ] + PARAM_KEYS + RESULT_KEYS + [
            "is_healthy",
            "device_id",
            "collector_id",
            "collector_name",
            "request_timestamp",
            "field_last_updated",
        ]

        writer.writerow(header)

        root_context = {"writer": writer}

        field_manifests = collect_field_manifests(input_dir)

        if not field_manifests:
            raise Exception("No valid field manifests found")

        field_manifests = apply_export_filters(
            field_manifests=field_manifests,
            filters=filters,
            filter_params=filter_params
        )

        all_field_ids = [f["field_id"] for f in field_manifests]

        if not all_field_ids:
            raise Exception("No fields matched export filters")

        for field_id in all_field_ids:
            print(f"Exporting field {field_id}")

            export_field(
                input_dir,
                field_id,
                temp_export_root,
                root_context,
                writer,
                mode
            )

        csv_file.close()

        output_dir = output_dir / mode
        backup_dir = output_dir.with_name(output_dir.name + "_old")

        if backup_dir.exists():
            shutil.rmtree(backup_dir)

        if output_dir.exists():
            output_dir.rename(backup_dir)

        shutil.move(str(temp_export_root), str(output_dir))

        make_readable(output_dir)

        if backup_dir.exists():
            shutil.rmtree(backup_dir)

    return {
        "status": "success",
        "output_dir": str(output_dir),
        "exported_field_count": len(all_field_ids),
        "mode": mode,
        "applied_filters": filters
    }