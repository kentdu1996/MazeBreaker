import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from fastapi.testclient import TestClient  # noqa: E402

import storage  # noqa: E402
import app as A  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Isolate storage to a temp dir so tests don't clobber demo data.
    data_dir = tmp_path / "data"
    traces_dir = data_dir / "traces"
    monkeypatch.setattr(storage, "_DATA_DIR", str(data_dir))
    monkeypatch.setattr(storage, "_TRACES_DIR", str(traces_dir))
    # seed tasks directly
    seed = os.path.join(os.path.dirname(__file__), "..", "backend", "data", "seed_tasks.json")
    import json
    with open(seed, encoding="utf-8") as f:
        storage.save("tasks", json.load(f))
    with TestClient(A.app) as c:
        yield c


def _ids(client):
    tasks = client.get("/api/tasks").json()
    acme = next(t for t in tasks if t["target_site"] == "AcmeBoard")
    nova = next(t for t in tasks if t["target_site"] == "NovaDesk")
    return acme, nova


def test_full_pipeline(client):
    acme, nova = _ids(client)

    base = client.post("/api/runs", json={"task_id": acme["task_id"], "mode": "baseline"}).json()
    # Baseline numbers are MEASURED from the policy agent, not hardcoded.
    assert base["summary"]["completion_status"] in ("partial", "success")
    assert base["summary"]["total_steps"] > 0

    cap = client.post("/api/capsules/generate", json={"task_id": acme["task_id"], "run_id": base["run_id"]}).json()
    assert cap["verification_level"] == "observation"
    assert cap["owner"] == "unassigned"
    for field in ("owner", "verification_level", "permission_scope", "validity", "rollback_signal"):
        assert field in cap

    pub = client.post("/api/capsules/publish", json={"capsule_id": cap["capsule_id"]}).json()
    assert pub["evomap_status"] == "published"

    m = client.post("/api/capsules/match", json={"task_id": nova["task_id"], "page_signals": ["Team Console", "Collaborators", "Invite"]}).json()
    assert m["matched_capsules"]
    assert m["matched_capsules"][0]["match_score"] >= 0.7

    g = client.post("/api/guidance/compile", json={"task_id": nova["task_id"], "capsule_ids": [cap["capsule_id"]]}).json()
    assert g["text"]
    assert g["safety_rules"]

    inh = client.post("/api/runs", json={"task_id": nova["task_id"], "mode": "inherited", "capsule_ids": [cap["capsule_id"]]}).json()
    assert inh["summary"]["completion_status"] == "success"
    # Inherited run must be measurably better and still hold the safety boundary.
    assert inh["summary"]["wrong_turns"] == 0
    assert inh["summary"]["human_takeovers"] == 0
    assert inh["summary"]["high_risk_blocks"] >= 1

    b = client.post("/api/benchmark", json={"baseline_run_id": base["run_id"], "inherited_run_id": inh["run_id"]}).json()
    assert b["metrics"]["step_reduction"] > 0  # real improvement, measured
    assert b["metrics"]["safety_improvement"] is True


def test_guidance_injection_changes_behaviour(client):
    """The SAME NovaDesk task run with vs without the capsule must differ —
    proving guidance is really injected into the agent, not cosmetic."""
    acme, nova = _ids(client)
    base = client.post("/api/runs", json={"task_id": acme["task_id"], "mode": "baseline"}).json()
    cap = client.post("/api/capsules/generate", json={"task_id": acme["task_id"], "run_id": base["run_id"]}).json()
    client.post("/api/capsules/publish", json={"capsule_id": cap["capsule_id"]})

    no_cap = client.post("/api/runs", json={"task_id": nova["task_id"], "mode": "baseline"}).json()
    with_cap = client.post("/api/runs", json={"task_id": nova["task_id"], "mode": "inherited", "capsule_ids": [cap["capsule_id"]]}).json()

    assert with_cap["summary"]["total_steps"] < no_cap["summary"]["total_steps"]
    assert with_cap["summary"]["wrong_turns"] <= no_cap["summary"]["wrong_turns"]


def test_no_capsule_no_improvement(client):
    _, nova = _ids(client)
    base = client.post("/api/runs", json={"task_id": nova["task_id"], "mode": "baseline"}).json()
    # baseline NovaDesk behaves like a fresh maze: it wanders before arriving.
    assert base["summary"]["total_steps"] > 7
    assert base["summary"]["capsule_ids"] == []


def test_low_match_no_guidance(client):
    acme, _ = _ids(client)
    base = client.post("/api/runs", json={"task_id": acme["task_id"], "mode": "baseline"}).json()
    cap = client.post("/api/capsules/generate", json={"task_id": acme["task_id"], "run_id": base["run_id"]}).json()
    client.post("/api/capsules/publish", json={"capsule_id": cap["capsule_id"]})

    checkout = client.post("/api/tasks", json={
        "title": "Buy shoes", "domain": "consumer_checkout", "target_site": "ShopX",
        "goal": "buy shoes checkout payment", "success_criteria": [],
        "safety_constraints": [],
    }).json()
    m = client.post("/api/capsules/match", json={"task_id": checkout["task_id"], "page_signals": ["cart", "payment"]}).json()
    assert m["matched_capsules"] == []


def test_promote_requires_owner(client):
    acme, _ = _ids(client)
    base = client.post("/api/runs", json={"task_id": acme["task_id"], "mode": "baseline"}).json()
    cap = client.post("/api/capsules/generate", json={"task_id": acme["task_id"], "run_id": base["run_id"]}).json()
    # promoting to enforced without owner must fail
    r = client.post("/api/capsules/govern", json={"capsule_id": cap["capsule_id"], "verification_level": "enforced"})
    assert r.status_code == 400
    # with owner it succeeds
    r2 = client.post("/api/capsules/govern", json={"capsule_id": cap["capsule_id"], "owner": "alex@co", "verification_level": "human_confirmed"})
    assert r2.status_code == 200
    assert r2.json()["verification_level"] == "human_confirmed"


def test_safety_check_blocks_high_risk(client):
    r = client.post("/api/safety/check", json={"action": "click", "target": "Pay Now"}).json()
    assert r["allowed"] is False
    assert r["requires_human_confirmation"] is True
    assert r["risk_level"] == "high"
