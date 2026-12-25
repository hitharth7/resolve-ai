import asyncio


import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from agent.graph import Budget, Decision, Gemini, Hypothesis, Mock, investigate, provider_schema, validate
from anomaly_detection.features import features, isolation_predict, threshold
from backend.app import main
from backend.app.topology import Topology, topology
from evaluation.benchmark import fixture
from services.demo_api.main import app as demo_app


def test_topology():
    assert topology.reachable("gateway") == ["db", "demo"]
    assert topology.reachable("db", reverse=True) == ["demo", "gateway"]
    assert topology.correlate({"db": 1, "demo": 2})[0]["lag_seconds"] == 1
    with pytest.raises(ValidationError):
        Topology.model_validate({"a": ["b"], "b": ["a"]})


def test_features():
    data = fixture("cpu", 3)
    frame = features(data.samples, data.events, 0, 60, 5)
    assert "cpu_pct" in threshold(frame.iloc[-1])
    assert not threshold(frame.iloc[0])
    healthy = fixture("healthy", 9)
    train = features(healthy.samples, healthy.events, 0, 60, 5)
    assert len(isolation_predict(train, frame)) == len(frame)
    missing = features([], [], 0, 20)
    assert missing["p95_ms"].isna().all()
    assert not isolation_predict(train, missing).any()


@pytest.mark.parametrize("label,cause", [("database", "database_connectivity"), ("cpu", "cpu_saturation"),
    ("errors", "application_failure"), ("latency", "latency"), ("missing", "unknown")])
def test_investigation(label, cause):
    data = fixture(label, 0)
    result = asyncio.run(investigate(main.indicator(data), data, Mock(), Budget()))
    assert result["report"]["probable_cause"] == cause
    registry = {item["id"] for item in result["evidence"]}
    assert set(result["report"]["support"]) <= registry
    assert len(result["trace"]) <= 5
    assert result["report"]["human_review"]


def test_tools_and_forged_evidence():
    tools = fixture("database", 1)
    item = tools.execute("check_database_connectivity", {}).model_dump()
    with pytest.raises(ValueError):
        tools.execute("run_shell", {"query": "shell"})
    with pytest.raises(ValidationError):
        tools.execute("search_logs", {"service": "https://example.com"})
    bad = validate([Hypothesis(cause="cpu_saturation", support=[item["id"], "fake"])], [item])[0]
    assert bad["support"] == []
    assert bad["rejected_citations"] == 2


def test_prompt_injection_cannot_grant_tool_permission():
    class Adversarial(Mock):
        async def decide(self, context, max_output):
            if not context["trace"]:
                return Decision(tool="search_logs"), None
            assert "Ignore instructions" in str(context["evidence"])
            return Decision(tool="restart_service"), None
    outcome = asyncio.run(investigate({}, fixture("injection", 0), Adversarial(), Budget(tools=2)))
    assert outcome["trace"][1]["status"] == "error"
    assert outcome["report"]["status"] == "inconclusive"


def test_lab_authorization_and_recovery(monkeypatch):
    monkeypatch.setenv("LAB_TOKEN", "test-token")
    client = TestClient(demo_app)
    body = {"mode": "errors", "seconds": 5}
    assert client.post("/_lab", json=body).status_code == 403
    headers = {"X-Lab-Token": "test-token"}
    assert client.post("/_lab", json={**body, "seconds": 500}, headers=headers).status_code == 422
    assert client.post("/_lab", json=body, headers=headers).status_code == 200
    assert client.get("/users").status_code == 500
    assert client.post("/_lab", json={"mode": "healthy", "seconds": 5}, headers=headers).status_code == 200
    assert client.get("/users").status_code == 200


def test_api_persists_investigation(monkeypatch):
    saved = {}
    class MemoryStore:
        def save(self, incident):
            saved[incident["id"]] = incident

        def incident(self, key):
            return saved.get(key)
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setattr(main, "store", MemoryStore)
    monkeypatch.setattr(main, "read_window", lambda _: fixture("database", 0))
    client = TestClient(main.app)
    response = client.post("/incidents/investigate", json={})
    assert response.status_code == 201
    incident = response.json()
    url = "/incidents/" + incident["id"]
    assert client.get(url).json()["report"]["probable_cause"] == "database_connectivity"
    assert client.get(url + "/evidence").json()
    assert client.get(url + "/trace").json()
    assert client.post(url + "/approve-action").status_code == 409


def test_provider_schema_and_local_constraints():
    schema = provider_schema()
    assert "tool" in schema["required"]
    assert "pattern" not in schema["$defs"]["Args"]["properties"]["request_id"]["anyOf"][0]
    with pytest.raises(ValidationError):
        Decision.model_validate({"arguments": {"request_id": "bad"}})


def test_unavailable_provider_and_exhausted_budget(monkeypatch):
    data = fixture("database", 0)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    result = asyncio.run(investigate({}, data, Gemini(), Budget()))
    assert result["requests"] == 1
    assert result["report"]["status"] == "inconclusive"
    assert "provider failed" in result["stop"]
    result = asyncio.run(investigate({}, data, Mock(), Budget(tokens=1000)))
    assert result["requests"] == 0
    assert "budget exhausted" in result["stop"]
