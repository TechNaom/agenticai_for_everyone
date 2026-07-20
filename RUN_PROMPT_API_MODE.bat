@echo off
setlocal

cd /d "%~dp0"

echo ============================================================
echo Bank Peer Review - Prompt API Mode
echo Project: %CD%
echo ============================================================
echo.
echo This mode uses an OpenAI-compatible hosted API.
echo Examples:
echo   OpenAI base URL:     https://api.openai.com/v1
echo   Groq base URL:       https://api.groq.com/openai/v1
echo   OpenRouter base URL: https://openrouter.ai/api/v1
echo.

if not exist ".venv-test\Scripts\python.exe" (
    echo Creating local Python virtual environment: .venv-test
    python -m venv .venv-test
    if errorlevel 1 (
        echo.
        echo ERROR: Python was not found on PATH.
        pause
        exit /b 1
    )
)

set /p LLM_BASE_URL=Enter LLM base URL [https://api.groq.com/openai/v1]: 
if "%LLM_BASE_URL%"=="" set LLM_BASE_URL=https://api.groq.com/openai/v1

set /p LLM_MODEL=Enter model [llama-3.1-8b-instant]: 
if "%LLM_MODEL%"=="" set LLM_MODEL=llama-3.1-8b-instant

set /p LLM_API_KEY=Enter API key: 
if "%LLM_API_KEY%"=="" (
    echo.
    echo ERROR: API key is required for prompt API mode.
    pause
    exit /b 1
)

set LLM_PROVIDER=openai_compatible

echo.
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
echo Starting prompt API mode...
echo Dashboard: http://127.0.0.1:8000/dashboard
echo Choose "Prompt Path" in the dashboard to call the hosted model.
echo.
echo Keep this window open while using the dashboard.
echo Press CTRL+C to stop the server.
echo.

start "" "http://127.0.0.1:8000/dashboard"
".venv-test\Scripts\python.exe" -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000

echo.
echo Server stopped.
pause
