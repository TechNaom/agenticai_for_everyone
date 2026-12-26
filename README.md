<a href="https://github.com/TechNaom"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TechNaom/TechNaom/main/assets/brand/logo-dark.svg">
  <img src="https://raw.githubusercontent.com/TechNaom/TechNaom/main/assets/brand/logo-light.svg" alt="TechNaom AI R&amp;D Lab" height="44">
</picture></a>

# Agentic AI for Everyone

This repository contains open source agentic AI learning projects.

## Projects

- [bank_peer_review](bank_peer_review/) - LangGraph-based bank peer review platform with code and prompt orchestration paths, dashboard visuals, tests, and user guides.

## How to use this repo

1. Click **Code**, then **Download ZIP**, and extract it.
2. Install [Python](https://www.python.org/downloads/) 3.11 or newer. On Windows, tick **Add Python to PATH**.
3. **On Windows:** open the `bank_peer_review` folder and double click `RUN_BANK_PEER_REVIEW.bat`. It installs what it needs and opens the dashboard.
4. **On Mac or Linux:** open a terminal in the extracted folder and run:

```bash
cd bank_peer_review
python3 -m venv .venv
source .venv/bin/activate
pip install pytest==8.3.3 fastapi==0.115.4 httpx==0.27.2 pydantic==2.8.2 pydantic-settings==2.4.0 langgraph==0.2.50 uvicorn==0.32.0
python -m uvicorn src.api.main:app --port 8000
```

Then open <http://127.0.0.1:8000/dashboard>. Press Ctrl+C in the terminal to stop.

More help: the [user guide](bank_peer_review/docs/USER_GUIDE.md).

Looking for the full course? Go to [agentic-ai-for-everyone](https://github.com/TechNaom/agentic-ai-for-everyone).
