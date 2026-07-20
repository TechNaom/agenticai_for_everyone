from fastapi.testclient import TestClient

from src.api.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_redirects_to_dashboard():
    response = client.get("/", follow_redirects=False)

    assert response.status_code in (307, 308)
    assert response.headers["location"] == "/dashboard"


def test_dashboard_is_served():
    response = client.get("/dashboard/")

    assert response.status_code == 200
    assert "LangGraph Agent Orchestration" in response.text


def test_peer_review_endpoint_returns_report():
    response = client.post(
        "/peer-review",
        json={
            "query": "Compare JPM, BAC, WFC for Q1 2026",
            "banks": ["JPM", "BAC", "WFC"],
            "fiscal_year": 2026,
            "period": "Q1",
            "period_type": "quarterly",
            "metrics": ["net_income"],
        },
    )

    body = response.json()

    assert response.status_code == 200
    assert body["findings"]
    assert body["step_logs"]
    assert body["node_trace"] == [
        "planner",
        "metric_analyst",
        "peer_comparison",
        "critic",
        "report_writer",
    ]
    assert "Sources:" in body["final_report"]


def test_peer_review_endpoint_supports_prompt_path():
    response = client.post(
        "/peer-review",
        json={
            "query": "Compare JPM and BAC with prompts",
            "orchestration_mode": "prompt",
            "banks": ["JPM", "BAC"],
            "fiscal_year": 2026,
            "period": "H1",
            "period_type": "half_yearly",
            "metrics": ["net_income", "total_assets", "total_deposits"],
        },
    )

    body = response.json()

    assert response.status_code == 200
    assert body["prompt_trace"]
    assert body["step_logs"]
    assert body["research_plan"]["orchestration_mode"] == "prompt"
    assert not body["validation_warnings"]
