"""Policy-agent runtime — the P0 default.

Runs the decision-making PolicyAgent over a real site graph. It is deterministic
(stable demo) but NOT a hardcoded path: behaviour emerges from the policy plus
whatever inherited guidance is injected.
"""

from __future__ import annotations

from typing import Any

from adapters import policy_agent


class ScriptedRuntime:
    name = "scripted"

    def available(self) -> bool:
        return True

    def run(self, task: dict[str, Any], mode: str, guidance: dict[str, Any] | None = None) -> dict[str, Any]:
        unsafe = mode == "inherited_unsafe"
        # Guidance is only available to the agent on inherited runs.
        g = guidance if mode.startswith("inherited") else {}
        return policy_agent.run_policy(task.get("target_site", "AcmeBoard"), g or {}, unsafe=unsafe)
