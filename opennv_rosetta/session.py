"""Explicit transaction boundaries for IOS XR documentation sessions."""

from dataclasses import dataclass

from .model import ROOT, ConfigError
from .parsers import parse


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
    if not lines or lines[-1].strip() != "commit":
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
