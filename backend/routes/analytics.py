"""Dynamic analytics and overview routes."""
from flask import Blueprint, current_app, jsonify

from services.analytics import compute_analytics

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")


@analytics_bp.route("/analytics", methods=["GET"])
@analytics_bp.route("/overview", methods=["GET"])
def get_analytics():
    db_path = current_app.config["DB_PATH"]
    models_dir = current_app.config["MODELS_DIR"]
    return jsonify(compute_analytics(db_path=db_path, models_dir=models_dir))
