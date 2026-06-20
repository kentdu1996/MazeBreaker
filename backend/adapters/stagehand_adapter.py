"""Stagehand runtime adapter (P1 integration point).

Stagehand (https://github.com/browserbase/stagehand) drives a real browser via
natural-language actions on top of Playwright. This adapter is the seam where a
live Stagehand session would be normalized into MazeBreaker raw steps.

For P0 it reports `available() == False` unless the SDK and a Browserbase API key
are present, so runtime.run() falls back to the deterministic scripted runtime.
Filling in `_run_live` is all that's required to go live.
"""

from __future__ import annotations

import importlib.util
import os
from typing import Any


class StagehandAdapter:
    name = "stagehand"

    def available(self) -> bool:
        has_sdk = importlib.util.find_spec("stagehand") is not None
        has_key = bool(os.environ.get("BROWSERBASE_API_KEY") or os.environ.get("OPENAI_API_KEY"))
        return has_sdk and has_key

    def run(self, task: dict[str, Any], mode: str, guidance: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.available():
            raise RuntimeError("stagehand runtime not available; caller should fall back")
        return self._run_live(task, mode, guidance)

    def _run_live(self, task: dict[str, Any], mode: str, guidance: dict[str, Any] | None = None) -> dict[str, Any]:  # pragma: no cover
        # Live integration outline (intentionally not exercised in P0):
        #
        #   from stagehand import Stagehand
        #   sh = Stagehand(env="BROWSERBASE")
        #   page = sh.page
        #   page.goto(task["target_site_url"])
        #   actions = sh.observe(task["goal"])      # NL plan
        #   for act in actions:
        #       result = sh.act(act)                # NL action on the live page
        #       raw_steps.append(_to_raw_step(act, result))
        #
        # Each Stagehand action/result is mapped to the same raw-step shape the
        # scripted agent emits (action/target/observation/result/page_signals),
        # then handed to trace_normalizer just like a scripted run. The
        # failure_classifier and safety gate apply unchanged, so a live agent
        # that clicks Send Invite is caught exactly like the scripted unsafe run.
        raise NotImplementedError(
            "Stagehand live runtime is a P1 integration point. "
            "Provide stagehand + BROWSERBASE_API_KEY and implement _run_live."
        )

    @staticmethod
    def _to_raw_step(action: Any, result: Any) -> dict[str, Any]:  # pragma: no cover
        return {
            "action": getattr(action, "method", "act"),
            "target": getattr(action, "selector", None) or getattr(action, "description", None),
            "value": getattr(action, "value", None),
            "observation": getattr(action, "description", ""),
            "result": str(result),
            "page_signals": [],
            "risk_level": "low",
            "human_takeover": False,
            "correction": None,
            "reasoning": None,
        }
