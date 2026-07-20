Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Test-Path ".venv-test\Scripts\python.exe")) {
    python -m venv .venv-test
}

.\.venv-test\Scripts\python -m pip install --upgrade pip
.\.venv-test\Scripts\python -m pip install `
    pytest==8.3.3 `
    fastapi==0.115.4 `
    httpx==0.27.2 `
    pydantic==2.8.2 `
    pydantic-settings==2.4.0 `
    langgraph==0.2.50 `
    uvicorn==0.32.0

.\.venv-test\Scripts\python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
