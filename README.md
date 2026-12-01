# AI-Driven Predictive Maintenance for Industrial Equipment

A complete, modular, real-time **Predictive Maintenance and Machine Health Monitoring System** built with **Python 3.12**, **scikit-learn**, **imbalanced-learn**, **XGBoost**, **SHAP**, **Flask (Blueprints)**, **SQLite**, and **plain HTML/CSS/JavaScript with Chart.js** (no React, no build step).

---

## 1. Problem Statement & Project Goal

### Problem Statement
Unexpected breakdowns in industrial machinery (CNC mills, lathes, rotary drives, cutting spindles) lead to costly unplanned downtime, secondary mechanical damage, scrapped workpieces, and safety risks. Traditional maintenance falls into two traps:
- **Reactive maintenance** waits for a breakdown to happen, maximizing repair cost and downtime.
- **Fixed-interval preventive maintenance** replaces components on a rigid calendar schedule regardless of actual mechanical load, thermal stress, or tool wear.

### Project Goal
The goal of this system is to **predict the probability of machine failure before breakdown occurs** using multi-sensor operational telemetry, and turn raw predictions into transparent, actionable shop-floor diagnostics:
1. Accept sensor readings from manual operator input, a configurable real-time fleet simulator, or an external PLC/IoT REST API.
2. Validate physical plausibility and run automated data quality & out-of-distribution checks against training statistics (without silently clipping values).
3. Run leak-free machine learning inference and **probability calibration** so probabilities reflect true failure priors rather than oversampled synthetic ratios.
4. Explain *why* a reading received its risk score using **per-prediction SHAP TreeExplainer** feature attributions.
5. Generate cautious, domain-grounded **maintenance recommendations** combining SHAP contributions with physical dataset rules.
6. Persist every reading, prediction, alert, and maintenance event in **SQLite** with foreign-key integrity.
7. Drive live monitoring views, machine-to-machine comparisons, de-duplicated alerts, and **10 dynamic SQLite-computed analytics charts**—with **zero hard-coded dashboard numbers**.

---

## 2. What This Project Does (End-to-End Workflow)

```text
USER / SIMULATOR / PLC API SUBMITS 6 SENSOR INPUTS
        |
        v
1. INPUT VALIDATION & UNIT CONVERSION (Celsius -> Kelvin if selected)
        |
        v
2. DATA QUALITY CHECK (vs. models/training_stats.json)
   -> Normal | Unusual (outside p1-p99) | Outside Training Distribution | Invalid
        |
        v
3. LEAK-FREE ML PIPELINE INFERENCE (StandardScaler -> RandomForest / Best F2 Model)
   -> Raw Score + Calibrated Failure Probability (CalibratedClassifierCV)
        |
        v
4. HEALTH CLASSIFICATION (Configurable thresholds in SQLite settings: 30% / 60%)
   -> HEALTHY | WARNING | CRITICAL
        |
        v
5. EXPLAINABLE AI (SHAP TreeExplainer signed contributions)
   + RELIABLE FAILURE MODE PROBABILITIES (HDF, PWF, OSF; TWF & RNF withheld)
        |
        v
6. MAINTENANCE RECOMMENDATIONS (SHAP drivers + AI4I heuristic documentation rules)
        |
        v
7. SQLITE PERSISTENCE (machines, sensor_readings, predictions, alerts w/ de-duplication)
        |
        v
8. LIVE DASHBOARDS, TELEMETRY TRENDS, MACHINE COMPARISON & 10 ANALYTICS CHARTS
```

---

## 3. Dataset & Preprocessing (UCI AI4I 2020)

