"""Comprehensive pytest suite for the simplified Machine Health Check app."""
import io
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import pytest
from app import create_app
from config import MODELS_DIR
from db import get_connection, init_db


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_checks.db"
    app = create_app(db_path=db_file, models_dir=MODELS_DIR, testing=True)
    with app.test_client() as c:
        yield c, db_file


def test_pages_and_health(client):
    c, _ = client
    assert c.get("/health").get_json()["status"] == "ok"
    html = c.get("/").get_data(as_text=True)
    assert "Check a Machine" in html
    assert "History" in html
    assert "Help" in html
    assert "Advanced" in html
    # Chart.js must NOT be loaded on the main shell; only lazy-loaded on Advanced
    assert "chart.js" not in html.lower()
    for asset in ["css/style.css", "js/api.js", "js/app.js", "js/pages/check.js", "js/pages/history.js", "js/pages/help.js", "js/pages/advanced.js"]:
        assert c.get(f"/{asset}").status_code == 200


def test_ranges_and_example_predictions_no_db_write(client):
    c, db_file = client
    ranges = c.get("/api/ranges")
    assert ranges.status_code == 200
    data = ranges.get_json()
    assert len(data["fields"]) == 5
    examples = data["examples"]

    # 1. Healthy example -> safe
    r_h = c.post("/api/predict", json=examples["healthy"]).get_json()
    assert r_h["level"] == "safe"
    assert r_h["headline"] == "No action needed."
    assert r_h["risk_percent"] < 30

    # 2. Overheating example -> danger + HDF plain message
    r_o = c.post("/api/predict", json=examples["overheating"]).get_json()
    assert r_o["level"] == "danger"
    assert any(cause["code"] == "HDF" and "overheating" in cause["plain_name"].lower() for cause in r_o["likely_causes"])

    # 3. Worn-out tool example -> danger + TWF/OSF plain messages
    r_w = c.post("/api/predict", json=examples["worn"]).get_json()
    assert r_w["level"] == "danger"
    codes = {cause["code"] for cause in r_w["likely_causes"]}
    assert "TWF" in codes and "OSF" in codes

    # 4. Watch-level input (30% - 60%)
    r_watch = c.post("/api/predict", json={
        "type": "L", "air_temp": 302.5, "process_temp": 310.8,
        "rpm": 1350, "torque": 42, "tool_wear": 205,
    }).get_json()
    assert r_watch["level"] == "watch"
    assert 30 <= r_watch["risk_percent"] <= 60

    # 5. Latency under 100ms on warm predict
    t0 = time.perf_counter()
    c.post("/api/predict", json=examples["healthy"])
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 100.0, f"Predict latency too slow: {elapsed_ms:.1f}ms"

    # 6. /api/predict must NOT write to DB
    with get_connection(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM checks").fetchone()[0] == 0


def test_input_validation_friendly_errors(client):
    c, _ = client
    cases = [
        {"type": "X", "air_temp": 300, "process_temp": 310, "rpm": 1500, "torque": 40, "tool_wear": 50},
        {"type": "M", "air_temp": 300, "process_temp": 310, "rpm": 9000, "torque": 40, "tool_wear": 50},
        {"type": "M", "air_temp": 300, "process_temp": 310, "rpm": 1500, "torque": -5, "tool_wear": 50},
        {"type": "M", "air_temp": 300, "process_temp": 310, "rpm": "abc", "torque": 40, "tool_wear": 50},
        {"type": "M", "air_temp": 50, "process_temp": 310, "rpm": 1500, "torque": 40, "tool_wear": 50},
    ]
    for bad in cases:
        res = c.post("/api/predict", json=bad)
        assert res.status_code == 400
        assert "error" in res.get_json()


def test_celsius_to_kelvin_conversion(client):
    c, _ = client
    res_c = c.post("/api/predict", json={
        "type": "M", "temp_unit": "C",
        "air_temp": 26.85, "process_temp": 36.85,
        "rpm": 1500, "torque": 40.0, "tool_wear": 80,
    }).get_json()
    res_k = c.post("/api/predict", json={
        "type": "M", "temp_unit": "K",
        "air_temp": 300.0, "process_temp": 310.0,
        "rpm": 1500, "torque": 40.0, "tool_wear": 80,
    }).get_json()
    assert res_c["risk_percent"] == res_k["risk_percent"]
    assert res_c["level"] == res_k["level"]


def test_history_crud_and_csv_export(client):
    c, _ = client
    # Empty state initially
    assert c.get("/api/checks").get_json()["total"] == 0

    # Save two explicit checks
    r1 = c.post("/api/checks", json={
        "machine_name": "Pump Alpha", "type": "M",
        "air_temp": 299.5, "process_temp": 309.8, "rpm": 1540, "torque": 39.5, "tool_wear": 60,
    })
    assert r1.status_code == 201
    id1 = r1.get_json()["id"]

    r2 = c.post("/api/checks", json={
        "machine_name": "Mill Beta", "type": "L",
        "air_temp": 300.5, "process_temp": 310.8, "rpm": 1290, "torque": 65.0, "tool_wear": 230,
    })
    assert r2.status_code == 201

    # Search and filter
    assert c.get("/api/checks?q=Pump").get_json()["total"] == 1
    assert c.get("/api/checks?level=danger").get_json()["total"] == 1

    # Single check detail
    detail = c.get(f"/api/checks/{id1}")
    assert detail.status_code == 200
    assert detail.get_json()["inputs"]["machine_name"] == "Pump Alpha"

    # CSV export
    csv_res = c.get("/api/checks/export.csv")
    assert csv_res.status_code == 200
    assert "Pump Alpha" in csv_res.get_data(as_text=True)

    # Clear history
    assert c.delete("/api/checks").status_code == 200
    assert c.get("/api/checks").get_json()["total"] == 0


def test_batch_csv_and_model_info(client):
    c, _ = client
    tpl = c.get("/api/batch/template.csv")
    assert tpl.status_code == 200
    tpl_text = tpl.get_data(as_text=True)
    assert "machine_name,type,air_temp" in tpl_text

    # Upload template CSV to /api/batch
    res = c.post("/api/batch", data={
        "file": (io.BytesIO(tpl_text.encode("utf-8")), "test.csv")
    }, content_type="multipart/form-data")
    assert res.status_code == 200
    bdata = res.get_json()
    assert bdata["summary"]["total"] == 3
    assert bdata["summary"]["safe"] >= 1

    # Model info for Advanced page
    mi = c.get("/api/model-info")
    assert mi.status_code == 200
    assert "metrics" in mi.get_json()


def test_db_migration_preserves_manual_history_and_drops_obsolete_tables(tmp_path):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript("""
        CREATE TABLE machines (machine_id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE sensor_readings (
            id INTEGER PRIMARY KEY, machine_id TEXT, type TEXT, air_temp REAL,
            process_temp REAL, rotational_speed REAL, torque REAL, tool_wear REAL,
            input_temp_unit TEXT, is_simulated INTEGER
        );
        CREATE TABLE predictions (
            id INTEGER PRIMARY KEY, reading_id INTEGER, machine_id TEXT,
            calibrated_prob REAL, mode_probs_json TEXT, explanation_json TEXT, created_at TEXT
        );
        CREATE TABLE alerts (id INTEGER PRIMARY KEY, machine_id TEXT);
        CREATE TABLE readings (id INTEGER PRIMARY KEY);

        INSERT INTO machines VALUES ('SIM-M1', 'Sim'), ('REAL-1', 'Real Press');
        INSERT INTO sensor_readings VALUES (1, 'SIM-M1', 'L', 300, 310, 1500, 40, 50, 'K', 1);
        INSERT INTO sensor_readings VALUES (2, 'REAL-1', 'M', 300.5, 310.8, 1290, 65, 230, 'K', 0);
        INSERT INTO predictions VALUES (1, 1, 'SIM-M1', 0.05, '{}', '{}', '2026-12-01 10:00:00');
        INSERT INTO predictions VALUES (2, 2, 'REAL-1', 0.91, '{"OSF":{"reliable":true,"probability":0.8}}', '{"top_features":[]}', '2026-12-01 10:05:00');
    """)
    conn.close()

    init_db(legacy_db)

    with get_connection(legacy_db) as check_conn:
        tables = {r[0] for r in check_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "checks" in tables
        assert "alerts" not in tables
        assert "machines" not in tables
        assert "readings" not in tables
        rows = check_conn.execute("SELECT * FROM checks").fetchall()
        assert len(rows) == 1
        assert rows[0]["machine_name"] == "REAL-1"
        assert rows[0]["level"] == "danger"
