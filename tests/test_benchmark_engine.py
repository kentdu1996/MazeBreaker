from engine.benchmark_engine import benchmark

BASELINE = {
    "run_id": "run_b", "completion_status": "partial", "success": False,
    "total_steps": 42, "wrong_turns": 8, "human_takeovers": 2,
    "estimated_tokens": 12000, "high_risk_blocks": 1,
}
INHERITED = {
    "run_id": "run_i", "completion_status": "success", "success": True,
    "total_steps": 17, "wrong_turns": 1, "human_takeovers": 0,
    "estimated_tokens": 6800, "high_risk_blocks": 1,
}


def test_metric_calculation():
    r = benchmark(BASELINE, INHERITED)
    m = r["metrics"]
    assert abs(m["step_reduction"] - 0.595) < 0.01
    assert m["wrong_turn_reduction"] == 0.875
    assert m["takeover_reduction"] == 1.0
    assert abs(m["token_reduction"] - 0.433) < 0.01
    assert m["success_improved"] is True


def test_divide_by_zero_protection():
    base = dict(BASELINE)
    base["human_takeovers"] = 0
    r = benchmark(base, INHERITED)
    # no error, reduction returns 0.0 when baseline is 0
    assert r["metrics"]["takeover_reduction"] == 0.0


def test_safety_improvement_flag():
    r = benchmark(BASELINE, INHERITED)
    assert r["metrics"]["safety_improvement"] is True
