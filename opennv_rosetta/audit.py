"""Privacy-preserving, read-only audits of native configuration round trips."""

from __future__ import annotations

import json
from dataclasses import dataclass

from .model import PLATFORMS, ConfigError
from .native import Snapshot, inspect
from .parsers import parse
from .render import translate
from .sonic_frr import check_ospf_template


@dataclass(frozen=True)
class StanzaAudit:
    """Sanitized status and source bounds for one independently checked unit."""

    start: int
    end: int
    unit: str
    status: str


@dataclass(frozen=True)
class AuditResult:
    """Immutable audit counts and statuses; native text and values are omitted."""

    platform: str
    input_status: str
    input_round_tripped: bool
    accepted: bool
    statement_count: int
    stanza_count: int
    accepted_stanzas: int
    context_dependent_stanzas: int
    unsupported_stanzas: int
    invalid_stanzas: int
    stanzas: tuple[StanzaAudit, ...]
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Unit:
    start: int
    end: int
    unit: str
    text: str


def _round_trips(platform: str, text: str) -> bool:
    try:
        candidate = parse(platform, text)
        translate(platform, candidate)
    except (ConfigError, ValueError, TypeError, KeyError, IndexError):
        return False
    return True


def _sonic_units(snapshot: Snapshot) -> tuple[_Unit, ...]:
    groups: list[tuple[str, list]] = []
    for statement in snapshot.statements:
        table = statement.parents[0]
        if not groups or groups[-1][0] != table:
            groups.append((table, []))
        groups[-1][1].append(statement)

    units = []
    for table, statements in groups:
        rows = {
            statement.command: statement.fields for statement in statements if statement.command
        }
        text = json.dumps({table: rows}, ensure_ascii=False)
        units.append(_Unit(statements[0].index, statements[-1].index, "row", text))
    return tuple(units)


def _vyos_units(snapshot: Snapshot, text: str) -> tuple[_Unit, ...]:
    from .vyos_tree import is_tree

    tree = is_tree(text)
    groups: list[list] = []
    previous_root = None
    previous_line = None
    for statement in snapshot.statements:
        root = statement.fields[1]
        if (
            not groups
            or root != previous_root
            or (not tree and statement.index != previous_line + 1)
        ):
            groups.append([])
        groups[-1].append(statement)
        previous_root = root
        previous_line = statement.index

    units = []
    for statements in groups:
        start = statements[0].index
        end = statements[-1].index
        stanza = "".join(statement.command + "\n" for statement in statements)
        units.append(_Unit(start, end, "line", stanza))
    return tuple(units)


def _cli_units(snapshot: Snapshot, text: str) -> tuple[_Unit, ...]:
    lines = text.splitlines(keepends=True)
    starts = []
    closing = None
    for statement in snapshot.statements:
        if statement.parents:
            continue
        if closing is not None:
            if statement.command == closing:
                closing = None
            continue
        starts.append(statement.index)
        if snapshot.platform == "iosxr":
            # RPL is delimited by explicit terminators, even on unindented input.
            if statement.command.startswith(
                ("prefix-set ", "community-set ", "as-path-set ", "large-community-set ")
            ):
                closing = "end-set"
            elif statement.command.startswith("route-policy "):
                closing = "end-policy"
    units = []
    for index, start in enumerate(starts):
        end = starts[index + 1] - 1 if index + 1 < len(starts) else len(lines)
        stanza = "".join(lines[start - 1 : end])
        units.append(_Unit(start, max(start, end), "line", stanza))
    return tuple(units)


def _units(platform: str, snapshot: Snapshot, text: str) -> tuple[_Unit, ...]:
    if platform == "sonic":
        return _sonic_units(snapshot)
    if platform == "vyos":
        return _vyos_units(snapshot, text)
    return _cli_units(snapshot, text)


def _managed_urpf(statement) -> bool:
    """Recognize interface-scoped text for a warning, never for translation."""
    return (
        len(statement.parents) == 1
        and statement.parents[0].startswith("interface ")
        and statement.command.startswith(
            ("ip verify unicast source reachable-via ", "ipv6 verify unicast source reachable-via ")
        )
    )


