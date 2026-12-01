@echo off
setlocal
cd /d "%~dp0"

echo ==================================================
echo   Machine Health Check - One-Click Windows Starter
echo ==================================================

REM Find existing virtual environment (.venv or venv)
set "PY_EXE="
if exist ".venv\Scripts\python.exe" set "PY_EXE=.venv\Scripts\python.exe"
if not defined PY_EXE if exist "venv\Scripts\python.exe" set "PY_EXE=venv\Scripts\python.exe"

if not defined PY_EXE (
    echo Creating a new Python virtual environment in venv\ ...
    where py >nul 2>nul
    if %errorlevel%==0 (
        py -3.12 -m venv venv 2>nul || py -m venv venv
    ) else (
        python -m venv venv
    )
    if exist "venv\Scripts\python.exe" (
        set "PY_EXE=venv\Scripts\python.exe"
    ) else (
        echo.
        echo [ERROR] Python was not found on your computer.
        echo Please install Python 3.12 from https://www.python.org/downloads/
        echo IMPORTANT: Tick the box "Add Python to PATH" during installation.
        pause
        exit /b 1
    )
)

REM Check if waitress & qrcode are installed; install requirements if missing
"%PY_EXE%" -c "import waitress, qrcode, flask, shap" >nul 2>nul
if %errorlevel% neq 0 (
    echo Installing required Python packages (first time takes a few minutes)...
    "%PY_EXE%" -m pip install --upgrade pip
    "%PY_EXE%" -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] Package installation failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

echo.
echo Opening http://localhost:5000 in your browser shortly...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:5000"

"%PY_EXE%" run.py %*
pause
