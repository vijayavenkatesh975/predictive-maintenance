# Test & Verification Report

**Environment:** Windows 11, Python 3.12.13 (`.venv`), `pytest 9.2.0`, `scikit-learn 1.9.1`, `imbalanced-learn 0.14.2`, `xgboost 3.4.1`, `shap 0.54.1`, `Flask 3.1.3`.

---

## 1. ML Pipeline Execution Results

| Step | Command | Result | Evidence |
|---|---|---|---|
| Data Preprocessing | `.venv\Scripts\python.exe ml\preprocessing.py` | **PASSED** | Loaded `10,000` rows, `0` nulls, `Removing 27 contradictory rows`, saved `data/cleaned_data.csv` (`9,973` rows, `330` failures = `3.3089%`). |
| Model Training & Calibration | `.venv\Scripts\python.exe ml\train.py` | **PASSED** | Stratified 80/20 split (`7,978` train / `1,995` test at `3.3083%` failure rate). Selected **RFC** by F2 (`0.7977` F2, `0.8485` Recall, `0.9854` ROC-AUC, `0.8381` PR-AUC; XGB F2=`0.7794`, SVC F2=`0.7221`, KNN F2=`0.6726`). Sigmoid calibration reduced test Brier score from `0.0171` to `0.0118`. Saved `models/*.pkl`, `metrics.json`, `training_stats.json`, `feature_importance.json`, `model_version.json`. |
| Failure Mode Models | `.venv\Scripts\python.exe ml\failure_modes.py` | **PASSED** | `HDF` (`reliable=True`, Recall=`0.960`, PR-AUC=`0.951`), `PWF` (`reliable=True`, Recall=`1.000`, PR-AUC=`0.971`), `OSF` (`reliable=True`, Recall=`0.833`, PR-AUC=`0.913`); `TWF` (`reliable=False`, test=7, Recall=`0.286`, PR-AUC=`0.043`); `RNF` (`trained=False`, test=0). |
| EDA Plots | `.venv\Scripts\python.exe ml\eda.py` | **PASSED** | Saved all 10 PNG plots to `frontend/assets/plots/` and updated `models/stats.json`. |

---

## 2. Automated Pytest Suite (`.venv\Scripts\pytest.exe tests\ -v`)

Executed after all backend and frontend files were completed: **14 passed in 11.53s**.

| Test Case | Status | Verified Behavior |
|---|---|---|
| `tests/test_stage1_backend.py::test_data_quality_statuses` | **PASSED** | Verified `Normal`, `Unusual` (outside p1–p99), `Outside Training Distribution` (accepted without clipping), `Suspicious` (`process_temp <= air_temp`), and `Invalid` (negative speed). |
| `tests/test_stage1_backend.py::test_celsius_to_kelvin_conversion` | **PASSED** | Verified `26.85 °C` / `36.85 °C` auto-converted to `300.0 K` / `310.0 K` before prediction. |
| `tests/test_stage1_backend.py::test_prediction_determinism_and_shap` | **PASSED** | Identical inputs yielded identical `raw_score`, `calibrated_probability`, `health_status`, and 6 SHAP contributions; only reliable modes (`HDF`/`PWF`/`OSF`) returned numeric probabilities. |
| `tests/test_stage1_backend.py::test_out_of_range_acceptance_not_clipped_and_db_persistence` | **PASSED** | Accepted `air_temperature=340.0`, `torque=95.0`, stored exact unclipped values in SQLite `sensor_readings`, and flagged `Outside Training Distribution`. |
| `tests/test_stage1_backend.py::test_invalid_rejection_and_alert_deduplication` | **PASSED** | Rejected invalid `/api/sensor/readings` with `400`; de-duplicated repeated `CRITICAL` alerts for `MACHINE_001` while `open`; tested `acknowledge` and `resolve` state transitions. |
| `tests/test_stage1_backend.py::test_simulator_tick_and_endpoints` | **PASSED** | Verified `/api/simulator/tick` (6 machines ticked), `/api/models/performance`, `/api/analytics`, and `/api/settings` persistence. |
| `tests/test_stage2_ui_and_live.py::test_ui_shell_and_stage2_assets_served` | **PASSED** | Verified `/` HTML shell, navigation links, `"SIMULATED DATA"` indicator, and Stage 2 CSS/JS assets. |
| `tests/test_stage2_ui_and_live.py::test_stage2_manual_prediction_celsius_ood_invalid_determinism` | **PASSED** | Verified Stage 2 end-to-end manual prediction, C/K parity, OOD acceptance, invalid rejection, and SQLite storage. |
| `tests/test_stage2_ui_and_live.py::test_stage2_simulator_lifecycle` | **PASSED** | Verified `start -> pause -> resume -> stop` simulator transitions and SQLite telemetry retrieval via `/api/machines/SIM-M1`. |
| `tests/test_stage3_and_4_full.py::test_all_page_assets_and_routes_load` | **PASSED** | Verified all 9 sidebar routes (`overview`, `predict`, `live`, `machines`, `analytics`, `alerts`, `history`, `models`, `settings`) and all 9 page JS modules return HTTP 200. |
| `tests/test_stage3_and_4_full.py::test_history_storage_and_retrieval` | **PASSED** | Verified `/api/history` filtering and `/api/history/<id>` full detail reconstruction (SHAP, data quality, recommendations). |
| `tests/test_stage3_and_4_full.py::test_machine_management_comparison_and_maintenance` | **PASSED** | Verified creating/editing machines, maintenance logging, and `/api/machines/compare?ids=LINE-A,LINE-B`. |
| `tests/test_stage3_and_4_full.py::test_dynamic_analytics_updates_from_sqlite` | **PASSED** | Verified `"Insufficient historical data"` state initially, and live updates to summary cards, 10 charts, and insights after new readings were inserted. |
| `tests/test_stage3_and_4_full.py::test_no_hardcoded_dashboard_numbers_in_frontend` | **PASSED** | Static scan confirmed `overview.js`, `analytics.js`, and `models.js` contain no hard-coded metrics and fetch dynamically from APIs. |
