"""Centralized configuration for the Flask backend, paths, and model feature schema."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_RAW = DATA_DIR / "predictive_maintenance.csv"
DATA_CLEAN = DATA_DIR / "cleaned_data.csv"
DB_PATH = DATA_DIR / "maintenance.db"
MODELS_DIR = ROOT / "models"
FRONTEND_DIR = ROOT / "frontend"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

FEATURES = [
    "Type",
    "Air temperature",
    "Process temperature",
    "Rotational speed",
    "Torque",
    "Tool wear",
]
TYPE_MAP = {"L": 0, "M": 1, "H": 2}
TYPE_DESCRIPTIONS = {
    "L": "Low quality variant (~60% of AI4I 2020 synthetic dataset)",
    "M": "Medium quality variant (~30% of AI4I 2020 synthetic dataset)",
    "H": "High quality variant (~10% of AI4I 2020 synthetic dataset)",
}

FEATURE_UNITS = {
    "Type": "Variant (L/M/H)",
    "Air temperature": "K",
    "Process temperature": "K",
    "Rotational speed": "rpm",
    "Torque": "Nm",
    "Tool wear": "min",
}

DEFAULT_SETTINGS = {
    "healthy_max_pct": "30",
    "warning_max_pct": "60",
    "sim_interval_sec": "2",
    "sim_default_profile": "mixed",
}
