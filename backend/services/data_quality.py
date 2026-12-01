"""Data validation, unit conversion, and out-of-distribution quality checks against training_stats.json."""
import json
import math
from pathlib import Path

from config import FEATURE_UNITS, MODELS_DIR, TYPE_MAP


def load_training_stats(models_dir: Path = MODELS_DIR) -> dict:
    stats_path = models_dir / "training_stats.json"
    if not stats_path.exists():
        raise FileNotFoundError(
            f"Missing {stats_path}. Run ml/train.py to compute training dataset statistics."
        )
    return json.loads(stats_path.read_text(encoding="utf-8"))


def _parse_float(raw, field_name: str):
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        return None, f"Missing required input '{field_name}'."
    try:
        val = float(raw)
    except (ValueError, TypeError):
        return None, f"Input '{field_name}' must be a valid number."
    if not math.isfinite(val):
        return None, f"Input '{field_name}' must be finite."
    return val, None


def validate_and_assess_quality(payload: dict, models_dir: Path = MODELS_DIR) -> dict:
    """Validate incoming readings, convert C->K if selected, and evaluate data quality.

    Statuses: 'Invalid', 'Outside Training Distribution', 'Unusual', 'Normal'.
    NEVER silently clips out-of-range values!
    """
    if not isinstance(payload, dict):
        return {"valid": False, "status": "Invalid", "errors": ["Request body must be a JSON object."]}

    machine_id = str(payload.get("machine_id", "MANUAL")).strip() or "MANUAL"
    mtype = str(payload.get("type", "")).strip().upper()
    temp_unit = str(payload.get("temp_unit", "K")).strip().upper()
    if temp_unit not in ("K", "C"):
        return {"valid": False, "status": "Invalid", "errors": ["temp_unit must be 'K' or 'C'."]}

    errors = []
    if mtype not in TYPE_MAP:
        errors.append("Type must be 'L', 'M', or 'H' (dataset product quality variant).")

    # Support both API conventions (air_temp / air_temperature, etc.)
    raw_air = payload.get("air_temperature", payload.get("air_temp"))
    raw_proc = payload.get("process_temperature", payload.get("process_temp"))
    raw_speed = payload.get("rotational_speed", payload.get("speed"))
    raw_torque = payload.get("torque")
    raw_wear = payload.get("tool_wear")

    air_in, err = _parse_float(raw_air, "air_temperature")
    if err:
        errors.append(err)
    proc_in, err = _parse_float(raw_proc, "process_temperature")
    if err:
        errors.append(err)
    speed, err = _parse_float(raw_speed, "rotational_speed")
    if err:
        errors.append(err)
    torque, err = _parse_float(raw_torque, "torque")
    if err:
        errors.append(err)
    wear, err = _parse_float(raw_wear, "tool_wear")
    if err:
        errors.append(err)

    if errors:
        return {"valid": False, "status": "Invalid", "errors": errors, "machine_id": machine_id}

    # Unit conversion: Celsius -> Kelvin
    air_k = air_in + 273.15 if temp_unit == "C" else air_in
    proc_k = proc_in + 273.15 if temp_unit == "C" else proc_in

    # Physical impossibility checks (never confuse dataset bounds with physical limits)
    if air_k < 0.0:
        errors.append(f"Air temperature ({air_k:.2f} K) cannot be below absolute zero (0 K).")
    if proc_k < 0.0:
        errors.append(f"Process temperature ({proc_k:.2f} K) cannot be below absolute zero (0 K).")
    if speed < 0.0:
        errors.append(f"Rotational speed ({speed}) cannot be negative.")
    if torque < 0.0:
        errors.append(f"Torque ({torque}) cannot be negative.")
    if wear < 0.0:
        errors.append(f"Tool wear ({wear}) cannot be negative.")

    if errors:
        return {"valid": False, "status": "Invalid", "errors": errors, "machine_id": machine_id}

    # Load actual computed training statistics (no hard-coded bounds)
    stats_meta = load_training_stats(models_dir)
    fstats = stats_meta["features"]

    feature_values = {
        "Air temperature": round(air_k, 4),
        "Process temperature": round(proc_k, 4),
        "Rotational speed": round(speed, 4),
        "Torque": round(torque, 4),
        "Tool wear": round(wear, 4),
    }

    ood_features = []
    unusual_features = []
    warnings = []
    sensor_analysis = []

    # Type row
    sensor_analysis.append({
        "sensor": "Type",
        "value": mtype,
        "unit": FEATURE_UNITS["Type"],
        "dataset_range": "L / M / H (0–2)",
        "range_status": "Normal",
        "explanation": "Product quality variant in the AI4I 2020 synthetic dataset (not a machine category).",
    })

    for fname, val in feature_values.items():
        st = fstats[fname]
        lo, hi = st["min"], st["max"]
        p1, p99 = st["p1"], st["p99"]
        unit = st.get("unit", FEATURE_UNITS.get(fname, ""))
        range_str = f"{lo} – {hi} {unit}"

        if val < lo or val > hi:
            r_status = "Outside Training Distribution"
            ood_features.append(fname)
            expl = (
                f"Value {val:g} {unit} is outside the training set observed min–max ({lo}–{hi} {unit}). "
                "The model may not generalize reliably here."
            )
            warnings.append(f"{fname} ({val:g} {unit}) is outside training range [{lo}, {hi}].")
        elif val < p1 or val > p99:
            r_status = "Unusual"
            unusual_features.append(fname)
            expl = (
                f"Value {val:g} {unit} is within min–max but outside the central 1st–99th percentile ({p1}–{p99} {unit}). "
                "Statistical unusualness does not automatically imply physical danger."
            )
            warnings.append(f"{fname} ({val:g} {unit}) is in the statistical tail (outside p1–p99: {p1}–{p99}).")
        else:
            r_status = "Normal"
            expl = f"Within central training distribution (p1={p1}, p99={p99}, mean={st['mean']} {unit})."

        sensor_analysis.append({
            "sensor": fname,
            "value": val,
            "unit": unit,
            "dataset_range": range_str,
            "p1_p99": f"{p1} – {p99} {unit}",
            "range_status": r_status,
            "explanation": expl,
        })

    # Suspicious cross-sensor physical check (process temperature not above air temperature)
    if proc_k <= air_k:
        warnings.append(
            f"Suspicious thermal relationship: Process temperature ({proc_k:.2f} K) is not above "
            f"Air temperature ({air_k:.2f} K). Flagged for sensor verification (not rejected)."
        )
        if not ood_features and not unusual_features:
            unusual_features.append("Thermal Differential")

    if ood_features:
        overall_status = "Outside Training Distribution"
        warnings.insert(
            0,
            "One or more readings fall outside the AI4I 2020 training range. "
            "Predictions are still computed without clipping, but model extrapolation may be unreliable.",
        )
    elif unusual_features:
        overall_status = "Unusual"
    else:
        overall_status = "Normal"

    return {
        "valid": True,
        "status": overall_status,
        "warnings": warnings,
        "ood_features": ood_features,
        "unusual_features": unusual_features,
        "sensor_analysis": sensor_analysis,
        "converted": {
            "machine_id": machine_id,
            "type": mtype,
            "temp_unit": temp_unit,
            "air_temp_input": air_in,
            "process_temp_input": proc_in,
            "air_temp": round(air_k, 4),
            "process_temp": round(proc_k, 4),
            "rotational_speed": round(speed, 4),
            "torque": round(torque, 4),
            "tool_wear": round(wear, 4),
        },
    }
