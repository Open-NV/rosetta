"""Offline named EOS configuration sessions, independent of running configuration."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .change_marker import parse_change_marker, render_change_marker
from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate

_TIMER = re.compile(r"commit timer ([0-9]{2}):([0-5][0-9]):([0-5][0-9])")
# One level of CLI context. A child of another mode must never be lifted to
# global configuration by a formatter or silently re-ordered across an exit.
_MODE = re.compile(
    r"(?:interface |vlan |router bgp |ip access-list |ipv6 access-list |route-map ).+"
)
_FOLLOW = re.compile(r"configure session (\S+) (commit|abort)")


@dataclass(frozen=True)
class EOSSession:
    opener: dict
    candidate: dict
    boundary: str
    timer_seconds: int | None = None
    follow_up: str | None = None
    end_in_submode: bool = False


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or unsupported named EOS configuration session")


def _body(lines):
    """Turn one-command-per-line input with explicit mode changes into EOS config."""
    active = False
    body = []
    for line in lines:
        if line == "exit":
            _require(active)
            active = False
            continue
        _require(line.split(" ", 1)[0] not in {"commit", "abort", "end", "configure", "rollback"})
        _require(not line.startswith(("!", "#")) and not any(c in line for c in "|;"))
        starts = bool(_MODE.fullmatch(line))
        _require(not (active and starts))
        body.append((" " if active else "") + line)
        active = active or starts
    _require(body)
    candidate = parse("eos", "\n".join(body) + "\n")
    _require(candidate[ROOT])
    return candidate, active


def _commands(session):
    _require(isinstance(session, EOSSession) and isinstance(session.opener, dict))
    opener = render_change_marker("eos", session.opener).rstrip("\n")
    name = session.opener.get("session-name")
    _require(name and type(session.end_in_submode) is bool)
    _require(session.boundary in ("end", "commit", "abort", "commit-timer"))
    _require(isinstance(session.candidate, dict) and session.candidate.get(ROOT))
    lines = [opener]
    active = False
    for raw in translate("eos", session.candidate).splitlines():
        line = raw.strip()
        if line == "!":
            continue
        _require(line)
        if raw.startswith(" "):
            _require(active and not _MODE.fullmatch(line))
        else:
            if active:
                lines.append("exit")
            active = bool(_MODE.fullmatch(line))
        lines.append(line)
    if session.end_in_submode:
        _require(active and session.boundary == "end")
    elif active:
        lines.append("exit")
    if session.boundary == "commit-timer":
        seconds = session.timer_seconds
        _require(type(seconds) is int and 1 <= seconds < 100 * 3600)
        lines.append(f"commit timer {seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}")
    else:
        _require(session.timer_seconds is None)
        lines.append(session.boundary)
    if session.follow_up is not None:
        _require(session.boundary in ("end", "commit-timer"))
        _require(session.follow_up in ("commit", "abort"))
        _require(session.boundary != "commit-timer" or session.follow_up == "commit")
        lines.append(f"configure session {name} {session.follow_up}")
    return lines


def parse_eos_session(text: str) -> EOSSession:
    """Require one complete named transcript and preserve each explicit decision."""
    _require(isinstance(text, str) and len(text) <= 65536)
    text = text.replace("\r\n", "\n").removesuffix("\n")
    _require(re.fullmatch(r"[ -~]+(?:\n[ -~]+)*", text))
    lines = [line.strip(" ") for line in text.split("\n")]
    _require(len(lines) >= 3 and all(lines))
    opener = parse_change_marker("eos", lines[0])
    body = lines[1:]
    follow = _FOLLOW.fullmatch(body[-1])
    if follow:
        _require(follow[1] == opener.get("session-name"))
        body.pop()
    boundary = body.pop()
    timer = _TIMER.fullmatch(boundary)
    seconds = None
    if timer:
        seconds = 3600 * int(timer[1]) + 60 * int(timer[2]) + int(timer[3])
        boundary = "commit-timer"
    else:
        _require(boundary in ("end", "commit", "abort"))
    candidate, active = _body(body)
    session = EOSSession(
        opener, candidate, boundary, seconds, follow[2] if follow else None, active
    )
    # Reject normalization that would drop, insert, reorder or regroup commands.
    _require(_commands(session) == lines)
    return session


def render_eos_session(session: EOSSession) -> str:
    """Recheck even a manually constructed or modified candidate before returning text."""
    text = "\n".join(_commands(session)) + "\n"
    again = parse_eos_session(text)
    _require(normalized(again.candidate) == normalized(session.candidate))
    _require(again.opener == session.opener)
    return text


def audit_eos_session(text: str, *, baseline: bytes | None = None, current: bytes | None = None):
    """Compare exact saved snapshots. No raw commands, names or values leave this audit."""
    session = parse_eos_session(text)
    render_eos_session(session)
    status = "unavailable"
    reviews = ["session-state-unverified"]
    if baseline is not None or current is not None:
        _require(isinstance(baseline, bytes) and isinstance(current, bytes))
        _require(baseline.strip() and current.strip())
        status = "unchanged" if baseline == current else "changed"
        if status == "changed":
            reviews.append("rebuild-session-from-current-configuration")
    else:
        reviews.append("compare-complete-running-configurations")
    if session.boundary == "commit-timer":
        reviews.append("timer-and-confirmation-state-unverified")
    return {
        "round_trip": True,
        "boundary": session.boundary,
        "timer_seconds": session.timer_seconds,
        "follow_up": session.follow_up,
        "running_snapshot": status,
        "deployment_blocked": True,
        "reviews": reviews,
    }
