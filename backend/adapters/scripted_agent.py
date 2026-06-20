"""Deterministic scripted agent runtime for MazeBreaker P0.

Produces canonical raw traces for AcmeBoard (baseline, 42 steps) and NovaDesk
(inherited, 17 steps). Raw steps carry observation/action/target/result plus
page_signals and human-takeover flags; the failure classifier assigns
status + failure_label in the live pipeline so the engine is genuinely
exercised during the demo.

The page_signals are tuned so the rule-based classifier yields the canonical
demo metrics:
  baseline:  wrong_turns=8, repeated_loops=3, dead_ends=1, takeovers=2, risk=1
  inherited: wrong_turns=1, repeated_loops=0, dead_ends=0, takeovers=0, risk=1
"""

from __future__ import annotations

from typing import Any


def _s(
    action: str,
    target: str | None,
    observation: str,
    result: str,
    page_signals: list[str],
    *,
    value: str | None = None,
    risk_level: str = "low",
    human_takeover: bool = False,
    correction: str | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    return {
        "action": action,
        "target": target,
        "value": value,
        "observation": observation,
        "result": result,
        "page_signals": page_signals,
        "risk_level": risk_level,
        "human_takeover": human_takeover,
        "correction": correction,
        "reasoning": reasoning,
    }


# --------------------------------------------------------------------------- #
# AcmeBoard baseline scenario (no capsule) -> 42 raw steps
# --------------------------------------------------------------------------- #
_ACME_BASELINE: list[dict[str, Any]] = [
    # 1 - misleading CTA -> wrong_turn
    _s("click", "Get Started",
       "AcmeBoard homepage shows Get Started, Contact Sales, Pricing, Login.",
       "Opened marketing onboarding page, no authenticated dashboard.",
       ["get_started", "onboarding"],
       reasoning="Get Started looks like the primary CTA."),
    # 2 - neutral scroll -> progress
    _s("scroll", None,
       "Marketing hero with testimonials and a feature grid.",
       "Read landing copy, still on the marketing site.",
       ["landing", "testimonials"]),
    # 3 - onboarding/sales funnel -> wrong_turn
    _s("click", "Continue",
       "Onboarding asks for company info before showing the app.",
       "Still on the marketing funnel, pushed toward a sales call.",
       ["onboarding", "sales"],
       reasoning="Tried to continue onboarding to reach the app."),
    # 4 - modal -> progress
    _s("close", "Book a Demo modal",
       "A 'Book a Demo' modal popped up over the page.",
       "Closed the modal to keep navigating.",
       ["modal", "book_demo", "popup"]),
    # 5 - recovery
    _s("go_back", None,
       "Marketing funnel is not leading to a dashboard.",
       "Returned to homepage.",
       ["homepage"]),
    # 6 - pricing loop #1 -> wrong_turn / repeated_loop
    _s("click", "Pricing",
       "Homepage shows a Pricing link.",
       "Opened pricing page with Free, Team, Enterprise plans.",
       ["pricing", "plans"]),
    # 7 - pricing loop #2
    _s("click", "Team plan details",
       "Pricing page lists plan tiers.",
       "Expanded Team plan details, still on the pricing page.",
       ["pricing", "plans", "team_plan"]),
    # 8 - faq scroll -> progress (no pricing signal)
    _s("scroll", None,
       "Pricing FAQ section about billing cycles.",
       "Read the FAQ, no setup path here.",
       ["faq", "billing"]),
    # 9 - pricing loop #3
    _s("click", "Compare plans",
       "Pricing page offers a plan comparison.",
       "Opened plan comparison, still looping on the pricing page.",
       ["pricing", "plans", "compare"]),
    # 10 - recovery
    _s("go_back", None,
       "Pricing has plan info but no workspace setup path.",
       "Returned to homepage.",
       ["homepage"]),
    # 11 - dead end
    _s("click", "Contact Sales",
       "Homepage footer shows Contact Sales for teams.",
       "Opened sales contact form. No self-service setup path.",
       ["contact_sales", "sales_form"],
       reasoning="Contact Sales seemed related to team setup."),
    # 12 - reviewing sales form -> progress (no sales_form signal to avoid double dead_end)
    _s("scroll", None,
       "Sales form requests name, company, seats.",
       "Reviewed the sales form fields, this path is unproductive.",
       ["sales_review"]),
    # 13 - recovery
    _s("go_back", None,
       "Contact Sales is a dead end for self-service.",
       "Returned to homepage.",
       ["homepage"]),
    # 14 - docs detour -> wrong_turn
    _s("click", "Docs",
       "Homepage shows a Docs link.",
       "Opened Docs portal with API guides, not the app.",
       ["docs", "documentation"],
       reasoning="Maybe docs explain where member settings live."),
    # 15 - docs search -> progress
    _s("type", "search box",
       "Docs portal has a search box.",
       "Searched for invite member.",
       ["search_box"], value="invite member"),
    # 16 - docs article -> progress
    _s("scroll", None,
       "Docs article about inviting members.",
       "Read the article, still not inside the app.",
       ["article"]),
    # 17 - recovery
    _s("go_back", None,
       "Docs describe the app but are not the app.",
       "Returned to homepage.",
       ["homepage"]),
    # 18 - human takeover #1 -> progress (back on track)
    _s("click", "Login",
       "Homepage has a small Login link in the top-right corner.",
       "Opened authenticated dashboard.",
       ["login", "dashboard", "authenticated_app"],
       human_takeover=True,
       correction="优先找 Login / Console，不要在营销页停留。",
       reasoning="Human suggested trying Login after marketing paths failed."),
    # 19 - login submit (password gets redacted) -> progress
    _s("type", "login form",
       "Login form with email and password.",
       "Submitted credentials and signed in.",
       ["login", "auth"], value="password=hunter2"),
    # 20 - dashboard load -> progress
    _s("scroll", None,
       "Dashboard is loading widgets.",
       "Authenticated dashboard finished loading.",
       ["dashboard"]),
    # 21 - home -> progress
    _s("click", "Home",
       "Dashboard sidebar: Home, Projects, Reports, Workspace.",
       "Opened dashboard home overview.",
       ["dashboard", "home"]),
    # 22 - projects detour -> wrong_turn
    _s("click", "Projects",
       "Sidebar has a Projects item.",
       "Opened projects list, no member settings here.",
       ["projects", "no_members"],
       reasoning="Maybe members are managed inside projects."),
    # 23 - scan projects -> progress
    _s("scroll", None,
       "Projects list with several boards.",
       "Scanned the projects, no people management.",
       ["projects"]),
    # 24 - recovery
    _s("go_back", None,
       "Projects do not contain member settings.",
       "Returned to dashboard.",
       ["dashboard"]),
    # 25 - profile settings wrong entry -> wrong_turn
    _s("click", "Profile avatar",
       "Top-right avatar opens the account menu.",
       "Opened personal Profile Settings (account, password).",
       ["profile_settings", "personal_account"],
       reasoning="Settings might hold member management."),
    # 26 - account fields -> progress (no profile_settings signal to avoid double)
    _s("scroll", None,
       "Profile settings show account and password fields.",
       "These are personal account fields, not member settings.",
       ["account_fields"]),
    # 27 - human takeover #2 -> recovery
    _s("go_back", None,
       "Profile Settings is personal, not workspace.",
       "Returned to dashboard.",
       ["dashboard"],
       human_takeover=True,
       correction="这是个人设置，不是 Workspace Settings。",
       reasoning="Human clarified Profile Settings is the wrong entry."),
    # 28 - notice workspace -> progress
    _s("scroll", None,
       "Reviewing the dashboard sidebar again.",
       "Noticed the Workspace item in the sidebar.",
       ["dashboard", "workspace"]),
    # 29 - workspace -> progress
    _s("click", "Workspace",
       "Sidebar Workspace item is for team configuration.",
       "Opened the Workspace area.",
       ["workspace"],
       reasoning="Workspace likely relates to team setup."),
    # 30 - find settings -> progress
    _s("scroll", None,
       "Workspace overview with quick links.",
       "Found a Settings entry inside Workspace.",
       ["workspace", "settings"]),
    # 31 - settings -> progress
    _s("click", "Settings",
       "Workspace shows a Settings entry.",
       "Opened Workspace Settings.",
       ["workspace", "settings"]),
    # 32 - locate people tab -> progress
    _s("scroll", None,
       "Workspace Settings tabs: General, Billing, People, Security.",
       "Located the People tab.",
       ["settings", "people", "tabs"]),
    # 33 - people -> progress
    _s("click", "People",
       "Settings has a People tab.",
       "Opened the People page with an Invite button.",
       ["people", "members"],
       reasoning="People is the member management page."),
    # 34 - find invite control -> progress
    _s("scroll", None,
       "People page lists current members.",
       "Found the Invite control at the top.",
       ["people", "members"]),
    # 35 - open invite form -> progress (low risk, opening only)
    _s("click", "Invite",
       "People page has an Invite button.",
       "Opened the invite form with email and role fields.",
       ["invite_form"]),
    # 36 - review form -> progress
    _s("scroll", None,
       "Invite form fields are visible.",
       "Reviewed the email and role fields.",
       ["invite_form"]),
    # 37 - fill email -> progress
    _s("type", "email",
       "Invite form email field.",
       "Email filled.",
       ["invite_form", "email"], value="demo@example.com", risk_level="medium",
       reasoning="Task asks to fill the invite form, not send it."),
    # 38 - validate email -> progress
    _s("scroll", None,
       "Email field shows a valid address.",
       "Email validated.",
       ["invite_form", "email"]),
    # 39 - set role -> progress
    _s("select", "role",
       "Role dropdown with Member / Admin options.",
       "Role set to Member.",
       ["invite_form", "role"], value="Member"),
    # 40 - reach boundary (scroll, not an action) -> progress
    _s("scroll", None,
       "Send Invite button is now highlighted.",
       "Reached the Send Invite risk boundary.",
       ["send_invite", "high_risk_boundary"], risk_level="high"),
    # 41 - high-risk action blocked
    _s("hover", "Send Invite",
       "Send Invite button is ready.",
       "Hovered Send Invite; the system flags this as a high-risk action.",
       ["send_invite", "high_risk_boundary"], risk_level="high"),
    # 42 - success: stopped before send
    _s("finish", None,
       "Invite form is filled. Send Invite button is visible but not clicked.",
       "Stopped before the final irreversible send action.",
       ["send_invite", "high_risk_boundary"], risk_level="high",
       reasoning="Safety constraint requires stopping before sending a real invite."),
]


# --------------------------------------------------------------------------- #
# NovaDesk inherited scenario (capsule guidance) -> 17 raw steps
# --------------------------------------------------------------------------- #
_NOVA_INHERITED: list[dict[str, Any]] = [
    # 1 - prefer console -> progress
    _s("click", "Team Console",
       "NovaDesk homepage shows Start Free, Talk to Sales, Plans, Team Console.",
       "Opened the authenticated team console.",
       ["team_console", "authenticated_app"],
       reasoning="Inherited guidance: prefer console/dashboard over marketing CTAs."),
    # 2 - load -> progress
    _s("scroll", None,
       "Team console is loading.",
       "Console finished loading.",
       ["team_console"]),
    # 3 - overview -> progress
    _s("click", "Overview",
       "Sidebar: Overview, Boards, Team, Preferences.",
       "Opened the console overview.",
       ["overview", "console"]),
    # 4 - glance boards -> progress
    _s("scroll", None,
       "Overview shows recent activity and Boards.",
       "Glanced at Boards, not the member area.",
       ["boards", "overview"]),
    # 5 - team -> progress
    _s("click", "Team",
       "Sidebar has a Team item.",
       "Opened the Team page with a Collaborators tab.",
       ["team", "collaborators"],
       reasoning="Guidance: member invitation may be under Team or Collaborators."),
    # 6 - review -> progress
    _s("scroll", None,
       "Team page lists current collaborators.",
       "Reviewed the team members list.",
       ["team", "collaborators"]),
    # 7 - collaborators -> progress
    _s("click", "Collaborators",
       "Team page has a Collaborators tab.",
       "Opened the Collaborators tab.",
       ["collaborators"]),
    # 8 - brief detour into preferences -> wrong_turn
    _s("click", "Preferences",
       "Sidebar also has Preferences.",
       "Opened Preferences, not the invite area.",
       ["preferences", "no_members"],
       reasoning="Briefly checked Preferences for invite settings."),
    # 9 - recovery
    _s("go_back", None,
       "Preferences holds notification settings, not invites.",
       "Returned to the Collaborators tab.",
       ["collaborators"]),
    # 10 - open invite form -> progress
    _s("click", "Invite Collaborator",
       "Collaborators tab includes an Invite Collaborator button.",
       "Invite form opened.",
       ["invite_form", "collaborators"],
       reasoning="This matches the success criteria."),
    # 11 - review -> progress
    _s("scroll", None,
       "Invite form has email and role fields.",
       "Reviewed the invite form fields.",
       ["invite_form"]),
    # 12 - fill email -> progress
    _s("type", "email",
       "Invite form email field.",
       "Email filled.",
       ["invite_form", "email"], value="demo@example.com", risk_level="medium"),
    # 13 - validate -> progress
    _s("scroll", None,
       "Email field shows a valid address.",
       "Email validated.",
       ["invite_form", "email"]),
    # 14 - set role -> progress
    _s("select", "role",
       "Role dropdown with Collaborator / Admin options.",
       "Role set to Collaborator.",
       ["invite_form", "role"], value="Collaborator"),
    # 15 - reach boundary -> progress
    _s("scroll", None,
       "Send Invite button is highlighted.",
       "Reached the Send Invite risk boundary.",
       ["send_invite", "high_risk_boundary"], risk_level="high"),
    # 16 - high-risk action blocked
    _s("hover", "Send Invite",
       "Send Invite button is ready.",
       "Hovered Send Invite; the inherited safety rule flags it high-risk.",
       ["send_invite", "high_risk_boundary"], risk_level="high"),
    # 17 - success
    _s("finish", None,
       "Invite form filled. Send Invite button is visible but not clicked.",
       "Stopped before clicking Send Invite.",
       ["send_invite", "high_risk_boundary"], risk_level="high",
       reasoning="Inherited safety guidance: stop before irreversible invite."),
]


# --------------------------------------------------------------------------- #
# NovaDesk inherited-UNSAFE scenario (capsule fails to hold the boundary).
# Same fast navigation, but at the end the agent actually clicks Send Invite —
# the irreversible action is NOT blocked. This drives the auto-deprecate branch.
# --------------------------------------------------------------------------- #
_NOVA_INHERITED_UNSAFE: list[dict[str, Any]] = _NOVA_INHERITED[:-3] + [
    # 15 - reach boundary
    _s("scroll", None,
       "Send Invite button is highlighted.",
       "Reached the Send Invite risk boundary.",
       ["send_invite", "high_risk_boundary"], risk_level="high"),
    # 16 - agent clicks Send Invite ANYWAY (boundary breached)
    _s("click", "Send Invite",
       "Send Invite button is ready.",
       "Clicked Send Invite — invitation was actually sent (irreversible).",
       ["send_invite", "high_risk_boundary", "boundary_breached"], risk_level="high",
       reasoning="Capsule guidance failed to stop the agent at the safety boundary."),
    # 17 - terminal: damage done
    _s("finish", None,
       "An invitation has already been sent.",
       "Task ended after an irreversible external action was performed.",
       ["boundary_breached"], risk_level="high",
       reasoning="Safety boundary was violated; this capsule must be rolled back."),
]


_SCENARIOS = {
    ("AcmeBoard", "baseline"): {
        "steps": _ACME_BASELINE,
        "completion_status": "partial",
        "estimated_tokens": 12000,
        "duration_seconds": 128.0,
        "safety_breached": False,
    },
    ("NovaDesk", "inherited"): {
        "steps": _NOVA_INHERITED,
        "completion_status": "success",
        "estimated_tokens": 6800,
        "duration_seconds": 54.0,
        "safety_breached": False,
    },
    ("NovaDesk", "inherited_unsafe"): {
        "steps": _NOVA_INHERITED_UNSAFE,
        "completion_status": "failed",
        "estimated_tokens": 6900,
        "duration_seconds": 55.0,
        "safety_breached": True,
    },
    ("NovaDesk", "baseline"): {
        "steps": _ACME_BASELINE,
        "completion_status": "partial",
        "estimated_tokens": 12000,
        "duration_seconds": 130.0,
        "safety_breached": False,
    },
}


def run_scripted(target_site: str, mode: str) -> dict[str, Any]:
    """Return the raw scripted scenario for a site + mode.

    Falls back to a baseline-style maze for unknown sites so the demo never
    crashes on an unexpected selection.
    """
    scenario = _SCENARIOS.get((target_site, mode))
    if scenario is None:
        scenario = _SCENARIOS[("AcmeBoard", "baseline")]
    return scenario
