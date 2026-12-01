#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "=================================================="
echo "  Machine Health Check - One-Click Mac/Linux Start"
echo "=================================================="

PY_BIN=""
if [ -x ".venv/bin/python" ]; then
  PY_BIN=".venv/bin/python"
elif [ -x "venv/bin/python" ]; then
  PY_BIN="venv/bin/python"
else
  if command -v python3.12 >/dev/null 2>&1; then
    SYS_PY="python3.12"
  elif command -v python3 >/dev/null 2>&1; then
    SYS_PY="python3"
  else
    echo "[ERROR] python3 was not found. Please install Python 3.12 first."
    exit 1
  fi
  echo "Creating virtual environment in venv/ using $SYS_PY ..."
  "$SYS_PY" -m venv venv
  PY_BIN="venv/bin/python"
fi

if ! "$PY_BIN" -c "import waitress, qrcode, flask, shap" >/dev/null 2>&1; then
  echo "Installing required Python packages (first time takes a few minutes)..."
  "$PY_BIN" -m pip install --upgrade pip
  "$PY_BIN" -m pip install -r requirements.txt
fi

PORT_NUM="${PORT:-5000}"
URL="http://localhost:${PORT_NUM}"
echo "Opening ${URL} in your browser shortly..."
(
  sleep 2
  if command -v open >/dev/null 2>&1; then
    open "$URL" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 || true
  fi
) &

exec "$PY_BIN" run.py "$@"
