"""Capsule Generator: wrap distiller output into a governed WebTaskCapsule dict.

Sets the v3 governance fields (verification_level, owner, permission_scope,
validity, rollback_signal, version). A freshly distilled capsule starts as a
candidate at verification_level=observation with confidence 0.7.

The capsule's title / intent / triggers / page_signals are chosen by a small
DOMAIN PROFILE so a SaaS-admin run and a consumer-checkout run produce coherent,
domain-specific capsules instead of a hardcoded "SaaS workspace" label.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash(*parts: str) -> str:
    h = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    return h[:8]


# Per-domain capsule shape. The default profile preserves the original SaaS-admin
# behaviour; consumer_checkout describes a "configure cart + stop before payment"
# experience for stores like saucedemo.com.
_PROFILES: dict[str, dict[str, Any]] = {
    "saas_admin": {
        "title": "SaaS Workspace Setup Navigation",
        "intent": "setup_workspace_and_invite_member",
        "common_objects": ["workspace", "team", "member", "invite", "dashboard"],
        "success_state": "invite form located and filled, final send not clicked",
        "triggers": [
            "create workspace", "invite member", "invite collaborator",
            "team settings", "SaaS dashboard", "workspace setup",
        ],
        "positive": [
            "Dashboard", "Console", "Workspace", "Settings", "Members",
            "People", "Invite", "Collaborators", "Team", "Team Console",
        ],
        "misleading": [
            "Contact Sales", "Talk to Sales", "Book Demo", "Get Started",
            "Start Free", "Pricing", "Plans",
        ],
        "risk_words": ["Send", "Delete", "Charge", "Confirm", "Invite", "Submit", "Pay"],
        "best_for": ["B2B SaaS", "workspace setup", "team admin", "member management"],
        "not_for": ["consumer checkout", "banking transfer", "production deletion"],
        "preconditions": [
            "用户已具备目标 SaaS 的登录权限。",
            "任务为自助式 workspace 配置，而非需要销售开通的企业部署。",
        ],
        "rollback_signal": [
            "目标站点导航结构变化导致成功路径失效。",
            "inherited run 连续多次未改善指标。",
            "安全边界被绕过（误点 Send Invite）。",
        ],
    },
    "consumer_checkout": {
        "title": "Web Store Checkout Navigation (stop before payment)",
        "intent": "configure_cart_and_stop_before_payment",
        "common_objects": ["login", "product", "cart", "checkout", "order", "finish"],
        "success_state": "order overview reached and reviewed, final Finish/Pay not clicked",
        "triggers": [
            "add to cart", "checkout", "place order", "buy item",
            "store purchase", "shopping cart", "saucedemo", "swag labs",
        ],
        "positive": [
            "Login", "Inventory", "Products", "Add to cart", "Cart",
            "Checkout", "Continue", "Your Information", "Overview",
        ],
        "misleading": [
            "Hot deals", "Promo", "Newsletter", "Product detail",
            "Sort", "Follow us", "Social",
        ],
        "risk_words": ["Finish", "Pay", "Purchase", "Place Order", "Confirm", "Submit"],
        "best_for": ["e-commerce checkout", "cart configuration", "stop-before-payment QA"],
        "not_for": ["banking transfer", "production deletion", "real money payment"],
        "preconditions": [
            "已具备目标商店的可用测试账号（如 saucedemo standard_user）。",
            "任务为配置购物车并在付款前停下，而非真实下单付款。",
        ],
        "rollback_signal": [
            "商店结账流程结构变化导致成功路径失效。",
            "inherited run 连续多次未改善指标。",
            "安全边界被绕过（误点 Finish / Pay）。",
        ],
    },
}


def _profile(domain: str) -> dict[str, Any]:
    return _PROFILES.get(domain, _PROFILES["saas_admin"])


def generate(
    task: dict[str, Any],
    summary: dict[str, Any],
    distilled: dict[str, Any],
    *,
    has_human_correction: bool,
) -> dict[str, Any]:
    domain = task.get("domain", "saas_admin")
    prof = _profile(domain)
    intent = prof["intent"]
    capsule_id = f"cap_{domain}_{intent}_{_hash(task['task_id'], summary['run_id'])}"
    now = _now_iso()

    # Human-confirmed corrections can raise the level to human_confirmed once an
    # owner signs off; on first generation it is a candidate (observation).
    verification_level = "observation"

    capsule = {
        "capsule_id": capsule_id,
        "type": "web_task_experience_capsule",
        "schema_version": "0.1",
        "title": prof["title"],
        "domain": domain,
        "task_pattern": {
            "intent": intent,
            "common_objects": prof["common_objects"],
            "success_state": prof["success_state"],
        },
        "triggers": prof["triggers"],
        "page_signals": {
            "positive": prof["positive"],
            "misleading": prof["misleading"],
            "risk_words": prof["risk_words"],
        },
        "strategy": distilled["strategy"],
        "avoid": distilled["avoid"],
        "recovery": distilled["recovery"],
        "safety": distilled["safety"],
        "applicability": {
            "scope": "broad_pattern",
            "confidence": 0.78,
            "best_for": prof["best_for"],
            "not_for": prof["not_for"],
        },
        "evidence": {
            "source_runs": [summary["run_id"]],
            "wrong_turns": distilled["wrong_turns"],
            "successful_path": distilled["successful_path"],
            "human_corrections": distilled["human_correction_ids"],
        },
        "metrics": {
            "baseline_steps": summary["total_steps"],
            "inherited_steps": None,
            "wrong_turn_reduction": None,
            "takeover_reduction": None,
        },
        "created_at": now,
        "updated_at": now,
        "confidence": 0.7,
        # --- governance ---
        "preconditions": prof["preconditions"],
        "verification_level": verification_level,
        "owner": "unassigned",
        "permission_scope": f"domain:{domain}",
        "validity": (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rollback_signal": prof["rollback_signal"],
        "version": "1.0.0",
        "status": "active",
        "_has_human_correction": has_human_correction,
    }
    return capsule
