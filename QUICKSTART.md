# Quick Start (Under 1 Minute)

Pick your device below and follow the 5 shortest steps.

## Option 1: Online (Any Phone, Tablet, or Computer — No Install)
1. Open your Render website link in any browser (Chrome, Safari, Edge).
2. Wait **30–60 seconds** on the very first load if the free server is waking up.
3. Optional: tap **Help → Install app** (or Safari **Share → Add to Home Screen** on iPhone).

## Option 2: Windows (10 / 11)
1. Install **Python 3.12** from python.org (tick **"Add Python to PATH"**).
2. Download and unzip this folder, or double-click **`start.bat`** for one-click start.
3. Or open Command Prompt inside the folder (`cmd` in the folder address bar):
4. Run: `python -m venv venv` then `venv\Scripts\activate` then `pip install -r requirements.txt`
5. Run: `python run.py` and open **`http://localhost:5000`**.

## Option 3: Mac (macOS)
1. Install **Python 3.12** (`brew install python@3.12` or python.org).
2. Open Terminal inside the project folder (or run `chmod +x start.sh && ./start.sh`).
3. Run: `python3 -m venv venv` then `source venv/bin/activate`
4. Run: `pip install -r requirements.txt`
5. Run: `PORT=5001 python3 run.py` and open **`http://localhost:5001`**. *(Port 5001 avoids Mac AirPlay Receiver on 5000.)*

## Option 4: Linux (Ubuntu / Fedora / Arch)
1. Install Python 3.12 + venv + pip (`sudo apt install python3 python3-venv python3-pip` on Ubuntu).
2. Open Terminal in the project folder (or run `chmod +x start.sh && ./start.sh`).
3. Run: `python3 -m venv venv && source venv/bin/activate`
4. Run: `pip install -r requirements.txt`
5. Run: `python3 run.py` and open **`http://localhost:5000`**.

## Option 5: Phone / Tablet on Same WiFi
1. On your computer, start the app with WiFi sharing: `python run.py --lan`
2. Scan the **QR code** shown in the terminal with your phone camera (or type the `http://...` link shown).