Trained on the **UCI AI4I 2020 Predictive Maintenance Dataset** (`data/predictive_maintenance.csv`, 10,000 synthetic milling machine records):
- **Intentional Contradictory Row Removal (`ml/preprocessing.py`)**: The raw dataset contains **27 contradictory rows** (`Machine failure = 1` with all 5 failure flags `0`, or `Machine failure = 0` with a failure flag `1`). `ml/preprocessing.py` removes those 27 rows intentionally, producing `data/cleaned_data.csv` with **9,973 clean cycles** (`330` failures = **3.31%**).
- **Zero Target Leakage**: `Machine failure` (`Target`) and `Failure Type` (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`) are **never** used as model input features.
- **`Type` Clarification**: In AI4I 2020, `Type` (`L` / `M` / `H`) denotes **product quality variants** (Low 60%, Medium 30%, High 10%)—not machine hardware categories.

### All Inputs Explained
| Input | Type / Unit | Observed Training Range (Min–Max) | Meaning & Role |
|---|---|---|---|
| **Machine ID** | Text (metadata) | Any string (e.g., `CNC-7`) | Tracks per-machine history, alerts, and comparisons in SQLite (not passed to ML model). |
| **Type** | `L`, `M`, `H` | `0`, `1`, `2` | Product quality variant in AI4I 2020. Mapped consistently via `TYPE_MAP`. |
| **Air temperature** | Decimal (`K` or `°C`) | `295.3 – 304.5 K` | Ambient air temperature; `°C` inputs are converted to Kelvin (`+ 273.15`) prior to scoring. |
| **Process temperature** | Decimal (`K` or `°C`) | `305.7 – 313.8 K` | Internal operating temperature; low thermal gap (`Process - Air < 8.6 K`) at low speed drives heat dissipation risk. |
| **Rotational speed** | Number (`RPM`) | `1168 – 2886 RPM` | Spindle speed; coupled inversely with torque (`Power = Torque * Speed * 2π / 60`). |
| **Torque** | Decimal (`Nm`) | `3.8 – 76.6 Nm` | Shaft torque load; primary driver of power overload and overstrain failures. |
| **Tool wear** | Number (`Minutes`) | `0 – 253 min` | Cumulative cutting tool wear; failures escalate sharply above `200 min`. |

> **Out-of-Range Handling:** Observed dataset min–max ranges are **not** hard safety limits. Physically valid readings outside these ranges (e.g., `340 K` or `95 Nm`) are **accepted without clipping**, scored by the model, and flagged as `Outside Training Distribution` in a separate Data Quality banner.

---

## 4. Machine Learning Pipeline & Model Evaluation

1. **Train/Test Split First**: Stratified 80/20 split (`7,978` train / `1,995` test at `3.31%` failure rate) before any scaling, resampling, or tuning.
2. **Leak-Free Pipeline**: `imblearn.pipeline.Pipeline([("scale", StandardScaler()), ("smote", SMOTE(sampling_strategy=0.25)), ("clf", model)])` ensures scaling and SMOTE run strictly inside 5-fold cross-validation training folds.
3. **F2-Score Hyperparameter Tuning**: `GridSearchCV(cv=5)` optimizes **F2 score** ($\beta = 2$, weighting Recall twice as heavily as Precision so missed failures are penalized strongly), rather than accuracy alone.
4. **4 Models Evaluated**:
   - **KNN** (`ACC=0.9549`, `Recall=0.8030`, `F2=0.6726`, `ROC-AUC=0.9340`, `PR-AUC=0.5694`)
   - **SVC** (`ACC=0.9684`, `Recall=0.8030`, `F2=0.7221`, `ROC-AUC=0.9809`, `PR-AUC=0.7470`)
   - **Random Forest (RFC — Selected Best by F2)** (`ACC=0.9794`, `Precision=0.6437`, `Recall=0.8485`, `F1=0.7320`, `F2=0.7977`, `ROC-AUC=0.9854`, `PR-AUC=0.8381`)
   - **XGBoost (XGB)** (`ACC=0.9820`, `Precision=0.6974`, `Recall=0.8030`, `F1=0.7465`, `F2=0.7794`, `ROC-AUC=0.9828`, `PR-AUC=0.8604`)
5. **Probability Calibration**: SMOTE shifts training priors from ~3.3% to 20%, inflating raw probabilities. Wrapping the winning pipeline in `CalibratedClassifierCV(method='sigmoid')` reduces test Brier score from `0.0171` to `0.0118`.
6. **Per-Failure-Mode Classifiers (`ml/failure_modes.py`)**: Trains separate leak-free pipelines for `TWF`, `HDF`, `PWF`, `OSF`, and `RNF`. Only modes passing reliability thresholds (`test_support >= 10`, `Recall >= 0.50`, `PR-AUC >= 0.40`) display probabilities in the UI (`HDF`, `PWF`, `OSF`), while `TWF` (7 test positives, PR-AUC `0.043`) and `RNF` (0 positives after cleaning) are honestly withheld.

---

## 5. Guide to Outputs, Data Analysis Charts & Pages

### Prediction Outputs
- **Calibrated Failure Probability (%) vs. Raw Pipeline Score (%)**: Primary gauge uses the calibrated probability; raw score is displayed alongside with a calibration explanation note.
- **Health Status (`HEALTHY` / `WARNING` / `CRITICAL`)**: Determined by editable demonstration thresholds in Settings (`0–30%` Healthy, `30–60%` Warning, `>60%` Critical).
- **Data Quality Status (`Normal` / `Unusual` / `Outside Training Distribution` / `Invalid`)**: Evaluated independently from health status using `models/training_stats.json`.
- **SHAP Feature Contributions**: Signed TreeExplainer contributions showing which sensors pushed risk up (`+`) or pulled it down (`-`) with plain-language sentences.
- **Recommendations & Heuristics**: Cautious inspection/scheduling advice combining SHAP drivers with 4 AI4I dataset rules: Tool Wear $\ge 200\text{ min}$, Temp Gap $< 8.6\text{ K}$ & Speed $< 1380\text{ rpm}$, Power outside $3500\text{--}9000\text{ W}$, and Torque $\times$ Wear $> 11\text{k}/12\text{k}/13\text{k}$.

### Pages in the Web Application
1. **Overview (`#/overview`)**: Live SQLite KPI cards, machine health doughnut, machine-wise risk bars, computed insight sentences, and open alerts.
2. **Machine Prediction (`#/predict`)**: Manual 6-input diagnostic console with Machine ID, °C/K conversion, sample presets, gauge, sensor table, SHAP bars, and recommendations.
3. **Live Monitoring (`#/live` & `#/machine/<id>`)**: Real-time **SIMULATED DATA** stream (Start/Pause/Resume/Stop, target machine, 1–10s interval) + clickable machine detail view with 6 live SQLite time-series charts.
4. **Machine Management (`#/machines`)**: Register/edit machines and compare 2+ machines side-by-side.
5. **Analytics (`#/analytics`)**: 8 summary cards + **10 dynamic charts** (Health Distribution, Failure vs Non-Failure, Probability Distribution, Temperature Trends, Torque Trends, Speed Trends, Tool Wear Distribution, Machine-wise Risk, Daily Activity, Reliable Failure Modes) + computed insights.
6. **Alerts (`#/alerts`)**: Severity/status filters, duplicate prevention while open, and Acknowledge / Resolve actions.
7. **Prediction History (`#/history`)**: Filterable SQLite prediction log with ability to reopen any past prediction in the full diagnostic result view.
8. **Model Performance (`#/models`)**: Complete 4-model metrics table, confusion matrices, ROC & PR curves, feature importance, CV scores, calibration reliability curve, and failure-mode reliability table.
9. **Settings & About (`#/settings`)**: Editable Healthy/Warning thresholds, simulator defaults, API snippet, synthetic dataset disclosures, and limitations.
10. **Instructions & Guide (`#/instructions`)**: In-app documentation explaining every input, ML step, output, and chart.

---

## 6. Local Setup & Run Order (Windows, Python 3.12)

> **Note:** SHAP / numba often lack prebuilt wheels on Python 3.14. Use Python 3.12 (`.python-version` is pinned to `3.12.13`).

```powershell
# 1. Create and activate Python 3.12 virtual environment
uv venv .venv --python 3.12
.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run ML pipeline in order (optional if models/ already exists)
.venv\Scripts\python.exe ml\preprocessing.py
.venv\Scripts\python.exe ml\train.py
.venv\Scripts\python.exe ml\failure_modes.py
.venv\Scripts\python.exe ml\eda.py

# 4. Run Flask server
.venv\Scripts\python.exe backend\app.py
```
Open **`http://127.0.0.1:5000`**.

---

## 7. Deploying to Render

Use these exact settings in Render's **New Web Service** form for `https://github.com/vijayavenkatesh975/predictive-maintenance`:
- **Language**: `Python 3` (`.python-version` automatically pins `3.12.13`)
- **Branch**: `main`
- **Root Directory**: *(leave blank)*
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `gunicorn backend.app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4`
- **Health Check Path**: `/health`
- **Environment Variable (recommended)**: `PYTHON_VERSION` = `3.12.13`
- **24/7 Note**: Render's **$0 Free** plan spins down after 15 minutes of inactivity and uses ephemeral disk (SQLite resets on restart). For uninterrupted 24/7 uptime and persistent SQLite storage, select Render's **$7/month Starter** plan (or higher) with a Persistent Disk mounted at `/opt/render/project/src/data`.

---

## 8. REST API Reference & Curl Examples

- `GET /health` — Render health check (`{"status": "ok"}`)
- `POST /api/predict` — Score manual prediction:
  ```bash
  curl -X POST http://127.0.0.1:5000/api/predict \
    -H "Content-Type: application/json" \
    -d '{"machine_id":"CNC-1","type":"L","temp_unit":"C","air_temperature":27.0,"process_temperature":37.0,"rotational_speed":1300,"torque":65.0,"tool_wear":220}'
  ```
- `POST /api/sensor/readings` — External IoT / PLC / MQTT gateway ingestion:
  ```bash
  curl -X POST http://127.0.0.1:5000/api/sensor/readings \
    -H "Content-Type: application/json" \
    -d '{"machine_id":"MACHINE_001","type":"M","air_temperature":300.5,"process_temperature":310.8,"rotational_speed":1500,"torque":42.5,"tool_wear":120}'
  ```
- `POST /api/simulator/{start,pause,resume,stop,tick,configure,profile}` & `GET /api/simulator/status`
- `GET/POST/PUT /api/machines`, `GET /api/machines/<id>`, `GET /api/machines/compare?ids=M1,M2`
- `GET /api/analytics` (and `/api/overview`)
- `GET /api/alerts`, `POST /api/alerts/<id>/{acknowledge,resolve}`
- `GET /api/history`, `GET /api/history/<id>`
- `GET /api/models/performance`, `GET /api/models/stats`
- `GET/PUT /api/settings`

---

## 9. Limitations & Future Work

- **Synthetic Data**: AI4I 2020 is synthetic; model probabilities are estimates and must be retrained on real factory sensor telemetry before production use.
- **No Time-to-Failure (RUL) Claim**: Predictions evaluate instantaneous cycles, not remaining useful life.
- **Future Work**: Sequential LSTM/GRU models for RUL prediction, live MQTT/OPC-UA PLC connectors posting to `/api/sensor/readings`, and transfer learning on plant telemetry.
