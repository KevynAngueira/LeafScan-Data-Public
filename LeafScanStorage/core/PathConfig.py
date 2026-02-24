from pathlib import Path

BASE_DIR = Path("/volume/leafscan")  # CephFS mount
#BASE_DIR = Path("./software/leafscan")  # Local mount

PROD_DIR = BASE_DIR / "prod"
DEV_DIR = BASE_DIR / "dev"

OBJECTS_SUBDIR = "objects"

FIELDS_SUBDIR = f"{OBJECTS_SUBDIR}/field"
PLANTS_SUBDIR = f"{OBJECTS_SUBDIR}/plant"
LEAVES_SUBDIR = f"{OBJECTS_SUBDIR}/leaf"

(PROD_DIR / OBJECTS_SUBDIR).mkdir(parents=True, exist_ok=True)
(DEV_DIR / OBJECTS_SUBDIR).mkdir(parents=True, exist_ok=True)