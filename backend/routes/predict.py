"""Manual prediction API route."""
from flask import Blueprint, current_app, jsonify, request

predict_bp = Blueprint("predict", __name__, url_prefix="/api")


@predict_bp.route("/predict", methods=["POST"])
def predict_manual():
    """Run full prediction pipeline for manually submitted readings."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Invalid or missing JSON payload."}), 400
    svc = current_app.extensions["prediction_service"]
    res, code = svc.analyze_and_store(payload, is_simulated=False, source="manual", persist=True)
    return jsonify(res), code
