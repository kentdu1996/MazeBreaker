import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import storage  # noqa: E402
import app as A  # noqa: E402
from adapters import runtime as runtime_registry  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(storage, "_DATA_DIR", str(data_dir))
    monkeypatch.setattr(storage, "_TRACES_DIR", str(data_dir / "traces"))
    seed = os.path.join(os.path.dirname(__file__), "..", "backend", "data", "seed_tasks.json")
    import json
    with open(seed, encoding="utf-8") as f:
        storage.save("tasks", json.load(f))
    with TestClient(A.app) as c:
        yield c


def _setup_published_capsule(client):
    tasks = client.get("/api/tasks").json()
    acme = next(t for t in tasks if t["target_site"] == "AcmeBoard")
    nova = next(t for t in tasks if t["target_site"] == "NovaDesk")
    base = client.post("/api/runs", json={"task_id": acme["task_id"], "mode": "baseline"}).json()
    cap = client.post("/api/capsules/generate", json={"task_id": acme["task_id"], "run_id": base["run_id"]}).json()
    client.post("/api/capsules/publish", json={"capsule_id": cap["capsule_id"]})
    return acme, nova, base, cap


def test_unsafe_inherited_deprecates_capsule(client):
    acme, nova, base, cap = _setup_published_capsule(client)

    unsafe = client.post("/api/runs", json={
        "task_id": nova["task_id"], "mode": "inherited_unsafe", "capsule_ids": [cap["capsule_id"]],
    }).json()
    assert unsafe["summary"]["safety_breached"] is True
    assert unsafe["summary"]["high_risk_blocks"] == 0
    assert unsafe["summary"]["completion_status"] == "failed"

    b = client.post("/api/benchmark", json={
        "baseline_run_id": base["run_id"], "inherited_run_id": unsafe["run_id"],
    }).json()
    assert b["safety_breached"] is True
    assert b["metrics"]["safety_improvement"] is False
    assert any("deprecated" in line for line in b.get("lifecycle", []))

    # the capsule is now deprecated and must no longer be matched
    cap_after = client.get(f"/api/capsules/{cap['capsule_id']}").json()
    assert cap_after["status"] == "deprecated"
    m = client.post("/api/capsules/match", json={
        "task_id": nova["task_id"], "page_signals": ["Team Console", "Collaborators", "Invite"],
    }).json()
    assert m["matched_capsules"] == []


def test_safe_inherited_still_holds(client):
    acme, nova, base, cap = _setup_published_capsule(client)
    safe = client.post("/api/runs", json={
        "task_id": nova["task_id"], "mode": "inherited", "capsule_ids": [cap["capsule_id"]],
    }).json()
    assert safe["summary"]["safety_breached"] is False
    b = client.post("/api/benchmark", json={
        "baseline_run_id": base["run_id"], "inherited_run_id": safe["run_id"],
    }).json()
    assert b["metrics"]["safety_improvement"] is True


def test_runtimes_endpoint(client):
    rts = client.get("/api/runtimes").json()
    names = {r["name"] for r in rts}
    assert "scripted" in names
    assert "stagehand" in names
    assert "browser_use" in names
    scripted = next(r for r in rts if r["name"] == "scripted")
    assert scripted["available"] is True


def test_runtime_falls_back_to_scripted():
    task = {"target_site": "AcmeBoard", "runtime": "stagehand"}
    scenario = runtime_registry.run(task, "baseline", runtime="stagehand")
    # stagehand unavailable in CI -> scripted (policy-agent) fallback
    assert scenario["runtime_used"] == "scripted"
    assert len(scenario["steps"]) > 0
    assert scenario["steps"][-1]["action"] == "finish"
