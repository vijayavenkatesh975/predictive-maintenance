# Machine Health Check (AI-Driven Predictive Maintenance)

A fast, plain-language **Predictive Maintenance & Machine Health Monitoring** web application built with **Flask, SQLite, scikit-learn / XGBoost, SHAP, and vanilla JavaScript/SVG (plus PWA support)**. Designed so anyone—even with zero technical background—can check whether an industrial machine is **SAFE (`0–25%`)**, needs a **WATCH (`26–60%`)**, or is in **DANGER (`61–100%`)** immediately as sliders move or numbers change.

> **Important Note:** All predictions are estimates based on the synthetic **UCI AI4I 2020** sample dataset (`data/predictive_maintenance.csv`), not a guarantee of machine safety or future breakdown timing.

---

## Table of Contents
1. [About the Website & Pages](#1-about-the-website--pages)
2. [How Predictions Work (Hybrid Risk Engine + ML)](#2-how-predictions-work-hybrid-risk-engine--ml)
3. [Machine Inputs & Dataset Cleaning](#3-machine-inputs--dataset-cleaning)
4. [API Endpoints & Project Structure](#4-api-endpoints--project-structure)
5. [Three Ways to Use the App](#5-three-ways-to-use-the-app)
6. [How to Run (Step-by-Step Copy-Paste Guides)](#6-how-to-run-step-by-step-copy-paste-guides)
7. [Troubleshooting Table](#7-troubleshooting-table)
8. [Deploying to Render & Environment Variables](#8-deploying-to-render--environment-variables)

---

## 1. About the Website & Pages

The website has **3 main everyday tabs** in the top navigation bar plus **1 hidden technical page** in the footer, alongside a **Dark Mode** toggle and installable **PWA** support:

### 1. Check a Machine (`#/check` — Home Page)
- **Quick Examples & Reset:** One-click test presets (**Healthy machine**, **Overheating machine**, **Worn-out tool**) and **Reset** so first-time visitors can explore immediately.
- **Friendly Controls with Health Zones:** Select machine quality grade (**Light (L)**, **Medium (M)**, **Heavy (H)**), switch temperature units live between **Kelvin (K)** and **Celsius (°C)**, and adjust 5 synchronized sliders / number boxes with color-coded green/yellow/red safety zones.
- **Instant Results (No Reloads):** Smooth debounced predictions combine optimistic client-side responsiveness with server-side ML + SHAP analysis:
  - **Traffic-Light Status & Speedometer Gauge:** Animated `0–100%` risk score classified into **SAFE** (`<= 25%`), **WATCH** (`26–60%`), or **DANGER** (`> 60%`) with 3-point hysteresis to avoid boundary flicker.
  - **What is likely wrong (5 Cause Meters):** Ranks specific failure risks—**Tool is worn out [TWF]**, **Machine is overheating [HDF]**, **Power problem [PWF]**, **Machine is overloaded [OSF]**, and **Random unexpected fault [RNF]**.
  - **Interactive 3-Part Machine SVG Diagram:** Tap or hover over **Cooling**, **Motor/Load**, or **Tool** to inspect part-level health and plain-English guidance.
  - **Fastest Ways to Lower Risk (What-If Cards):** Compares your current risk against concrete adjustments (for example, reducing tool wear or load).
  - **Risk Curve & Save to History:** Plots a 40-point `/api/sweep` curve across an input's range, lets you save named checks to SQLite History, and shows a sticky bottom status bar on mobile screens.

### 2. History (`#/history`)
- Browse past saved checks stored in SQLite (`data/maintenance.db`).
- Live **search** by machine name or main problem and filter by status (**All statuses**, **Safe only**, **Watch only**, **Danger only**).
- Re-open any saved check's full details, **Download as CSV** (`/api/checks/export.csv`), or **Clear history**.

### 3. Help (`#/help`)
- **5-Step Guide & Word Guide:** Plain-language explanations of every input and failure mode, plus a **"Show technical names"** toggle to reveal original dataset sensor names (e.g., `Torque [Nm]`) across the UI.
- **Use on Any Device:** Auto-detects **Phone**, **Tablet**, **Windows**, **Mac**, or **Linux** and displays copyable terminal commands, **Install app (PWA)** steps, and a **"Test my device"** check.

### 4. Advanced (`#/advanced` — Footer Link)
- Technical view loaded on demand with **Chart.js** visualizations: model benchmark metrics, calibration summary, feature importance, dual labels, and **CSV Batch Check** (`/api/batch`) with a downloadable starter template (`/api/batch/template.csv`).

---

## 2. How Predictions Work (Hybrid Risk Engine + ML)

A raw classifier trained on imbalanced data (`~3.3%` failure rate) can stay overly flat between edge cases. To make the risk meter **smooth, monotonic, and physically meaningful** whenever any slider moves, `backend/services/predictor.py` and `backend/services/risk_engine.py` pair a **continuous physical rule engine** with a **calibrated machine learning model**:

- **Continuous Physical Cause Ramps (`risk_engine.py`):**
  - **Overheating (`HDF`):** Evaluates `temp_diff = process_temp - air_temp` (ramping as `temp_diff` narrows below `10.5 K` toward `8.6 K` alongside low RPM near `1380 rpm`, or extreme working temperature).
  - **Power problem (`PWF`):** Computes mechanical power $P = \tau \cdot \omega = \text{torque} \times \text{rpm} \times \frac{2\pi}{60}$ and ramps risk outside the `3,500 W – 9,000 W` operating band.
  - **Overload (`OSF`):** Tracks `strain = tool_wear * torque` ramping from `70%` to `100%` of the grade threshold (`L = 11,000`, `M = 12,000`, `H = 13,000` min·Nm).
  - **Worn tool (`TWF`):** Smoothly ramps as tool wear increases from `150` to `240 min`.
- **Calibrated ML & SHAP Explanations:**
  - `ml/retrain_balanced.py` trains class-balanced models with 5-fold stratified CV (`XGB_BALANCED` + isotonic calibration in `models/calibrated_model.pkl`, achieving **Precision `0.8548`**, **Recall `0.8030`**, **F1 `0.8281`**, **F2 `0.8129`**, **ROC-AUC `0.9855`**, and **Brier score `0.0097`** on the `1,995`-row test split).
  - `backend/services/explain.py` uses `shap.TreeExplainer` to surface top contributing sensor readings in plain language.

---

## 3. Machine Inputs & Dataset Cleaning

| Web Input | Original Dataset Feature | Range / Values | Plain Meaning |
|---|---|---|---|
| `type` | `Type [L/M/H]` | `L`, `M`, `H` | Machine quality grade (Light / Medium / Heavy) |
| `air_temp` | `Air temperature [K]` | `K` or `°C` | Room temperature around the machine |
| `process_temp` | `Process temperature [K]` | `K` or `°C` | Machine's working temperature |
| `rpm` | `Rotational speed [rpm]` | `rpm` | How fast the spindle/machine is spinning |
| `torque` | `Torque [Nm]` | `Nm` | How hard the machine is working |
| `tool_wear` | `Tool wear [min]` | `min` | How long the cutting tool has been used |

- **Intentional Dataset Cleaning (`ml/preprocessing.py`):** Starts from the 10,000-row **UCI AI4I 2020** dataset (`data/predictive_maintenance.csv`), merges `TWF / HDF / PWF / OSF / RNF` into `Failure Type` and `Target`, drops identifiers (`UDI`, `Product ID`), and **intentionally removes 27 contradictory rows** (`Target=0` with a failure flag set, or `Target=1` with `No Failure`), resulting in **9,973 cleaned rows** (`7,978` train / `1,995` test in `data/cleaned_data.csv`). `Failure Type` and `Target` are never used as model inputs (zero target leakage).

---

## 4. API Endpoints & Project Structure

| Endpoint | Method | Purpose |
|---|---|---|
| `/` & `/health` | `GET` | Serves the single-page web UI and Render health check |
| `/api/labels` & `/api/ranges` | `GET` | Dual plain/technical labels, slider ranges, presets, and rule config |
| `/api/predict` | `POST` | Instant hybrid prediction, cause meters, part states, What-Ifs, SHAP factors |
| `/api/sweep` | `GET` | Generates a 40-point risk curve across one input slider |
| `/api/checks` & `/api/checks/<id>` | `GET`, `POST`, `DELETE` | Save, search, filter, inspect, or clear check history in SQLite |
| `/api/checks/export.csv` | `GET` | Downloads saved check history as CSV |
| `/api/batch` & `/api/batch/template.csv` | `POST`, `GET` | Batch predicts uploaded UTF-8 CSV files (up to 2 MB) |
| `/api/model-info` | `GET` | Returns model benchmarks, calibration report, feature importance, training stats |

```text
predictive-maintenance/
├── backend/                # Flask app factory, SQLite DB, routes & hybrid risk/SHAP services
├── frontend/               # Responsive HTML/CSS/JS SPA, SVG visuals, PWA manifest & service worker
├── ml/                     # Preprocessing, EDA plots, training, failure-mode models & balanced calibration
├── models/                 # Trained models (.pkl), training stats, feature importance & metrics.json
├── data/                   # Raw UCI AI4I 2020 CSV and cleaned_data.csv (SQLite created at runtime)
├── tests/                  # Pytest suite covering presets, monotonic sweeps, boundaries & history CRUD
├── run.py                  # Cross-platform Waitress server launcher (supports --lan + terminal QR code)
├── check_setup.py          # Pre-flight environment, package, model & DB verification script
├── start.bat / start.sh    # One-click local launchers for Windows and macOS/Linux
└── Dockerfile / docker-compose.yml
```

---

## 5. Three Ways to Use the App

### A. Use Online (Easiest — No Installation)
- Open your Render website link (`https://<your-service-name>.onrender.com`) in any browser on any phone, tablet, or computer.
- **Free Tier Wake-Up:** Render's free plan puts the app to sleep after 15 minutes with no visitors. When you open the link, the first load can take **30 to 60 seconds** while the server wakes up (the page shows *"Warming up, one moment..."*).
- **Install as an App (PWA):** You can save this website to your phone or computer home screen just like a regular app:
  - **iPhone / iPad (Safari):** Tap **Share** (square with upward arrow) → **Add to Home Screen**.
  - **Android (Chrome):** Tap the **3-dot menu** → **Install app** (or *Add to Home screen*).
  - **Windows / Mac (Chrome or Edge):** Click the **Install icon** on the right side of the address bar, or open the **Help** tab and click **Install app**.

### B. Run on Your Own Computer (Windows, macOS, Linux)
Run everything locally at `http://localhost:5000`—fast, private, and works offline. You can double-click `start.bat` (Windows) or run `./start.sh` (Mac/Linux), or follow the step-by-step instructions below.

### C. Use on a Phone or Tablet
1. **Online:** Open the Render link in your phone's browser.
2. **Over Your Home/Office WiFi:** Start the app on your computer with `python run.py --lan` and scan the **QR code** printed in the terminal with your phone camera!

---

## 6. How to Run (Step-by-Step Copy-Paste Guides)

> **Python Version Note:** Our pinned ML libraries (`numpy==2.5.5`, `xgboost==3.4.1`, `shap==0.54.1`) require **Python 3.12** (`.python-version` is `3.12.13`). Using Python 3.12 avoids missing wheel build errors.

### One-Click Start Scripts (Fastest Local Way)
- **Windows:** Double-click **`start.bat`** inside the project folder. It creates the virtual environment if missing, installs libraries, opens `http://localhost:5000` in your browser, and starts the server. Safe to run again anytime.
- **macOS / Linux:** Run once to make executable, then run anytime:
  ```bash
  chmod +x start.sh
  ./start.sh
  ```

---

### Windows (10 / 11) — Tested Here
1. **Install Python 3.12** from [python.org/downloads](https://www.python.org/downloads/).  
   **IMPORTANT:** Check the box **"Add Python to PATH"** at the bottom of the installer before clicking Install.
2. **Download the project:** Click **Code → Download ZIP** on GitHub and unzip it (or `git clone https://github.com/vijayavenkatesh975/predictive-maintenance.git`).
3. **Open a terminal in the project folder:** Open the unzipped folder in File Explorer, click the top address bar, type `cmd`, and press **Enter**.
4. **Create a virtual environment (tool box for libraries):**
   ```cmd
   python -m venv venv
   ```
   *What you should see:* A new `venv` folder appears (no errors).
5. **Turn on (activate) the virtual environment:**
   - In **Command Prompt (`cmd`)**:
     ```cmd
     venv\Scripts\activate
     ```
   - In **PowerShell**:
     ```powershell
     venv\Scripts\Activate.ps1
     ```
   *What you should see:* `(venv)` appears at the start of your command line.  
   *If PowerShell says "running scripts is disabled":* Run this once and repeat:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```
   *If Windows says `'python' is not recognized`:* Close the window, reinstall Python making sure **"Add Python to PATH"** is ticked (or try `py -3.12 -m venv venv`), and open a new window.
6. **Install required libraries:**
   ```cmd
   pip install -r requirements.txt
   ```
   *What you should see:* Downloads complete and end with `Successfully installed ...`.
7. **(Optional) Verify your setup:**
   ```cmd
   python check_setup.py
   ```
   *What you should see:* Five `[PASS]` lines ending with `Summary: ALL CHECKS PASSED`.
8. **Start the app (uses Waitress):**
   ```cmd
   python run.py
   ```
   *What you should see:* `Open on this computer : http://localhost:5000`.
9. Open **`http://localhost:5000`** in Chrome or Edge.

---

### macOS *(commands not executed on macOS in this Windows environment)*
1. **Install Python 3.12** from [python.org](https://www.python.org/downloads/) or via Homebrew:
   ```bash
   brew install python@3.12
   ```
   *(Apple Silicon M1/M2/M3 note: if a package build fails, install Apple command-line tools first with `xcode-select --install`.)*
2. **Open Terminal** and move into the project folder:
   ```bash
   cd ~/Downloads/predictive-maintenance
   ```
3. **Create a virtual environment:**
   ```bash
   python3 -m venv venv
   ```
4. **Activate it:**
   ```bash
   source venv/bin/activate
   ```
   *What you should see:* `(venv)` at the beginning of your Terminal prompt.
5. **Install required libraries:**
   ```bash
   pip install -r requirements.txt
   ```
6. **Start the app:** *(macOS AirPlay Receiver often reserves port 5000, so port 5001 is safest)*
   ```bash
   PORT=5001 python3 run.py
   ```
7. Open **`http://localhost:5001`** in Safari or Chrome.

---

### Linux (Ubuntu/Debian, Fedora, Arch) *(commands not executed on Linux in this Windows environment)*
1. **Install Python + venv + pip** for your distribution:
   - **Ubuntu / Debian:**
     ```bash
     sudo apt update && sudo apt install -y python3 python3-venv python3-pip
     ```
   - **Fedora:**
     ```bash
     sudo dnf install -y python3 python3-pip
     ```
   - **Arch Linux:**
     ```bash
     sudo pacman -S python python-pip
     ```
2. **Create and activate the virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. **Install libraries and start:**
   ```bash
   pip install -r requirements.txt
   python3 run.py
   ```
4. Open **`http://localhost:5000`** in your browser.

---

### Docker (Optional — One Command on Any OS) *(not executed in this environment)*
```bash
docker compose up
```
Then open **`http://localhost:5000`**. Uses a compact `python:3.12-slim` image with a persistent volume for SQLite history.

---

### Run on a Phone or Tablet (Same WiFi as Your Computer)
1. Make sure your computer and phone are connected to the **same WiFi network** (disable any VPN on both).
2. Start the server in LAN/WiFi mode (`0.0.0.0`):
   ```bash
   python run.py --lan
   ```
3. Your terminal will automatically print:
   - `Open on your phone : http://<your-computer-ip>:5000`
   - A **scannable QR code** right inside the terminal!
4. Point your phone camera at the QR code (or type that IP address manually).
   - How to find your computer's IP manually if needed:
     - **Windows:** `ipconfig` (look for `IPv4 Address`)
     - **Mac:** `ipconfig getifaddr en0`
     - **Linux:** `hostname -I`
   - **Firewall Prompt:** On the first run, Windows Defender Firewall or macOS may ask *"Allow Python to accept incoming network connections?"* — click **Allow**.

---

## 7. Troubleshooting Table

| Problem | What to Do |
|---|---|
| **`python is not recognized` / `python3: command not found`** | Install Python 3.12 from python.org. On Windows, tick **"Add Python to PATH"** and open a brand-new Command Prompt window. |
| **`pip install` fails** | Upgrade pip first: `python -m pip install --upgrade pip`. On Mac (especially M1/M2/M3), run `xcode-select --install` first. Use Python 3.12. |
| **Port 5000 already in use** | Set another port with `PORT`: on Windows `set PORT=5001` then `python run.py`; on Mac/Linux `PORT=5001 python3 run.py` (macOS AirPlay Receiver uses port 5000). |
| **Page doesn't load on phone** | Ensure phone and computer share the exact same WiFi, turn off VPN, allow Python through your firewall, and make sure you ran `python run.py --lan` (not plain `127.0.0.1`). |
| **First load is slow on Render** | Render's free tier sleeps after 15 minutes of inactivity. Wait **30–60 seconds** on the first load for it to wake up. |
| **Model file error / version mismatch** | Make sure the `models/` folder is present and reinstall exact pinned versions: `pip install -r requirements.txt`. |
| **Blank page / old version showing** | Hard refresh: **`Ctrl + Shift + R`** (Windows/Linux) or **`Cmd + Shift + R`** (Mac). If needed, open DevTools → Application → Service Workers → Unregister. |
| **Database locked / data lost on Render** | Render's free tier uses temporary (ephemeral) storage that resets on restarts/redeploys. Click **Download as CSV** on the History page to keep checks, or attach a Render Persistent Disk (`DATABASE_PATH=/var/data/maintenance.db`) on a paid plan. |

---

## 8. Deploying to Render & Environment Variables

| Setting | Value |
|---|---|
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn backend.app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4` |
| **Health Check Path** | `/health` |
| **Environment Variables** | `PYTHON_VERSION=3.12.13` (and optional `DATABASE_PATH=/var/data/maintenance.db`) |

For full system testing, run:
```bash
python check_setup.py
pytest tests/ -v
```
