@echo off
setlocal

cd /d "%~dp0"

echo ============================================================
echo Bank Peer Review - Local Dashboard
echo Project: %CD%
echo ============================================================
echo.

if not exist ".venv-test\Scripts\python.exe" (
    echo Creating local Python virtual environment: .venv-test
    python -m venv .venv-test
    if errorlevel 1 (
        echo.
        echo ERROR: Python was not found on PATH.
        echo Install Python 3.11+ or create .venv-test manually, then rerun this file.
        pause
        exit /b 1
    )
)

echo Installing/updating lightweight runtime dependencies...
".venv-test\Scripts\python.exe" -m pip install --upgrade pip
".venv-test\Scripts\python.exe" -m pip install pytest==8.3.3 fastapi==0.115.4 httpx==0.27.2 pydantic==2.8.2 pydantic-settings==2.4.0 langgraph==0.2.50 uvicorn==0.32.0

if errorlevel 1 (
    echo.
    echo ERROR: Dependency installation failed.
    pause
    exit /b 1
)

echo.
echo Starting Bank Peer Review API and dashboard...
echo Dashboard: http://127.0.0.1:8000/dashboard
echo API docs:  http://127.0.0.1:8000/docs
echo.
echo Keep this window open while using the dashboard.
echo Press CTRL+C to stop the server.
echo.

start "" "http://127.0.0.1:8000/dashboard"
".venv-test\Scripts\python.exe" -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000

echo.
echo Server stopped.
pause
