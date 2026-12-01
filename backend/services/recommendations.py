"""Maintenance recommendation engine combining sensor readings, SHAP contributions, and dataset heuristics."""
import math


def heuristic_checks(mtype: str, air_k: float, proc_k: float, speed: float, torque: float, wear: float) -> list[dict]:
    """Dataset documentation heuristic checks (NOT model output).

    Derived from the UCI AI4I 2020 physical failure generation rules.
    """
    findings = []
    if wear >= 200.0:
        findings.append({
            "rule": "Tool Wear Threshold (>= 200 min)",
            "detail": f"Tool wear is {wear:.1f} min, entering the high-wear window documented in AI4I 2020.",
            "action": "Inspect the cutting tool condition and schedule tool replacement before excessive wear occurs.",
        })

    temp_diff = proc_k - air_k
    if temp_diff < 8.6 and speed < 1380.0:
        findings.append({
            "rule": "Low Thermal Gradient at Low Speed",
            "detail": f"Temperature differential is {temp_diff:.2f} K (< 8.6 K) while rotational speed is {speed:.0f} rpm (< 1380 rpm).",
            "action": "Review cooling airflow and heat dissipation paths, and inspect spindle speed control.",
        })

    power_w = torque * speed * 2.0 * math.pi / 60.0
    if power_w < 3500.0 or power_w > 9000.0:
        findings.append({
            "rule": "Mechanical Power Envelope (3,500–9,000 W)",
            "detail": f"Calculated mechanical power is {power_w:,.0f} W, outside the 3,500–9,000 W reference band.",
            "action": "Inspect torque/load conditions and review drive/spindle load parameters.",
        })

    osf_limits = {"L": 11000.0, "M": 12000.0, "H": 13000.0}
    limit = osf_limits.get(mtype, 11000.0)
    strain = torque * wear
    if strain > limit:
        findings.append({
            "rule": f"Torque × Tool Wear Overstrain Limit (Type {mtype}: {limit:,.0f})",
            "detail": f"Torque × tool wear is {strain:,.0f} Nm·min (above {limit:,.0f}).",
            "action": "Inspect mechanical load and tool wear interaction; schedule preventive inspection.",
        })

    return findings


def generate_recommendations(
    reading: dict,
    health_status: str,
    calibrated_prob: float,
    shap_explanation: dict,
    quality_status: str,
) -> dict:
    """Build advisory maintenance recommendations from model risk, SHAP drivers, and dataset heuristics.

    Note: Uses cautious phrasing ('inspect', 'review', 'schedule') and never claims a component has failed.
    """
    mtype = reading["type"]
    air_k = reading["air_temp"]
    proc_k = reading["process_temp"]
    speed = reading["rotational_speed"]
    torque = reading["torque"]
    wear = reading["tool_wear"]

    heuristics = heuristic_checks(mtype, air_k, proc_k, speed, torque, wear)
    actions = []

    if quality_status == "Outside Training Distribution":
        actions.append(
            "Verify sensor calibration and data acquisition scaling: one or more inputs lie outside the synthetic training distribution."
        )

    for h in heuristics:
        if h["action"] not in actions:
            actions.append(h["action"])

    # Add SHAP-driven inspection suggestions for top positive risk contributors
    for item in shap_explanation.get("top_features", []):
        if item.get("direction") == "increases" and abs(item.get("contribution", 0.0)) >= 0.15:
            feat = item["feature"]
            if feat == "Tool wear" and not any("tool" in a.lower() for a in actions):
                actions.append("Inspect tool wear progression and plan preventive tool change if needed.")
            elif feat == "Torque" and not any("torque" in a.lower() for a in actions):
                actions.append("Inspect torque load conditions and check for mechanical resistance.")
            elif feat == "Rotational speed" and not any("speed" in a.lower() for a in actions):
                actions.append("Review spindle rotational speed stability and drive settings.")
            elif feat in ("Air temperature", "Process temperature") and not any("cooling" in a.lower() or "thermal" in a.lower() for a in actions):
                actions.append("Review ambient and process thermal management and cooling system performance.")

    if health_status == "CRITICAL":
        summary = (
            f"Estimated failure probability is {calibrated_prob * 100:.1f}% (CRITICAL demonstration threshold). "
            "Schedule an immediate maintenance inspection and review operating load before continuing production."
        )
        if not actions:
            actions.append("Schedule an immediate maintenance inspection of tooling, spindle drive, and thermal systems.")
    elif health_status == "WARNING":
        summary = (
            f"Estimated failure probability is {calibrated_prob * 100:.1f}% (WARNING demonstration threshold). "
            "Schedule a targeted inspection and monitor sensor trends closely."
        )
        if not actions:
            actions.append("Schedule a preventive inspection during the next planned maintenance window.")
    else:
        summary = (
            f"Estimated failure probability is {calibrated_prob * 100:.1f}% (HEALTHY demonstration threshold). "
            "Continue routine monitoring."
        )
        if not actions:
            actions.append("No immediate maintenance action indicated; continue routine telemetry monitoring.")

    return {
        "summary": summary,
        "actions": actions,
        "heuristic_findings": heuristics,
        "heuristic_disclaimer": (
            "Heuristic rules above are derived from UCI AI4I 2020 dataset documentation, not directly from the ML model output."
        ),
    }
