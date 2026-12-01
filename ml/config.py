"""Shared configuration for ML preprocessing, training, evaluation, and failure modes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "predictive_maintenance.csv"
DATA_CLEAN = ROOT / "data" / "cleaned_data.csv"
MODELS = ROOT / "models"
PLOTS = ROOT / "frontend" / "assets" / "plots"

RANDOM_STATE = 42
MODEL_VERSION = "3.0.0"

NUMERIC = [
    "Air temperature",
    "Process temperature",
    "Rotational speed",
    "Torque",
    "Tool wear",
]
FEATURES = ["Type"] + NUMERIC  # Failure Type and Target are NEVER features (no leakage)
TYPE_MAP = {"L": 0, "M": 1, "H": 2}
SMOTE_RATIO = 0.25  # minority / majority = 0.25 -> failures become 20% of training folds

FEATURE_UNITS = {
    "Type": "Variant (L/M/H)",
    "Air temperature": "K",
    "Process temperature": "K",
    "Rotational speed": "rpm",
    "Torque": "Nm",
    "Tool wear": "min",
}

FAILURE_MODES = {
    "TWF": "Tool Wear Failure",
    "HDF": "Heat Dissipation Failure",
    "PWF": "Power Failure",
    "OSF": "Overstrain Failure",
    "RNF": "Random Failures",
}

# Minimum test performance thresholds to mark a per-mode classifier as reliable in UI
FAILURE_MODE_MIN_SUPPORT = 10
FAILURE_MODE_MIN_RECALL = 0.50
FAILURE_MODE_MIN_PR_AUC = 0.40
