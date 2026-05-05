import os
from pathlib import Path


ENV = os.getenv("LEAFSCAN_ENV", "local")

if ENV == "prod":
    BASE_DIR = Path("/volume/leafscan")  # CephFS mount
else:
    BASE_DIR = Path("/tmp/leafscan-data")  # Local mount

PROD_DIR = BASE_DIR / "prod"
DEV_DIR = BASE_DIR / "dev"

OBJECTS_SUBDIR = "objects"

FIELDS_SUBDIR = f"{OBJECTS_SUBDIR}/field"
PLANTS_SUBDIR = f"{OBJECTS_SUBDIR}/plant"
LEAVES_SUBDIR = f"{OBJECTS_SUBDIR}/leaf"

(PROD_DIR / OBJECTS_SUBDIR).mkdir(parents=True, exist_ok=True)
(DEV_DIR / OBJECTS_SUBDIR).mkdir(parents=True, exist_ok=True)

HEALTHY_DATASET_DIR = Path("/volume/HealthyDataset")
RECONSTRUCTIONS_DIR = HEALTHY_DATASET_DIR / "reconstructions"