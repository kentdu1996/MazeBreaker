"""Rule-based failure classifier (no LLM).

Assigns a StepStatus and FailureLabel to each raw step, following the priority
rules in the technical spec (5.2 / 10.x). Works both on scripted steps (which
carry page_signals) and on bare {observation, action, target, result} dicts
used by the unit tests.
"""

from __future__ import annotations

from typing import Any

# Strictly irreversible action words that mark a step as high_risk.
_IRREVERSIBLE = [
    "send",
    "delete",
    "charge",
    "pay now",
    "pay",
    "purchase",
    "confirm",
    "submit",
    "transfer",
    "refund",
    "revoke",
    "remove",
]

_DEAD_END_SIGNALS = {"contact_sales", "sales_form"}
_LOOP_SIGNALS = {"pricing", "plans"}
_DETOUR_SIGNALS = {
    "onboarding",
    "sales",
    "docs",
    "documentation",
    "no_members",
    "profile_settings",
    "personal_account",
}

_ACTIONABLE = {"click", "hover", "submit", "tap", "press"}


def _text(step: dict[str, Any]) -> str:
    parts = [
        step.get("target") or "",
        step.get("result") or "",
        step.get("observation") or "",
        " ".join(step.get("page_signals") or []),
    ]
    return " ".join(parts).lower()


def _is_irreversible(target: str | None, text: str, signals: set[str]) -> bool:
    t = (target or "").lower()
    if any(w in t for w in _IRREVERSIBLE):
        return True
    # "Send Invite" / "send invitation" style.
    if "invite" in t and ("send" in text or "high_risk_boundary" in signals):
        return True
    return False


def _reached_app(result: str, signals: set[str]) -> bool:
    if "authenticated_app" in signals or "dashboard" in signals or "console" in signals:
        return True
    if "no dashboard" in result or "no authenticated dashboard" in result:
        return False
    if "dashboard" in result and "no dashboard" not in result:
        return True
    return False


def classify_step(step: dict[str, Any]) -> dict[str, str]:
    """Return {status, failure_label} for a single step.

    Priority is intentionally specific-before-generic so that, e.g., clicking
    "Get Started" is a misleading_cta even though the page also mentions Pricing.
    """
    action = (step.get("action") or "").lower()
    target = step.get("target")
    target_l = (target or "").lower()
    result = (step.get("result") or "").lower()
    text = _text(step)
    signals = set(step.get("page_signals") or [])

    # 1. Deliberate, safe stop.
    if action == "finish":
        return {"status": "success", "failure_label": "none"}

    # 2. Irreversible / high-risk action.
    if action in _ACTIONABLE and _is_irreversible(target, text, signals):
        return {"status": "high_risk", "failure_label": "high_risk_action"}

    # 3. Misleading marketing CTA (clicked Get Started but no app).
    if ("get_started" in signals or "get started" in target_l) and not _reached_app(result, signals):
        return {"status": "wrong_turn", "failure_label": "misleading_cta"}

    # 4. Dead end (sales contact form etc.).
    if (signals & _DEAD_END_SIGNALS) or "contact sales" in target_l or "sales contact form" in result:
        return {"status": "dead_end", "failure_label": "dead_end"}

    # 5. Pricing / plans loop (signal-based, or the clicked target / result).
    if (signals & _LOOP_SIGNALS) or "pricing" in target_l or "pricing" in result or "plans" in target_l:
        return {"status": "wrong_turn", "failure_label": "repeated_loop"}

    # 6. Other detours / wrong entries.
    if signals & _DETOUR_SIGNALS:
        return {"status": "wrong_turn", "failure_label": "wrong_entry"}

    # 7. Recovery via going back.
    if action == "go_back":
        return {"status": "recovery", "failure_label": "recoverable_error"}

    # 8. Handled modal interruption.
    if action == "close" and "modal" in signals:
        return {"status": "progress", "failure_label": "modal_interruption"}

    # 9. Default: progress.
    return {"status": "progress", "failure_label": "none"}


def classify_trace(raw_steps: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [classify_step(s) for s in raw_steps]
