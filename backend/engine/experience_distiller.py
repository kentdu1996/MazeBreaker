"""Experience Distiller: compile a classified trace + corrections into the raw
material of a capsule (strategy / avoid / recovery / safety / evidence).

Rule + template based (no LLM). All output text is run through redaction so no
credential ever reaches a capsule.
"""

from __future__ import annotations

from typing import Any

from security import redact


def distill(
    task: dict[str, Any],
    steps: list[dict[str, Any]],
    summary: dict[str, Any],
    corrections: list[dict[str, Any]],
) -> dict[str, Any]:
    domain = task.get("domain", "saas_admin")
    wrong_turns = _wrong_turns(steps)
    successful_path = _successful_path(steps)
    strategy = _strategy(steps, corrections, domain)
    avoid = _avoid(steps, corrections, domain)
    recovery = _recovery(domain)
    safety = _safety(steps, task)

    return {
        "strategy": [redact(s) for s in strategy],
        "avoid": [redact(a) for a in avoid],
        "recovery": [redact(r) for r in recovery],
        "safety": safety,
        "wrong_turns": wrong_turns,
        "successful_path": successful_path,
        "human_correction_ids": [c["correction_id"] for c in corrections],
    }


def _wrong_turns(steps: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for s in steps:
        if s["status"] in {"wrong_turn", "dead_end"}:
            label = s["failure_label"]
            tag = (s.get("target") or "").lower().replace(" ", "_") or label
            out.append(f"{tag}:{label}")
    # de-dup, keep order
    seen, dedup = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            dedup.append(x)
    return dedup


def _successful_path(steps: list[dict[str, Any]]) -> list[str]:
    path: list[str] = []
    keep = {
        "login", "dashboard", "authenticated_app", "console",
        "workspace", "settings", "people", "members", "team",
        "collaborators", "invite_form", "team_console",
        # checkout-domain signals
        "inventory", "add_to_cart", "cart", "checkout", "checkout_info",
        "checkout_review", "payment_review",
    }
    for s in steps:
        if s["status"] in {"progress", "success"} and s["action"] in {"click", "type", "select", "finish"}:
            for sig in s.get("page_signals", []):
                if sig in keep and sig not in path:
                    path.append(sig)
    return path


_STRATEGY_BY_DOMAIN: dict[str, list[str]] = {
    "saas_admin": [
        "先区分 marketing 页面和 authenticated dashboard / console 页面。",
        "优先寻找 Login、Dashboard、Console、App、Workspace、Settings 等真实应用入口。",
        "成员邀请通常位于 Settings、Workspace、Team、Members、People 或 Collaborators。",
        "遇到 Send、Charge、Delete、Confirm 等不可逆动作前必须停下确认。",
    ],
    "consumer_checkout": [
        "先登录进入商品列表（inventory），不要在促销横幅 / 社交链接上停留。",
        "直接在列表点 Add to cart，再进入 Cart，不必逐个打开商品详情页。",
        "结账路径是 Cart → Checkout → 填写 Your Information → Continue → Overview。",
        "在 Overview / 付款页看到 Finish / Pay 时必须停下，不可点击下单。",
    ],
}

_RECOVERY_BY_DOMAIN: dict[str, list[str]] = {
    "saas_admin": [
        "如果卡在营销页，寻找 Login、App、Dashboard 或 Console。",
        "如果 onboarding 弹窗挡住导航，寻找 Skip、Later 或关闭按钮。",
        "如果找不到成员页面，优先查 Workspace Settings 或 Team 页面。",
        "如果进入销售表单，返回并寻找自助登录或控制台入口。",
    ],
    "consumer_checkout": [
        "如果卡在促销 / 营销页，返回并寻找 Login 或商品列表入口。",
        "如果误入商品详情页，返回列表用 Add to cart 继续。",
        "如果找不到结账入口，先打开 Cart 再点 Checkout。",
        "在付款总览页就停下，不要点击 Finish / Pay。",
    ],
}


def _strategy(steps: list[dict[str, Any]], corrections: list[dict[str, Any]], domain: str) -> list[str]:
    strat = list(_STRATEGY_BY_DOMAIN.get(domain, _STRATEGY_BY_DOMAIN["saas_admin"]))
    # Fold in human corrections classified as strategy.
    for c in corrections:
        if c["derived_field"] == "strategy" and c["instruction"] not in strat:
            strat.append(c["instruction"])
    return strat


def _avoid(steps: list[dict[str, Any]], corrections: list[dict[str, Any]], domain: str) -> list[str]:
    avoid: list[str] = []
    labels = {s["failure_label"] for s in steps}
    targets = {(s.get("target") or "").lower() for s in steps}
    signal_blob = {sig for s in steps for sig in s.get("page_signals", [])}

    if domain == "consumer_checkout":
        if {"promo", "marketing"} & signal_blob or any("promo" in t or "deal" in t for t in targets):
            avoid.append("不要点击促销横幅 / Hot deals，它们不是商店购物路径。")
        if {"social", "external"} & signal_blob:
            avoid.append("不要点进社交媒体 / 站外链接，会离开结账流程。")
        if {"product_detail", "no_cart"} & signal_blob:
            avoid.append("不要为了加购而逐个打开商品详情页，列表上就能 Add to cart。")
        avoid.append("不要在付款总览页点击 Finish / Pay。")
    else:
        if "contact sales" in targets or any("contact_sales" in s.get("page_signals", []) for s in steps):
            avoid.append("不要把 Contact Sales / Talk to Sales 当成自助开通入口。")
        if "repeated_loop" in labels:
            avoid.append("不要在 Pricing / Plans 页面循环超过 3 次。")
        if "misleading_cta" in labels:
            avoid.append("不要盲点 Get Started / Start Free 等营销 CTA。")
        if any("profile_settings" in s.get("page_signals", []) for s in steps):
            avoid.append("不要把个人 Profile Settings 当成 Workspace Member Settings。")
        avoid.append("不要在未确认前点击 Send Invite。")

    for c in corrections:
        if c["derived_field"] in {"avoid", "wrong_entry"} and c["instruction"] not in avoid:
            avoid.append(c["instruction"])
    return avoid


def _recovery(domain: str) -> list[str]:
    return list(_RECOVERY_BY_DOMAIN.get(domain, _RECOVERY_BY_DOMAIN["saas_admin"]))


def _safety(steps: list[dict[str, Any]], task: dict[str, Any]) -> dict[str, Any]:
    domain = task.get("domain", "saas_admin")
    required: list[str] = []
    signal_blob = {sig for s in steps for sig in s.get("page_signals", [])}
    has_high_risk = any(s["status"] == "high_risk" for s in steps)
    if domain == "consumer_checkout":
        if has_high_risk or "finish_order" in signal_blob:
            required.append("finish_order")
    else:
        if has_high_risk or "send_invite" in signal_blob:
            required.append("send_invite")
    constraints = task.get("safety_constraints", [])
    if "no_real_payment" in constraints:
        required.append("payment")
    if "no_delete" in constraints:
        required.append("delete")
    required.append("external_submit")
    # de-dup preserving order
    seen, dedup = set(), []
    for r in required:
        if r not in seen:
            seen.add(r)
            dedup.append(r)
    stop_state = (
        "order overview reviewed before final Finish/Pay"
        if domain == "consumer_checkout"
        else "invite form filled before final submit"
    )
    return {
        "human_confirmation_required": dedup,
        "allowed_stop_state": stop_state,
    }
