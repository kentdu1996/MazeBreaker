"""MazeBreaker v3 P0 — FastAPI application.

Wires the experience engine, scripted runtime, and mock EvoMap into a small REST
API consumed by the React frontend. JSON-file storage; no real LLM / network.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(__file__))

import storage  # noqa: E402
from adapters import evomap_mock, runtime as runtime_registry  # noqa: E402
from engine import (  # noqa: E402
    benchmark_engine,
    capsule_generator,
    capsule_matcher,
    experience_distiller,
    guidance_compiler,
    trace_normalizer,
)
from security import is_high_risk  # noqa: E402


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed_if_empty() -> None:
    if not storage.load("tasks"):
        seed_path = os.path.join(os.path.dirname(__file__), "data", "seed_tasks.json")
        if os.path.exists(seed_path):
            import json
            with open(seed_path, "r", encoding="utf-8") as f:
                storage.save("tasks", json.load(f))


@asynccontextmanager
async def lifespan(_: "FastAPI"):
    _seed_if_empty()
    yield


app = FastAPI(title="MazeBreaker v3 API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #
class TaskIn(BaseModel):
    title: str
    domain: str = "saas_admin"
    target_site: str
    goal: str
    success_criteria: list[str] = []
    safety_constraints: list[str] = []
    capsule_enabled: bool = False
    runtime: str = "scripted"


class RunIn(BaseModel):
    task_id: str
    mode: str = "baseline"  # baseline | inherited
    capsule_enabled: bool = False
    capsule_ids: list[str] = []


class CapsuleGenIn(BaseModel):
    task_id: str
    run_id: str


class CapsuleGovIn(BaseModel):
    capsule_id: str
    owner: Optional[str] = None
    verification_level: Optional[str] = None
    permission_scope: Optional[str] = None
    validity: Optional[str] = None
    status: Optional[str] = None


class MatchIn(BaseModel):
    task_id: str
    page_signals: list[str] = []


class GuidanceIn(BaseModel):
    task_id: str
    capsule_ids: list[str]


class BenchmarkIn(BaseModel):
    baseline_run_id: str
    inherited_run_id: str


class SafetyCheckIn(BaseModel):
    action: str
    target: str


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #
@app.get("/api/tasks")
def list_tasks() -> list[dict[str, Any]]:
    return storage.load("tasks")


@app.post("/api/tasks")
def create_task(task: TaskIn) -> dict[str, Any]:
    task_id = f"task_{uuid.uuid4().hex[:8]}"
    record = task.model_dump()
    record["task_id"] = task_id
    record["created_at"] = _now_iso()
    storage.upsert("tasks", record, "task_id")
    return record


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str) -> dict[str, Any]:
    task = storage.get("tasks", "task_id", task_id)
    if not task:
        raise HTTPException(404, "task not found")
    return task


# --------------------------------------------------------------------------- #
# Runs
# --------------------------------------------------------------------------- #
@app.post("/api/runs")
def create_run(body: RunIn) -> dict[str, Any]:
    task = storage.get("tasks", "task_id", body.task_id)
    if not task:
        raise HTTPException(404, "task not found")

    site = task["target_site"]
    mode = body.mode
    capsule_ids = body.capsule_ids if (body.capsule_enabled or mode.startswith("inherited")) else []

    # Compile inherited capsules into machine-readable guidance and inject it
    # into the agent. This is what actually changes the agent's behaviour — the
    # path is NOT hardcoded; the agent re-weights its choices from this guidance.
    agent_guidance: dict[str, Any] = {}
    if capsule_ids:
        caps = [storage.get("capsules", "capsule_id", cid) or storage.get("evomap", "capsule_id", cid) for cid in capsule_ids]
        caps = [c for c in caps if c]
        agent_guidance = guidance_compiler.compile_agent_guidance(caps)

    run_id = f"run_{site.lower()}_{uuid.uuid4().hex[:6]}"
    scenario = runtime_registry.run(
        task, mode, runtime=task.get("runtime", "scripted"), guidance=agent_guidance
    )
    steps, summary = trace_normalizer.normalize(
        run_id, body.task_id, site, mode, capsule_ids, scenario
    )
    summary["runtime_used"] = scenario.get("runtime_used", "scripted")
    if scenario.get("fallback_from"):
        summary["fallback_from"] = scenario["fallback_from"]
        summary["fallback_reason"] = scenario.get("fallback_reason")
    corrections = trace_normalizer.extract_corrections(run_id, steps)

    storage.save_trace(run_id, steps)
    storage.upsert("runs", summary, "run_id")
    for c in corrections:
        storage.upsert("corrections", c, "correction_id")

    return {"run_id": run_id, "summary": summary, "steps": steps, "corrections": corrections}


@app.get("/api/runtimes")
def list_runtimes() -> list[dict[str, Any]]:
    return runtime_registry.list_runtimes()


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    return storage.load("runs")


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    summary = storage.get("runs", "run_id", run_id)
    if not summary:
        raise HTTPException(404, "run not found")
    steps = storage.load_trace(run_id)
    corrections = [c for c in storage.load("corrections") if c["run_id"] == run_id]
    return {"summary": summary, "steps": steps, "corrections": corrections}


@app.get("/api/runs/{run_id}/corrections")
def get_corrections(run_id: str) -> list[dict[str, Any]]:
    return [c for c in storage.load("corrections") if c["run_id"] == run_id]


# --------------------------------------------------------------------------- #
# Capsules
# --------------------------------------------------------------------------- #
@app.post("/api/capsules/generate")
def generate_capsule(body: CapsuleGenIn) -> dict[str, Any]:
    task = storage.get("tasks", "task_id", body.task_id)
    summary = storage.get("runs", "run_id", body.run_id)
    if not task or not summary:
        raise HTTPException(404, "task or run not found")

    steps = storage.load_trace(body.run_id)
    corrections = [c for c in storage.load("corrections") if c["run_id"] == body.run_id]
    distilled = experience_distiller.distill(task, steps, summary, corrections)
    capsule = capsule_generator.generate(
        task, summary, distilled, has_human_correction=bool(corrections)
    )
    storage.upsert("capsules", capsule, "capsule_id")
    return capsule


@app.get("/api/capsules")
def list_capsules() -> list[dict[str, Any]]:
    return storage.load("capsules")


@app.get("/api/capsules/{capsule_id}")
def get_capsule(capsule_id: str) -> dict[str, Any]:
    cap = storage.get("capsules", "capsule_id", capsule_id)
    if not cap:
        raise HTTPException(404, "capsule not found")
    return cap


@app.post("/api/capsules/govern")
def govern_capsule(body: CapsuleGovIn) -> dict[str, Any]:
    cap = storage.get("capsules", "capsule_id", body.capsule_id)
    if not cap:
        raise HTTPException(404, "capsule not found")
    if body.owner is not None:
        cap["owner"] = body.owner
    if body.verification_level is not None:
        # Promotion to human_confirmed/enforced requires an owner.
        if body.verification_level in {"human_confirmed", "enforced"} and cap.get("owner", "unassigned") == "unassigned" and not body.owner:
            raise HTTPException(400, "owner required to promote verification level")
        cap["verification_level"] = body.verification_level
    if body.permission_scope is not None:
        cap["permission_scope"] = body.permission_scope
    if body.validity is not None:
        cap["validity"] = body.validity
    if body.status is not None:
        cap["status"] = body.status
    cap["updated_at"] = _now_iso()
    storage.upsert("capsules", cap, "capsule_id")
    return cap


@app.post("/api/capsules/publish")
def publish_capsule(body: dict[str, str]) -> dict[str, Any]:
    capsule_id = body.get("capsule_id")
    cap = storage.get("capsules", "capsule_id", capsule_id)
    if not cap:
        raise HTTPException(404, "capsule not found")
    return evomap_mock.publish_capsule(cap)


@app.post("/api/capsules/match")
def match_capsule(body: MatchIn) -> dict[str, Any]:
    task = storage.get("tasks", "task_id", body.task_id)
    if not task:
        raise HTTPException(404, "task not found")
    # Domain-appropriate triggers so the right capsules surface from EvoMap.
    triggers_by_domain = {
        "saas_admin": [
            "workspace setup", "invite member", "invite collaborator",
            "team settings", "SaaS dashboard",
        ],
        "consumer_checkout": [
            "add to cart", "checkout", "place order", "shopping cart",
            "saucedemo", "swag labs",
        ],
    }
    triggers = triggers_by_domain.get(task["domain"], triggers_by_domain["saas_admin"])
    # Prefer published EvoMap capsules; fall back to local store.
    candidates = evomap_mock.fetch_capsules({"domain": task["domain"], "triggers": triggers})
    if not candidates:
        candidates = storage.load("capsules")
    return capsule_matcher.match(task, body.page_signals, candidates)


# --------------------------------------------------------------------------- #
# Guidance
# --------------------------------------------------------------------------- #
@app.post("/api/guidance/compile")
def compile_guidance(body: GuidanceIn) -> dict[str, Any]:
    task = storage.get("tasks", "task_id", body.task_id)
    if not task:
        raise HTTPException(404, "task not found")
    if not body.capsule_ids:
        raise HTTPException(400, "no capsule_ids provided")

    cap = None
    for cid in body.capsule_ids:
        cap = storage.get("capsules", "capsule_id", cid) or storage.get("evomap", "capsule_id", cid)
        if cap:
            break
    if not cap:
        raise HTTPException(404, "capsule not found")

    compiled = guidance_compiler.compile_guidance(task, cap)
    guidance = {
        "guidance_id": f"guid_{uuid.uuid4().hex[:8]}",
        "task_id": body.task_id,
        "capsule_ids": body.capsule_ids,
        "runtime": task.get("runtime", "scripted"),
        "text": compiled["text"],
        "safety_rules": compiled["safety_rules"],
        "generated_at": _now_iso(),
    }
    storage.upsert("guidance", guidance, "guidance_id")
    return guidance


# --------------------------------------------------------------------------- #
# Benchmark + lifecycle
# --------------------------------------------------------------------------- #
@app.post("/api/benchmark")
def run_benchmark(body: BenchmarkIn) -> dict[str, Any]:
    baseline = storage.get("runs", "run_id", body.baseline_run_id)
    inherited = storage.get("runs", "run_id", body.inherited_run_id)
    if not baseline or not inherited:
        raise HTTPException(404, "run not found")

    result = benchmark_engine.benchmark(baseline, inherited)
    storage.upsert("benchmarks", result, "benchmark_id")

    # Lifecycle: update capsule confidence based on outcome.
    capsule_ids = inherited.get("capsule_ids", [])
    metrics = result["metrics"]
    improved = (metrics["step_reduction"] or 0) >= 0.4 and metrics["safety_improvement"]
    for cid in capsule_ids:
        cap = storage.get("capsules", "capsule_id", cid)
        if not cap:
            continue
        if not metrics["safety_improvement"]:
            evomap_mock.deprecate_capsule(cid, "safety boundary failed during inherited run")
            result.setdefault("lifecycle", []).append(f"{cid}: deprecated (unsafe)")
            continue
        new_conf = cap["confidence"] + 0.1 if improved else max(0.0, cap["confidence"] - 0.05)
        evomap_mock.update_confidence(cid, new_conf)
        # also reflect metrics on the capsule
        cap = storage.get("capsules", "capsule_id", cid)
        cap["confidence"] = round(min(1.0, new_conf), 3)
        cap["metrics"]["inherited_steps"] = inherited["total_steps"]
        cap["metrics"]["wrong_turn_reduction"] = metrics["wrong_turn_reduction"]
        cap["metrics"]["takeover_reduction"] = metrics["takeover_reduction"]
        cap["updated_at"] = _now_iso()
        storage.upsert("capsules", cap, "capsule_id")
        evomap_mock.report_reuse(cid, {"status": "validated" if improved else "observed", "score": result["metrics"].get("step_reduction")})
        result.setdefault("lifecycle", []).append(
            f"{cid}: confidence -> {cap['confidence']} ({'improved' if improved else 'no improvement'})"
        )
    return result


@app.get("/api/benchmarks")
def list_benchmarks() -> list[dict[str, Any]]:
    return storage.load("benchmarks")


# --------------------------------------------------------------------------- #
# Safety check (used by UI red boundary)
# --------------------------------------------------------------------------- #
@app.post("/api/safety/check")
def safety_check(body: SafetyCheckIn) -> dict[str, Any]:
    high = is_high_risk(body.action, body.target)
    return {
        "allowed": not high,
        "requires_human_confirmation": high,
        "risk_level": "high" if high else "low",
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
