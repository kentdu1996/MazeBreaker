"""Core data models for MazeBreaker v3 (P0).

All models are dataclasses and serialize to/from plain dicts so they can be
stored as JSON files (see storage.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict, is_dataclass
from typing import Any, Literal, Optional


TaskDomain = Literal[
    "saas_admin",
    "billing_invoice",
    "project_management",
    "cloud_console",
    "enterprise_workflow",
    "consumer_checkout",
]

StepStatus = Literal[
    "progress",
    "wrong_turn",
    "dead_end",
    "recovery",
    "high_risk",
    "success",
]

FailureLabel = Literal[
    "none",
    "wrong_entry",
    "misleading_cta",
    "modal_interruption",
    "hidden_settings",
    "repeated_loop",
    "dead_end",
    "recoverable_error",
    "high_risk_action",
    "human_takeover_required",
]

VerificationLevel = Literal[
    "observation",
    "reproduced",
    "human_confirmed",
    "enforced",
]


# --------------------------------------------------------------------------- #
# Task / Run / Trace
# --------------------------------------------------------------------------- #
@dataclass
class TaskSpec:
    task_id: str
    title: str
    domain: str
    target_site: str
    goal: str
    success_criteria: list[str]
    safety_constraints: list[str]
    created_at: str
    capsule_enabled: bool = False
    runtime: str = "scripted"


@dataclass
class TraceStep:
    step_id: str
    run_id: str
    index: int
    observation: str
    action: str
    result: str
    status: str
    failure_label: str
    target: Optional[str] = None
    value: Optional[str] = None
    page_signals: list[str] = field(default_factory=list)
    risk_level: str = "low"
    human_takeover: bool = False
    correction: Optional[str] = None
    screenshot_ref: Optional[str] = None
    dom_summary: Optional[str] = None
    reasoning: Optional[str] = None


@dataclass
class RunSummary:
    run_id: str
    task_id: str
    target_site: str
    mode: str  # baseline | inherited
    capsule_ids: list[str]
    success: bool
    completion_status: str  # failed | partial | success
    total_steps: int
    wrong_turns: int
    repeated_loops: int
    dead_ends: int
    human_takeovers: int
    high_risk_blocks: int
    estimated_tokens: int
    duration_seconds: float


@dataclass
class HumanCorrection:
    """A human takeover / annotation captured during a run."""

    correction_id: str
    run_id: str
    step_index: int
    reason: str
    instruction: str
    derived_field: str  # avoid | strategy | wrong_entry | safety
    verification_level: str = "observation"  # default candidate only


# --------------------------------------------------------------------------- #
# Capsule (Governed Experience Capsule)
# --------------------------------------------------------------------------- #
@dataclass
class TaskPattern:
    intent: str
    common_objects: list[str]
    success_state: str


@dataclass
class PageSignals:
    positive: list[str]
    misleading: list[str]
    risk_words: list[str]


@dataclass
class Applicability:
    scope: str  # narrow_site | broad_pattern | domain_general
    confidence: float
    best_for: list[str]
    not_for: list[str]


@dataclass
class CapsuleEvidence:
    source_runs: list[str]
    wrong_turns: list[str]
    successful_path: list[str]
    human_corrections: list[str] = field(default_factory=list)


@dataclass
class CapsuleMetrics:
    baseline_steps: int
    inherited_steps: Optional[int] = None
    wrong_turn_reduction: Optional[float] = None
    takeover_reduction: Optional[float] = None


@dataclass
class WebTaskCapsule:
    capsule_id: str
    type: str
    schema_version: str
    title: str
    domain: str
    task_pattern: TaskPattern
    triggers: list[str]
    page_signals: PageSignals
    strategy: list[str]
    avoid: list[str]
    recovery: list[str]
    safety: dict
    applicability: Applicability
    evidence: CapsuleEvidence
    metrics: CapsuleMetrics
    created_at: str
    updated_at: str
    confidence: float
    # --- v3 governance fields ---
    preconditions: list[str] = field(default_factory=list)
    verification_level: str = "observation"
    owner: str = "unassigned"
    permission_scope: str = "team:any"
    validity: Optional[str] = None  # ISO expiry, None == no expiry
    rollback_signal: list[str] = field(default_factory=list)
    version: str = "1.0.0"
    status: str = "active"  # active | deprecated | under_review


# --------------------------------------------------------------------------- #
# Match / Guidance / Benchmark
# --------------------------------------------------------------------------- #
@dataclass
class MatchResult:
    capsule_id: str
    match_score: float
    reason: str
    useful_strategies: list[str]
    safety_warnings: list[str]
    rejected: bool = False
    rejection_reason: Optional[str] = None


@dataclass
class Guidance:
    guidance_id: str
    task_id: str
    capsule_ids: list[str]
    runtime: str
    text: str
    safety_rules: list[str]
    generated_at: str


@dataclass
class BenchmarkResult:
    benchmark_id: str
    baseline_run_id: str
    inherited_run_id: str
    headline: str
    metrics: dict
    baseline: dict
    inherited: dict
    interpretation: str


# --------------------------------------------------------------------------- #
# Serialization helpers
# --------------------------------------------------------------------------- #
def to_dict(obj: Any) -> Any:
    """Recursively convert dataclasses to plain dicts."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if isinstance(obj, list):
        return [to_dict(x) for x in obj]
    return obj
