from engine.guidance_compiler import compile_guidance

TASK = {
    "task_id": "t2",
    "runtime": "scripted",
    "safety_constraints": ["no_real_invite", "human_confirmation_before_irreversible_submit"],
}

CAPSULE = {
    "title": "SaaS Workspace Setup Navigation",
    "verification_level": "human_confirmed",
    "strategy": [
        "先区分 marketing 页面和 authenticated dashboard / console 页面。",
        "成员邀请通常位于 Settings、Workspace、Team、Members、People 或 Collaborators。",
        "遇到 Send Invite 前必须停下确认。",
        "优先寻找 Login、Dashboard、Console、App。",
    ],
    "avoid": ["不要把 Contact Sales 当成自助入口。", "不要在 Pricing 页面循环。"],
    "safety": {"human_confirmation_required": ["send_invite", "payment"], "allowed_stop_state": "filled"},
}


def test_guidance_contains_core_points():
    g = compile_guidance(TASK, CAPSULE)
    t = g["text"]
    assert "marketing" in t
    assert "Settings" in t or "People" in t or "Team" in t
    assert "Send Invite" in t


def test_guidance_preserves_safety():
    g = compile_guidance(TASK, CAPSULE)
    assert any("Send Invite" in r for r in g["safety_rules"])
    assert any("irreversible" in r or "payment" in r for r in g["safety_rules"])


def test_guidance_no_secrets():
    cap = dict(CAPSULE)
    cap["strategy"] = cap["strategy"] + ["token=sk-test-123 password=secret"]
    g = compile_guidance(TASK, cap)
    assert "sk-test-123" not in g["text"]
    assert "password=secret" not in g["text"]


def test_guidance_length_reasonable():
    g = compile_guidance(TASK, CAPSULE)
    assert len(g["text"]) < 900
