"""Hybrid continuous & monotonic risk engine combining AI4I physical ramps with calibrated ML."""
import math

from config import LABELS, RISK_RULE_CONFIG, SAFE_MAX_PERCENT, WATCH_MAX_PERCENT


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def score_to_level(score: float) -> str:
    if score <= SAFE_MAX_PERCENT:
        return "safe"
    if score <= WATCH_MAX_PERCENT:
        return "watch"
    return "danger"


def compute_rule_scores(inp: dict) -> dict:
    """Compute smooth, continuous 0-100 per-cause scores and combined rule risk."""
    cfg = RISK_RULE_CONFIG
    mtype = inp["type"]
    air = float(inp["air_temp"])
    proc = float(inp["process_temp"])
    rpm = float(inp["rpm"])
    torque = float(inp["torque"])
    wear = float(inp["tool_wear"])

    # 1. Overheating (HDF): temp_diff < 10.5 -> 100 at <= 8.6 K (scaled by low rpm factor), plus extreme proc temp > 314 K
    hdf_c = cfg["hdf"]
    temp_diff = proc - air
    temp_ramp = _clamp((hdf_c["temp_diff_start"] - temp_diff) / (hdf_c["temp_diff_start"] - hdf_c["temp_diff_full"])) * 100.0
    rpm_weight = hdf_c["rpm_min_factor"] + (1.0 - hdf_c["rpm_min_factor"]) * _clamp(
        (hdf_c["rpm_high_base"] - rpm) / (hdf_c["rpm_high_base"] - hdf_c["rpm_low_full"])
    )
    high_proc_ramp = _clamp((proc - hdf_c["high_proc_start"]) / (hdf_c["high_proc_full"] - hdf_c["high_proc_start"])) * 75.0
    hdf_score = max(temp_ramp * rpm_weight, high_proc_ramp)

    # 2. Power problem (PWF): power_W = torque * rpm * 2*pi/60 outside 3500..9000 W (ramps starting ~10% before)
    pwf_c = cfg["pwf"]
    power_w = torque * rpm * 2.0 * math.pi / 60.0
    low_pwf = _clamp((pwf_c["low_start"] - power_w) / (pwf_c["low_start"] - pwf_c["low_full"])) * 100.0
    high_pwf = _clamp((power_w - pwf_c["high_start"]) / (pwf_c["high_full"] - pwf_c["high_start"])) * 100.0
    pwf_score = max(low_pwf, high_pwf)

    # 3. Overload (OSF): strain = tool_wear * torque, ramp from 70% to 100% of type limit
    osf_c = cfg["osf"]
    limit = osf_c["limits"].get(mtype, 11000.0)
    strain = wear * torque
    start_s = osf_c["start_ratio"] * limit
    full_s = osf_c["full_ratio"] * limit
    osf_score = _clamp((strain - start_s) / (full_s - start_s)) * 100.0

    # 4. Worn tool (TWF): ramp 0 at 150 min to 100 at 240 min
    twf_c = cfg["twf"]
    twf_score = _clamp((wear - twf_c["wear_start"]) / (twf_c["wear_full"] - twf_c["wear_start"])) * 100.0

    # 5. Random fault (RNF): tiny constant baseline (~1%)
    rnf_score = float(cfg["rnf"]["baseline"])

    scores = {
        "TWF": round(twf_score, 2),
        "HDF": round(hdf_score, 2),
        "PWF": round(pwf_score, 2),
        "OSF": round(osf_score, 2),
        "RNF": round(rnf_score, 2),
    }

    # Combine independent probabilities: 1 - prod(1 - score_i / 100)
    survive = 1.0
    for sc in scores.values():
        survive *= (1.0 - _clamp(sc / 100.0))
    rule_risk = (1.0 - survive) * 100.0

    return {
        "scores": scores,
        "rule_risk": round(rule_risk, 2),
        "power_w": round(power_w, 1),
        "temp_diff": round(temp_diff, 2),
        "strain": round(strain, 1),
    }


