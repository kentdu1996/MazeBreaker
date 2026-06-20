"""Runtime adapter registry.

A runtime adapter turns a (task, mode) into a raw scenario dict of the shape
expected by trace_normalizer.normalize:

    {
        "steps": [ <raw step dict>, ... ],
        "completion_status": "partial" | "success" | "failed",
        "estimated_tokens": int,
        "duration_seconds": float,
        "safety_breached": bool,
    }

P0 ships the deterministic `scripted` runtime. The `stagehand` and `browser_use`
adapters are real integration points: if their SDK + an API key are present they
drive a live browser, otherwise they transparently fall back to the scripted
runtime so the demo never breaks.
"""

from __future__ import annotations

from typing import Any, Protocol


class RuntimeAdapter(Protocol):
    name: str

    def available(self) -> bool: ...

    def run(self, task: dict[str, Any], mode: str, guidance: dict[str, Any] | None = None) -> dict[str, Any]: ...


# Lazy import to avoid hard deps at module load.
def _registry() -> dict[str, "RuntimeAdapter"]:
    from adapters.scripted_runtime import ScriptedRuntime
    from adapters.stagehand_adapter import StagehandAdapter
    from adapters.browser_use_adapter import BrowserUseAdapter

    adapters: list[RuntimeAdapter] = [
        ScriptedRuntime(),
        StagehandAdapter(),
        BrowserUseAdapter(),
    ]
    return {a.name: a for a in adapters}


def list_runtimes() -> list[dict[str, Any]]:
    out = []
    for name, a in _registry().items():
        out.append({"name": name, "available": a.available()})
    return out


def run(
    task: dict[str, Any],
    mode: str,
    runtime: str = "scripted",
    guidance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a task on the requested runtime, falling back to scripted if the
    requested runtime is unavailable OR if a live run fails for any reason
    (network error, no usable plan, LLM error, timeout). `guidance` is the
    machine-readable inherited guidance injected into the agent on inherited
    runs."""
    reg = _registry()
    scripted = reg["scripted"]
    adapter = reg.get(runtime) or scripted

    if adapter is not scripted and adapter.available():
        try:
            scenario = adapter.run(task, mode, guidance)
            scenario["runtime_used"] = adapter.name
            return scenario
        except Exception as exc:  # noqa: BLE001 — any live failure -> safe fallback
            scenario = scripted.run(task, mode, guidance)
            scenario["runtime_used"] = scripted.name
            scenario["fallback_from"] = adapter.name
            scenario["fallback_reason"] = f"{type(exc).__name__}: {exc}"
            return scenario

    scenario = scripted.run(task, mode, guidance)
    scenario["runtime_used"] = scripted.name
    return scenario
