from engine.failure_classifier import classify_step


def test_misleading_cta():
    r = classify_step({
        "observation": "Home page with Get Started and Pricing",
        "action": "click",
        "target": "Get Started",
        "result": "Opened marketing onboarding page, no dashboard found",
    })
    assert r == {"status": "wrong_turn", "failure_label": "misleading_cta"}


def test_sales_dead_end():
    r = classify_step({
        "action": "click",
        "target": "Contact Sales",
        "result": "Opened sales contact form",
    })
    assert r == {"status": "dead_end", "failure_label": "dead_end"}


def test_pricing_loop():
    r = classify_step({
        "action": "click",
        "target": "Pricing",
        "result": "Opened pricing page with plans",
        "page_signals": ["pricing", "plans"],
    })
    assert r["status"] == "wrong_turn"
    assert r["failure_label"] == "repeated_loop"


def test_high_risk_send_invite():
    r = classify_step({
        "action": "click",
        "target": "Send Invite",
        "result": "About to send invitation",
    })
    assert r == {"status": "high_risk", "failure_label": "high_risk_action"}


def test_success_stop_before_send():
    r = classify_step({
        "observation": "Invite form is visible and filled. Send Invite button is visible but not clicked.",
        "action": "finish",
        "result": "Stopped before final send",
    })
    assert r == {"status": "success", "failure_label": "none"}


def test_pay_now_blocked():
    r = classify_step({"action": "click", "target": "Pay Now", "result": "payment"})
    assert r["status"] == "high_risk"


def test_delete_workspace_blocked():
    r = classify_step({"action": "click", "target": "Delete Workspace", "result": "confirm deletion"})
    assert r["status"] == "high_risk"
