# AI-Driven Predictive Maintenance for Industrial Equipment

A modular, multi-page, real-time **Predictive Maintenance and Machine Health Monitoring System** built with Python 3.12, scikit-learn, imbalanced-learn, XGBoost, SHAP, Flask (Blueprints), SQLite, and vanilla HTML/CSS/JavaScript with Chart.js.

---

## 1. Environment Setup (Windows, Python 3.12)

> **Note:** SHAP / numba often lack wheel support on Python 3.14. Use the Python 3.12 virtual environment `.venv`.

```powershell
# 1. Create and activate Python 3.12 virtual environment (via uv or python 3.12)
uv venv .venv --python 3.12
.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt
```

---

## 2. Dataset & ML Pipeline Run Order

Trained on the **UCI AI4I 2020 Predictive Maintenance Dataset** (`data/predictive_maintenance.csv`, 10,000 synthetic rows).

```powershell
# Step 1: Preprocess raw CSV -> data/cleaned_data.csv (9,973 rows)
.venv\Scripts\python.exe ml\preprocessing.py

# Step 2: Train 4 models (KNN, SVC, RFC, XGB) with F2 GridSearchCV + Calibration
.venv\Scripts\python.exe ml\train.py

# Step 3: Train & evaluate per-mode binary classifiers (TWF, HDF, PWF, OSF, RNF)
.venv\Scripts\python.exe ml\failure_modes.py

# Step 4 (Optional): Generate static EDA plots to frontend/assets/plots/
.venv\Scripts\python.exe ml\eda.py
```

### Important Preprocessing & Modeling Notes
- **Intentional Removal of 27 Contradictory Rows**: Raw AI4I 2020 contains 27 rows where `Machine failure = 1` with no failure flag set, or `Machine failure = 0` with a failure flag set. `ml/preprocessing.py` removes these 27 contradictory rows intentionally (`9,973` clean rows, `330` failures = `3.31%`).
- **Leak-Free Pipeline**: Stratified 80/20 train/test split happens **before** any scaling or SMOTE resampling. `StandardScaler` and `SMOTE(sampling_strategy=0.25)` sit strictly inside `imblearn.pipeline.Pipeline` during 5-fold CV (`random_state=42`). `Failure Type` and `Target` are never model inputs.
- **Model Selection & Calibration**: Best model is selected by **F2 score** (`RFC`, test F2 = `0.7977`, Recall = `0.8485`, ROC-AUC = `0.9854`), not accuracy alone. Because SMOTE inflates predicted probabilities, `CalibratedClassifierCV(method='sigmoid')` is applied (`models/calibrated_model.pkl`) to reduce Brier score (`0.0171 -> 0.0118`).
- **Product Quality Variants (`Type L/M/H`)**: In the UCI AI4I 2020 dataset, `Type` represents product quality variants, not physical machine categories.

---

## 3. Running the Web Application

```powershell
.venv\Scripts\python.exe backend\app.py
```

Open **`http://127.0.0.1:5000`** in your browser.

*(Note: `backend/app.py` runs with `use_reloader=False` so background simulator threads never start twice on Windows.)*

---

## 4. System Architecture

```text
+-------------------------------------------------------------------+
|                   Frontend (Plain HTML / CSS / JS)                |
|  Hash Router (#/overview, #/predict, #/live, #/machines,          |
|  #/analytics, #/alerts, #/history, #/models, #/settings)          |
+----------------------------------+--------------------------------+
                                   | REST JSON (Chart.js + Fetch)
                                   v
+-------------------------------------------------------------------+
|                Flask Application (Blueprints, app.py)             |
|  routes/{pages, predict, sensors, machines, analytics, alerts,    |
|          history, models, settings}.py                            |
+----------------------------------+--------------------------------+
                                   |
        +--------------------------+--------------------------+
        v                          v                          v
+----------------+      +--------------------+      +-------------------+
| SimulatorMgr   |      | PredictionService  |      | AnalyticsService  |
| (SIMULATED)    |----->| - data_quality.py  |      | AlertService      |
+----------------+      | - best_model.pkl   |      | (SQLite queries)  |
                        | - calibrated.pkl   |      +---------+---------+
+----------------+      | - mode_*.pkl       |                |
| External PLC / |----->| - explain.py (SHAP)|                |
| Sensor API     |      | - recommendations  |                |
+----------------+      +---------+----------+                |
                                  |                           |
                                  v                           v
                        +-------------------------------------------+
                        |   SQLite (data/maintenance.db, FK ON)     |
                        | machines, sensor_readings, predictions,   |
                        | alerts, model_metrics, maintenance_logs,  |
                        | model_versions, settings                  |
                        +-------------------------------------------+
```

---

## 5. REST API Reference & Curl Examples

### Manual Prediction
```bash
curl -X POST http://127.0.0.1:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"machine_id":"CNC-1","type":"L","temp_unit":"C","air_temperature":27.0,"process_temperature":37.0,"rotational_speed":1300,"torque":65.0,"tool_wear":220}'
```

### External Sensor / Future PLC / MQTT Gateway Ingestion
```bash
curl -X POST http://127.0.0.1:5000/api/sensor/readings \
  -H "Content-Type: application/json" \
  -d '{"machine_id":"MACHINE_001","type":"M","air_temperature":300.5,"process_temperature":310.8,"rotational_speed":1500,"torque":42.5,"tool_wear":120}'
```

### Simulator & Monitoring Endpoints
- `POST /api/simulator/start` | `/pause` | `/resume` | `/stop` | `/tick` | `/configure` | `/profile`
- `GET /api/simulator/status`
- `GET /api/machines`, `POST /api/machines`, `PUT /api/machines/<id>`, `GET /api/machines/<id>`, `GET /api/machines/compare?ids=M1,M2`
- `GET /api/analytics` (and `/api/overview`)
- `GET /api/alerts`, `POST /api/alerts/<id>/acknowledge`, `POST /api/alerts/<id>/resolve`
- `GET /api/history`, `GET /api/history/<id>`
- `GET /api/models/performance`, `GET /api/models/stats`
- `GET /api/settings`, `PUT /api/settings`

---

## 6. Limitations & Future Work

- **Synthetic Training Data**: Predictions are statistical probability estimates learned from synthetic AI4I 2020 cycles, not guaranteed breakdowns. Model retraining and validation on real plant data are required before industrial deployment.
- **No Time-to-Failure (RUL) Claims**: Static sensor snapshots cannot forecast exact remaining useful life.
- **Future Work**:
  - Sequence models (LSTM / GRU / Temporal CNNs) on multi-cycle time-series logs for Remaining Useful Life (RUL) forecasting.
  - Live MQTT broker / OPC-UA / PLC bridge pushing directly into `POST /api/sensor/readings`.
  - Transfer learning and recalibration against real shop-floor vibration and thermal telemetry.