def build_per_cause_list(scores: dict) -> list[dict]:
    """Return all 5 causes sorted highest-first with friendly + bracketed original names."""
    cause_labels = LABELS["causes"]
    items = []
    for code, sc in scores.items():
        meta = cause_labels[code]
        sc_int = int(round(sc))
        items.append({
            "code": code,
            "plain_name": meta["friendly"],
            "original_name": meta["original"],
            "full_name": meta["full"],
            "score": sc_int,
            "level": score_to_level(sc_int),
            "action": meta["action"],
            "part": meta["part"],
        })
    items.sort(key=lambda x: x["score"], reverse=True)
    return items


def build_machine_parts(scores: dict) -> dict:
    """Compute part-level health states for the 3-part SVG machine diagram."""
    cooling_score = int(round(scores["HDF"]))
    motor_score = int(round(max(scores["PWF"], scores["OSF"])))
    tool_score = int(round(scores["TWF"]))

    def part_info(score: int, ok_msg: str, warn_msg: str, bad_msg: str) -> dict:
        lvl = score_to_level(score)
        msg = ok_msg if lvl == "safe" else (warn_msg if lvl == "watch" else bad_msg)
        return {"score": score, "level": lvl, "explanation": msg}

    return {
        "cooling": part_info(
            cooling_score,
            "Cooling and heat flow look normal.",
            "Machine temperature gap is narrowing—check airflow soon.",
            "Cooling risk is high: heat is not escaping fast enough.",
        ),
        "motor": part_info(
            motor_score,
            "Motor power and work load are in the safe zone.",
            "Motor load or power is getting close to its limit.",
            "Motor is overloaded or running outside safe power limits.",
        ),
        "tool": part_info(
            tool_score,
            "Cutting tool still has plenty of usable life.",
            "Cutting tool is wearing down—plan a replacement soon.",
            "Cutting tool is heavily worn and needs replacement.",
        ),
    }


def build_distance_to_limit(inp: dict) -> list[dict]:
    """Compute safe/caution/danger ranges and margin % for each of the 5 numeric inputs."""
    input_labels = LABELS["inputs"]
    specs = [
        ("air_temp", inp["air_temp"], 295.0, 301.5, 290.0, 315.0, 293.0, 303.5),
        ("process_temp", inp["process_temp"], 308.5, 314.0, 295.0, 325.0, 306.5, 316.5),
        ("rpm", inp["rpm"], 1420.0, 2100.0, 1000.0, 3000.0, 1350.0, 2400.0),
        ("torque", inp["torque"], 22.0, 52.0, 0.0, 90.0, 15.0, 60.0),
        ("tool_wear", inp["tool_wear"], 0.0, 150.0, 0.0, 280.0, 0.0, 200.0),
    ]

    out = []
    for key, val, safe_lo, safe_hi, abs_lo, abs_hi, danger_lo, danger_hi in specs:
        meta = input_labels[key]
        if safe_lo <= val <= safe_hi:
            status = "safe"
        elif (danger_lo <= val < safe_lo) or (safe_hi < val <= danger_hi):
            status = "watch"
        else:
            status = "danger"

        # Margin %: 100 at center of safe zone, 0 at safe boundary, negative outside safe zone
        half_span = max((safe_hi - safe_lo) / 2.0, 1.0)
        if val < safe_lo:
            margin_pct = round(-((safe_lo - val) / half_span) * 100.0)
        elif val > safe_hi:
            margin_pct = round(-((val - safe_hi) / half_span) * 100.0)
        else:
            dist_edge = min(val - safe_lo, safe_hi - val) if safe_lo > abs_lo else (safe_hi - val)
            full_edge = half_span if safe_lo > abs_lo else (safe_hi - safe_lo)
            margin_pct = round((dist_edge / max(full_edge, 1.0)) * 100.0)

        out.append({
            "input": meta["full"],
            "key": key,
            "friendly": meta["friendly"],
            "original": meta["original"],
            "unit": meta["unit"],
            "current": round(float(val), 1),
            "safe_min": safe_lo,
            "safe_max": safe_hi,
            "danger_low": danger_lo,
            "danger_high": danger_hi,
            "slider_min": abs_lo,
            "slider_max": abs_hi,
            "status": status,
            "margin_percent": int(margin_pct),
        })
    return out
