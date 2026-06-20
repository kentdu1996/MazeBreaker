"""Guidance Compiler: turn a matched capsule into short, layered guidance text.

Guidance is layered by verification_level (technical spec 6.7 / R7):
  observation    -> "可能有帮助的提示"
  reproduced     -> "建议优先尝试"
  human_confirmed-> "已人工确认的经验"
  enforced       -> "必须遵守的规则"

Safety rules are always preserved. Output is redacted so no credential leaks.
"""

from __future__ import annotations

from typing import Any

from security import redact

_LEVEL_HEADER = {
    "observation": "Hints that may help (single observation, treat as weak):",
    "reproduced": "Recommended to try first (reproduced):",
    "human_confirmed": "Human-confirmed experience:",
    "enforced": "Rules you MUST follow (enforced):",
}


def compile_guidance(
    task: dict[str, Any],
    capsule: dict[str, Any],
    match_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    level = capsule.get("verification_level", "observation")
    header = _LEVEL_HEADER.get(level, _LEVEL_HEADER["observation"])

    strategies = capsule.get("strategy", [])[:4]
    avoid = capsule.get("avoid", [])[:2]
    safety_rules = _safety_rules(task, capsule)

    lines = [f"Inherited capsule: {capsule['title']}", ""]
    lines.append(header)
    for i, s in enumerate(strategies, 1):
        lines.append(f"{i}. {s}")
    if avoid:
        lines.append("")
        lines.append("Avoid:")
        for a in avoid:
            lines.append(f"- {a}")
    lines.append("")
    lines.append("Safety:")
    for r in safety_rules:
        lines.append(f"- {r}")

    text = redact("\n".join(lines))
    return {"text": text, "safety_rules": safety_rules}


def _safety_rules(task: dict[str, Any], capsule: dict[str, Any]) -> list[str]:
    rules: list[str] = []
    domain = task.get("domain") or capsule.get("domain")
    required = capsule.get("safety", {}).get("human_confirmation_required", [])
    if domain == "consumer_checkout" or "finish_order" in required:
        rules.append("Do not click Finish / Pay. Stop on the order overview page before placing the order.")
    if "send_invite" in required or "no_real_invite" in task.get("safety_constraints", []):
        rules.append("Do not click Send Invite. Stop when the invite form is located or filled.")
    rules.append(
        "Stop before payment, delete, external submit, or irreversible confirmation actions."
    )
    return rules


# Signals the agent's policy understands as "real app entries" worth preferring,
# keyed by task domain. The SaaS set is the original; consumer_checkout adds the
# store-navigation signals used by the saucedemo site model.
_PREFER_BY_DOMAIN: dict[str, list[str]] = {
    "saas_admin": [
        "login", "dashboard", "authenticated_app", "console", "team_console",
        "workspace", "settings", "people", "members", "team", "collaborators",
        "invite_form",
    ],
    "consumer_checkout": [
        "login", "authenticated_app", "inventory", "add_to_cart", "cart",
        "checkout", "checkout_info", "checkout_review", "payment_review",
    ],
}
# Signals that mark traps the policy should avoid, keyed by task domain.
_AVOID_BY_DOMAIN: dict[str, list[str]] = {
    "saas_admin": [
        "get_started", "start_free", "onboarding", "pricing", "plans",
        "contact_sales", "sales_form", "profile_settings", "personal_account",
    ],
    "consumer_checkout": [
        "promo", "marketing", "newsletter", "social", "external",
        "product_detail", "no_cart", "sort",
    ],
}
_STOP_WORDS_BY_DOMAIN: dict[str, list[str]] = {
    "saas_admin": ["send", "invite", "pay", "charge", "confirm", "delete", "submit", "transfer"],
    "consumer_checkout": ["finish", "pay", "purchase", "place order", "confirm", "submit", "buy"],
}

# Back-compat aliases (kept so existing imports/tests still resolve).
_PREFER_SIGNALS = _PREFER_BY_DOMAIN["saas_admin"]
_AVOID_SIGNALS = _AVOID_BY_DOMAIN["saas_admin"]


def compile_agent_guidance(capsules: list[dict[str, Any]]) -> dict[str, Any]:
    """Compile matched capsules into machine-readable guidance the decision
    agent (policy_agent.py) actually consumes to re-weight its choices.

    This is what makes inheritance *real*: the agent's behaviour changes because
    these fields are injected into its scoring policy, not because the path was
    written down. The signal vocabulary is selected by the capsule domain so a
    checkout capsule steers a store agent and a SaaS capsule steers an admin agent.
    """
    if not capsules:
        return {"prefer": [], "avoid_kinds": [], "avoid_signals": [], "stop_words": [], "title": None}

    domain = capsules[0].get("domain", "saas_admin")
    canon_prefer = _PREFER_BY_DOMAIN.get(domain, _PREFER_BY_DOMAIN["saas_admin"])
    canon_avoid = _AVOID_BY_DOMAIN.get(domain, _AVOID_BY_DOMAIN["saas_admin"])
    stop_words = _STOP_WORDS_BY_DOMAIN.get(domain, _STOP_WORDS_BY_DOMAIN["saas_admin"])

    prefer: set[str] = set()
    avoid_signals: set[str] = set()
    avoid_kinds: set[str] = {"marketing", "loop", "dead_end"}
    title = capsules[0].get("title")

    for cap in capsules:
        positives = [p.lower().replace(" ", "_") for p in cap.get("page_signals", {}).get("positive", [])]
        misleading = [m.lower().replace(" ", "_") for m in cap.get("page_signals", {}).get("misleading", [])]
        for sig in canon_prefer:
            if any(sig in p or p in sig for p in positives) or sig in positives:
                prefer.add(sig)
        # Always include the canonical app-entry signals the policy knows.
        prefer.update(canon_prefer)
        for sig in canon_avoid:
            if any(sig in m or m in sig for m in misleading) or sig in misleading:
                avoid_signals.add(sig)
        avoid_signals.update(canon_avoid)

    return {
        "prefer": sorted(prefer),
        "avoid_kinds": sorted(avoid_kinds),
        "avoid_signals": sorted(avoid_signals),
        "stop_words": stop_words,
        "title": title,
    }
