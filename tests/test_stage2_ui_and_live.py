"""Stage 2 verification tests: UI shell routes, manual prediction flow, C->K conversion, simulator lifecycle."""
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import pytest
from app import create_app
from config import MODELS_DIR
from db import get_connection


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "stage2_test.db"
    app = create_app(db_path=db_file, models_dir=MODELS_DIR)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c, app, db_file


def test_ui_shell_and_stage2_assets_served(client):
    c, _, _ = client
    res = c.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'href="#/overview"' in html
    assert 'href="#/predict"' in html
    assert 'href="#/live"' in html
    assert 'href="#/settings"' in html
    assert "SIMULATED DATA" in html

    for asset in ["css/style.css", "js/app.js", "js/api.js", "js/ui.js", "js/charts-theme.js", "js/pages/predict.js", "js/pages/live.js"]:
        r = c.get(f"/{asset}")
        assert r.status_code == 200, f"Missing frontend asset {asset}"


def test_stage2_manual_prediction_celsius_ood_invalid_determinism(client):
    c, _, db_file = client
    # 1) Celsius conversion
    r_c = c.post("/api/predict", json={
        "machine_id": "M-C-TEST",
        "type": "M",
        "temp_unit": "C",
        "air_temperature": 26.85,
        "process_temperature": 36.85,
        "rotational_speed": 1500,
        "torque": 40.0,
        "tool_wear": 100,
    })
    assert r_c.status_code == 200
    d_c = r_c.get_json()
    assert abs(d_c["inputs"]["air_temp"] - 300.0) < 0.05
    assert abs(d_c["inputs"]["process_temp"] - 310.0) < 0.05

    # 2) Identical Kelvin inputs produce identical prediction
    r_k = c.post("/api/predict", json={
        "machine_id": "M-C-TEST",
        "type": "M",
        "temp_unit": "K",
        "air_temperature": 300.0,
        "process_temperature": 310.0,
        "rotational_speed": 1500,
        "torque": 40.0,
        "tool_wear": 100,
    }).get_json()
    assert d_c["calibrated_probability"] == r_k["calibrated_probability"]
    assert d_c["raw_score"] == r_k["raw_score"]

    # 3) Out-of-range input accepted without clipping
    r_ood = c.post("/api/predict", json={
        "machine_id": "M-OOD",
        "type": "H",
        "temp_unit": "K",
        "air_temperature": 335.0,
        "process_temperature": 350.0,
        "rotational_speed": 3100,
        "torque": 88.0,
        "tool_wear": 270,
    })
    assert r_ood.status_code == 200
    assert r_ood.get_json()["data_quality"]["status"] == "Outside Training Distribution"
    assert r_ood.get_json()["inputs"]["torque"] == 88.0

    # 4) Invalid input rejected
    r_bad = c.post("/api/predict", json={
        "machine_id": "M-BAD",
        "type": "M",
        "temp_unit": "K",
        "air_temperature": 300,
        "process_temperature": 310,
        "rotational_speed": -100,
        "torque": 40,
        "tool_wear": 10,
    })
    assert r_bad.status_code == 400

    # 5) Stored in SQLite
    with get_connection(db_file) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM predictions WHERE machine_id = 'M-C-TEST'").fetchone()[0]
        assert cnt == 2


def test_stage2_simulator_lifecycle(client):
    c, _, db_file = client
    assert c.post("/api/simulator/start", json={"machine_id": "SIM-M1", "interval_sec": 1}).get_json()["status"] == "running"
    time.sleep(1.3)
    assert c.post("/api/simulator/pause").get_json()["status"] == "paused"
    assert c.post("/api/simulator/resume").get_json()["status"] == "running"
    assert c.post("/api/simulator/stop").get_json()["status"] == "stopped"

    detail = c.get("/api/machines/SIM-M1").get_json()
    assert len(detail["history"]) >= 1
    assert detail["machine"]["is_simulated"] == 1
