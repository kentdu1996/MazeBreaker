"""Mock EvoMap adapter for P0.

Persists published capsules to a local JSON store and supports fetch by trigger
overlap, outcome reporting, confidence update, and deprecation. No real network.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import storage


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def publish_capsule(capsule: dict[str, Any]) -> dict[str, Any]:
    record = dict(capsule)
    record.setdefault("reuse_count", 0)
    record["published_at"] = _now_iso()
    record["evomap_status"] = "published"
    storage.upsert("evomap", record, "capsule_id")
    return {
        "ok": True,
        "capsule_id": capsule["capsule_id"],
        "evomap_status": "published",
        "evomap_payload": to_evomap_payload(capsule),
    }


def fetch_capsules(query: dict[str, Any]) -> list[dict[str, Any]]:
    triggers = {t.lower() for t in query.get("triggers", [])}
    domain = query.get("domain")
    results: list[dict[str, Any]] = []
    for cap in storage.load("evomap"):
        if cap.get("status") != "active":
            continue
        if domain and cap.get("domain") != domain:
            continue
        if triggers:
            cap_trigs = {t.lower() for t in cap.get("triggers", [])}
            if not (triggers & cap_trigs):
                continue
        results.append(cap)
    return results


def report_reuse(capsule_id: str, report: dict[str, Any]) -> dict[str, Any]:
    cap = storage.get("evomap", "capsule_id", capsule_id)
    if not cap:
        return {"ok": False, "error": "capsule not found"}
    cap["reuse_count"] = cap.get("reuse_count", 0) + 1
    cap["last_outcome"] = report
    storage.upsert("evomap", cap, "capsule_id")
    return {"ok": True, "reuse_count": cap["reuse_count"]}


def update_confidence(capsule_id: str, new_confidence: float, status: str | None = None) -> dict[str, Any]:
    for collection in ("evomap", "capsules"):
        cap = storage.get(collection, "capsule_id", capsule_id)
        if cap:
            cap["confidence"] = round(max(0.0, min(1.0, new_confidence)), 3)
            cap["updated_at"] = _now_iso()
            if status:
                cap["status"] = status
            storage.upsert(collection, cap, "capsule_id")
    return {"ok": True, "capsule_id": capsule_id, "confidence": round(new_confidence, 3)}


def deprecate_capsule(capsule_id: str, reason: str) -> dict[str, Any]:
    for collection in ("evomap", "capsules"):
        cap = storage.get(collection, "capsule_id", capsule_id)
        if cap:
            cap["status"] = "deprecated"
            cap["deprecation_reason"] = reason
            cap["updated_at"] = _now_iso()
            storage.upsert(collection, cap, "capsule_id")
    return {"ok": True, "capsule_id": capsule_id, "status": "deprecated"}


def to_evomap_payload(capsule: dict[str, Any]) -> dict[str, Any]:
    """Render a capsule into an EvoMap-compatible payload (structured text in
    content / strategy as noted in technical spec 9.2)."""
    strat = capsule.get("strategy", [])
    return {
        "type": "capsule",
        "schema_version": "v1.5.0-compatible",
        "trigger": capsule.get("triggers", []),
        "summary": (
            "Helps browser agents navigate B2B SaaS workspace setup and member "
            "invitation tasks while avoiding marketing dead ends and irreversible "
            "invite actions."
        ),
        "confidence": capsule.get("confidence", 0.7),
        "outcome": {"status": "candidate", "score": capsule.get("confidence", 0.7)},
        "env_fingerprint": {
            "runtime": "scripted_demo",
            "task_domain": capsule.get("domain"),
        },
        "content": (
            "Web Task Capsule: " + capsule.get("title", "")
            + ". Strategies: distinguish marketing pages from dashboard; prefer "
            "dashboard/console/workspace/settings entries; find invite under "
            "settings/workspace/team/members/people/collaborators; stop before "
            "Send Invite."
        ),
        "strategy": strat[:3],
        "verification_level": capsule.get("verification_level"),
        "owner": capsule.get("owner"),
        "permission_scope": capsule.get("permission_scope"),
        "validity": capsule.get("validity"),
    }
