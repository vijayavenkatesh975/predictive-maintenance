"""Alerts list, acknowledge, and resolve routes."""
from flask import Blueprint, current_app, jsonify, request

from services.alerts import acknowledge_alert, list_alerts, resolve_alert

alerts_bp = Blueprint("alerts", __name__, url_prefix="/api/alerts")


@alerts_bp.route("", methods=["GET"])
def get_alerts():
    severity = request.args.get("severity")
    status = request.args.get("status")
    machine_id = request.args.get("machine_id")
    db_path = current_app.config["DB_PATH"]
    return jsonify({"alerts": list_alerts(severity=severity, status=status, machine_id=machine_id, db_path=db_path)})


@alerts_bp.route("/<int:alert_id>/acknowledge", methods=["POST"])
def ack_alert(alert_id):
    db_path = current_app.config["DB_PATH"]
    updated = acknowledge_alert(alert_id, db_path=db_path)
    if not updated:
        return jsonify({"error": "Alert not found."}), 404
    return jsonify(updated)


@alerts_bp.route("/<int:alert_id>/resolve", methods=["POST"])
def res_alert(alert_id):
    db_path = current_app.config["DB_PATH"]
    updated = resolve_alert(alert_id, db_path=db_path)
    if not updated:
        return jsonify({"error": "Alert not found."}), 404
    return jsonify(updated)
