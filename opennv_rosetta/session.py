"""Explicit transaction boundaries for IOS XR documentation sessions."""

import re
from dataclasses import dataclass

from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate

_COMMIT = re.compile(r"[ \t]*commit[ \t]*(?:\r?\n)?")


@dataclass(frozen=True)
class XRSession:
    """Model and exact transaction boundary. The boundary is never rendered implicitly."""

    candidate: dict
    boundary: str


def parse_xr_session(text: str) -> XRSession:
    """Consume one plain trailing commit, refusing other operations or empty candidates."""
    if not isinstance(text, str):
        raise ConfigError("Expected IOS XR session text")
    lines = text.splitlines(keepends=True)
    if not lines or not _COMMIT.fullmatch(lines[-1]):
        raise ConfigError("Expected a single final plain IOS XR commit")
    boundary = lines.pop()
    if any(
        line.strip().split()[:1] in (["commit"], ["abort"], ["rollback"], ["end"]) for line in lines
    ):
        raise ConfigError("Multiple or unsupported IOS XR transactions")
    candidate = parse("iosxr", "".join(lines))
    if not candidate[ROOT]:
        raise ConfigError("Empty IOS XR transaction")
    return XRSession(candidate, boundary)


def render_xr_session(session: XRSession) -> str:
    """Render the candidate and append only its explicit plain commit boundary."""
    if not isinstance(session, XRSession) or not isinstance(session.boundary, str):
        raise ConfigError("Expected an IOS XR session")
    if not _COMMIT.fullmatch(session.boundary):
        raise ConfigError("Invalid IOS XR commit boundary")
    rendered = translate("iosxr", session.candidate) + session.boundary
    # A caller may construct or mutate an XRSession independently. Recheck the
    # rendered transaction for empty content or a nested transaction boundary.
    parse_xr_session(rendered)
    return rendered


def audit_xr_session(text: str) -> dict:
    """Check a recorded transaction without returning its commands or applying it."""
    first = parse_xr_session(text)
    again = parse_xr_session(render_xr_session(first))
    if first.boundary != again.boundary or normalized(first.candidate) != normalized(
        again.candidate
    ):
        raise ConfigError("Unstable IOS XR transaction")
    return {
        "round_trip": True,
        "explicit_commit": True,
        "deployment_blocked": True,
        "reviews": ["device-commit-state-unverified"],
    }
