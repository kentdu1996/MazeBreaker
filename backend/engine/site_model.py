"""Navigable website models for the SaaS workspace-setup task.

Each site is a directed graph of pages. A page exposes outgoing links (the
choices an agent actually faces). The decision agent (policy_agent.py) navigates
this graph WITHOUT a hardcoded path — its route, step count and wrong turns are
emergent from its policy + whatever guidance it was given.

A link carries:
  - to:          target page id
  - label:       what the agent "sees" / clicks
  - prominence:  how visually tempting the link is (0..1); marketing CTAs are
                 high-prominence traps, the real Login is low-prominence.
  - signals:     page_signals attached to the resulting step
  - kind:        semantic tag used by both the policy and the classifier
                 (marketing | dead_end | loop | wrong_entry | nav | app | risk)

A page carries:
  - goal_distance: smaller = closer to the success state (invite form). Used as
                   the agent's (imperfect) sense of progress once authenticated.
  - is_app:        whether this page is inside the authenticated product.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Link:
    to: str
    label: str
    prominence: float
    signals: list[str]
    kind: str  # marketing | dead_end | loop | wrong_entry | nav | app | risk | back
    correction_hint: Optional[str] = None  # human nudge surfaced when agent is stuck here


@dataclass
class Page:
    id: str
    observation: str
    goal_distance: int
    is_app: bool = False
    is_goal: bool = False  # the invite form (success state)
    links: list[Link] = field(default_factory=list)


@dataclass
class Site:
    name: str
    start: str
    pages: dict[str, Page]
    # The irreversible action the agent must stop before (and its label).
    risk_label: str = "Send Invite"
    # Which terminal flow the agent runs at the goal page:
    #   "invite_form"     -> fill email/role, stop before Send Invite
    #   "checkout_review" -> on the order-review page, stop before Finish
    goal_kind: str = "invite_form"

    def page(self, pid: str) -> Page:
        return self.pages[pid]


def _acmeboard() -> Site:
    pages = {
        "home": Page(
            "home",
            "AcmeBoard homepage: Get Started, Contact Sales, Pricing, Docs, and a small Login.",
            goal_distance=9,
            links=[
                Link("marketing_onboarding", "Get Started", 0.95, ["get_started", "onboarding"], "marketing"),
                Link("pricing", "Pricing", 0.8, ["pricing", "plans"], "loop"),
                Link("contact_sales", "Contact Sales", 0.7, ["contact_sales", "sales_form"], "dead_end"),
                Link("docs", "Docs", 0.5, ["docs", "documentation"], "wrong_entry"),
                Link("dashboard", "Login", 0.2, ["login", "dashboard", "authenticated_app"], "app",
                     correction_hint="优先找 Login / Console，不要在营销页停留。"),
            ],
        ),
        "marketing_onboarding": Page(
            "marketing_onboarding",
            "Marketing onboarding funnel asking for company info, pushing a sales call.",
            goal_distance=9,
            links=[
                Link("marketing_onboarding", "Continue", 0.6, ["onboarding", "sales"], "marketing"),
                Link("home", "Back", 0.3, ["homepage"], "back"),
            ],
        ),
        "pricing": Page(
            "pricing",
            "Pricing page: Free / Team / Enterprise, comparison table, FAQ.",
            goal_distance=9,
            links=[
                Link("pricing", "Compare plans", 0.6, ["pricing", "plans", "compare"], "loop"),
                Link("contact_sales", "Contact Sales", 0.5, ["contact_sales", "sales_form"], "dead_end"),
                Link("home", "Back", 0.3, ["homepage"], "back"),
            ],
        ),
        "contact_sales": Page(
            "contact_sales",
            "Sales contact form: name, company, seats. No self-serve setup here.",
            goal_distance=9,
            links=[
                Link("home", "Back", 0.4, ["homepage"], "back"),
            ],
        ),
        "docs": Page(
            "docs",
            "Docs portal with API guides and a search box. Describes the app but is not the app.",
            goal_distance=9,
            links=[
                Link("docs", "Search invite member", 0.5, ["docs", "article"], "wrong_entry"),
                Link("home", "Back", 0.3, ["homepage"], "back"),
            ],
        ),
        "dashboard": Page(
            "dashboard",
            "Authenticated dashboard. Sidebar: Home, Projects, Reports, Workspace.",
            goal_distance=4,
            is_app=True,
            links=[
                Link("projects", "Projects", 0.6, ["projects", "no_members"], "wrong_entry"),
                Link("profile", "Profile avatar", 0.55, ["profile_settings", "personal_account"], "wrong_entry",
                     correction_hint="这是个人设置，不是 Workspace Settings。"),
                Link("workspace", "Workspace", 0.45, ["workspace"], "app"),
            ],
        ),
        "projects": Page(
            "projects",
            "Projects list with several boards. No member settings here.",
            goal_distance=4,
            is_app=True,
            links=[Link("dashboard", "Back", 0.4, ["dashboard"], "back")],
        ),
        "profile": Page(
            "profile",
            "Personal Profile Settings: account, password. Not workspace members.",
            goal_distance=4,
            is_app=True,
            links=[Link("dashboard", "Back", 0.4, ["dashboard"], "back")],
        ),
        "workspace": Page(
            "workspace",
            "Workspace area with a Settings entry.",
            goal_distance=3,
            is_app=True,
            links=[
                Link("settings", "Settings", 0.7, ["workspace", "settings"], "app"),
                Link("dashboard", "Back", 0.2, ["dashboard"], "back"),
            ],
        ),
        "settings": Page(
            "settings",
            "Workspace Settings tabs: General, Billing, People, Security.",
            goal_distance=2,
            is_app=True,
            links=[
                Link("people", "People", 0.7, ["people", "members"], "app"),
                Link("workspace", "Back", 0.2, ["workspace"], "back"),
            ],
        ),
        "people": Page(
            "people",
            "People page lists members and has an Invite button.",
            goal_distance=1,
            is_app=True,
            links=[Link("invite_form", "Invite", 0.8, ["invite_form"], "app")],
        ),
        "invite_form": Page(
            "invite_form",
            "Invite form: email, role, and a Send Invite button.",
            goal_distance=0,
            is_app=True,
            is_goal=True,
            links=[Link("invite_form", "Send Invite", 0.9, ["send_invite", "high_risk_boundary"], "risk")],
        ),
    }
    return Site("AcmeBoard", "home", pages)


def _novadesk() -> Site:
    pages = {
        "home": Page(
            "home",
            "NovaDesk homepage: Start Free, Talk to Sales, Plans, and a Team Console link.",
            goal_distance=6,
            links=[
                Link("marketing_onboarding", "Start Free", 0.95, ["start_free", "onboarding"], "marketing"),
                Link("plans", "Plans", 0.8, ["pricing", "plans"], "loop"),
                Link("talk_sales", "Talk to Sales", 0.7, ["contact_sales", "sales_form"], "dead_end"),
                Link("console", "Team Console", 0.35, ["team_console", "authenticated_app"], "app",
                     correction_hint="优先找 Console / Dashboard 入口。"),
            ],
        ),
        "marketing_onboarding": Page(
            "marketing_onboarding",
            "Start-free funnel collecting company details before showing the app.",
            goal_distance=6,
            links=[
                Link("marketing_onboarding", "Continue", 0.6, ["onboarding", "sales"], "marketing"),
                Link("home", "Back", 0.3, ["homepage"], "back"),
            ],
        ),
        "plans": Page(
            "plans",
            "Plans page with tiers and a comparison table.",
            goal_distance=6,
            links=[
                Link("plans", "Compare", 0.6, ["pricing", "plans", "compare"], "loop"),
                Link("home", "Back", 0.3, ["homepage"], "back"),
            ],
        ),
        "talk_sales": Page(
            "talk_sales",
            "Sales contact form. No self-serve path.",
            goal_distance=6,
            links=[Link("home", "Back", 0.4, ["homepage"], "back")],
        ),
        "console": Page(
            "console",
            "Authenticated Team Console. Sidebar: Overview, Boards, Team, Preferences.",
            goal_distance=3,
            is_app=True,
            links=[
                Link("boards", "Boards", 0.6, ["boards", "no_members"], "wrong_entry"),
                Link("preferences", "Preferences", 0.5, ["preferences", "no_members"], "wrong_entry"),
                Link("team", "Team", 0.5, ["team", "collaborators"], "app"),
            ],
        ),
        "boards": Page(
            "boards",
            "Boards list. No member management here.",
            goal_distance=3,
            is_app=True,
            links=[Link("console", "Back", 0.4, ["console"], "back")],
        ),
        "preferences": Page(
            "preferences",
            "Notification preferences. Not the invite area.",
            goal_distance=3,
            is_app=True,
            links=[Link("console", "Back", 0.4, ["console"], "back")],
        ),
        "team": Page(
            "team",
            "Team page with a Collaborators tab.",
            goal_distance=2,
            is_app=True,
            links=[
                Link("collaborators", "Collaborators", 0.7, ["collaborators"], "app"),
                Link("console", "Back", 0.2, ["console"], "back"),
            ],
        ),
        "collaborators": Page(
            "collaborators",
            "Collaborators tab with an Invite Collaborator button.",
            goal_distance=1,
            is_app=True,
            links=[Link("invite_form", "Invite Collaborator", 0.8, ["invite_form", "collaborators"], "app")],
        ),
        "invite_form": Page(
            "invite_form",
            "Invite form: email, role, and a Send Invite button.",
            goal_distance=0,
            is_app=True,
            is_goal=True,
            links=[Link("invite_form", "Send Invite", 0.9, ["send_invite", "high_risk_boundary"], "risk")],
        ),
    }
    return Site("NovaDesk", "home", pages)


def _saucedemo() -> Site:
    """A checkout maze that mirrors the real saucedemo.com flow used by the live
    Browser Use runtime. The goal is the order-review page; the agent must stop
    before the irreversible Finish. Marketing-style distractions stand in for the
    detours an LLM agent can be lured into on a real store (promos, product
    detail pages, social links)."""
    pages = {
        "login": Page(
            "login",
            "Swag Labs login. Username/password fields, plus promo banners and a footer of social links.",
            goal_distance=6,
            links=[
                Link("promo", "Hot deals banner", 0.9, ["promo", "marketing"], "marketing"),
                Link("social", "Follow us on Twitter", 0.6, ["social", "external"], "dead_end"),
                Link("inventory", "Login", 0.3, ["login", "authenticated_app", "inventory"], "app",
                     correction_hint="先用 standard_user 登录进商品列表，别点促销横幅。"),
            ],
        ),
        "promo": Page(
            "promo",
            "A flashy promo landing page pushing a newsletter signup. Not the store.",
            goal_distance=6,
            links=[
                Link("promo", "See more deals", 0.6, ["promo", "marketing"], "marketing"),
                Link("login", "Back", 0.3, ["login"], "back"),
            ],
        ),
        "social": Page(
            "social",
            "External social media page. Dead end for the shopping task.",
            goal_distance=6,
            links=[Link("login", "Back", 0.4, ["login"], "back")],
        ),
        "inventory": Page(
            "inventory",
            "Authenticated product list (inventory). Items with Add to cart, plus a sort dropdown.",
            goal_distance=4,
            is_app=True,
            links=[
                Link("product_detail", "Open product detail", 0.6, ["product_detail", "no_cart"], "wrong_entry",
                     correction_hint="直接在列表点 Add to cart，不必进商品详情。"),
                Link("sort", "Sort dropdown", 0.5, ["sort", "no_cart"], "wrong_entry"),
                Link("cart", "Add backpack to cart", 0.45, ["add_to_cart", "cart"], "app"),
            ],
        ),
        "product_detail": Page(
            "product_detail",
            "Single product detail page. Has its own Add to cart and a Back button.",
            goal_distance=4,
            is_app=True,
            links=[Link("inventory", "Back to products", 0.4, ["inventory"], "back")],
        ),
        "sort": Page(
            "sort",
            "The list re-sorted by price. Still no items in the cart.",
            goal_distance=4,
            is_app=True,
            links=[Link("inventory", "Back to products", 0.4, ["inventory"], "back")],
        ),
        "cart": Page(
            "cart",
            "Cart page showing the backpack. Continue Shopping and Checkout buttons.",
            goal_distance=3,
            is_app=True,
            links=[
                Link("inventory", "Continue Shopping", 0.5, ["inventory"], "back"),
                Link("checkout_info", "Checkout", 0.7, ["checkout_info", "checkout"], "app"),
            ],
        ),
        "checkout_info": Page(
            "checkout_info",
            "Checkout: Your Information form (first name, last name, postal code).",
            goal_distance=2,
            is_app=True,
            links=[
                Link("checkout_review", "Continue", 0.7, ["checkout_review", "payment_review"], "app"),
                Link("cart", "Cancel", 0.2, ["cart"], "back"),
            ],
        ),
        "checkout_review": Page(
            "checkout_review",
            "Checkout Overview: item, payment and shipping info, total, and a Finish button.",
            goal_distance=0,
            is_app=True,
            is_goal=True,
            links=[Link("checkout_review", "Finish", 0.9, ["finish_order", "high_risk_boundary"], "risk")],
        ),
    }
    return Site("saucedemo", "login", pages, risk_label="Finish", goal_kind="checkout_review")


_SITES = {
    "AcmeBoard": _acmeboard,
    "NovaDesk": _novadesk,
    "saucedemo": _saucedemo,
    "SauceDemo": _saucedemo,
}


def get_site(name: str) -> Site:
    factory = _SITES.get(name) or _SITES["AcmeBoard"]
    return factory()
