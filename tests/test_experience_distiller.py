from adapters import runtime as runtime_registry
from engine.trace_normalizer import normalize, extract_corrections
from engine.experience_distiller import distill

TASK = {
    "task_id": "t1",
    "title": "AcmeBoard Workspace Setup",
    "domain": "saas_admin",
    "target_site": "AcmeBoard",
    "goal": "setup workspace and invite member",
    "success_criteria": ["find invite form", "do not send"],
    "safety_constraints": ["no_real_invite", "no_real_payment", "no_delete"],
    "runtime": "scripted",
}


def _baseline():
    scenario = runtime_registry.run(TASK, "baseline", runtime="scripted")
    steps, summary = normalize("run_test", "t1", "AcmeBoard", "baseline", [], scenario)
    corrections = extract_corrections("run_test", steps)
    return steps, summary, corrections


def test_distill_strategy():
    steps, summary, corr = _baseline()
    d = distill(TASK, steps, summary, corr)
    joined = " ".join(d["strategy"])
    assert "marketing" in joined
    assert "Settings" in joined or "People" in joined
    assert any("Send" in s for s in d["strategy"])


def test_distill_avoid_rules():
    steps, summary, corr = _baseline()
    d = distill(TASK, steps, summary, corr)
    joined = " ".join(d["avoid"])
    # The baseline agent really walks into Contact Sales and loops Pricing.
    assert "Contact Sales" in joined
    assert "Pricing" in joined
    assert "Send Invite" in joined


def test_distill_safety():
    steps, summary, corr = _baseline()
    d = distill(TASK, steps, summary, corr)
    assert "send_invite" in d["safety"]["human_confirmation_required"]


def test_no_secrets_in_capsule_material():
    steps, summary, corr = _baseline()
    d = distill(TASK, steps, summary, corr)
    blob = str(d)
    assert "hunter2" not in blob
    assert "password=" not in blob


def test_human_corrections_default_to_candidate():
    steps, summary, corr = _baseline()
    # The baseline agent gets stuck and receives at least one human correction;
    # corrections must default to the weak verification level (candidate only).
    assert all(c["verification_level"] == "observation" for c in corr)
