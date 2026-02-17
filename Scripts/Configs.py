from pathlib import Path

BASE_DIR = Path("/volume/rhgit/leafscan")  # CephFS mount
#BASE_DIR = Path("./software/leafscan")  # Local mount
OBJECTS_DIR = BASE_DIR / "objects"

FIELDS_DIR = OBJECTS_DIR / "field"
PLANTS_DIR = OBJECTS_DIR / "plant"
LEAVES_DIR = OBJECTS_DIR / "leaf"

OBJECTS_DIR.mkdir(parents=True, exist_ok=True)