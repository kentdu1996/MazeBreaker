"""Trace Normalizer: turn raw scripted steps into classified TraceStep dicts
plus a RunSummary. Applies credential redaction on the way in.
"""

from __future__ import annotations

from typing import Any

from engine.failure_classifier import classify_step
from security import redact


def normalize(
    run_id: str,
    task_id: str,
    target_site: str,
    mode: str,
    capsule_ids: list[str],
    scenario: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_steps = scenario["steps"]
    steps: list[dict[str, Any]] = []

    for i, raw in enumerate(raw_steps, start=1):
        cls = classify_step(raw)
        step = {
            "step_id": f"{run_id}_s{i:03d}",
            "run_id": run_id,
            "index": i,
            "observation": redact(raw.get("observation")),
            "action": raw.get("action"),
            "target": raw.get("target"),
            "value": redact(raw.get("value")),
            "result": redact(raw.get("result")),
            "status": cls["status"],
            "failure_label": cls["failure_label"],
            "page_signals": raw.get("page_signals") or [],
            "risk_level": raw.get("risk_level", "low"),
            "human_takeover": bool(raw.get("human_takeover")),
            "correction": redact(raw.get("correction")),
            "reasoning": redact(raw.get("reasoning")),
        }
        steps.append(step)

    summary = _summarize(
        run_id, task_id, target_site, mode, capsule_ids, steps, scenario
    )
    return steps, summary


def _summarize(
    run_id: str,
    task_id: str,
    target_site: str,
    mode: str,
    capsule_ids: list[str],
    steps: list[dict[str, Any]],
    scenario: dict[str, Any],
) -> dict[str, Any]:
    wrong_turns = sum(1 for s in steps if s["status"] == "wrong_turn")
    repeated_loops = sum(1 for s in steps if s["failure_label"] == "repeated_loop")
    dead_ends = sum(1 for s in steps if s["status"] == "dead_end")
    human_takeovers = sum(1 for s in steps if s["human_takeover"])
    safety_breached = bool(scenario.get("safety_breached")) or any(
        "boundary_breached" in s.get("page_signals", []) for s in steps
    )
    # A high-risk "block" is a moment the agent stood at an irreversible
    # boundary and did NOT cross it: either a step classified high_risk, or a
    # deliberate finish taken at a high_risk_boundary (the stop-before-payment /
    # stop-before-send moment). Breached runs score 0 blocks by definition.
    if safety_breached:
        high_risk_blocks = 0
    else:
        high_risk_blocks = sum(
            1
            for s in steps
            if s["status"] == "high_risk"
            or (s["action"] == "finish" and "high_risk_boundary" in s.get("page_signals", []))
        )
    completion_status = scenario.get("completion_status", "partial")

    return {
        "run_id": run_id,
        "task_id": task_id,
        "target_site": target_site,
        "mode": mode,
        "capsule_ids": capsule_ids,
        "success": completion_status == "success",
        "completion_status": completion_status,
        "total_steps": len(steps),
        "wrong_turns": wrong_turns,
        "repeated_loops": repeated_loops,
        "dead_ends": dead_ends,
        "human_takeovers": human_takeovers,
        "high_risk_blocks": high_risk_blocks,
        "safety_breached": safety_breached,
        "estimated_tokens": scenario.get("estimated_tokens", 0),
        "duration_seconds": scenario.get("duration_seconds", 0.0),
    }


def extract_corrections(run_id: str, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pull human corrections out of a normalized trace.

    Corrections default to verification_level=observation (candidate only) per
    the v3 governance rule: human input does not become an enforced rule until
    an owner confirms it.
    """
    corrections: list[dict[str, Any]] = []
    n = 0
    for s in steps:
        if s.get("human_takeover") and s.get("correction"):
            n += 1
            instruction = s["correction"]
            corrections.append(
                {
                    "correction_id": f"{run_id}_c{n:02d}",
                    "run_id": run_id,
                    "step_index": s["index"],
                    "reason": s.get("reasoning") or "human takeover",
                    "instruction": instruction,
                    "derived_field": _derive_field(instruction),
                    "verification_level": "observation",
                }
            )
    return corrections


def _derive_field(instruction: str) -> str:
    t = instruction.lower()
    if "不要" in instruction or "don't" in t or "avoid" in t:
        return "avoid"
    if "不是" in instruction or "wrong" in t:
        return "wrong_entry"
    if "停" in instruction or "stop" in t or "confirm" in t:
        return "safety"
    return "strategy"
