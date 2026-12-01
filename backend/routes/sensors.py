"""External sensor ingestion API and simulator control routes."""
from flask import Blueprint, current_app, jsonify, request

sensors_bp = Blueprint("sensors", __name__, url_prefix="/api")


@sensors_bp.route("/sensor/readings", methods=["POST"])
def ingest_sensor_reading():
    """Real sensor / PLC / MQTT gateway endpoint calling the unified PredictionService."""
    payload = request.get_json(silent=True)
    if payload is None or not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON body."}), 400
    if not str(payload.get("machine_id", "")).strip():
        return jsonify({"error": "machine_id is required for /api/sensor/readings."}), 400

    svc = current_app.extensions["prediction_service"]
    res, code = svc.analyze_and_store(payload, is_simulated=False, source="sensor_api", persist=True)
    return jsonify(res), code


@sensors_bp.route("/simulator/status", methods=["GET"])
def simulator_status():
    sim = current_app.extensions["simulator"]
    return jsonify(sim.get_status())


@sensors_bp.route("/simulator/start", methods=["POST"])
def simulator_start():
    data = request.get_json(silent=True) or {}
    sim = current_app.extensions["simulator"]
    mid = data.get("machine_id")
    interval = data.get("interval_sec")
    return jsonify(sim.start(machine_id=mid, interval=interval))


@sensors_bp.route("/simulator/pause", methods=["POST"])
def simulator_pause():
    sim = current_app.extensions["simulator"]
    return jsonify(sim.pause())


@sensors_bp.route("/simulator/resume", methods=["POST"])
def simulator_resume():
    sim = current_app.extensions["simulator"]
    return jsonify(sim.resume())


@sensors_bp.route("/simulator/stop", methods=["POST"])
def simulator_stop():
    sim = current_app.extensions["simulator"]
    return jsonify(sim.stop())


@sensors_bp.route("/simulator/tick", methods=["POST"])
def simulator_tick():
    data = request.get_json(silent=True) or {}
    sim = current_app.extensions["simulator"]
    results = sim.tick_once(target_machine=data.get("machine_id"))
    return jsonify({"ticked": len(results), "results": results, "simulator": sim.get_status()})


@sensors_bp.route("/simulator/configure", methods=["POST"])
def simulator_configure():
    data = request.get_json(silent=True) or {}
    sim = current_app.extensions["simulator"]
    return jsonify(sim.configure(machine_id=data.get("machine_id"), interval=data.get("interval_sec")))


@sensors_bp.route("/simulator/profile", methods=["POST"])
def simulator_profile():
    data = request.get_json(silent=True) or {}
    mid = str(data.get("machine_id", "")).strip()
    profile = str(data.get("profile", "")).strip()
    sim = current_app.extensions["simulator"]
    if not mid or not sim.set_machine_profile(mid, profile):
        return jsonify({"error": "Invalid machine_id or profile."}), 400
    return jsonify({"ok": True, "machine_id": mid, "profile": profile})
