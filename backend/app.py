"""Flask application factory with rate limiting, clean JSON error handlers, and startup model loading."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import DB_PATH, FRONTEND_DIR, MODELS_DIR
from db import init_db
from routes.checks import checks_bp
from routes.model_info import model_info_bp
from routes.pages import pages_bp
from routes.predict import predict_bp
from services.predictor import PredictorService


def create_app(db_path: Path = DB_PATH, models_dir: Path = MODELS_DIR, testing: bool = False) -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.config["DB_PATH"] = Path(db_path)
    app.config["MODELS_DIR"] = Path(models_dir)
    app.config["FRONTEND_DIR"] = str(FRONTEND_DIR)
    app.config["TESTING"] = testing

    # Initialize & migrate SQLite database
    init_db(app.config["DB_PATH"])

    # Load model & explainer ONCE at startup
    predictor = PredictorService(models_dir=app.config["MODELS_DIR"])
    app.extensions["predictor"] = predictor

    # Rate limiting (generous for interactive slider debounce: 120 req/min on /api/predict)
    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=[],
        storage_uri="memory://",
        enabled=not testing,
    )
    app.extensions["limiter"] = limiter

    # Register modular Blueprints
    app.register_blueprint(pages_bp)
    app.register_blueprint(predict_bp)
    app.register_blueprint(checks_bp)
    app.register_blueprint(model_info_bp)

    # Apply rate limit directly to /api/predict view
    limiter.limit("120 per minute")(app.view_functions["predict.predict"])

    # Consistent JSON error handlers (never return raw stack traces)
    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Not found."}), 404

    @app.errorhandler(429)
    def rate_limited(_err):
        return jsonify({"error": "Too many requests right now. Please pause for a moment."}), 429

    @app.errorhandler(500)
    def server_error(_err):
        return jsonify({"error": "Something went wrong on the server. Please try again."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True, use_reloader=False)
