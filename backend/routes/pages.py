"""Static frontend and Render health-check routes."""
from flask import Blueprint, current_app, jsonify, send_from_directory

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    return send_from_directory(current_app.config["FRONTEND_DIR"], "index.html")


@pages_bp.route("/health")
def health():
    """Health check endpoint for Render."""
    return jsonify({"status": "ok"}), 200
