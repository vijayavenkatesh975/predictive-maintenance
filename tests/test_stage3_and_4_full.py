"""Stage 3 & 4 full system tests: all 9 pages, history, machine comparison, dynamic analytics, and no hard-coded scan."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import pytest
from app import create_app
from config import MODELS_DIR


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "full_system_test.db"
    app = create_app(db_path=db_file, models_dir=MODELS_DIR)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_all_page_assets_and_routes_load(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)

    # Health check endpoint for Render
    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.get_json()["status"] == "ok"

    # All sidebar navigation items (9 pages + Instructions & Guide)
    for route in ["overview", "predict", "live", "machines", "analytics", "alerts", "history", "models", "settings", "instructions"]:
        assert f'href="#/{route}"' in html
        js_res = client.get(f"/js/pages/{route}.js")
        assert js_res.status_code == 200, f"Page JS missing: js/pages/{route}.js"

    for core_asset in ["css/style.css", "js/app.js", "js/api.js", "js/ui.js", "js/charts-theme.js"]:
        assert client.get(f"/{core_asset}").status_code == 200


def test_history_storage_and_retrieval(client):
    p_res = client.post("/api/predict", json={
        "machine_id": "HIST-M1",
        "type": "L",
        "temp_unit": "K",
        "air_temperature": 301.2,
        "process_temperature": 310.5,
        "rotational_speed": 1310,
        "torque": 62.5,
        "tool_wear": 215,
    })
    assert p_res.status_code == 200
    pred_id = p_res.get_json()["prediction_id"]

    hist_list = client.get("/api/history?machine_id=HIST-M1").get_json()["history"]
    assert len(hist_list) == 1
    assert hist_list[0]["prediction_id"] == pred_id

    hist_detail = client.get(f"/api/history/{pred_id}")
    assert hist_detail.status_code == 200
    detail = hist_detail.get_json()
    assert detail["machine_id"] == "HIST-M1"
    assert len(detail["explanation"]["top_features"]) == 6
    assert "actions" in detail["recommendations"]


def test_machine_management_comparison_and_maintenance(client):
    # Create two machines
    assert client.post("/api/machines", json={"machine_id": "LINE-A", "name": "Line A Mill", "type": "L"}).status_code == 201
    assert client.post("/api/machines", json={"machine_id": "LINE-B", "name": "Line B Mill", "type": "H"}).status_code == 201

    # Edit LINE-A
    assert client.put("/api/machines/LINE-A", json={"location": "Building 2"}).status_code == 200

    # Post readings to both
    client.post("/api/sensor/readings", json={
        "machine_id": "LINE-A", "type": "L", "air_temperature": 300, "process_temperature": 310,
        "rotational_speed": 1300, "torque": 64, "tool_wear": 215,
    })
    client.post("/api/sensor/readings", json={
        "machine_id": "LINE-B", "type": "H", "air_temperature": 300, "process_temperature": 310,
        "rotational_speed": 1600, "torque": 38, "tool_wear": 45,
    })

    # Log maintenance
    assert client.post("/api/machines/LINE-A/maintenance", json={
        "action_taken": "Tool inspected", "performed_by": "Tech 1"
    }).status_code == 201

    # Compare both
    cmp_res = client.get("/api/machines/compare?ids=LINE-A,LINE-B")
    assert cmp_res.status_code == 200
    items = cmp_res.get_json()["comparison"]
    assert len(items) == 2
    assert items[0]["latest"]["calibrated_prob"] > items[1]["latest"]["calibrated_prob"]


def test_dynamic_analytics_updates_from_sqlite(client):
    before = client.get("/api/analytics").get_json()
    n_before = before["summary"]["total_predictions"]
    assert before["has_enough_data"] is False  # insufficient data message returned initially
    assert any("Insufficient historical data" in i["text"] for i in before["insights"])

    # Add 4 readings via simulator + sensor API
    client.post("/api/simulator/tick", json={})
    after = client.get("/api/analytics").get_json()
    assert after["summary"]["total_predictions"] == n_before + 6
    assert after["has_enough_data"] is True
    assert len(after["charts"]) == 10
    assert len(after["insights"]) >= 2


def test_no_hardcoded_dashboard_numbers_in_frontend():
    """Verify overview.js, analytics.js, and models.js read from API rather than hard-coding stats."""
    for fname in ["overview.js", "analytics.js", "models.js"]:
        text = (ROOT / "frontend" / "js" / "pages" / fname).read_text(encoding="utf-8")
        # Ensure no hard-coded accuracy/failure percentages like 98.2% or 3.31%
        assert not re.search(r"\b0\.9[0-9]{2,3}\b", text), f"Suspicious hard-coded metric in {fname}"
        assert "API." in text, f"{fname} must fetch dynamically from API"
