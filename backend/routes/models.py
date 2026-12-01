"""Model evaluation metrics, feature importance, training stats, and version routes."""
import json
from flask import Blueprint, current_app, jsonify

models_bp = Blueprint("models", __name__, url_prefix="/api")


def _read_model_json(filename: str):
    path = current_app.config["MODELS_DIR"] / filename
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@models_bp.route("/models/performance", methods=["GET"])
def model_performance():
    metrics = _read_model_json("metrics.json")
    importance = _read_model_json("feature_importance.json")
    version = _read_model_json("model_version.json")
    stats = _read_model_json("training_stats.json")
    if metrics is None:
        return jsonify({"error": "metrics.json not found. Run ml/train.py first."}), 404
    return jsonify({
        "metrics": metrics,
        "feature_importance": importance or {},
        "version": version or {},
        "training_stats": stats or {},
    })


@models_bp.route("/models/stats", methods=["GET"])
def training_stats():
    stats = _read_model_json("training_stats.json")
    if stats is None:
        return jsonify({"error": "training_stats.json not found."}), 404
    return jsonify(stats)


@models_bp.route("/metrics", methods=["GET"])
def metrics_compat():
    metrics = _read_model_json("metrics.json")
    if metrics is None:
        return jsonify({"error": "metrics.json not found."}), 404
    return jsonify(metrics)


@models_bp.route("/feature-importance", methods=["GET"])
def feature_importance_compat():
    fi = _read_model_json("feature_importance.json")
    if fi is None:
        return jsonify({"error": "feature_importance.json not found."}), 404
    return jsonify(fi)
