import os
import json
import shutil
import re
import csv
from pathlib import Path
from tempfile import TemporaryDirectory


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

    # New format
    if "data" in raw and "config" in raw:
        return raw["data"], raw["config"]

    # Legacy format fallback
    return raw, {}

def sanitize_name(name: str) -> str:
    name = name.strip()
    name = re.sub(r"[^\w\s-]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name


def load_json(path: Path):
    if not path.exists():
        return None

    with open(path, "r") as f:
        return json.load(f)


def find_entity_dir(objects_dir: Path, level: str, entity_id: str):
    level_dir = objects_dir / level

    if not level_dir.exists():
        return None

    for shard in level_dir.iterdir():
        if not shard.is_dir():
            continue

        candidate = shard / entity_id

        if candidate.exists():
            return candidate

    return None


def latest_artifact_file(entity_dir: Path, artifact_name: str):
    artifact_dir = entity_dir / artifact_name

    if not artifact_dir.exists():
        return None

    matches = list(artifact_dir.glob("latest.*"))

    if not matches:
        return None

    return matches[0]


def copy_latest_artifacts(entity_dir: Path, export_leaf_dir: Path):
    copied_paths = {}

    for artifact_dir in entity_dir.iterdir():
        if not artifact_dir.is_dir():
            continue

        latest_files = list(artifact_dir.glob("latest.*"))

        if not latest_files:
            continue

        src = latest_files[0]
        ext = src.suffix

        dst = export_leaf_dir / f"{artifact_dir.name}{ext}"

        shutil.copy2(src, dst)
        copied_paths[artifact_dir.name] = str(dst)

    return copied_paths


# -----------------------------
# Export Logic
# -----------------------------
def export_leaf(
    objects_dir,
    leaf_id,
    plant_export_dir,
    leaf_index,
    context
):
    leaf_dir = find_entity_dir(objects_dir, "leaf", leaf_id)

    if not leaf_dir:
        print(f"Missing leaf {leaf_id}")
        return

    leaf_export_dir = plant_export_dir / f"Leaf_{leaf_index}"
    leaf_export_dir.mkdir(parents=True, exist_ok=True)

    copied_paths = copy_latest_artifacts(
        leaf_dir,
        leaf_export_dir
    )

    writer = context["writer"]

    writer.writerow([
        context["field_id"],
        context["field_name"],
        context["plant_id"],
        context["plant_name"],
        leaf_id,
        leaf_index,
        copied_paths.get("video"),
        copied_paths.get("defoliation"),
        copied_paths.get("reconstruction"),
    ])


def export_plant(
    objects_dir,
    plant_id,
    field_export_dir,
    context
):
    plant_dir = find_entity_dir(objects_dir, "plant", plant_id)

    if not plant_dir:
        return

    manifest_path = latest_artifact_file(
        plant_dir,
        "manifest"
    )

    if not manifest_path:
        return

    raw_manifest = load_json(manifest_path)
    manifest, manifest_config = unwrap_manifest(raw_manifest)


    plant_name = sanitize_name(
        manifest.get("name", f"plant_{plant_id}")
    )

    plant_export_dir = field_export_dir / plant_name
    plant_export_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(
        manifest_path,
        plant_export_dir / "plant_manifest.json"
    )

    plant_context = context.copy()
    plant_context.update({
        "plant_id": plant_id,
        "plant_name": plant_name
    })

    for i, leaf_id in enumerate(
        manifest.get("leaves", []),
        start=1
    ):
        export_leaf(
            objects_dir,
            leaf_id,
            plant_export_dir,
            i,
            plant_context
        )


def export_field(
    objects_dir,
    field_id,
    export_root,
    context
):
    field_dir = find_entity_dir(
        objects_dir,
        "field",
        field_id
    )

    if not field_dir:
        return

    manifest_path = latest_artifact_file(
        field_dir,
        "manifest"
    )

    if not manifest_path:
        return

    raw_manifest = load_json(manifest_path)
    manifest, manifest_config = unwrap_manifest(raw_manifest)

    field_name = sanitize_name(
        manifest.get("name", f"field_{field_id}")
    )

    field_export_dir = export_root / field_name
    field_export_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(
        manifest_path,
        field_export_dir / "field_manifest.json"
    )

    field_context = context.copy()
    field_context.update({
        "field_id": field_id,
        "field_name": field_name
    })

    for plant_id in manifest.get("plants", []):
        export_plant(
            objects_dir,
            plant_id,
            field_export_dir,
            field_context
        )


# -----------------------------
# Main Public API
# -----------------------------
def rebuild_exports(
    input_dir: Path,
    output_dir: Path,
    filters: dict = None
):
    """
    input_dir:
        canonical objects directory

    output_dir:
        final export directory

    filters:
        reserved for future filtering:
            {
                "field_ids": [...],
                "latest_n_fields": 10
            }
    """

    field_root = input_dir / "field"

    if not field_root.exists():
        raise Exception("No field directory found")

    filters = filters or {}

    with TemporaryDirectory() as tmp:
        temp_export_root = Path(tmp)

        index_dir = temp_export_root / "index"
        index_dir.mkdir(parents=True, exist_ok=True)

        csv_path = index_dir / "leaves.csv"

        csv_file = open(csv_path, "w", newline="")
        writer = csv.writer(csv_file)

        writer.writerow([
            "field_id",
            "field_name",
            "plant_id",
            "plant_name",
            "leaf_id",
            "leaf_index",
            "video_path",
            "defoliation_path",
            "reconstruction_path"
        ])

        root_context = {
            "writer": writer
        }

        all_field_ids = []

        for shard_dir in field_root.iterdir():
            if not shard_dir.is_dir():
                continue

            for field_dir in shard_dir.iterdir():
                all_field_ids.append(field_dir.name)

        # -------------------------
        # Future filtering hook
        # -------------------------
        if "field_ids" in filters:
            allowed = set(filters["field_ids"])
            all_field_ids = [
                f for f in all_field_ids
                if f in allowed
            ]

        # placeholder for:
        # latest_n_fields

        for field_id in all_field_ids:
            print(f"Exporting field {field_id}")

            export_field(
                input_dir,
                field_id,
                temp_export_root,
                root_context
            )

        csv_file.close()

        backup_dir = output_dir.with_name(
            output_dir.name + "_old"
        )

        if backup_dir.exists():
            shutil.rmtree(backup_dir)

        if output_dir.exists():
            output_dir.rename(backup_dir)

        shutil.move(
            str(temp_export_root),
            str(output_dir)
        )

        make_readable(output_dir)

        if backup_dir.exists():
            shutil.rmtree(backup_dir)

    return {
        "status": "success",
        "output_dir": str(output_dir)
    }