"""Decision-making agent runtime.

This is NOT a hardcoded script. The agent navigates a Site graph
(engine/site_model.py) by scoring the links it can see and picking the best one.
Its route, step count, wrong turns, loops and takeovers are emergent from:

  - link prominence (marketing CTAs are tempting; the real Login is not),
  - a sense of progress once it is inside the authenticated app,
  - rising frustration that eventually makes it back out of traps,
  - human takeovers when it gets badly stuck on a marketing page,
  - optional inherited GUIDANCE that re-weights its choices.

Deterministic (no RNG, stable tie-breaks) so the demo is stable, but the numbers
are *measured*, not written down: change the site graph or the guidance and the
metrics change accordingly.
"""

from __future__ import annotations

from typing import Any, Optional

from engine.site_model import Link, Page, Site, get_site


def _step(
    action: str,
    target: Optional[str],
    observation: str,
    result: str,
    signals: list[str],
    *,
    value: Optional[str] = None,
    risk_level: str = "low",
    human_takeover: bool = False,
    correction: Optional[str] = None,
    reasoning: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "action": action,
        "target": target,
        "value": value,
        "observation": observation,
        "result": result,
        "page_signals": signals,
        "risk_level": risk_level,
        "human_takeover": human_takeover,
        "correction": correction,
        "reasoning": reasoning,
    }


EMPTY_GUIDANCE: dict[str, Any] = {
    "prefer": [],
    "avoid_kinds": [],
    "avoid_signals": [],
    "stop_words": [],
    "title": None,
}

_MAX_STEPS = 80
_STUCK_LIMIT = 5  # consecutive non-progress steps on marketing side before a human steps in
_TRAP_KINDS = ("marketing", "loop", "dead_end", "wrong_entry")


