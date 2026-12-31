"""Check the fixed C8000V UTD observations independently of console acceptance."""

import json
import sys
from collections import deque
from pathlib import Path

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.render import normalized

POLICY = "utd engine standard"
HANDOFF = " redirect interface "
FIELDS = {
    "utd": {
        " all-interfaces",
        " engine standard",
        "  fail close",
        *(
            HANDOFF + name + number
            for name in ("VirtualPortGroup", "virtualPortGroup")
            for number in ("1", " 1")
        ),
    },
    POLICY: {" threat-inspection", "  threat detection", "  policy security"},
    "interface GigabitEthernet1": {" utd enable", " no utd enable"},
    "interface GigabitEthernet2": {" utd enable", " no utd enable"},
}
GROUPS = {
    "policy": ("utd", POLICY),
    "port1": ("interface GigabitEthernet1",),
    "port2": ("interface GigabitEthernet2",),
}
APPLY = {
    "handoff": ("vpg", "address"),
    "policy": ("standard", "inspection", "detection", "signature"),
    "service": ("utd", "redirect", "standard", "failure"),
    "selected": ("port", "enable"),
}
CHANGE = {"remove": ("port", "enable"), "global": ("utd", "all", "standard", "failure")}
STATUSES = {"accepted", "error", "rejected", "skipped", "unchanged-mode"}


def require(test):
    if not test:
        raise ValueError("Unexpected or incomplete UTD lab projection")


def _expected(stage):
    policy = "utd engine standard\n threat-inspection\n  threat detection\n  policy security\n"
    service = "utd\n redirect interface VirtualPortGroup 1\n"
    if stage == "selected":
        service += " engine standard\n  fail close\ninterface GigabitEthernet2\n utd enable\n"
    else:
        service += " all-interfaces\n engine standard\n"
    return normalized(parse("iosxe", policy + service))


def replay(text):
    """Validate each line, preserve negative observations, and compare both reads."""
    require(text.isascii() and len(text) <= 32768 and text.endswith("\n"))
    require(all(char == "\n" or " " <= char <= "~" for char in text))
    rows = deque(text.splitlines())
    commands = {}
    reads = {}
    invalid = []

    def apply(groups):
        for group, names in groups.items():
            for name in names:
                key = f"{group}-{name}"
                parts = (rows.popleft() if rows else "").split("|")
                require(len(parts) == 3 and parts[:2] == ["cmd", key] and parts[2] in STATUSES)
                commands[key] = parts[2]

    def read(phase):
        sections = {}
        for group, parents in GROUPS.items():
            parts = (rows.popleft() if rows else "").split("|")
            require(
                len(parts) == 4
                and parts[:3] == ["read", phase, group]
                and parts[3] in {"ok", "invalid"}
            )
            if parts[3] == "invalid":
                invalid.append(f"{phase}-{group}")
                continue
            while rows and rows[0].startswith("seen|"):
                next_row = rows.popleft()
                parts = next_row.split("|")
                require(len(parts) == 5 and parts[:3] == ["seen", phase, group])
                parent, child = parts[3:]
                require(parent in parents and child in FIELDS[parent])
                lines = sections.setdefault(parent, [])
                require(child not in lines)
                lines.append(child)
        reads[phase] = "".join(
            parent + "\n" + "\n".join(lines) + "\n" for parent, lines in sections.items()
        )

    read("before")
    for stage, groups in (("selected", APPLY), ("global", CHANGE)):
        apply(groups)
        for index in (1, 2):
            read(f"{stage}-{index}")
    require((rows.popleft() if rows else "") == "complete|utd" and not rows)
    stages = {}
    for stage in ("selected", "global"):
        first, second = reads[stage + "-1"], reads[stage + "-2"]
        stable = first == second and not any(x.startswith(stage + "-") for x in invalid)
        matched = False
        if stable and first:
            try:
                model = parse("iosxe", first)
                translate("iosxe", model)
                matched = normalized(model) == _expected(stage)
            except ConfigError:
                pass
        stages[stage] = {"stable": stable, "matches_requested_settings": matched}
    return {
        "commands": commands,
        "invalid_queries": invalid,
        "baseline_empty": not reads["before"] and not any(x.startswith("before-") for x in invalid),
        "stages": stages,
    }, reads


if __name__ == "__main__":
    try:
        report, _ = replay(Path(sys.argv[1]).read_bytes().decode("ascii"))
    except (ValueError, IndexError, OSError):
        raise SystemExit("Cannot validate the UTD observations") from None
    print(json.dumps(report, indent=2))
