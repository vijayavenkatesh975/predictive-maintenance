"""Central configuration for thresholds, dataset ranges, validation bounds, and paths."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODELS_DIR = ROOT / "models"
FRONTEND_DIR = ROOT / "frontend"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

# Configurable SQLite path via environment variable (useful for Render Persistent Disk)
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(DATA_DIR / "maintenance.db")))

# Traffic-light risk thresholds (percentage 0-100) in one place
SAFE_MAX_PERCENT = 30
WATCH_MAX_PERCENT = 60

LEVEL_COPY = {
    "safe": {"label": "SAFE", "headline": "No action needed."},
    "watch": {"label": "WATCH", "headline": "Check this machine soon."},
    "danger": {"label": "DANGER", "headline": "Stop and inspect."},
}

# Model feature schema (matches ml/config.py)
FEATURES = [
    "Type",
    "Air temperature",
    "Process temperature",
    "Rotational speed",
    "Torque",
    "Tool wear",
]
TYPE_MAP = {"L": 0, "M": 1, "H": 2}

# Physical validity bounds (wider than AI4I dataset min-max so valid edge inputs work)
PHYSICAL_LIMITS = {
    "air_temp": (200.0, 400.0, "Room temperature"),
    "process_temp": (200.0, 450.0, "Working temperature"),
    "rpm": (100.0, 5000.0, "Spinning speed"),
    "torque": (0.0, 150.0, "Work load (torque)"),
    "tool_wear": (0.0, 400.0, "Tool usage time"),
}

# Plain-language failure cause translations & actions
FAILURE_CAUSE_TRANSLATIONS = {
    "TWF": {
        "plain_name": "The tool is worn out",
        "action": "Replace or sharpen the cutting tool soon.",
    },
    "HDF": {
        "plain_name": "The machine is overheating",
        "action": "Inspect the cooling system today.",
    },
    "PWF": {
        "plain_name": "Power problem (too much or too little power)",
        "action": "Check the power supply and motor load.",
    },
    "OSF": {
        "plain_name": "Machine is overloaded",
        "action": "Reduce the work load or inspect the drive.",
    },
    "RNF": {
        "plain_name": "Random unexpected fault",
        "action": "Run a general safety inspection before starting.",
    },
}

# Batch CSV upload constraints
MAX_BATCH_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_BATCH_ROWS = 500

DISCLAIMER = "This is an estimate based on sample data, not a guarantee."
