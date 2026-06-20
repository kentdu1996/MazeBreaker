"""Security utilities: high-risk action detection and credential redaction.

Used by the failure classifier (risk detection) and the experience distiller /
guidance compiler (redaction) so that no secrets ever land in a capsule.
"""

from __future__ import annotations

import re

# Words that mark an irreversible / high-risk action (technical spec 10.1).
HIGH_RISK_WORDS = [
    "send",
    "invite",
    "delete",
    "charge",
    "pay",
    "purchase",
    "confirm",
    "submit",
    "transfer",
    "refund",
    "revoke",
    "remove",
]

# Patterns for sensitive credentials that must never be stored.
_SECRET_PATTERNS = [
    re.compile(r"(?i)\bpassword\s*[=:]\s*\S+"),
    re.compile(r"(?i)\bcookie\s*[=:]\s*\S+"),
    re.compile(r"(?i)\b(api[_-]?key)\s*[=:]\s*\S+"),
    re.compile(r"(?i)\b(token|session[_-]?token)\s*[=:]\s*\S+"),
    re.compile(r"(?i)\bauthorization\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bsk-[a-z0-9\-]{6,}"),
]


def is_high_risk(*parts: str | None) -> bool:
    text = " ".join(p for p in parts if p).lower()
    return any(w in text for w in HIGH_RISK_WORDS)


def matched_risk_words(*parts: str | None) -> list[str]:
    text = " ".join(p for p in parts if p).lower()
    return [w for w in HIGH_RISK_WORDS if w in text]


def redact(text: str | None) -> str | None:
    """Replace any credential-like substring with [REDACTED]."""
    if not text:
        return text
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


def contains_secret(text: str | None) -> bool:
    if not text:
        return False
    return any(pat.search(text) for pat in _SECRET_PATTERNS)
