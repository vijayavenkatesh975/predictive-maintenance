# Machine Health Check (AI-Driven Predictive Maintenance)

A simple, plain-language web tool that lets anyone—even with zero technical background—check whether a machine is **SAFE**, needs a **WATCH**, or is in **DANGER**, right as you move sliders or enter numbers.

> **Important Note:** All predictions are estimates based on the synthetic **UCI AI4I 2020** sample dataset, not a guarantee of machine safety or future breakdown timing.

---

## 1. Three Ways to Use the App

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

## 2. How to Run (Step-by-Step Copy-Paste Guides)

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

## 3. Troubleshooting Table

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

## 4. Deploying to Render & Environment Variables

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
