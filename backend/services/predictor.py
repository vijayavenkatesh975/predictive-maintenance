"""Fast, deterministic ML prediction service loaded once at app startup."""
import json
import math
from pathlib import Path
import joblib
import pandas as pd

from config import (
    DISCLAIMER,
    FAILURE_CAUSE_TRANSLATIONS,
    FEATURES,
    LEVEL_COPY,
    MODELS_DIR,
    PHYSICAL_LIMITS,
    SAFE_MAX_PERCENT,
    TYPE_MAP,
    WATCH_MAX_PERCENT,
)
from services.explain import ExplainService

FRIENDLY_LIMIT_MESSAGES = {
    "air_temp": (
        "This room temperature looks too low. Please check the value and unit.",
        "This room temperature looks too high. Please check the value and unit.",
    ),
    "process_temp": (
        "This working temperature looks too low. Please check the value and unit.",
        "This working temperature looks too high. Please check the value and unit.",
    ),
    "rpm": (
        "This speed looks too low. Please check the value.",
        "This speed looks too high. Please check the value.",
    ),
    "torque": (
        "Work load cannot be below zero. Please check the value.",
        "This work load looks too high. Please check the value.",
    ),
    "tool_wear": (
        "Tool usage time cannot be below zero. Please check the value.",
        "This tool usage time looks too high. Please check the value.",
    ),
}


def _parse_number(val, friendly_name: str):
    if val is None or (isinstance(val, str) and val.strip() == ""):
        return None, f"Please enter a value for {friendly_name}."
    try:
        num = float(val)
    except (ValueError, TypeError):
        return None, f"Please enter a valid number for {friendly_name}."
    if not math.isfinite(num):
        return None, f"Please enter a valid number for {friendly_name}."
    return num, None


