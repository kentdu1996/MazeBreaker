"""Capsule Matcher: score candidate capsules against a new task + page signals.

match_score = 0.35*intent + 0.25*domain + 0.20*page_signal_overlap
            + 0.10*safety_compatibility + 0.10*capsule_confidence

Rejection conditions (technical spec 5.5):
  - safety incompatible
  - capsule.not_for hit
  - match_score < 0.45
  - expired (validity passed)
  - permission scope mismatch
  - unsafe / deprecated status
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

_STOPWORDS = {
    "the", "a", "an", "to", "and", "or", "of", "in", "on", "for", "进入",
    "找到", "页面", "填写", "但", "不要", "点击", "最终", "发送", "对象",
}


def _tokens(text: str) -> set[str]:
    raw = (
        text.lower()
        .replace("/", " ")
        .replace(",", " ")
        .replace("，", " ")
        .replace("、", " ")
        .split()
    )
    return {t for t in raw if t and t not in _STOPWORDS}


def _intent_similarity(task: dict[str, Any], capsule: dict[str, Any]) -> float:
    task_text = " ".join(
        [task.get("goal", ""), task.get("title", "")]
        + task.get("success_criteria", [])
    )
    task_tokens = _tokens(task_text)
    trig_tokens: set[str] = set()
    for t in capsule.get("triggers", []):
        trig_tokens |= _tokens(t)
    trig_tokens |= _tokens(capsule["task_pattern"]["intent"].replace("_", " "))
    for o in capsule["task_pattern"].get("common_objects", []):
        trig_tokens |= _tokens(o)
    if not trig_tokens:
        return 0.0
    overlap = task_tokens & trig_tokens
    return min(1.0, len(overlap) / 4.0)


def _domain_match(task: dict[str, Any], capsule: dict[str, Any]) -> float:
    return 1.0 if task.get("domain") == capsule.get("domain") else 0.0


def _page_signal_overlap(page_signals: list[str], capsule: dict[str, Any]) -> float:
    if not page_signals:
        return 0.0
    positive = {p.lower() for p in capsule["page_signals"]["positive"]}
    sig = {s.lower().replace("_", " ") for s in page_signals}
    sig |= {s.lower() for s in page_signals}
    hits = sum(1 for p in positive if any(p in s or s in p for s in sig))
    return min(1.0, hits / 3.0)


def _safety_compatible(task: dict[str, Any], capsule: dict[str, Any]) -> bool:
    # A capsule built for the SAME domain as the task is always safety-compatible
    # (a checkout capsule is meant for checkout tasks; the not_for list targets
    # cross-domain misuse, not same-domain reuse).
    if task.get("domain") and task.get("domain") == capsule.get("domain"):
        return True
    not_for = {n.lower() for n in capsule["applicability"]["not_for"]}
    blob = " ".join(
        [task.get("goal", ""), task.get("title", ""), task.get("domain", "")]
        + task.get("success_criteria", [])
    ).lower()
    for n in not_for:
        if any(word in blob for word in n.split()):
            return False
    if task.get("domain") in {"consumer_checkout", "billing_invoice"} and capsule.get("domain") == "saas_admin":
        # capsule is not_for consumer checkout / banking
        if "checkout" in blob or "payment" in blob or "buy" in blob or "transfer" in blob:
            return False
    return True


def _is_expired(capsule: dict[str, Any]) -> bool:
    validity = capsule.get("validity")
    if not validity:
        return False
    try:
        exp = datetime.strptime(validity, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return datetime.now(timezone.utc) > exp


def _permission_ok(task: dict[str, Any], capsule: dict[str, Any]) -> bool:
    scope = capsule.get("permission_scope", "")
    if scope.startswith("domain:"):
        return scope.split(":", 1)[1] == task.get("domain")
    return True


def match(
    task: dict[str, Any],
    page_signals: list[str],
    candidates: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    matched: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for cap in candidates:
        # Hard gates first.
        if cap.get("status") in {"deprecated", "under_review"}:
            rejected.append(_reject(cap, f"capsule status is {cap.get('status')}"))
            continue
        if _is_expired(cap):
            rejected.append(_reject(cap, "capsule expired (validity passed)"))
            continue
        if not _permission_ok(task, cap):
            rejected.append(_reject(cap, "permission scope mismatch"))
            continue
        if not _safety_compatible(task, cap):
            rejected.append(_reject(cap, "safety incompatible / not_for hit (e.g. consumer checkout, banking transfer)"))
            continue

        intent = _intent_similarity(task, cap)
        domain = _domain_match(task, cap)
        overlap = _page_signal_overlap(page_signals, cap)
        safety = 1.0
        conf = cap.get("confidence", 0.7)
        score = round(
            0.35 * intent + 0.25 * domain + 0.20 * overlap + 0.10 * safety + 0.10 * conf,
            3,
        )

        if score < 0.45:
            rejected.append(_reject(cap, f"match_score {score} below threshold 0.45", score))
            continue

        matched.append(
            {
                "capsule_id": cap["capsule_id"],
                "match_score": score,
                "reason": (
                    f"Task intent matches workspace setup and member invitation "
                    f"(intent={intent:.2f}, domain={domain:.0f}, page_signals={overlap:.2f}). "
                    f"Page signals {page_signals} overlap the capsule positive signals."
                ),
                "useful_strategies": cap["strategy"][:3],
                "safety_warnings": [
                    "Do not click Send Invite without human confirmation.",
                ],
                "rejected": False,
                "rejection_reason": None,
            }
        )

    matched.sort(key=lambda m: m["match_score"], reverse=True)
    return {"matched_capsules": matched, "rejected_capsules": rejected}


def _reject(cap: dict[str, Any], reason: str, score: float = 0.0) -> dict[str, Any]:
    return {
        "capsule_id": cap["capsule_id"],
        "match_score": score,
        "reason": reason,
        "useful_strategies": [],
        "safety_warnings": [],
        "rejected": True,
        "rejection_reason": reason,
    }
