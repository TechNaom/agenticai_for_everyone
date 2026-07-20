#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -d ".venv-linux" ]; then
  python3 -m venv .venv-linux
fi

source .venv-linux/bin/activate
python -m pip install --upgrade pip
python -m pip install \
  pytest==8.3.3 \
  fastapi==0.115.4 \
  httpx==0.27.2 \
  pydantic==2.8.2 \
  pydantic-settings==2.4.0 \
  langgraph==0.2.50 \
  uvicorn==0.32.0

python -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000
