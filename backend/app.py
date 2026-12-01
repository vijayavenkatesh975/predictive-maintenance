"""Flask application entry point and Blueprint registration."""
import os
from pathlib import Path
import sys

# Ensure backend directory is on sys.path regardless of working directory
sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask

from config import DB_PATH, FRONTEND_DIR, MODELS_DIR
from db import init_db
from routes.alerts import alerts_bp
from routes.analytics import analytics_bp
from routes.history import history_bp
from routes.machines import machines_bp
from routes.models import models_bp
from routes.pages import pages_bp
from routes.predict import predict_bp
from routes.sensors import sensors_bp
from routes.settings import settings_bp
from services.prediction_service import PredictionService
from services.simulator import SimulatorManager


def create_app(db_path: Path = DB_PATH, models_dir: Path = MODELS_DIR) -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )
    app.config["DB_PATH"] = Path(db_path)
    app.config["MODELS_DIR"] = Path(models_dir)
    app.config["FRONTEND_DIR"] = str(FRONTEND_DIR)

    # Initialize relational SQLite schema & seed defaults
    init_db(app.config["DB_PATH"])

    # Shared prediction service and simulator manager
    prediction_service = PredictionService(
        models_dir=app.config["MODELS_DIR"],
        db_path=app.config["DB_PATH"],
    )
    simulator = SimulatorManager(
        prediction_service=prediction_service,
        db_path=app.config["DB_PATH"],
    )

    app.extensions["prediction_service"] = prediction_service
    app.extensions["simulator"] = simulator

    # Register modular Blueprints
    app.register_blueprint(pages_bp)
    app.register_blueprint(predict_bp)
    app.register_blueprint(sensors_bp)
    app.register_blueprint(machines_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(models_bp)
    app.register_blueprint(settings_bp)

    return app


app = create_app()

if __name__ == "__main__":
    # use_reloader=False prevents Flask from spawning duplicate simulator threads on Windows
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True, use_reloader=False)
