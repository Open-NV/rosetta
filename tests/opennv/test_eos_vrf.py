"""Check EOS routing table placement independently of reachability and CLI acceptance."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.cli import main
from opennv_rosetta.eos_vrf import VrfCheck, check_eos_vrf

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "docs/examples/eos-vrf"
CAPTURES = ROOT / "fixtures/captures/eos/rip-tagged"
DEFAULT = (EXAMPLES / "default.cfg").read_text()
PARTNER = (EXAMPLES / "partner.cfg").read_text()
MEMBERS = (EXAMPLES / "membership.json").read_text()
ROUTES = (EXAMPLES / "routing.json").read_text()
SUBNET = "192.0.2.0/24"


def evaluate(raw, states, tables):
    return check_eos_vrf(raw, json.dumps(states), json.dumps(tables))


def named():
    return (
        json.loads((EXAMPLES / "partner-membership.json").read_text()),
        json.loads((EXAMPLES / "partner-routing.json").read_text()),
    )


def test_same_commands_move_both_ports_and_routes_in_the_repaired_lab():
    trial = json.loads((CAPTURES / "trial-8/observations.json").read_text())
    earlier = json.loads((CAPTURES / "trial-6.json").read_text())
    assert trial["applied"] == earlier["applied"]
    assert trial["worker_sha256"] == earlier["worker_sha256"]
    assert [phase["stage"] for phase in trial["phases"]] == ["baseline", "move", "restore"]
    for phase, old in zip(trial["phases"], earlier["phases"], strict=True):
        moved = phase["stage"] == "move"
        assert phase["matched"] and phase["readback"] == old["readback"]
        assert phase["traffic"]["connected"] == phase["traffic"]["reverse"] == 5
        assert phase["traffic"]["wrong_vlan"] == phase["traffic"]["duplicates"] == 0
        assert not any(phase["guest"]["agent"].values())
        assert phase["guest"]["partner_addresses"] == (
            ["192.0.2.2/24", "203.0.113.1/24"] if moved else []
        )
        net = [SUBNET, "203.0.113.0/24"]
        assert phase["samples"][-1] == {
            "default": [] if moved else net,
            "PARTNER": net if moved else [],
        }
        states, tables = named() if moved else (json.loads(MEMBERS), json.loads(ROUTES))
        assert phase["snapshot"] == {"membership": states, "routing": tables}
        assert evaluate(PARTNER if moved else DEFAULT, states, tables) == VrfCheck(2, 2, ())
        assert evaluate(DEFAULT if moved else PARTNER, states, tables).matched_interfaces == 0


def test_live_transition_and_copyable_examples_are_identical():
    trial = json.loads((CAPTURES / "trial-6.json").read_text())
    first = json.loads((CAPTURES / "trial-5.json").read_text())
    assert trial["complete"] and trial["network"] == "none"
    assert trial["applied"] == first["applied"]
    assert trial["worker_sha256"] == first["worker_sha256"]
    baseline, moved, restored = trial["phases"]
    assert len(moved["samples"]) == 15 and moved["wait_seconds"] >= 45
    assert all(
        row == {"default": [SUBNET, "203.0.113.0/24"], "PARTNER": []} for row in moved["samples"]
    )
    for phase in (baseline, moved, restored):
        raw = PARTNER if phase is moved else DEFAULT
        assert phase["readback"] == {"lines": raw.splitlines(), "unmatched": 0}
        assert json.loads(MEMBERS) == phase["snapshot"]["membership"]
        assert json.loads(ROUTES) == phase["snapshot"]["routing"]
        assert phase["traffic"]["connected"] == phase["traffic"]["reverse"] == 5
        assert all(
            i["up"] and i["address_matches"] and i["ipv4_forwarding"] == "enabled"
            for i in phase["interfaces"].values()
        )
        result = check_eos_vrf(raw, MEMBERS, ROUTES)
        assert phase["matched"] == (not result.issues)
        if phase is moved:
            assert result == VrfCheck(
                2,
                0,
                (
                    "connected-route-in-other-vrf",
                    "connected-route-missing",
                    "interface-in-other-vrf",
                    "ipv4-member-missing",
                ),
            )
        else:
            assert result == VrfCheck(2, 2, ())
    assert json.loads((CAPTURES / "trial-6-agent.json").read_text()) == {
        "ira_delayed_restart": True,
        "ira_namespace_setup_assertion": 4,
        "ira_terminations": 3,
    }


def test_overlapping_networks_belong_to_different_companies():
    states, tables = named()
    assert evaluate(PARTNER, states, tables) == VrfCheck(2, 2, ())
    raw = PARTNER + "interface Ethernet5\n no switchport\n ip address 192.0.2.3/24\n"
    states["vrfs"]["default"]["interfacesV4"] = ["Ethernet5"]
    routes = tables["vrfs"]["default"]["routes"]
    routes[SUBNET] = deepcopy(tables["vrfs"]["PARTNER"]["routes"][SUBNET])
    routes[SUBNET]["vias"] = [{"interface": "Ethernet5"}]
    assert evaluate(raw, states, tables) == VrfCheck(3, 3, ())
    routes[SUBNET]["vias"] = [{"interface": "Ethernet2.17"}]
    result = evaluate(raw, states, tables)
    assert result.matched_interfaces == 1
    assert set(result.issues) == {"connected-route-in-other-vrf", "connected-route-mismatch"}


def test_duplicated_membership_and_route_surviving_in_another_table():
    states, tables = named()
    states["vrfs"]["default"]["interfacesV4"] = ["Ethernet3"]
    tables["vrfs"]["default"]["routes"] = json.loads(ROUTES)["vrfs"]["default"]["routes"]
    assert evaluate(PARTNER, states, tables) == VrfCheck(
        2, 0, ("connected-route-in-other-vrf", "interface-in-other-vrf")
    )


def test_local_loopback_from_tagged_extranet_example():
    raw = (ROOT / "docs/examples/extranet-eos/eos-tagged-vrf.cfg").read_text()
    states, tables = named()
    states["vrfs"]["PARTNER"]["interfacesV4"] = ["Ethernet1.310", "Loopback101"]
    routes = tables["vrfs"]["PARTNER"]["routes"]
    routes["192.0.2.0/30"] = routes.pop(SUBNET)
    routes["203.0.113.1/32"] = routes.pop("203.0.113.0/24")
    routes["192.0.2.0/30"]["vias"] = [{"interface": "Ethernet1.310"}]
    routes["203.0.113.1/32"]["vias"] = [{"interface": "Loopback101"}]
    assert evaluate(raw, states, tables) == VrfCheck(2, 2, ())
    del routes["203.0.113.1/32"]
    assert evaluate(raw, states, tables) == VrfCheck(2, 1, ("connected-route-missing",))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("routeLeaked", True),
        ("routeLeaked", 0),
        ("directlyConnected", 1),
        ("routeType", "RIP"),
        ("routeAction", "drop"),
        ("kernelProgrammed", False),
        ("hardwareProgrammed", 1),
        ("vias", [{"interface": "Ethernet2.410"}]),
        ("vias", [{"interface": "Ethernet2.17"}, {"interface": "Ethernet3"}]),
        ("vias", [{"interface": "Ethernet2.17", "nexthopAddr": "192.0.2.1"}]),
    ],
)
def test_wrong_forwarding_state_cannot_count_as_connected(key, value):
    states, tables = named()
    tables["vrfs"]["PARTNER"]["routes"][SUBNET][key] = value
    assert evaluate(PARTNER, states, tables) == VrfCheck(2, 1, ("connected-route-mismatch",))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("vrfState", "down"),
        ("supported", 1),
        ("protocolState", "down"),
        ("routingState", "down"),
        ("routingDisabled", 0),
        ("routingDisabled", True),
    ],
)
def test_inactive_ipv4_state(key, value):
    states, tables = named()
    target = states["vrfs"]["PARTNER"]
    if key == "routingDisabled":
        target = tables["vrfs"]["PARTNER"]
    elif key != "vrfState":
        target = target["protocols"]["ipv4"]
    target[key] = value
    assert evaluate(PARTNER, states, tables) == VrfCheck(2, 0, ("ipv4-routing-not-ready",))


def test_missing_instance_and_member():
    states, tables = named()
    states["vrfs"]["PARTNER"]["interfacesV4"].pop()
    assert evaluate(PARTNER, states, tables) == VrfCheck(2, 1, ("ipv4-member-missing",))
    for doc in (states, tables):
        del doc["vrfs"]["PARTNER"]
    assert "expected-vrf-missing" in evaluate(PARTNER, states, tables).issues


@pytest.mark.parametrize(
    "bad",
    [
        "ip routing\n",
        PARTNER.replace("ip routing vrf PARTNER", ""),
        DEFAULT.replace("ip routing\n", ""),
        DEFAULT.replace(" no switchport", " shutdown", 1),
        DEFAULT.replace(" no switchport", " no switchport\n shutdown", 1),
        PARTNER.replace(" vrf PARTNER\n", " vrf PARTNER\n shutdown\n", 1),
        DEFAULT.replace(" encapsulation dot1q vlan 410\n", ""),
        DEFAULT.replace("192.0.2.2/24", "dhcp"),
        DEFAULT.replace("203.0.113.1/24", "192.0.2.5/24"),
        DEFAULT.replace("192.0.2.2/24", "192.0.2.2/24\n ip address 198.51.100.1/24 secondary"),
        DEFAULT
        + "interface Ethernet2.18\n encapsulation dot1q vlan 410\n ip address 198.51.100.1/24\n",
    ],
)
def test_no_partial_pass_for_unsupported_input(bad):
    with pytest.raises(ConfigError):
        check_eos_vrf(bad, MEMBERS, ROUTES)


@pytest.mark.parametrize(
    "bad",
    [
        "null",
        "[]",
        "{}",
        '{"vrfs": {"default": {}, "default": {}}}',
        '{"vrfs":{"default":null}}',
        MEMBERS.replace('"Ethernet3"', '"Ethernet2.17"'),
        MEMBERS.replace('"Ethernet3"', "NaN"),
        MEMBERS.replace('"interfacesV4"', '"interfaces"'),
        ROUTES.replace('"routes"', '"other"'),
        ROUTES.replace('"interface"', '"other"'),
        ROUTES.replace('"vias"', '"paths"'),
    ],
)
def test_rejects_incomplete_ambiguous_or_malformed_evidence(bad):
    with pytest.raises(ConfigError):
        if '"routes"' in bad or '"other"' in bad:
            check_eos_vrf(DEFAULT, MEMBERS, bad)
        else:
            check_eos_vrf(DEFAULT, bad, ROUTES)


@pytest.mark.parametrize("mode", ["match", "mismatch", "malformed", "missing", "unsupported"])
def test_cli_keeps_inputs_private(mode, tmp_path, monkeypatch, capsys):
    config = tmp_path / "PRIVATE.cfg"
    config.write_text({"match": DEFAULT, "unsupported": "unknown PRIVATE"}.get(mode, PARTNER))
    routing = tmp_path / "PRIVATE.json"
    if mode != "missing":
        routing.write_text('{"PRIVATE":' if mode == "malformed" else ROUTES)
    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "check-eos-vrf", str(config), str(EXAMPLES / "membership.json"), str(routing)],
    )
    if mode == "match":
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == (1 if mode == "mismatch" else 2)
    out, err = capsys.readouterr()
    if mode in ("match", "mismatch"):
        assert json.loads(out)["matched_interfaces"] == (2 if mode == "match" else 0)
    else:
        assert not out and "Cannot read or validate a device input" in err
    for value in ("PARTNER", "192.0.2.", "Ethernet", "PRIVATE", str(tmp_path)):
        assert value not in out + err
