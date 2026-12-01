"""Comprehensive pytest suite for hybrid risk engine, monotonicity, boundaries, labels, and UI/API."""
import io
import math
from pathlib import Path
import sqlite3
import sys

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


def test_pages_labels_and_health(client):
    c, _ = client
    assert c.get("/health").get_json()["status"] == "ok"
    html = c.get("/").get_data(as_text=True)
    assert "Check a Machine" in html
    assert "History" in html
    assert "Help" in html
    assert "Advanced" in html
    assert "chart.js" not in html.lower()
    assert "/manifest.json" in html

    # PWA files served cleanly
    assert c.get("/manifest.json").status_code == 200
    assert c.get("/sw.js").status_code == 200
    assert c.get("/icons/icon-192.png").status_code == 200
    assert c.get("/icons/icon-512.png").status_code == 200

    lbl_res = c.get("/api/labels")
    assert lbl_res.status_code == 200
    lbls = lbl_res.get_json()
    assert lbls["inputs"]["tool_wear"]["full"] == "How long the tool has been used (Tool wear [min])"
    assert lbls["causes"]["HDF"]["full"] == "Machine is overheating (Heat Dissipation Failure [HDF])"


def test_three_example_presets_land_in_safe_watch_danger(client):
    c, db_file = client
    ranges = c.get("/api/ranges").get_json()
    examples = ranges["examples"]

    r_safe = c.post("/api/predict", json=examples["healthy"]).get_json()
    assert r_safe["level"] == "safe"
    assert r_safe["risk_percent"] <= 25

    r_watch = c.post("/api/predict", json=examples["overheating"]).get_json()
    assert r_watch["level"] == "watch"
    assert 25 < r_watch["risk_percent"] <= 60

    r_danger = c.post("/api/predict", json=examples["worn"]).get_json()
    assert r_danger["level"] == "danger"
    assert r_danger["risk_percent"] > 60

    # Extra required fields present
    for key in ["per_cause", "distance_to_limit", "what_if", "machine_parts", "summary_sentence"]:
        assert key in r_danger
    assert len(r_danger["per_cause"]) == 5
    assert len(r_danger["distance_to_limit"]) == 5
    assert len(r_danger["what_if"]) >= 1

    # /api/predict must NOT write to DB
    with get_connection(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM checks").fetchone()[0] == 0


def test_slider_sweeps_monotonic_in_dangerous_direction(client):
    c, _ = client
    base = {"type": "M", "air_temp": 300.0, "process_temp": 310.0, "rpm": 1540, "torque": 40.0, "tool_wear": 100}

    # 1. Tool wear increasing -> non-decreasing risk
    wear_risks = [c.post("/api/predict", json={**base, "tool_wear": w}).get_json()["risk_percent"] for w in range(0, 261, 20)]
    for i in range(1, len(wear_risks)):
        assert wear_risks[i] >= wear_risks[i - 1] - 1, f"Non-monotonic wear: {wear_risks}"

    # 2. Air temp increasing (narrowing thermal gap) -> non-decreasing risk
    air_risks = [c.post("/api/predict", json={**base, "air_temp": a}).get_json()["risk_percent"] for a in [295, 297, 299, 300.5, 301.5, 303, 304.5]]
    for i in range(1, len(air_risks)):
        assert air_risks[i] >= air_risks[i - 1] - 1, f"Non-monotonic air_temp: {air_risks}"

    # 3. High torque increasing (above normal 40 Nm) -> non-decreasing risk
    torque_risks = [c.post("/api/predict", json={**base, "torque": t}).get_json()["risk_percent"] for t in [40, 48, 54, 60, 68, 76]]
    for i in range(1, len(torque_risks)):
        assert torque_risks[i] >= torque_risks[i - 1] - 1, f"Non-monotonic high torque: {torque_risks}"

    # 4. High speed increasing (above normal 1540 rpm) -> non-decreasing risk
    rpm_risks = [c.post("/api/predict", json={**base, "rpm": r}).get_json()["risk_percent"] for r in [1540, 1800, 2000, 2200, 2500, 2800]]
    for i in range(1, len(rpm_risks)):
        assert rpm_risks[i] >= rpm_risks[i - 1] - 1, f"Non-monotonic high rpm: {rpm_risks}"


def test_boundary_conditions_and_10pct_sensitivity_near_danger(client):
    c, _ = client
    # Boundary 1: 8.6 K temp diff at low rpm (<1380) -> HDF = 100
    r_hdf = c.post("/api/predict", json={
        "type": "M", "air_temp": 302.0, "process_temp": 310.5, "rpm": 1350, "torque": 40.0, "tool_wear": 100
    }).get_json()
    hdf_score = next(x["score"] for x in r_hdf["per_cause"] if x["code"] == "HDF")
    assert hdf_score == 100

    # Boundary 2: Power < 3500 W -> PWF elevated
    r_pwf_low = c.post("/api/predict", json={
        "type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 1200, "torque": 25.0, "tool_wear": 80
    }).get_json()
    pwf_low = next(x["score"] for x in r_pwf_low["per_cause"] if x["code"] == "PWF")
    assert pwf_low > 60

    # Boundary 3: Power > 9000 W -> PWF elevated
    r_pwf_high = c.post("/api/predict", json={
        "type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 2000, "torque": 45.0, "tool_wear": 80
    }).get_json()
    pwf_high = next(x["score"] for x in r_pwf_high["per_cause"] if x["code"] == "PWF")
    assert pwf_high > 60

    # Boundary 4: Tool wear >= 200 min -> TWF elevated (>50)
    r_twf = c.post("/api/predict", json={
        "type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 1540, "torque": 40.0, "tool_wear": 200
    }).get_json()
    twf_score = next(x["score"] for x in r_twf["per_cause"] if x["code"] == "TWF")
    assert twf_score > 50

    # 10% slider movement sensitivity near danger (each input changes risk by > 1 point)
    ranges = {f["key"]: f for f in c.get("/api/ranges").get_json()["fields"]}
    near_danger_points = {
        "air_temp": ({"type": "L", "air_temp": 301.4, "process_temp": 310.8, "rpm": 1350, "torque": 40.0, "tool_wear": 100}, 1),
        "process_temp": ({"type": "L", "air_temp": 301.5, "process_temp": 311.0, "rpm": 1350, "torque": 40.0, "tool_wear": 100}, -1),
        "rpm": ({"type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 2000, "torque": 42.0, "tool_wear": 80}, 1),
        "torque": ({"type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 1540, "torque": 51.0, "tool_wear": 80}, 1),
        "tool_wear": ({"type": "M", "air_temp": 300.0, "process_temp": 310.5, "rpm": 1540, "torque": 40.0, "tool_wear": 165}, 1),
    }
    for key, (pt, direction) in near_danger_points.items():
        span = ranges[key]["slider_max"] - ranges[key]["slider_min"]
        delta = 0.10 * span * direction
        r1 = c.post("/api/predict", json=pt).get_json()["risk_percent"]
        pt2 = dict(pt)
        pt2[key] = pt[key] + delta
        r2 = c.post("/api/predict", json=pt2).get_json()["risk_percent"]
        assert abs(r2 - r1) > 1, f"Expected >1 pt change for 10% move on {key}: {r1} -> {r2}"


def test_sweep_endpoint_and_unit_conversion(client):
    c, _ = client
    sw = c.get("/api/sweep?input=tool_wear&type=M&air_temp=300&process_temp=310.5&rpm=1540&torque=40&tool_wear=120")
    assert sw.status_code == 200
    sdata = sw.get_json()
    assert len(sdata["points"]) == 40
    assert sdata["points"][-1]["risk"] > sdata["points"][0]["risk"]

    # Unit conversion °C -> K
    r_c = c.post("/api/predict", json={"type": "M", "temp_unit": "C", "air_temp": 26.85, "process_temp": 36.85, "rpm": 1540, "torque": 39.5, "tool_wear": 60}).get_json()
    r_k = c.post("/api/predict", json={"type": "M", "temp_unit": "K", "air_temp": 300.0, "process_temp": 310.0, "rpm": 1540, "torque": 39.5, "tool_wear": 60}).get_json()
    assert r_c["risk_percent"] == r_k["risk_percent"]


def test_history_crud_batch_and_validation(client):
    c, _ = client
    assert c.post("/api/predict", json={"type": "M", "air_temp": 300, "process_temp": 310, "rpm": 9000, "torque": 40, "tool_wear": 50}).status_code == 400

    saved = c.post("/api/checks", json={
        "machine_name": "Drill #9", "type": "L",
        "air_temp": 300.5, "process_temp": 310.8, "rpm": 1290, "torque": 65.0, "tool_wear": 230,
    })
    assert saved.status_code == 201
    cid = saved.get_json()["id"]
    assert c.get("/api/checks?q=Drill").get_json()["total"] == 1
    assert c.get(f"/api/checks/{cid}").status_code == 200
    assert "Drill #9" in c.get("/api/checks/export.csv").get_data(as_text=True)

    tpl = c.get("/api/batch/template.csv").get_data(as_text=True)
    b_res = c.post("/api/batch", data={"file": (io.BytesIO(tpl.encode("utf-8")), "t.csv")}, content_type="multipart/form-data")
    assert b_res.status_code == 200
    assert b_res.get_json()["summary"]["total"] == 3

    assert c.delete("/api/checks").status_code == 200
    assert c.get("/api/checks").get_json()["total"] == 0
