"""Technical model info route for the hidden Advanced page."""
import json
from flask import Blueprint, current_app, jsonify

model_info_bp = Blueprint("model_info", __name__, url_prefix="/api")


def _read_json(name: str):
    path = current_app.config["MODELS_DIR"] / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@model_info_bp.route("/model-info", methods=["GET"])
def get_model_info():
    metrics = _read_json("metrics.json")
    importance = _read_json("feature_importance.json")
    version = _read_json("model_version.json")
    stats = _read_json("training_stats.json")
    return jsonify({
        "metrics": metrics,
        "feature_importance": importance,
        "version": version,
        "training_stats": stats,
    }), 200
