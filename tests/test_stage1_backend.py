"""Stage 1 backend verification tests: data quality, unit conversion, determinism, DB, alerts, and APIs."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import pytest
from app import create_app
from config import MODELS_DIR
from db import get_connection
from services.data_quality import validate_and_assess_quality


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_readings.db"
    app = create_app(db_path=db_file, models_dir=MODELS_DIR)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c, db_file


def test_data_quality_statuses():
    # Normal reading
    res_norm = validate_and_assess_quality({
        "machine_id": "M-TEST",
        "type": "M",
        "temp_unit": "K",
        "air_temperature": 300.0,
        "process_temperature": 310.0,
        "rotational_speed": 1500,
        "torque": 40.0,
        "tool_wear": 100,
    }, MODELS_DIR)
    assert res_norm["valid"] is True
    assert res_norm["status"] == "Normal"

    # Unusual (within min-max, outside p1-p99)
    res_unusual = validate_and_assess_quality({
        "machine_id": "M-TEST",
        "type": "L",
        "temp_unit": "K",
        "air_temperature": 300.0,
        "process_temperature": 310.0,
        "rotational_speed": 2600,
        "torque": 40.0,
        "tool_wear": 100,
    }, MODELS_DIR)
    assert res_unusual["valid"] is True
    assert res_unusual["status"] == "Unusual"

    # Outside training distribution (accepted and NEVER clipped)
    res_ood = validate_and_assess_quality({
        "machine_id": "M-TEST",
        "type": "H",
        "temp_unit": "K",
        "air_temperature": 345.0,
        "process_temperature": 355.0,
        "rotational_speed": 1500,
        "torque": 95.0,
        "tool_wear": 100,
    }, MODELS_DIR)
    assert res_ood["valid"] is True
    assert res_ood["status"] == "Outside Training Distribution"
    assert res_ood["converted"]["air_temp"] == 345.0
    assert res_ood["converted"]["torque"] == 95.0

    # Suspicious (process_temp <= air_temp, still valid)
    res_susp = validate_and_assess_quality({
        "machine_id": "M-TEST",
        "type": "M",
        "temp_unit": "K",
        "air_temperature": 305.0,
        "process_temperature": 304.0,
        "rotational_speed": 1500,
        "torque": 40.0,
        "tool_wear": 100,
    }, MODELS_DIR)
    assert res_susp["valid"] is True
    assert any("Suspicious thermal" in w for w in res_susp["warnings"])

    # Invalid (negative torque, temp < 0 K, non-numeric)
    res_neg = validate_and_assess_quality({
        "type": "M",
        "air_temperature": 300.0,
        "process_temperature": 310.0,
        "rotational_speed": -50,
        "torque": 40.0,
        "tool_wear": 10,
    }, MODELS_DIR)
    assert res_neg["valid"] is False
    assert res_neg["status"] == "Invalid"


def test_celsius_to_kelvin_conversion(client):
    c, db_file = client
    resp = c.post("/api/predict", json={
        "machine_id": "UNIT-TEST",
        "type": "M",
        "temp_unit": "C",
        "air_temperature": 26.85,
        "process_temperature": 36.85,
        "rotational_speed": 1500,
        "torque": 40.0,
        "tool_wear": 100,
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert abs(data["inputs"]["air_temp"] - 300.0) < 0.01
    assert abs(data["inputs"]["process_temp"] - 310.0) < 0.01
    assert data["inputs"]["temp_unit"] == "C"


def test_prediction_determinism_and_shap(client):
    c, _ = client
    payload = {
        "machine_id": "DET-1",
        "type": "L",
        "temp_unit": "K",
        "air_temperature": 300.0,
        "process_temperature": 310.0,
        "rotational_speed": 1300,
        "torque": 65.0,
        "tool_wear": 220,
    }
    r1 = c.post("/api/predict", json=payload).get_json()
    r2 = c.post("/api/predict", json=payload).get_json()

    assert r1["raw_score"] == r2["raw_score"]
    assert r1["calibrated_probability"] == r2["calibrated_probability"]
    assert r1["health_status"] == r2["health_status"] == "CRITICAL"
    assert len(r1["explanation"]["top_features"]) == 6
    assert r1["explanation"]["top_features"] == r2["explanation"]["top_features"]
    # Reliable modes only show probabilities (HDF, PWF, OSF); unreliable (TWF, RNF) have probability None
    assert r1["failure_modes"]["HDF"]["reliable"] is True
    assert r1["failure_modes"]["HDF"]["probability"] is not None
    assert r1["failure_modes"]["TWF"]["reliable"] is False
    assert r1["failure_modes"]["TWF"]["probability"] is None


def test_out_of_range_acceptance_not_clipped_and_db_persistence(client):
    c, db_file = client
    resp = c.post("/api/predict", json={
        "machine_id": "OOD-1",
        "type": "L",
        "temp_unit": "K",
        "air_temperature": 340.0,
        "process_temperature": 360.0,
        "rotational_speed": 1500,
        "torque": 95.0,
        "tool_wear": 280,
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["data_quality"]["status"] == "Outside Training Distribution"
    assert data["inputs"]["torque"] == 95.0
    assert data["inputs"]["air_temp"] == 340.0

    with get_connection(db_file) as conn:
        row = conn.execute(
            "SELECT * FROM sensor_readings WHERE id = ?", (data["reading_id"],)
        ).fetchone()
        assert row["torque"] == 95.0
        assert row["air_temp"] == 340.0


def test_invalid_rejection_and_alert_deduplication(client):
    c, db_file = client
    bad_resp = c.post("/api/sensor/readings", json={
        "machine_id": "PLC-99",
        "type": "M",
        "air_temperature": -10.0,
        "process_temperature": 310.0,
        "rotational_speed": -5,
        "torque": 40.0,
        "tool_wear": 100,
    })
    assert bad_resp.status_code == 400

    # Post high-risk reading twice -> should emit alert once (de-duplicated while open)
    high_payload = {
        "machine_id": "MACHINE_001",
        "type": "L",
        "air_temperature": 300.5,
        "process_temperature": 310.8,
        "rotational_speed": 1280,
        "torque": 66.0,
        "tool_wear": 225,
    }
    res1 = c.post("/api/sensor/readings", json=high_payload)
    res2 = c.post("/api/sensor/readings", json=high_payload)
    assert res1.status_code == 200
    assert res2.status_code == 200

    alerts_resp = c.get("/api/alerts?machine_id=MACHINE_001&status=open").get_json()
    crit_alerts = [a for a in alerts_resp["alerts"] if a["severity"] == "CRITICAL"]
    assert len(crit_alerts) == 1

    aid = crit_alerts[0]["id"]
    ack = c.post(f"/api/alerts/{aid}/acknowledge")
    assert ack.status_code == 200
    assert ack.get_json()["status"] == "acknowledged"

    resolved = c.post(f"/api/alerts/{aid}/resolve")
    assert resolved.status_code == 200
    assert resolved.get_json()["status"] == "resolved"


def test_simulator_tick_and_endpoints(client):
    c, _ = client
    tick_res = c.post("/api/simulator/tick", json={})
    assert tick_res.status_code == 200
    assert tick_res.get_json()["ticked"] == 6

    perf = c.get("/api/models/performance")
    assert perf.status_code == 200
    assert "RFC" in perf.get_json()["metrics"]["models"]

    analytics = c.get("/api/analytics")
    assert analytics.status_code == 200
    assert analytics.get_json()["summary"]["total_predictions"] >= 6

    settings_put = c.put("/api/settings", json={"healthy_max_pct": 25, "warning_max_pct": 55})
    assert settings_put.status_code == 200
    assert settings_put.get_json()["healthy_max_pct"] == "25.0"
