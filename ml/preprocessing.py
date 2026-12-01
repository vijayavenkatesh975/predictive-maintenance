"""Load, inspect, clean, and encode the UCI AI4I 2020 predictive maintenance dataset."""
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from config import DATA_RAW, DATA_CLEAN, TYPE_MAP, FEATURES, FEATURE_UNITS


def load_raw() -> pd.DataFrame:
    if not DATA_RAW.exists():
        raise FileNotFoundError(
            f"Raw dataset missing at {DATA_RAW}. Download UCI AI4I 2020 dataset and save as data/predictive_maintenance.csv."
        )
    df = pd.read_csv(DATA_RAW)
    # Strip units from column names e.g. "Air temperature [K]" -> "Air temperature"
    df.columns = [re.sub(r"\s*\[.*?\]", "", c).strip() for c in df.columns]
    if "Machine failure" in df.columns:
        df = merge_failure_modes(df)
    return df


def merge_failure_modes(df: pd.DataFrame) -> pd.DataFrame:
    """Merge TWF/HDF/PWF/OSF/RNF into one 'Failure Type' column and rename 'Machine failure' to 'Target'."""
    modes = {
        "TWF": "Tool Wear Failure",
        "HDF": "Heat Dissipation Failure",
        "PWF": "Power Failure",
        "OSF": "Overstrain Failure",
        "RNF": "Random Failures",
    }
    df = df.rename(columns={"Machine failure": "Target"})
    df["Failure Type"] = "No Failure"
    # First listed mode wins if multiple flags are set
    for col, label in reversed(list(modes.items())):
        if col in df.columns:
            df.loc[df[col] == 1, "Failure Type"] = label
    return df.drop(columns=[c for c in modes if c in df.columns])


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Remove identifiers, duplicates, and contradictory label rows (27 in AI4I 2020)."""
    df = df.drop(columns=[c for c in ["UDI", "Product ID"] if c in df.columns])
    df = df.drop_duplicates()
    # Contradictory rows: Target=1 with No Failure, or Target=0 with a failure mode label
    bad = ((df["Target"] == 0) & (df["Failure Type"] != "No Failure")) | (
        (df["Target"] == 1) & (df["Failure Type"] == "No Failure")
    )
    print(f"Removing {bad.sum()} contradictory rows")
    return df[~bad].reset_index(drop=True)


def encode_type(df: pd.DataFrame) -> pd.DataFrame:
    """Encode product quality variant Type (L/M/H -> 0/1/2) consistently."""
    df = df.copy()
    if "Type" in df.columns and not pd.api.types.is_numeric_dtype(df["Type"]):
        df["Type"] = df["Type"].map(TYPE_MAP).astype(int)
    return df


def compute_data_hash(path: Path = DATA_CLEAN) -> str:
    """Compute SHA-256 checksum of dataset file for model version traceability."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def compute_training_stats(X_train: pd.DataFrame) -> dict:
    """Compute min, max, mean, std, p1, p99 from the training split for OOD/unusual checks."""
    stats = {}
    for col in FEATURES:
        s = X_train[col].astype(float)
        stats[col] = {
            "unit": FEATURE_UNITS.get(col, ""),
            "min": round(float(s.min()), 4),
            "max": round(float(s.max()), 4),
            "mean": round(float(s.mean()), 4),
            "std": round(float(s.std()), 4),
            "p1": round(float(s.quantile(0.01)), 4),
            "p99": round(float(s.quantile(0.99)), 4),
        }
    return stats


if __name__ == "__main__":
    raw = load_raw()
    print("Raw dataset shape:", raw.shape)
    raw.info()
    print("\nNull counts:")
    print(raw.isnull().sum())
    print("\nClass balance (raw):")
    print(raw["Target"].value_counts(normalize=True))
    cleaned = clean(raw)
    print(
        f"Cleaned dataset shape: {cleaned.shape} "
        f"(failures: {cleaned['Target'].sum()} / {len(cleaned)} = {cleaned['Target'].mean():.4%})"
    )
    cleaned.to_csv(DATA_CLEAN, index=False)
    print("Saved", DATA_CLEAN)
