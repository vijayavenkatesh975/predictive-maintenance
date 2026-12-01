"""Prediction history list and detailed inspection routes."""
import json
from flask import Blueprint, current_app, jsonify, request

from db import get_connection
from services.data_quality import validate_and_assess_quality

history_bp = Blueprint("history", __name__, url_prefix="/api/history")


@history_bp.route("", methods=["GET"])
def list_history():
    machine_id = request.args.get("machine_id")
    status = request.args.get("status")
    source = request.args.get("source")
    limit = min(max(int(request.args.get("limit", 100)), 1), 500)

    query = """
        SELECT p.id AS prediction_id, p.reading_id, p.machine_id, p.raw_score,
               p.calibrated_prob, p.predicted_label, p.health_status,
               p.model_name, p.model_version, p.data_quality_status, p.created_at,
               sr.type, sr.air_temp, sr.process_temp, sr.rotational_speed,
               sr.torque, sr.tool_wear, sr.input_temp_unit, sr.is_simulated, sr.source
        FROM predictions p
        INNER JOIN sensor_readings sr ON p.reading_id = sr.id
        WHERE 1=1
    """
    params = []
    if machine_id:
        query += " AND p.machine_id = ?"
        params.append(machine_id)
    if status:
        query += " AND p.health_status = ?"
        params.append(status.upper())
    if source:
        query += " AND sr.source = ?"
        params.append(source)
    query += " ORDER BY p.id DESC LIMIT ?"
    params.append(limit)

    db_path = current_app.config["DB_PATH"]
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return jsonify({"history": [dict(r) for r in rows]})


@history_bp.route("/<int:prediction_id>", methods=["GET"])
def get_history_item(prediction_id):
    db_path = current_app.config["DB_PATH"]
    models_dir = current_app.config["MODELS_DIR"]
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT p.*, sr.type, sr.air_temp, sr.process_temp, sr.rotational_speed,
                   sr.torque, sr.tool_wear, sr.input_temp_unit, sr.is_simulated, sr.source
            FROM predictions p
            INNER JOIN sensor_readings sr ON p.reading_id = sr.id
            WHERE p.id = ?
            """,
            (prediction_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "Prediction record not found."}), 404

        r = dict(row)
        dq = validate_and_assess_quality(
            {
                "machine_id": r["machine_id"],
                "type": r["type"],
                "temp_unit": "K",
                "air_temperature": r["air_temp"],
                "process_temperature": r["process_temp"],
                "rotational_speed": r["rotational_speed"],
                "torque": r["torque"],
                "tool_wear": r["tool_wear"],
            },
            models_dir=models_dir,
        )

        return jsonify({
            "prediction_id": r["id"],
            "reading_id": r["reading_id"],
            "timestamp": r["created_at"],
            "machine_id": r["machine_id"],
            "type": r["type"],
            "is_simulated": bool(r["is_simulated"]),
            "source": r["source"],
            "inputs": {
                "machine_id": r["machine_id"],
                "type": r["type"],
                "temp_unit": r["input_temp_unit"],
                "air_temp": r["air_temp"],
                "process_temp": r["process_temp"],
                "rotational_speed": r["rotational_speed"],
                "torque": r["torque"],
                "tool_wear": r["tool_wear"],
            },
            "raw_score": r["raw_score"],
            "calibrated_probability": r["calibrated_prob"],
            "failure_probability_pct": round(float(r["calibrated_prob"]) * 100.0, 2),
            "predicted_label": r["predicted_label"],
            "predicted_result": "Potential Failure" if r["predicted_label"] == 1 else "Normal Operation",
            "health_status": r["health_status"],
            "model_info": {
                "selected_model": r["model_name"],
                "model_version": r["model_version"],
            },
            "data_quality": {
                "status": r["data_quality_status"],
                "warnings": json.loads(r["quality_warnings_json"]),
                "sensor_analysis": dq.get("sensor_analysis", []),
            },
            "explanation": json.loads(r["explanation_json"]),
            "failure_modes": json.loads(r["mode_probs_json"]),
            "recommendations": json.loads(r["recommendations_json"]),
        })
