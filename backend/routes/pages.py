"""Static frontend serving routes."""
from flask import Blueprint, current_app, send_from_directory

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    return send_from_directory(current_app.config["FRONTEND_DIR"], "index.html")
