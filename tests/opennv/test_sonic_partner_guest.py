"""Offline policy tests for the isolated SONiC partner guest helpers."""

import json
from pathlib import Path

import pytest

from lab.sonic.rip.partner import guest

PARTNER_DIR = Path(guest.__file__).resolve().parent


def candidate(name="partner-a.cfg"):
    return (PARTNER_DIR / name).read_text(encoding="ascii")


def test_project_keeps_exact_partner_rows_and_ignores_unrelated_sections():
    expected = candidate()
    running = (
        "hostname sonic\ninterface Ethernet0\n description uplink\n!\n"
        + expected
        + "!\nrouter bgp 65000\n neighbor 192.0.2.1 remote-as 65001\n"
    )

    assert guest.project(running, expected) == guest.project(expected, expected)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda s: s.replace("network Ethernet0", "network Ethernet1", 1),
        lambda s: s.replace(
            "prefix PARTNER-OUT out Ethernet0", "prefix PARTNER-IN out Ethernet0", 1
        ),
        lambda s: s.replace("passive-interface Ethernet4", "passive-interface Ethernet0", 1),
        lambda s: s.replace("timers basic 5 40 20", "timers basic 5 40 21", 1),
    ],
)
def test_project_rejects_changed_or_unsafe_partner_rows(mutation):
    expected = candidate()
    with pytest.raises(ValueError):
        guest.project(mutation(expected), expected)


def test_project_rejects_unowned_candidate_directives_and_duplicate_rows():
    expected = candidate()
    with pytest.raises(ValueError):
        guest.project(expected + "  network Ethernet9\n", expected)
    with pytest.raises(ValueError):
        guest.project(expected, expected + "ip prefix-list PARTNER-IN seq 20 permit 0.0.0.0/0\n")


def _routes(monkeypatch, rows4=(), rows6=()):
    by_family = {"-4": rows4, "-6": rows6}
    monkeypatch.setattr(guest, "ip", lambda family, *args: json.dumps(by_family[family]))


def test_routes_reports_only_present_allowlisted_rip_prefixes(monkeypatch):
    lans4 = [
        {"dst": "198.51.100.0/24", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "198.19.0.0/24", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    lans6 = [
        {"dst": "2001:db8:2::/64", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "2001:db8:22::/64", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    learned = [
        {"dst": "192.0.2.0/24", "dev": "Ethernet0", "gateway": "203.0.113.2", "protocol": "rip"},
        {"dst": "2001:db8:11::/64", "dev": "Ethernet0", "gateway": "fe80::2", "protocol": "ripng"},
    ]
    _routes(monkeypatch, lans4 + [learned[0]], lans6 + [learned[1]])

    assert guest.routes() == (1 << 0) | (1 << 3)


@pytest.mark.parametrize(
    "bad",
    [
        {"dst": "default", "dev": "Ethernet0", "gateway": "203.0.113.2", "protocol": "rip"},
        {"dst": "192.0.2.0/24", "dev": "Ethernet4", "gateway": "203.0.113.2", "protocol": "rip"},
        {"dst": "192.0.2.0/24", "dev": "Ethernet0", "gateway": "203.0.113.3", "protocol": "rip"},
    ],
)
def test_routes_rejects_default_or_wrong_path_for_known_prefix(monkeypatch, bad):
    lans4 = [
        {"dst": "198.51.100.0/24", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "198.19.0.0/24", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    lans6 = [
        {"dst": "2001:db8:2::/64", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "2001:db8:22::/64", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    _routes(monkeypatch, lans4 + [bad], lans6)

    with pytest.raises(ValueError):
        guest.routes()


def test_routes_does_not_mistake_non_rip_static_route_for_learned_prefix(monkeypatch):
    lans4 = [
        {"dst": "198.51.100.0/24", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "198.19.0.0/24", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    lans6 = [
        {"dst": "2001:db8:2::/64", "dev": "Ethernet4", "protocol": "kernel"},
        {"dst": "2001:db8:22::/64", "dev": "Ethernet4", "protocol": "kernel"},
    ]
    static = {
        "dst": "192.0.2.0/24",
        "dev": "Ethernet0",
        "gateway": "203.0.113.2",
        "protocol": "static",
    }
    _routes(monkeypatch, lans4 + [static], lans6)

    with pytest.raises(ValueError):
        guest.routes()


FILTERS = """Outgoing update filter list for all interface is not set
    Ethernet0 filtered by (prefix-list) PARTNER-OUT
Incoming update filter list for all interface is not set
    Ethernet0 filtered by (prefix-list) PARTNER-IN
"""


def test_filters_requires_each_exact_ethernet0_prefix_list_reference(monkeypatch):
    commands = []

    def show(*args):
        commands.append(args[-1])
        return FILTERS

    monkeypatch.setattr(guest, "run", show)
    guest.filters()
    assert commands == ["show ip rip status", "show ipv6 ripng status"]


@pytest.mark.parametrize(
    "bad",
    [
        FILTERS.replace("PARTNER-IN", "PARTNER-IN-UNSAFE"),
        FILTERS.replace("PARTNER-OUT", "PARTNER-OUT-UNSAFE"),
        FILTERS.replace("Outgoing", "Incoming"),
        FILTERS.replace("Ethernet0", "Ethernet4"),
        FILTERS + FILTERS,
        "",
    ],
)
def test_filters_rejects_changed_bindings_on_second_family(monkeypatch, bad):
    outputs = iter([FILTERS, bad])
    monkeypatch.setattr(guest, "run", lambda *args: next(outputs))
    with pytest.raises(ValueError):
        guest.filters()
