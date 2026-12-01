# Machine Health Check (AI-Driven Predictive Maintenance)

A simple, plain-language web tool that lets anyone check whether an industrial machine is **SAFE**, needs a **WATCH**, or is in **DANGER**—instantly as you move sliders or enter numbers.

---

## 1. What This App Does (In Plain Words)

- **Instant Check ("Check a Machine"):** Pick the machine quality grade (Light, Medium, or Heavy) and move sliders for temperature, spinning speed, work load, and tool usage. Within a fraction of a second, you see:
  - A clear traffic light: **SAFE** (< 30%), **WATCH** (30%–60%), or **DANGER** (> 60%).
  - Plain-English risk percentage (e.g., *"73% chance of trouble"*).
  - **What is likely wrong** (overheating, worn-out tool, power issue, or overload).
  - **What to do** (one clear action step per problem).
  - **Why this result** (the top 2–3 readings that pushed the risk up).
- **Save & Review ("History"):** Click **Save this check** when you want to keep a record. Search past checks, filter by Safe/Watch/Danger, click any row to re-open it, or download everything as a CSV spreadsheet.
- **Simple Guide ("Help"):** 5 quick steps, a plain-word glossary, and common questions.
- **Technical Tools ("Advanced" link in footer):** Model accuracy/precision/recall/F1/ROC/feature importance charts and a **CSV Batch Check** to score up to 500 machines in one upload.

> **Important Note:** Predictions are estimates learned from the synthetic **UCI AI4I 2020** sample dataset, not a guarantee of machine safety or future breakdown timing.

---

## 2. How to Run Locally (Windows, Python 3.12)

```powershell
# 1. Create and activate Python 3.12 virtual environment
uv venv .venv --python 3.12
.venv\Scripts\activate

# 2. Install pinned dependencies
pip install -r requirements.txt

# 3. Start the web server
.venv\Scripts\python.exe backend\app.py
```

Open **`http://127.0.0.1:5000`** in your browser.

To run the test suite:
```powershell
.venv\Scripts\pytest.exe tests\ -v
```

---

## 3. Deploying to Render

Use these settings in Render's **New Web Service** form:

| Setting | Value |
|---|---|
| **Language** | `Python 3` (`.python-version` pins `3.12.13`) |
| **Branch** | `main` |
| **Root Directory** | *(leave blank)* |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn backend.app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4` |
| **Health Check Path** | `/health` |

### Environment Variables
| Variable | Purpose | Default |
|---|---|---|
| `PYTHON_VERSION` | Ensures Python 3.12 on Render | `3.12.13` |
| `DATABASE_PATH` | Path to the SQLite database file | `data/maintenance.db` |
| `PORT` | Port injected automatically by Render | `5000` |

### Note on Render Storage (SQLite) & Uptime
- **Ephemeral Free-Tier Disk:** On Render's **$0 Free** plan, local disk resets whenever the service restarts or redeploys, so saved SQLite checks do not persist permanently across restarts. For persistent history, either attach a **Render Persistent Disk** on a paid plan (e.g., mount at `/var/data` and set `DATABASE_PATH=/var/data/maintenance.db`) or switch to a managed **PostgreSQL** database.
- **Auto-Wake on Visit:** On the Free plan, Render spins down after 15 minutes of inactivity and wakes up automatically (~30–50 seconds) whenever you open your website link. Render's **$7/month Starter** plan stays awake 24/7 with zero spin-down.

---

## 4. Project Structure

```text
├── backend/
│   ├── app.py                  # Flask app factory, rate limiter, JSON error handlers
│   ├── config.py               # Thresholds (30% / 60%), DB_PATH, plain-language translations
│   ├── db.py                   # SQLite connection & safe schema migration to `checks`
│   ├── schema.sql              # `checks` table schema
│   ├── routes/
│   │   ├── pages.py            # `/` and `/health`
│   │   ├── predict.py          # `/api/ranges`, `/api/predict`, `/api/batch`, `/api/batch/template.csv`
│   │   ├── checks.py           # `/api/checks` CRUD + `/api/checks/export.csv`
│   │   └── model_info.py       # `/api/model-info` (for Advanced page)
│   └── services/
│       ├── predictor.py        # Startup model loading, validation, °C->K, plain-language output
│       └── explain.py          # SHAP TreeExplainer -> plain-language top factors
├── frontend/
│   ├── index.html              # 3-tab header + footer Advanced link
│   ├── css/style.css           # Accessible >=16px UI, dark mode, mobile-first layout
│   └── js/
│       ├── app.js              # Hash router & localStorage dark-mode toggle
│       ├── api.js              # Fetch client & plain status badges
│       └── pages/{check,history,help,advanced}.js
├── ml/                         # Original model training, evaluation, calibration, failure-mode scripts
├── models/                     # Saved trained pipelines, training_stats.json, metrics.json
├── data/                       # AI4I 2020 raw/cleaned CSVs and SQLite DB
├── tests/test_app.py           # Pytest suite
├── requirements.txt            # Pinned Python dependencies
└── .python-version             # 3.12.13
```
