"""Replay only the preselected commands and routes from the IOS XE address trial."""

from __future__ import annotations

from collections import deque
from ipaddress import ip_interface

PORTS = {
    "GigabitEthernet1": ("198.51.100.193", "203.0.113.33", "192.0.2.161"),
    "GigabitEthernet2.17": ("203.0.113.161", "192.0.2.33", "198.51.100.65"),
}
# First letter is the primary. Each stage is independently checked against the plan.
STAGES = {
    "primary": ("a", "a"),
    "two-secondary": ("acb", "c b"),
    "relay": ("acb", ""),
    "one-removed": ("ab", "c"),
    "swapped": ("bac", "clear b a c"),
    "restored": ("acb", "clear a c b"),
    "cleared": ("", "clear"),
}


def _read(rows, phase, stage, roles):
    """Keep only complete selections. Check each route query separately."""

    def expect(line):
        if not rows or rows.popleft() != line:
            raise ValueError("incomplete or failed IOS XE observation")

    expect(f"read|{phase}|interfaces|ok")
    native = []
    complete = True
    routes = set()
    for name, values in PORTS.items():
        prefix = f"seen|{phase}|interfaces|interface {name}|"
        actual = []
        while rows and rows[0].startswith(prefix):
            actual.append(rows.popleft()[len(prefix) :])
        required = set()
        if stage != "before":
            if name == "GigabitEthernet1":
                required.add(" description LAB-PLAIN")
            else:
                required.add(" description LAB-TAGGED")
                required.add(
                    " encapsulation dot1q 410"
                    if " encapsulation dot1q 410" in actual
                    else " encapsulation dot1Q 410"
                )
                if stage == "relay":
                    required.add(" ip helper-address 198.18.0.10")
        for index, role in enumerate(roles):
            address = values["abc".index(role)]
            suffix = " secondary" if index else ""
            required.add(f" ip address {address} 255.255.255.224{suffix}")
            network = ip_interface(address + "/27").network
            routes.add(f"route|{phase}|{name}|{network}")
        if not roles and " no ip address" in actual:
            required.add(" no ip address")
        if len(actual) != len(set(actual)) or not set(actual) <= required:
            raise ValueError("unexpected IOS XE interface address or helper state")
        if set(actual) != required:
            complete = False
        if actual:
            native.extend(["interface " + name, *actual, "!"])
    expect(f"read|{phase}|relay|ok")
    if stage == "relay":
        expect(f"seen|{phase}|relay||ip dhcp smart-relay")
        native.insert(0, "ip dhcp smart-relay")
    expect(f"routes|{phase}|ok")
    for _ in range(len(routes)):
        if not rows or rows[0] not in routes:
            raise ValueError("unexpected IOS XE connected routes")
        routes.remove(rows.popleft())
    return "".join(line + "\n" for line in native) if complete else None


def observations(text: str) -> dict[str, str | None]:
    """Return a native fragment or None for each read. Never merge partial reads."""
    if not isinstance(text, str) or not text.endswith("\n") or len(text) > 65536:
        raise ValueError("invalid IOS XE report")
    rows = deque(text[:-1].split("\n"))

    def accept(names):
        for name in names:
            if not rows or rows.popleft() != f"cmd|{name}|accepted":
                raise ValueError("missing or rejected IOS XE command")

    _read(rows, "before", "before", "")
    accept(
        (
            "parent-port",
            "parent-up",
            "setup-plain-port",
            "setup-plain-label",
            "setup-plain-up",
            "setup-tagged-port",
            "setup-tagged-label",
            "setup-tagged-tag",
        )
    )
    result = {}
    for stage, (roles, changes) in STAGES.items():
        if stage == "relay":
            accept(("enable-smart", "add-port", "add-helper"))
        elif stage == "one-removed":
            accept(("disable-smart", "drop-port", "drop-helper"))
        if changes:
            for label in ("plain", "tagged"):
                accept(f"{stage}-{label}-{action}" for action in ("port", *changes.split()))
        for phase in (stage + "-1", stage + "-2"):
            result[phase] = _read(rows, phase, stage, roles)
    if list(rows) != ["complete|secondary"]:
        raise ValueError("missing completion or unexpected IOS XE data")
    return result


def replay(text: str) -> dict[str, str]:
    """Require both reads at every stage to be complete and equal."""
    reads = observations(text)
    result = {}
    for stage in STAGES:
        first = reads[stage + "-1"]
        if first is None or first != reads[stage + "-2"]:
            raise ValueError("IOS XE readbacks incomplete or different")
        result[stage] = first
    return result