class PredictorService:
    """Loads ML models once at startup and serves sub-100ms predictions."""

    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        best_path = self.models_dir / "best_model.pkl"
        cal_path = self.models_dir / "calibrated_model.pkl"
        if not best_path.exists():
            raise FileNotFoundError(f"Model file missing: {best_path}")

        self.raw_model = joblib.load(best_path)
        self.cal_model = joblib.load(cal_path) if cal_path.exists() else self.raw_model

        metrics_path = self.models_dir / "metrics.json"
        self.metrics_meta = (
            json.loads(metrics_path.read_text(encoding="utf-8"))
            if metrics_path.exists()
            else {}
        )

        stats_path = self.models_dir / "training_stats.json"
        self.training_stats = (
            json.loads(stats_path.read_text(encoding="utf-8"))
            if stats_path.exists()
            else {}
        )

        # Load reliable per-failure-mode models (HDF, PWF, OSF)
        self.mode_models = {}
        for code, info in self.metrics_meta.get("failure_mode_models", {}).items():
            if info.get("trained") and info.get("reliable") and info.get("model_file"):
                mfile = self.models_dir / info["model_file"]
                if mfile.exists():
                    self.mode_models[code] = joblib.load(mfile)

        # Initialize SHAP TreeExplainer using the best tree pipeline
        scaler = self.raw_model.named_steps["scale"]
        clf = self.raw_model.named_steps["clf"]
        self.explainer = ExplainService(scaler, clf, self.models_dir)

        # Warm up prediction path at startup so first user request is < 100 ms
        warm_df = pd.DataFrame([[1, 300.0, 310.0, 1500.0, 40.0, 100.0]], columns=FEATURES)
        _ = self.cal_model.predict_proba(warm_df)
        for m in self.mode_models.values():
            _ = m.predict_proba(warm_df)

    def get_ranges(self) -> dict:
        """Return dataset min/max/mean/unit and slider config from training_stats.json."""
        fstats = self.training_stats.get("features", {})
        fields = [
            {
                "key": "air_temp",
                "feature": "Air temperature",
                "label": "Room temperature around the machine",
                "helper": f"Normal: {round(fstats['Air temperature']['min'])} to {round(fstats['Air temperature']['max'])} K",
                "unit": "K",
                "min": round(fstats["Air temperature"]["min"], 1),
                "max": round(fstats["Air temperature"]["max"], 1),
                "mean": round(fstats["Air temperature"]["mean"], 1),
                "slider_min": 290,
                "slider_max": 315,
                "step": 0.5,
            },
            {
                "key": "process_temp",
                "feature": "Process temperature",
                "label": "Machine's working temperature",
                "helper": f"Normal: {round(fstats['Process temperature']['min'])} to {round(fstats['Process temperature']['max'])} K",
                "unit": "K",
                "min": round(fstats["Process temperature"]["min"], 1),
                "max": round(fstats["Process temperature"]["max"], 1),
                "mean": round(fstats["Process temperature"]["mean"], 1),
                "slider_min": 295,
                "slider_max": 325,
                "step": 0.5,
            },
            {
                "key": "rpm",
                "feature": "Rotational speed",
                "label": "How fast the machine is spinning",
                "helper": f"Normal: {int(fstats['Rotational speed']['min'])} to {int(fstats['Rotational speed']['max'])} rpm",
                "unit": "rpm",
                "min": round(fstats["Rotational speed"]["min"], 0),
                "max": round(fstats["Rotational speed"]["max"], 0),
                "mean": round(fstats["Rotational speed"]["mean"], 0),
                "slider_min": 1000,
                "slider_max": 3000,
                "step": 10,
            },
            {
                "key": "torque",
                "feature": "Torque",
                "label": "How hard the machine is working",
                "helper": f"Normal: {round(fstats['Torque']['min'])} to {round(fstats['Torque']['max'])} Nm",
                "unit": "Nm",
                "min": round(fstats["Torque"]["min"], 1),
                "max": round(fstats["Torque"]["max"], 1),
                "mean": round(fstats["Torque"]["mean"], 1),
                "slider_min": 0,
                "slider_max": 90,
                "step": 0.5,
            },
            {
                "key": "tool_wear",
                "feature": "Tool wear",
                "label": "How long the tool has been used",
                "helper": f"Higher means more worn out (normal up to {int(fstats['Tool wear']['max'])} min)",
                "unit": "min",
                "min": round(fstats["Tool wear"]["min"], 0),
                "max": round(fstats["Tool wear"]["max"], 0),
                "mean": round(fstats["Tool wear"]["mean"], 0),
                "slider_min": 0,
                "slider_max": 280,
                "step": 1,
            },
        ]
        return {
            "fields": fields,
            "thresholds": {
                "safe_max_percent": SAFE_MAX_PERCENT,
                "watch_max_percent": WATCH_MAX_PERCENT,
            },
            "examples": {
                "healthy": {
                    "machine_name": "Line A Cutter",
                    "type": "M",
                    "temp_unit": "K",
                    "air_temp": 299.5,
                    "process_temp": 309.8,
                    "rpm": 1540,
                    "torque": 39.5,
                    "tool_wear": 60,
                },
                "overheating": {
                    "machine_name": "Cooling Unit #2",
                    "type": "L",
                    "temp_unit": "K",
                    "air_temp": 303.5,
                    "process_temp": 310.8,
                    "rpm": 1310,
                    "torque": 48.0,
                    "tool_wear": 120,
                },
                "worn": {
                    "machine_name": "Spindle Mill #4",
                    "type": "L",
                    "temp_unit": "K",
                    "air_temp": 300.5,
                    "process_temp": 310.8,
                    "rpm": 1290,
                    "torque": 65.0,
                    "tool_wear": 230,
                },
            },
        }

    def validate_inputs(self, payload: dict) -> tuple[dict | None, str | None]:
        """Validate incoming inputs, convert °C to K if requested, and return friendly errors."""
        if not isinstance(payload, dict):
            return None, "Please send valid machine details."

        mtype = str(payload.get("type", "")).strip().upper()
        if mtype not in TYPE_MAP:
            return None, "Please pick a machine type: Light (L), Medium (M), or Heavy (H)."

        temp_unit = str(payload.get("temp_unit", "K")).strip().upper()
        if temp_unit not in ("K", "C"):
            return None, "Temperature unit must be Kelvin (K) or Celsius (°C)."

        raw_air = payload.get("air_temp", payload.get("air_temperature"))
        raw_proc = payload.get("process_temp", payload.get("process_temperature"))
        raw_rpm = payload.get("rpm", payload.get("rotational_speed"))
        raw_torque = payload.get("torque")
        raw_wear = payload.get("tool_wear")

        parsed = {}
        for key, raw_val, friendly in [
            ("air_temp", raw_air, "Room temperature"),
            ("process_temp", raw_proc, "Working temperature"),
            ("rpm", raw_rpm, "Spinning speed"),
            ("torque", raw_torque, "Work load"),
            ("tool_wear", raw_wear, "Tool usage time"),
        ]:
            val, err = _parse_number(raw_val, friendly)
            if err:
                return None, err
            parsed[key] = val

        # Convert Celsius to Kelvin if °C is selected
        if temp_unit == "C":
            parsed["air_temp"] = round(parsed["air_temp"] + 273.15, 2)
            parsed["process_temp"] = round(parsed["process_temp"] + 273.15, 2)

        for key, (lo, hi, _) in PHYSICAL_LIMITS.items():
            v = parsed[key]
            if v < lo:
                return None, FRIENDLY_LIMIT_MESSAGES[key][0]
            if v > hi:
                return None, FRIENDLY_LIMIT_MESSAGES[key][1]

        machine_name = str(payload.get("machine_name", "")).strip()[:80] or "Unnamed machine"

        return {
            "machine_name": machine_name,
            "type": mtype,
            "temp_unit": temp_unit,
            "air_temp": round(parsed["air_temp"], 2),
            "process_temp": round(parsed["process_temp"], 2),
            "rpm": round(parsed["rpm"], 0),
            "torque": round(parsed["torque"], 2),
            "tool_wear": round(parsed["tool_wear"], 0),
        }, None

    def _derive_likely_causes(self, row_df: pd.DataFrame, inp: dict, level: str) -> list[dict]:
        """Combine reliable failure-mode classifiers + AI4I rules into plain-language causes."""
        causes = []
        seen_codes = set()

        # 1. Reliable per-mode ML models (HDF, PWF, OSF)
        mode_probs = {}
        for code, model in self.mode_models.items():
            mode_probs[code] = float(model.predict_proba(row_df)[0][1])

        def add_cause(code: str):
            if code in seen_codes:
                return
            seen_codes.add(code)
            tr = FAILURE_CAUSE_TRANSLATIONS[code]
            causes.append({
                "code": code,
                "plain_name": tr["plain_name"],
                "action": tr["action"],
            })

        # 2. Engineered AI4I rules + ML mode predictions
        if inp["tool_wear"] >= 200:
            add_cause("TWF")

        temp_diff = inp["process_temp"] - inp["air_temp"]
        if (temp_diff < 8.6 and inp["rpm"] < 1380) or mode_probs.get("HDF", 0.0) >= 0.40:
            add_cause("HDF")

        power_w = inp["torque"] * inp["rpm"] * 2.0 * math.pi / 60.0
        if (power_w < 3500 or power_w > 9000) or mode_probs.get("PWF", 0.0) >= 0.40:
            add_cause("PWF")

        osf_limits = {"L": 11000.0, "M": 12000.0, "H": 13000.0}
        if (inp["tool_wear"] * inp["torque"] > osf_limits[inp["type"]]) or mode_probs.get("OSF", 0.0) >= 0.40:
            add_cause("OSF")

        if not causes and level in ("watch", "danger"):
            add_cause("RNF")

        return causes

    def predict(self, payload: dict) -> tuple[dict, int]:
        """Validate inputs and compute plain-language prediction WITHOUT writing to SQLite."""
        inp, err = self.validate_inputs(payload)
        if err:
            return {"error": err}, 400

        row_df = pd.DataFrame(
            [[
                TYPE_MAP[inp["type"]],
                inp["air_temp"],
                inp["process_temp"],
                inp["rpm"],
                inp["torque"],
                inp["tool_wear"],
            ]],
            columns=FEATURES,
        )

        prob = float(self.cal_model.predict_proba(row_df)[0][1])
        risk_percent = int(round(min(max(prob, 0.0), 1.0) * 100))

        if risk_percent < SAFE_MAX_PERCENT:
            level = "safe"
        elif risk_percent <= WATCH_MAX_PERCENT:
            level = "watch"
        else:
            level = "danger"

        headline = LEVEL_COPY[level]["headline"]
        likely_causes = self._derive_likely_causes(row_df, inp, level)
        top_factors = self.explainer.explain(row_df, inp, level)

        # Gentle notice if outside dataset observed bounds
        fstats = self.training_stats.get("features", {})
        warnings = []
        checks_map = [
            ("Air temperature", inp["air_temp"], "Room temperature"),
            ("Process temperature", inp["process_temp"], "Working temperature"),
            ("Rotational speed", inp["rpm"], "Spinning speed"),
            ("Torque", inp["torque"], "Work load"),
            ("Tool wear", inp["tool_wear"], "Tool usage time"),
        ]
        for fname, val, label in checks_map:
            st = fstats.get(fname)
            if st and (val < st["min"] or val > st["max"]):
                warnings.append(f"{label} is outside the sample data range ({st['min']}–{st['max']}).")

        return {
            "risk_percent": risk_percent,
            "level": level,
            "status_label": LEVEL_COPY[level]["label"],
            "headline": headline,
            "likely_causes": likely_causes,
            "top_factors": top_factors,
            "disclaimer": DISCLAIMER,
            "warnings": warnings,
            "inputs": inp,
        }, 200