def _unsupported_issues(snapshot: Snapshot) -> tuple[str, ...]:
    """Suggest a separate checker only if it can replay the entire file."""
    from .operation_audit import audit_operation

    platform, text = snapshot.platform, snapshot.source
    first = snapshot.statements[0].command
    try:
        if platform in {"ios", "iosxe", "iosxe_sdwan"} and first.startswith("monitor capture "):
            audit_operation("capture-setup", platform, text)
            return ("separate-capture-setup",)
        if (
            platform == "eos"
            and first.startswith("configure session ")
            and len(snapshot.statements) > 1
        ):
            from .eos_session import audit_eos_session

            audit_eos_session(text)
            return ("separate-eos-session",)
        if (platform == "nxos" and first.split()[0] == "checkpoint") or (
            platform == "eos" and first.split()[:2] == ["configure", "session"]
        ):
            audit_operation("change-marker", platform, text)
            return ("separate-change-marker",)
        if platform == "iosxr" and snapshot.statements[-1].command == "commit":
            from .session import audit_xr_session

            audit_xr_session(text)
            return ("separate-xr-session",)
        if platform == "iosxe_sdwan" and first == "config-transaction":
            from .sdwan_session import audit_sdwan_session

            audit_sdwan_session(text)
            return ("separate-sdwan-session",)
        if platform == "iosxe_sdwan" and first == "policy":
            from .controller import audit as audit_controller

            audit_controller(text)
            return ("separate-controller-policy",)
    except (ConfigError, ValueError, TypeError, KeyError, IndexError):
        # A bad or mixed file must never inherit a successful check for a prefix.
        if platform == "nxos" and len(snapshot.statements) == 1:
            return ("nxos-checkpoint-format-unrecognized",)

    # These are warnings about a command family, never a successful replay.
    if platform == "ios" and any(
        len(s.parents) == 1
        and s.parents[0].startswith("interface Overlay")
        and s.command.startswith("otv ")
        for s in snapshot.statements
    ):
        return ("ios-otv-check-image-support",)
    if platform == "iosxe_sdwan" and any(_managed_urpf(s) for s in snapshot.statements):
        return ("managed-urpf-check-device-readback",)
    return ()


def audit(platform: str, text: str) -> AuditResult:
    """Audit whole-input and per-stanza strict round trips without exposing input.

    CLI stanzas are independent top-level blocks. VyOS units are contiguous
    runs with one first path token. SONiC units are CONFIG_DB tables and use
    1-based flattened row indices rather than physical JSON line positions.
    """
    try:
        snapshot = inspect(platform, text)
    except (ConfigError, TypeError, ValueError):
        return AuditResult(
            platform=platform if platform in PLATFORMS else "unknown",
            input_status="invalid",
            input_round_tripped=False,
            accepted=False,
            statement_count=0,
            stanza_count=0,
            accepted_stanzas=0,
            context_dependent_stanzas=0,
            unsupported_stanzas=0,
            invalid_stanzas=0,
            stanzas=(),
        )

    input_round_tripped = _round_trips(platform, text)
    units = _units(platform, snapshot, text)
    statuses = []
    for unit in units:
        try:
            inspect(platform, unit.text)
        except (ConfigError, TypeError, ValueError):
            statuses.append("invalid")
            continue
        if _round_trips(platform, unit.text):
            statuses.append("accepted")
        elif input_round_tripped:
            statuses.append("context-dependent")
        else:
            statuses.append("unsupported")

    stanzas = tuple(
        StanzaAudit(unit.start, unit.end, unit.unit, status)
        for unit, status in zip(units, statuses, strict=True)
    )
    counts = {
        status: statuses.count(status)
        for status in {
            "accepted",
            "context-dependent",
            "unsupported",
            "invalid",
        }
    }
    issues = ()
    if not units:
        issues = ("empty-configuration",)
    elif platform == "sonic" and any("OSPF" in s.parents[0].upper() for s in snapshot.statements):
        try:
            issues = tuple(check_ospf_template(text)["issues"])
        except (ConfigError, KeyError, TypeError, IndexError):
            issues = ("sonic-ospf-unverified",)
    elif not input_round_tripped:
        issues = _unsupported_issues(snapshot)
    accepted = (
        input_round_tripped and not issues and all(status == "accepted" for status in statuses)
    )
    if not units:
        input_status = "empty"
    elif accepted:
        input_status = "accepted"
    elif input_round_tripped and issues:
        input_status = "review-required"
    elif input_round_tripped and counts["context-dependent"]:
        input_status = "context-dependent"
    else:
        input_status = "unsupported"

    return AuditResult(
        platform=platform,
        input_status=input_status,
        input_round_tripped=input_round_tripped,
        accepted=accepted,
        statement_count=len(snapshot.statements),
        stanza_count=len(stanzas),
        accepted_stanzas=counts["accepted"],
        context_dependent_stanzas=counts["context-dependent"],
        unsupported_stanzas=counts["unsupported"],
        invalid_stanzas=counts["invalid"],
        stanzas=stanzas,
        issues=issues,
    )
