"""Central configuration for thresholds, labels, dataset bounds, and hybrid risk rules."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
FRONTEND_DIR = ROOT / "frontend"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
LABELS_PATH = Path(__file__).resolve().parent / "labels.json"

# Configurable SQLite path via environment variable (useful for Render Persistent Disk)
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(DATA_DIR / "maintenance.db")))

# Traffic-light risk thresholds (percentage 0-100) in one place:
# SAFE: 0 to 25 | WATCH: 25 to 60 | DANGER: above 60
SAFE_MAX_PERCENT = 25
WATCH_MAX_PERCENT = 60

LEVEL_COPY = {
    "safe": {"label": "SAFE", "headline": "No action needed."},
    "watch": {"label": "WATCH", "headline": "Check this machine soon."},
    "danger": {"label": "DANGER", "headline": "Stop and inspect."},
}

# Shared labels dictionary (loaded once)
LABELS = json.loads(LABELS_PATH.read_text(encoding="utf-8"))

# Model feature schema
FEATURES = [
    "Type",
    "Air temperature",
    "Process temperature",
    "Rotational speed",
    "Torque",
    "Tool wear",
]
TYPE_MAP = {"L": 0, "M": 1, "H": 2}

# Physical validity bounds
PHYSICAL_LIMITS = {
    "air_temp": (200.0, 400.0),
    "process_temp": (200.0, 450.0),
    "rpm": (100.0, 5000.0),
    "torque": (0.0, 150.0),
    "tool_wear": (0.0, 400.0),
}

# Shared soft-ramp rule configuration (used by BOTH Python risk_engine.py and frontend optimistic UI)
RISK_RULE_CONFIG = {
    "safe_max": SAFE_MAX_PERCENT,
    "watch_max": WATCH_MAX_PERCENT,
    "hdf": {
        "temp_diff_start": 9.9,
        "temp_diff_full": 8.6,
        "rpm_low_full": 1380.0,
        "rpm_high_base": 1750.0,
        "rpm_min_factor": 0.35,
        "high_proc_start": 314.0,
        "high_proc_full": 322.0,
    },
    "pwf": {
        "low_start": 3850.0,   # 10% above 3500 W
        "low_full": 3300.0,
        "high_start": 8100.0,  # 10% below 9000 W
        "high_full": 9500.0,
    },
    "osf": {
        "limits": {"L": 11000.0, "M": 12000.0, "H": 13000.0},
        "start_ratio": 0.70,
        "full_ratio": 1.00,
    },
    "twf": {
        "wear_start": 150.0,
        "wear_full": 240.0,
    },
    "rnf": {
        "baseline": 1.0,
    },
}

MAX_BATCH_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_BATCH_ROWS = 500

DISCLAIMER = "This is an estimate based on sample data, not a guarantee."
