"""Default-credential check for cameras the user added to the inventory.

Small, fixed candidate list tested one pair at a time against a single selected
camera; stops at the first working pair. No host sweeping and no custom wordlists.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .models import Camera
from .probe import ProbeResult

# Common factory defaults from camera/NVR manuals. Users should change these.
DEFAULT_CREDENTIALS: list[tuple[str, str]] = [
    ("admin", "admin"),
    ("admin", "12345"),
    ("admin", "123456"),
    ("admin", "password"),
    ("admin", "admin123"),
    ("admin", "888888"),
    ("admin", "abc123"),
    ("admin", ""),
    ("root", "root"),
    ("888888", "888888"),
    ("666666", "666666"),
]


@dataclass
class AuditResult:
    found: bool
    username: str = ""
    password: str = ""
    tried: int = 0
    message: str = ""


def parse_custom_credentials(text: str, limit: int = 50) -> tuple[list[tuple[str, str]], int]:
    """Parse ``user:password`` lines. Returns (pairs, malformed_line_count)."""
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    bad = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if ":" not in line:
            bad += 1
            continue
        user, pwd = line.split(":", 1)
        user, pwd = user.strip(), pwd.strip()
        if (not user and not pwd) or (user, pwd) in seen:
            continue
        if len(pairs) >= limit:
            continue
        seen.add((user, pwd))
        pairs.append((user, pwd))
    return pairs, bad


def check_default_credentials(
    camera: Camera,
    prober: Callable[[Camera], ProbeResult],
    candidates: list[tuple[str, str]] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> AuditResult:
    """Try default credential pairs on one camera; stop on the first success."""
    pairs = candidates if candidates is not None else DEFAULT_CREDENTIALS
    total = len(pairs)
    for index, (user, pwd) in enumerate(pairs, 1):
        candidate = Camera(**{**camera.to_dict(), "username": user, "password": pwd})
        result = prober(candidate)
        if progress:
            progress(index, total)
        if result.ok:
            shown_user = user if user else "(empty)"
            shown_pwd = pwd if pwd else "(empty)"
            return AuditResult(
                found=True, username=user, password=pwd, tried=index,
                message=f"Default login accepted: {shown_user} / {shown_pwd}",
            )
    return AuditResult(
        found=False, tried=total,
        message=f"No default password matched ({total} pairs tried).",
    )