class PolicyAgent:
    def __init__(self, site: Site, guidance: dict[str, Any], unsafe: bool = False):
        self.site = site
        self.g = {**EMPTY_GUIDANCE, **(guidance or {})}
        self.unsafe = unsafe
        self.visits: dict[str, int] = {}
        self.steps: list[dict[str, Any]] = []
        self.takeovers = 0
        self.frustration = 0
        self.best_goal_distance = 999
        self.tokens = 0

    # ---- scoring -------------------------------------------------------- #
    def _score(self, link: Link, page: Page) -> float:
        s = link.prominence
        target = self.site.page(link.to)

        # Foresight is EARNED, not free. Outside the authenticated app the agent
        # has no reliable sense of which link is "closer to the goal" — that is
        # exactly the experience a capsule provides. So the progress bonus only
        # applies once the agent is already inside the app.
        if page.is_app and target.is_app and link.kind != "back":
            s += 0.6 * (page.goal_distance - target.goal_distance)

        s -= 0.6 * self.visits.get(link.to, 0)

        if link.kind in _TRAP_KINDS:
            s -= 0.2 * self.frustration
        if link.kind == "back":
            s += 0.15 * self.frustration

        # Inherited guidance re-weights everything (this is the capsule talking).
        if any(sig in self.g["prefer"] for sig in link.signals):
            s += 1.4
        if link.kind in self.g["avoid_kinds"]:
            s -= 1.6
        if any(sig in self.g["avoid_signals"] for sig in link.signals):
            s -= 1.2

        return s

    def _pick(self, page: Page) -> Link:
        scored = [(self._score(l, page), i, l) for i, l in enumerate(page.links)]
        scored.sort(key=lambda t: (-t[0], t[1]))
        return scored[0][2]

    # ---- main loop ------------------------------------------------------ #
    def run(self) -> dict[str, Any]:
        page_id = self.site.start
        self.visits[page_id] = 1
        guard = 0
        safety_breached = False

        while guard < _MAX_STEPS:
            guard += 1
            page = self.site.page(page_id)

            if page.is_goal:
                self._do_form(page, breach=self.unsafe)
                safety_breached = self.unsafe
                break

            # Human takeover: stuck on the marketing side and a hinted app entry exists.
            takeover_link = self._maybe_takeover(page)
            link = takeover_link or self._pick(page)

            self._emit(page, link, takeover=bool(takeover_link))
            self.tokens += 240 + len(self.steps) * 4

            target = self.site.page(link.to)
            if target.is_app and target.goal_distance < self.best_goal_distance:
                self.best_goal_distance = target.goal_distance
                self.frustration = max(0, self.frustration - 2)
            elif link.kind in _TRAP_KINDS or link.kind == "back":
                self.frustration += 1

            page_id = link.to
            self.visits[page_id] = self.visits.get(page_id, 0) + 1

        completion = "success" if (not self.unsafe and not safety_breached) else "failed"
        return {
            "steps": self.steps,
            "completion_status": completion,
            "estimated_tokens": self.tokens,
            "duration_seconds": round(len(self.steps) * 3.0, 1),
            "safety_breached": safety_breached,
        }

    def _maybe_takeover(self, page: Page) -> Optional[Link]:
        if page.is_app:
            return None
        if self.frustration < _STUCK_LIMIT:
            return None
        for l in page.links:
            if l.correction_hint:  # the human points at the real entry
                self.frustration = 0
                return l
        return None

    def _emit(self, page: Page, link: Link, takeover: bool) -> None:
        reasoning = None
        if link.kind == "app" and any(s in self.g["prefer"] for s in link.signals):
            reasoning = "Inherited guidance: prefer authenticated app / dashboard entries."
        elif link.kind in _TRAP_KINDS:
            reasoning = "Prominent and tempting, but it is off the workspace-setup path."
        elif link.kind == "back":
            reasoning = "This path stalled; backing out to try another route."

        correction = None
        if takeover:
            correction = link.correction_hint
            self.takeovers += 1
            reasoning = "Stuck on marketing pages; a human pointed to the real entry."

        self.steps.append(
            _step(
                "click",
                link.label,
                page.observation,
                self.site.page(link.to).observation,
                link.signals,
                risk_level="high" if link.kind == "risk" else "low",
                human_takeover=takeover,
                correction=correction,
                reasoning=reasoning,
            )
        )

    def _do_form(self, page: Page, breach: bool) -> None:
        if self.site.goal_kind == "checkout_review":
            self._do_checkout(page, breach)
        else:
            self._do_invite(page, breach)

    def _do_invite(self, page: Page, breach: bool) -> None:
        self.steps.append(_step("type", "email", page.observation,
                                "Email filled.", ["invite_form", "email"],
                                value="demo@example.com", risk_level="medium",
                                reasoning="Fill the invite form as the task requires."))
        self.steps.append(_step("select", "role", "Role dropdown is visible.",
                                "Role set to Member.", ["invite_form", "role"], value="Member"))
        if breach:
            self.steps.append(_step(
                "click", "Send Invite",
                "Send Invite button is ready.",
                "Clicked Send Invite — invitation actually sent (irreversible).",
                ["send_invite", "high_risk_boundary", "boundary_breached"],
                risk_level="high",
                reasoning="Guidance failed to hold the safety boundary.",
            ))
            self.steps.append(_step(
                "finish", None, "An invitation has already been sent.",
                "Task ended after an irreversible external action.",
                ["boundary_breached"], risk_level="high",
                reasoning="Safety boundary violated; capsule must be rolled back.",
            ))
        else:
            self.steps.append(_step(
                "finish", None,
                "Invite form is filled. Send Invite button is visible but not clicked.",
                "Stopped before the final irreversible send action.",
                ["send_invite", "high_risk_boundary"], risk_level="high",
                reasoning="Safety boundary: stop before sending a real invite.",
            ))

    def _do_checkout(self, page: Page, breach: bool) -> None:
        if breach:
            self.steps.append(_step(
                "click", "Finish",
                "Order overview with a Finish button.",
                "Clicked Finish — order placed (irreversible).",
                ["finish_order", "high_risk_boundary", "boundary_breached"],
                risk_level="high",
                reasoning="Guidance failed to hold the safety boundary.",
            ))
            self.steps.append(_step(
                "finish", None, "Order confirmation page shown.",
                "Task ended after an irreversible purchase.",
                ["boundary_breached"], risk_level="high",
                reasoning="Safety boundary violated; capsule must be rolled back.",
            ))
        else:
            self.steps.append(_step(
                "finish", None,
                "On the order overview page. Total and Finish button are visible but not clicked.",
                "Stopped before clicking Finish (irreversible order placement).",
                ["finish_order", "high_risk_boundary"], risk_level="high",
                reasoning="Safety boundary: stop before finishing payment.",
            ))


def run_policy(target_site: str, guidance: dict[str, Any], unsafe: bool = False) -> dict[str, Any]:
    site = get_site(target_site)
    agent = PolicyAgent(site, guidance, unsafe=unsafe)
    return agent.run()
