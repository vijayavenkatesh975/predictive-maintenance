"""Fast, deterministic hybrid predictor combining calibrated ML + continuous AI4I rules."""
import json
from pathlib import Path
import joblib
import pandas as pd

from config import (
    DISCLAIMER,
    FEATURES,
    LABELS,
    LEVEL_COPY,
    MODELS_DIR,
    PHYSICAL_LIMITS,
    RISK_RULE_CONFIG,
    TYPE_MAP,
)
from services.explain import ExplainService
from services.risk_engine import (
    build_distance_to_limit,
    build_machine_parts,
    build_per_cause_list,
    compute_rule_scores,
    score_to_level,
)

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
    if num != num or num in (float("inf"), float("-inf")):
        return None, f"Please enter a valid number for {friendly_name}."
    return num, None


class PredictorService:
    """Loads ML models once at startup and serves sub-100ms hybrid predictions."""

    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        best_path = self.models_dir / "best_model.pkl"
        cal_path = self.models_dir / "calibrated_model.pkl"
        if not best_path.exists():
            raise FileNotFoundError(f"Model file missing: {best_path}")

        self.raw_model = joblib.load(best_path)
        self.cal_model = joblib.load(cal_path) if cal_path.exists() else self.raw_model

        metrics_path = self.models_dir / "metrics.json"
        self.metrics_meta = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else {}

        stats_path = self.models_dir / "training_stats.json"
        self.training_stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}

        # Initialize SHAP TreeExplainer
        scaler = self.raw_model.named_steps["scale"]
        clf = self.raw_model.named_steps["clf"]
        self.explainer = ExplainService(scaler, clf, self.models_dir)

        # Warm up prediction & SHAP path at startup so first user request is < 100 ms
        warm_df = pd.DataFrame([[1, 300.0, 310.0, 1500.0, 40.0, 100.0]], columns=FEATURES)
        _ = self.cal_model.predict_proba(warm_df)
        _ = self.raw_model.predict_proba(warm_df)
        _ = self.explainer.explain(
            warm_df,
            {"type": "M", "air_temp": 300.0, "process_temp": 310.0, "rpm": 1500.0, "torque": 40.0, "tool_wear": 100.0},
            "safe",
        )

    def get_ranges(self) -> dict:
        """Return dataset min/max/mean/unit, slider config, labels, and shared rule config."""
        fstats = self.training_stats.get("features", {})
        in_labels = LABELS["inputs"]

        fields = [
            {
                "key": "air_temp",
                "feature": "Air temperature",
                "friendly": in_labels["air_temp"]["friendly"],
                "original": in_labels["air_temp"]["original"],
                "label": in_labels["air_temp"]["full"],
                "helper": f"Normal: {round(fstats['Air temperature']['min'])} to {round(fstats['Air temperature']['max'])} K",
                "unit": "K",
                "min": round(fstats["Air temperature"]["min"], 1),
                "max": round(fstats["Air temperature"]["max"], 1),
                "mean": round(fstats["Air temperature"]["mean"], 1),
                "slider_min": 290,
                "slider_max": 315,
                "safe_min": 295,
                "safe_max": 301.5,
                "danger_low": 293,
                "danger_high": 303.5,
                "step": 0.5,
            },
            {
                "key": "process_temp",
                "feature": "Process temperature",
                "friendly": in_labels["process_temp"]["friendly"],
                "original": in_labels["process_temp"]["original"],
                "label": in_labels["process_temp"]["full"],
                "helper": f"Normal: {round(fstats['Process temperature']['min'])} to {round(fstats['Process temperature']['max'])} K",
                "unit": "K",
                "min": round(fstats["Process temperature"]["min"], 1),
                "max": round(fstats["Process temperature"]["max"], 1),
                "mean": round(fstats["Process temperature"]["mean"], 1),
                "slider_min": 295,
                "slider_max": 325,
                "safe_min": 308.5,
                "safe_max": 314,
                "danger_low": 306.5,
                "danger_high": 316.5,
                "step": 0.5,
            },
            {
                "key": "rpm",
                "feature": "Rotational speed",
                "friendly": in_labels["rpm"]["friendly"],
                "original": in_labels["rpm"]["original"],
                "label": in_labels["rpm"]["full"],
                "helper": f"Normal: {int(fstats['Rotational speed']['min'])} to {int(fstats['Rotational speed']['max'])} rpm",
                "unit": "rpm",
                "min": round(fstats["Rotational speed"]["min"], 0),
                "max": round(fstats["Rotational speed"]["max"], 0),
                "mean": round(fstats["Rotational speed"]["mean"], 0),
                "slider_min": 1000,
                "slider_max": 3000,
                "safe_min": 1420,
                "safe_max": 2100,
                "danger_low": 1350,
                "danger_high": 2400,
                "step": 10,
            },
            {
                "key": "torque",
                "feature": "Torque",
                "friendly": in_labels["torque"]["friendly"],
                "original": in_labels["torque"]["original"],
                "label": in_labels["torque"]["full"],
                "helper": f"Normal: {round(fstats['Torque']['min'])} to {round(fstats['Torque']['max'])} Nm",
                "unit": "Nm",
                "min": round(fstats["Torque"]["min"], 1),
                "max": round(fstats["Torque"]["max"], 1),
                "mean": round(fstats["Torque"]["mean"], 1),
                "slider_min": 0,
                "slider_max": 90,
                "safe_min": 22,
                "safe_max": 52,
                "danger_low": 15,
                "danger_high": 60,
                "step": 0.5,
            },
            {
                "key": "tool_wear",
                "feature": "Tool wear",
                "friendly": in_labels["tool_wear"]["friendly"],
                "original": in_labels["tool_wear"]["original"],
                "label": in_labels["tool_wear"]["full"],
                "helper": f"Higher means more worn out (normal up to {int(fstats['Tool wear']['max'])} min)",
                "unit": "min",
                "min": round(fstats["Tool wear"]["min"], 0),
                "max": round(fstats["Tool wear"]["max"], 0),
                "mean": round(fstats["Tool wear"]["mean"], 0),
                "slider_min": 0,
                "slider_max": 280,
                "safe_min": 0,
                "safe_max": 150,
                "danger_low": 0,
                "danger_high": 200,
                "step": 1,
            },
        ]
        return {
            "fields": fields,
            "labels": LABELS,
            "rule_config": RISK_RULE_CONFIG,
            "examples": {
                "healthy": {
                    "machine_name": "Line A Cutter",
                    "type": "M",
                    "temp_unit": "K",
                    "air_temp": 299.5,
                    "process_temp": 310.5,
                    "rpm": 1540,
                    "torque": 39.5,
                    "tool_wear": 60,
                },
                "overheating": {
                    "machine_name": "Cooling Unit #2",
                    "type": "L",
                    "temp_unit": "K",
                    "air_temp": 301.6,
                    "process_temp": 310.8,
                    "rpm": 1390,
                    "torque": 42.0,
                    "tool_wear": 100,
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
        if not isinstance(payload, dict):
            return None, "Please send valid machine details."

        mtype = str(payload.get("type", "")).strip().upper()
        if mtype not in TYPE_MAP:
            return None, "Please pick a machine quality grade: Light (L), Medium (M), or Heavy (H)."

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

        if temp_unit == "C":
            parsed["air_temp"] = round(parsed["air_temp"] + 273.15, 2)
            parsed["process_temp"] = round(parsed["process_temp"] + 273.15, 2)

        for key, (lo, hi) in PHYSICAL_LIMITS.items():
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

    def _compute_hybrid_risk_fast(self, inp: dict, include_ml: bool = True) -> dict:
        """Compute rule risk, calibrated ML score, and monotonic hybrid final risk."""
        rules = compute_rule_scores(inp)
        rule_risk = rules["rule_risk"]

        ml_pct = 0.0
        if include_ml:
            row_df = pd.DataFrame(
                [[TYPE_MAP[inp["type"]], inp["air_temp"], inp["process_temp"], inp["rpm"], inp["torque"], inp["tool_wear"]]],
                columns=FEATURES,
            )
            ml_prob = float(self.cal_model.predict_proba(row_df)[0][1])
            # Sensible scaling: calibrated probability directly in 0..100
            ml_pct = ml_prob * 100.0

        # Ensure monotonicity in low-rule regions: only let ML raise risk when rule_risk is already non-trivial
        # or ML is strongly confident (>25%), avoiding tiny tree-step fluctuations near 0.
        effective_ml = ml_pct if (ml_pct >= 25.0 or rule_risk >= 5.0) else min(ml_pct, 10.0)
        final_float = max(rule_risk, effective_ml)
        risk_percent = int(round(min(max(final_float, 0.0), 100.0)))

        return {
            "risk_percent": risk_percent,
            "rule_risk_percent": round(rule_risk, 1),
            "ml_probability_percent": round(ml_pct, 1),
            "scores": rules["scores"],
        }

    def _compute_what_if(self, inp: dict, current_risk: int) -> list[dict]:
        """Find top 3 single-input adjustments that reduce risk the most (batched ML call for <15ms)."""
        if current_risk <= 5:
            return []

        candidates = {
            "tool_wear": ("Tool usage", "min", [150, 100, 40]),
            "torque": ("Work load", "Nm", [40, 35, 45]),
            "rpm": ("Spinning speed", "rpm", [1540, 1750, 1450]),
            "air_temp": ("Room temperature", "K", [298.5, 296.0]),
            "process_temp": ("Working temperature", "K", [311.0, 313.0]),
        }

        eval_items = []
        rows_df = []
        for key, (friendly, unit, targets) in candidates.items():
            cur_val = float(inp[key])
            for target_val in targets:
                if abs(cur_val - target_val) < 0.5:
                    continue
                test_inp = dict(inp)
                test_inp[key] = float(target_val)
                rule_r = compute_rule_scores(test_inp)["rule_risk"]
                eval_items.append((key, friendly, unit, cur_val, target_val, rule_r))
                rows_df.append([
                    TYPE_MAP[test_inp["type"]],
                    test_inp["air_temp"],
                    test_inp["process_temp"],
                    test_inp["rpm"],
                    test_inp["torque"],
                    test_inp["tool_wear"],
                ])

        if not eval_items:
            return []

        df = pd.DataFrame(rows_df, columns=FEATURES)
        ml_pcts = self.cal_model.predict_proba(df)[:, 1] * 100.0

        best_per_key = {}
        for (key, friendly, unit, cur_val, target_val, rule_r), ml_pct in zip(eval_items, ml_pcts):
            eff_ml = float(ml_pct) if (ml_pct >= 25.0 or rule_r >= 5.0) else min(float(ml_pct), 10.0)
            new_risk = int(round(min(max(max(rule_r, eff_ml), 0.0), 100.0)))
            drop = current_risk - new_risk
            if drop >= 2:
                prev = best_per_key.get(key)
                if prev is None or drop > prev["drop"]:
                    verb = "Lower" if target_val < cur_val else "Adjust"
                    cur_disp = int(round(cur_val)) if key in ("rpm", "tool_wear") else round(cur_val, 1)
                    tgt_disp = int(round(target_val)) if key in ("rpm", "tool_wear") else round(target_val, 1)
                    best_per_key[key] = {
                        "input_key": key,
                        "label": friendly,
                        "from_value": cur_disp,
                        "to_value": tgt_disp,
                        "unit": unit,
                        "current_risk": current_risk,
                        "new_risk": new_risk,
                        "drop": drop,
                        "message": f"{verb} {friendly.lower()} from {cur_disp} to {tgt_disp} {unit} — risk drops from {current_risk}% to {new_risk}%",
                    }

        fixes = list(best_per_key.values())
        fixes.sort(key=lambda x: x["drop"], reverse=True)
        return fixes[:3]

    def _build_summary_sentence(self, inp: dict, level: str, per_cause: list[dict], dist_list: list[dict]) -> str:
        status_word = LEVEL_COPY[level]["label"]
        top_cause = per_cause[0] if per_cause else None
        if level == "safe":
            return "Your machine looks SAFE right now. All readings are within comfortable limits."

        # Pick the primary driver message
        if top_cause and top_cause["code"] == "TWF":
            return (
                f"Your machine is in {status_word} because the tool has been used for "
                f"{int(round(inp['tool_wear']))} minutes (Tool wear [min]). {top_cause['action']}"
            )
        if top_cause and top_cause["code"] == "HDF":
            gap = round(inp["process_temp"] - inp["air_temp"], 1)
            return (
                f"Your machine is in {status_word} because the heat gap is narrow ({gap} K) "
                f"at {int(round(inp['rpm']))} rpm. {top_cause['action']}"
            )
        if top_cause and top_cause["code"] == "PWF":
            return (
                f"Your machine is in {status_word} due to unusual power load "
                f"({round(inp['torque'], 1)} Nm at {int(round(inp['rpm']))} rpm). {top_cause['action']}"
            )
        if top_cause and top_cause["code"] == "OSF":
            return (
                f"Your machine is in {status_word} because heavy work load ({round(inp['torque'], 1)} Nm) "
                f"and tool usage ({int(round(inp['tool_wear']))} min) are overloading it. {top_cause['action']}"
            )
        return f"Your machine is in {status_word}. {LEVEL_COPY[level]['headline']}"

    def predict(self, payload: dict) -> tuple[dict, int]:
        inp, err = self.validate_inputs(payload)
        if err:
            return {"error": err}, 400

        # Single batched ML inference for current input + all what-if candidate rows
        candidates = {
            "tool_wear": ("Tool usage", "min", [150, 100, 40]),
            "torque": ("Work load", "Nm", [40, 35, 45]),
            "rpm": ("Spinning speed", "rpm", [1540, 1750, 1450]),
            "air_temp": ("Room temperature", "K", [298.5, 296.0]),
            "process_temp": ("Working temperature", "K", [311.0, 313.0]),
        }

        cur_rules = compute_rule_scores(inp)
        cur_rule_risk = cur_rules["rule_risk"]
        rows_list = [[TYPE_MAP[inp["type"]], inp["air_temp"], inp["process_temp"], inp["rpm"], inp["torque"], inp["tool_wear"]]]
        eval_items = []

        if cur_rule_risk > 5.0 or True:
            for key, (friendly, unit, targets) in candidates.items():
                cur_val = float(inp[key])
                for target_val in targets:
                    if abs(cur_val - target_val) < 0.5:
                        continue
                    test_inp = dict(inp)
                    test_inp[key] = float(target_val)
                    r_score = compute_rule_scores(test_inp)["rule_risk"]
                    eval_items.append((key, friendly, unit, cur_val, target_val, r_score))
                    rows_list.append([
                        TYPE_MAP[test_inp["type"]],
                        test_inp["air_temp"],
                        test_inp["process_temp"],
                        test_inp["rpm"],
                        test_inp["torque"],
                        test_inp["tool_wear"],
                    ])

        batch_df = pd.DataFrame(rows_list, columns=FEATURES)
        ml_pcts = self.cal_model.predict_proba(batch_df)[:, 1] * 100.0

        cur_ml_pct = float(ml_pcts[0])
        cur_eff_ml = cur_ml_pct if (cur_ml_pct >= 25.0 or cur_rule_risk >= 5.0) else min(cur_ml_pct, 10.0)
        risk_percent = int(round(min(max(max(cur_rule_risk, cur_eff_ml), 0.0), 100.0)))
        level = score_to_level(risk_percent)
        headline = LEVEL_COPY[level]["headline"]

        what_if = []
        if risk_percent > 5:
            best_per_key = {}
            for (key, friendly, unit, cur_val, target_val, r_score), cand_ml in zip(eval_items, ml_pcts[1:]):
                cand_eff_ml = float(cand_ml) if (cand_ml >= 25.0 or r_score >= 5.0) else min(float(cand_ml), 10.0)
                new_risk = int(round(min(max(max(r_score, cand_eff_ml), 0.0), 100.0)))
                drop = risk_percent - new_risk
                if drop >= 2:
                    prev = best_per_key.get(key)
                    if prev is None or drop > prev["drop"]:
                        verb = "Lower" if target_val < cur_val else "Adjust"
                        cur_disp = int(round(cur_val)) if key in ("rpm", "tool_wear") else round(cur_val, 1)
                        tgt_disp = int(round(target_val)) if key in ("rpm", "tool_wear") else round(target_val, 1)
                        best_per_key[key] = {
                            "input_key": key,
                            "label": friendly,
                            "from_value": cur_disp,
                            "to_value": tgt_disp,
                            "unit": unit,
                            "current_risk": risk_percent,
                            "new_risk": new_risk,
                            "drop": drop,
                            "message": f"{verb} {friendly.lower()} from {cur_disp} to {tgt_disp} {unit} — risk drops from {risk_percent}% to {new_risk}%",
                        }
            what_if = sorted(best_per_key.values(), key=lambda x: x["drop"], reverse=True)[:3]

        per_cause = build_per_cause_list(cur_rules["scores"])
        biggest = per_cause[0] if (per_cause and per_cause[0]["score"] >= 15) else None

        likely_causes = [
            {"code": c["code"], "plain_name": c["plain_name"], "full_name": c["full_name"], "action": c["action"]}
            for c in per_cause
            if c["score"] >= 20 and c["code"] != "RNF"
        ]
        if not likely_causes and level in ("watch", "danger"):
            likely_causes = [
                {"code": c["code"], "plain_name": c["plain_name"], "full_name": c["full_name"], "action": c["action"]}
                for c in per_cause[:1]
            ]

        top_factors = self.explainer.explain(batch_df.iloc[[0]], inp, level)
        distance_to_limit = build_distance_to_limit(inp)
        machine_parts = build_machine_parts(cur_rules["scores"])
        summary_sentence = self._build_summary_sentence(inp, level, per_cause, distance_to_limit)

        # Gentle notice if outside dataset observed bounds
        fstats = self.training_stats.get("features", {})
        warnings = []
        for fname, key in [
            ("Air temperature", "air_temp"),
            ("Process temperature", "process_temp"),
            ("Rotational speed", "rpm"),
            ("Torque", "torque"),
            ("Tool wear", "tool_wear"),
        ]:
            st = fstats.get(fname)
            if st and (inp[key] < st["min"] or inp[key] > st["max"]):
                warnings.append(f"{LABELS['inputs'][key]['full']} is outside sample data range ({st['min']}–{st['max']}).")

        return {
            "risk_percent": risk_percent,
            "rule_risk_percent": round(cur_rule_risk, 1),
            "ml_probability_percent": round(cur_ml_pct, 1),
            "level": level,
            "status_label": LEVEL_COPY[level]["label"],
            "headline": headline,
            "summary_sentence": summary_sentence,
            "likely_causes": likely_causes,
            "per_cause": per_cause,
            "biggest_concern": biggest,
            "machine_parts": machine_parts,
            "distance_to_limit": distance_to_limit,
            "what_if": what_if,
            "top_factors": top_factors,
            "disclaimer": DISCLAIMER,
            "warnings": warnings,
            "inputs": inp,
        }, 200

    def sweep_input(self, input_key: str, base_payload: dict, points_count: int = 40) -> tuple[dict, int]:
        """Compute 40-point risk curve across one input's slider range for the Risk Curve chart."""
        ranges = self.get_ranges()
        field = next((f for f in ranges["fields"] if f["key"] == input_key), None)
        if not field:
            return {"error": f"Unknown input '{input_key}'."}, 400

        inp, err = self.validate_inputs(base_payload)
        if err:
            return {"error": err}, 400

        lo, hi = float(field["slider_min"]), float(field["slider_max"])
        step = (hi - lo) / max(points_count - 1, 1)
        xs = [round(lo + i * step, 2) for i in range(points_count)]

        rows_df = []
        rule_risks = []
        for x in xs:
            test_inp = dict(inp)
            test_inp[input_key] = x
            r = compute_rule_scores(test_inp)
            rule_risks.append(r["rule_risk"])
            rows_df.append([
                TYPE_MAP[test_inp["type"]],
                test_inp["air_temp"],
                test_inp["process_temp"],
                test_inp["rpm"],
                test_inp["torque"],
                test_inp["tool_wear"],
            ])

        df = pd.DataFrame(rows_df, columns=FEATURES)
        ml_probs = self.cal_model.predict_proba(df)[:, 1] * 100.0

        pts = []
        for x, rr, mp in zip(xs, rule_risks, ml_probs):
            eff_ml = float(mp) if (mp >= 25.0 or rr >= 5.0) else min(float(mp), 10.0)
            risk_val = int(round(min(max(max(rr, eff_ml), 0.0), 100.0)))
            pts.append({"x": round(x, 1), "risk": risk_val})

        current_res = self._compute_hybrid_risk_fast(inp, include_ml=True)
        return {
            "input_key": input_key,
            "label": field["label"],
            "friendly": field["friendly"],
            "original": field["original"],
            "unit": field["unit"],
            "slider_min": lo,
            "slider_max": hi,
            "current_x": round(float(inp[input_key]), 1),
            "current_y": current_res["risk_percent"],
            "points": pts,
        }, 200
