"""Explicit local configuration transaction sessions for managed cEdge IOS XE."""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass

from .addon import parse_cli_addon
from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate


@dataclass(frozen=True)
class SDWANStage:
    """One independently parsed candidate and its explicit commit state."""

    candidate: dict
    committed: bool


@dataclass(frozen=True)
class SDWANSession:
    """Ordered transaction stages and an explicitly supplied final end."""

    stages: tuple[SDWANStage, ...]
    ended: bool = False


_BOUNDARY = re.compile(
    r"(?:config-transaction|commit|end|preview|show|abort|rollback|banner|request|exec|do)(?:\s|$)",
    re.IGNORECASE,
)


def _body_candidate(lines: list[str]) -> dict:
    body = textwrap.dedent("\n".join(lines)).strip("\n")
    if not body:
        raise ConfigError("Empty IOS XE SD-WAN transaction block")
    if any(
        line.strip() != "!" and line.lstrip().startswith(("!", "#")) for line in body.splitlines()
    ):
        raise ConfigError("Comments are not accepted in IOS XE SD-WAN sessions")
    # The snapshot reader consumes bare exit lines as layout. In a session an
    # unmatched exit could leave configuration mode. Require balanced scopes.
    if any(line.strip() == "exit" for line in body.splitlines()):
        candidate = parse_cli_addon(body)
    else:
        candidate = parse("iosxe_sdwan", body)
    if not candidate.get(ROOT):
        raise ConfigError("Empty IOS XE SD-WAN transaction block")
    return candidate


def parse_sdwan_session(text: str) -> SDWANSession:
    """Parse committed and pending cEdge transaction stages without implying actions."""
    if not isinstance(text, str):
        raise ConfigError("Expected IOS XE SD-WAN session text")
    if re.search(r"[^\S \t\r\n]|\r(?!\n)", text):
        raise ConfigError("Invalid IOS XE SD-WAN session whitespace")
    lines = text.splitlines()
    if not lines or lines[0] != "config-transaction":
        raise ConfigError("Expected one first plain config-transaction opener")

    stages: list[SDWANStage] = []
    current: list[str] = []
    ended = False
    for line in lines[1:]:
        if not line.strip():
            continue
        if ended:
            raise ConfigError("Content follows IOS XE SD-WAN end")
        if not current and line.strip() == "!":
            # A bare mode separator between stages does not start a candidate.
            continue
        if line == "commit":
            stages.append(SDWANStage(_body_candidate(current), True))
            current = []
        elif line == "end":
            if current or not stages:
                raise ConfigError("IOS XE SD-WAN end requires a completed explicit commit")
            ended = True
        elif _BOUNDARY.match(line.lstrip()):
            raise ConfigError("Unsupported or nested IOS XE SD-WAN session operation")
        else:
            current.append(line)
    if current:
        stages.append(SDWANStage(_body_candidate(current), False))
    if not stages:
        raise ConfigError("IOS XE SD-WAN session has no transaction blocks")
    return SDWANSession(tuple(stages), ended)


def render_sdwan_session(session: SDWANSession) -> str:
    """Render only the session's explicit commit and end boundaries, then revalidate."""
    if not isinstance(session, SDWANSession) or not isinstance(session.stages, tuple):
        raise ConfigError("Expected an IOS XE SD-WAN session")
    if not session.stages or type(session.ended) is not bool:
        raise ConfigError("Invalid IOS XE SD-WAN session state")
    chunks = ["config-transaction"]
    for index, stage in enumerate(session.stages):
        if not isinstance(stage, SDWANStage) or type(stage.committed) is not bool:
            raise ConfigError("Invalid IOS XE SD-WAN transaction stage")
        if not stage.committed and index != len(session.stages) - 1:
            raise ConfigError("Only the final IOS XE SD-WAN stage may be pending")
        rendered = translate("iosxe_sdwan", stage.candidate).strip()
        if not rendered:
            raise ConfigError("Empty IOS XE SD-WAN transaction block")
        chunks.append(rendered)
        if stage.committed:
            chunks.append("commit")
    if session.ended:
        if not session.stages[-1].committed:
            raise ConfigError("IOS XE SD-WAN end requires an explicit commit")
        chunks.append("end")
    result = "\n".join(chunks)
    replay = parse_sdwan_session(result)
    if (
        replay.ended != session.ended
        or len(replay.stages) != len(session.stages)
        or any(
            expected.committed != actual.committed
            or normalized(expected.candidate) != normalized(actual.candidate)
            for expected, actual in zip(session.stages, replay.stages, strict=True)
        )
    ):
        raise ConfigError("IOS XE SD-WAN transaction changed during replay")
    return result


def audit_sdwan_session(text: str) -> dict:
    """Compare recorded configuration stages without revealing input or sending commands."""
    session = parse_sdwan_session(text)
    render_sdwan_session(session)
    issues = {"manager-ownership-and-device-commit-state-unverified"}
    # A standalone session may begin on an already configured router. Distinguish
    # missing prior evidence from proof that the interface does not exist.
    previous = set()
    for stage in session.stages:
        device = stage.candidate[ROOT]
        ports = device.get("interfaces", {}).get("interface", [])
        sources = {
            row["config"]["sdwan-tunnel"]["source-interface"]
            for row in ports
            if "source-interface" in row["config"].get("sdwan-tunnel", {})
        }
        if sources - previous:
            issues.add("transport-interface-not-in-earlier-commit")
        transports = {
            row["name"] for row in device.get("sd-wan", {}).get("transport", ()) if "tunnel" in row
        }
        if sources - transports:
            issues.add("overlay-and-transport-not-in-same-stage")
        if stage.committed:
            previous.update(row["name"] for row in ports)
    return {
        "round_trip": True,
        "stages": ["commit" if s.committed else "pending" for s in session.stages],
        "ended": session.ended,
        "reviews": sorted(issues),
    }
