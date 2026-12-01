"""Application settings routes (thresholds and simulator defaults)."""
from flask import Blueprint, current_app, jsonify, request

from db import get_settings, update_settings

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@settings_bp.route("", methods=["GET"])
def read_settings():
    db_path = current_app.config["DB_PATH"]
    return jsonify(get_settings(db_path))


@settings_bp.route("", methods=["PUT"])
def write_settings():
    data = request.get_json(silent=True) or {}
    db_path = current_app.config["DB_PATH"]
    current = get_settings(db_path)

    try:
        healthy_max = float(data.get("healthy_max_pct", current["healthy_max_pct"]))
        warning_max = float(data.get("warning_max_pct", current["warning_max_pct"]))
        sim_interval = float(data.get("sim_interval_sec", current["sim_interval_sec"]))
    except (ValueError, TypeError):
        return jsonify({"error": "Thresholds and interval must be valid numbers."}), 400

    if not (0 < healthy_max < warning_max < 100):
        return jsonify({"error": "Thresholds must satisfy 0 < healthy_max_pct < warning_max_pct < 100."}), 400
    if not (1 <= sim_interval <= 10):
        return jsonify({"error": "Simulator interval must be between 1 and 10 seconds."}), 400

    updates = {
        "healthy_max_pct": str(round(healthy_max, 1)),
        "warning_max_pct": str(round(warning_max, 1)),
        "sim_interval_sec": str(round(sim_interval, 1)),
    }
    if "sim_default_profile" in data:
        updates["sim_default_profile"] = str(data["sim_default_profile"])

    new_settings = update_settings(updates, db_path)
    return jsonify(new_settings)
