"""Pre-flight environment checker: prints clear PASS / FAIL items with plain-language fixes."""
import importlib.metadata as meta
import os
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parent
REQUIRED_PACKAGES = [
    "pandas",
    "numpy",
    "scikit-learn",
    "imbalanced-learn",
    "xgboost",
    "shap",
    "Flask",
    "Flask-Limiter",
    "joblib",
    "waitress",
    "qrcode",
    "pytest",
]


def check_item(label: str, ok: bool, detail: str, fix: str = "") -> bool:
    tag = "[PASS]" if ok else "[FAIL]"
    print(f"{tag} {label}: {detail}")
    if not ok and fix:
        print(f"       Fix: {fix}")
    return ok


def main() -> int:
    print("=== Machine Health Check — System Verification ===\n")
    all_ok = True

    # 1. Python version
    v = sys.version_info
    py_ok = (v.major == 3 and v.minor == 12) or (v.major == 3 and v.minor >= 12)
    all_ok &= check_item(
        "Python version",
        py_ok,
        f"{v.major}.{v.minor}.{v.micro}",
        "Install Python 3.12 from python.org (tick 'Add Python to PATH') and recreate your virtual environment.",
    )

    # 2. Installed packages
    missing = []
    versions = []
    for pkg in REQUIRED_PACKAGES:
        try:
            ver = meta.version(pkg)
            versions.append(f"{pkg}=={ver}")
        except meta.PackageNotFoundError:
            missing.append(pkg)
    all_ok &= check_item(
        "Python packages",
        len(missing) == 0,
        f"{len(versions)}/{len(REQUIRED_PACKAGES)} installed" + (f" (missing: {', '.join(missing)})" if missing else ""),
        "Run: pip install -r requirements.txt",
    )

    # 3. Model files load cleanly
    sys.path.insert(0, str(ROOT / "backend"))
    model_ok = False
    model_detail = ""
    try:
        from services.predictor import PredictorService

        p = PredictorService(models_dir=ROOT / "models")
        res, code = p.predict({"type": "M", "air_temp": 300, "process_temp": 310, "rpm": 1540, "torque": 40, "tool_wear": 60})
        model_ok = code == 200 and "risk_percent" in res
        model_detail = f"Loaded OK (sample prediction: {res['risk_percent']}%)"
    except Exception as exc:
        model_detail = str(exc)
    all_ok &= check_item(
        "Trained ML models",
        model_ok,
        model_detail,
        "Make sure the models/ folder is present and run: pip install -r requirements.txt",
    )

    # 4. SQLite DB writable
    db_ok = False
    db_detail = ""
    try:
        from config import DB_PATH
        from db import get_connection, init_db

        init_db(DB_PATH)
        with get_connection(DB_PATH) as conn:
            conn.execute("SELECT COUNT(*) FROM checks").fetchone()
        db_ok = True
        db_detail = f"Writable ({DB_PATH})"
    except Exception as exc:
        db_detail = str(exc)
    all_ok &= check_item(
        "Database writable",
        db_ok,
        db_detail,
        "Check folder write permissions on data/ or set DATABASE_PATH to a writable folder.",
    )

    # 5. Port free
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")
    port_ok = False
    port_detail = ""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, port))
        port_ok = True
        port_detail = f"{host}:{port} is free"
    except OSError as exc:
        port_detail = f"{host}:{port} busy ({exc})"
    finally:
        s.close()
    all_ok &= check_item(
        "Server port",
        port_ok,
        port_detail,
        f"Close the other app using port {port}, or set a different port: set PORT=5001 (Windows) / export PORT=5001 (Mac/Linux).",
    )

    print("\nSummary:", "ALL CHECKS PASSED. You can run: python run.py" if all_ok else "SOME CHECKS FAILED. Follow the fixes above.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
