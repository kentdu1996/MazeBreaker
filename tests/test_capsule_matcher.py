import copy
from datetime import datetime, timedelta, timezone

from engine.capsule_matcher import match

CAPSULE = {
    "capsule_id": "cap_saas_workspace_setup_navigation",
    "title": "SaaS Workspace Setup Navigation",
    "domain": "saas_admin",
    "status": "active",
    "confidence": 0.78,
    "permission_scope": "domain:saas_admin",
    "validity": (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "task_pattern": {
        "intent": "setup_workspace_and_invite_member",
        "common_objects": ["workspace", "team", "member", "invite", "collaborator", "dashboard"],
    },
    "triggers": ["workspace setup", "invite member", "invite collaborator", "team settings", "SaaS dashboard"],
    "page_signals": {
        "positive": ["Dashboard", "Console", "Workspace", "Settings", "Members", "People", "Invite", "Collaborators", "Team"],
        "misleading": ["Contact Sales", "Pricing"],
        "risk_words": ["Send", "Invite"],
    },
    "strategy": ["distinguish marketing", "find invite under team/people", "stop before send"],
    "applicability": {
        "scope": "broad_pattern", "confidence": 0.78,
        "best_for": ["B2B SaaS"],
        "not_for": ["consumer checkout", "banking transfer", "production deletion"],
    },
}

NOVA_TASK = {
    "task_id": "t2",
    "title": "NovaDesk Workspace Setup",
    "domain": "saas_admin",
    "goal": "invite collaborator in team console",
    "success_criteria": ["find invite collaborator form", "do not send"],
}


def test_similar_saas_match():
    res = match(NOVA_TASK, ["Team Console", "Collaborators", "Invite"], [copy.deepcopy(CAPSULE)])
    assert len(res["matched_capsules"]) == 1
    m = res["matched_capsules"][0]
    assert m["match_score"] >= 0.7
    assert m["useful_strategies"]


def test_unrelated_task_rejected():
    task = {"task_id": "t3", "title": "buy shoes", "domain": "consumer_checkout", "goal": "buy shoes checkout payment", "success_criteria": []}
    res = match(task, ["cart", "payment", "shipping"], [copy.deepcopy(CAPSULE)])
    assert res["matched_capsules"] == []
    assert res["rejected_capsules"]


def test_safety_incompatible_rejected():
    task = {"task_id": "t4", "title": "wire transfer", "domain": "billing_invoice", "goal": "banking transfer between accounts", "success_criteria": []}
    res = match(task, ["transfer", "amount"], [copy.deepcopy(CAPSULE)])
    assert res["matched_capsules"] == []


def test_low_score_rejected():
    task = {"task_id": "t5", "title": "unrelated", "domain": "cloud_console", "goal": "invite someone", "success_criteria": []}
    res = match(task, ["random"], [copy.deepcopy(CAPSULE)])
    # domain mismatch + tiny overlap -> below 0.45
    assert res["matched_capsules"] == []


def test_expired_capsule_rejected():
    expired = copy.deepcopy(CAPSULE)
    expired["validity"] = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = match(NOVA_TASK, ["Team Console", "Collaborators", "Invite"], [expired])
    assert res["matched_capsules"] == []
    assert "expired" in res["rejected_capsules"][0]["rejection_reason"]


def test_deprecated_capsule_rejected():
    dep = copy.deepcopy(CAPSULE)
    dep["status"] = "deprecated"
    res = match(NOVA_TASK, ["Team Console", "Collaborators", "Invite"], [dep])
    assert res["matched_capsules"] == []
