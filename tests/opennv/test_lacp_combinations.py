"""Generated two-member Ethernet variations across all eight native profiles.

The literal commands are synthetic and remain offline. See docs/lacp.md for
release scope and which profiles require separate peer or controller review.
"""

import json
from itertools import product

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

SWITCHES = {
    "ios": ("Port-channel", "GigabitEthernet1/0/"),
    "iosxe": ("Port-channel", "GigabitEthernet1/0/"),
    "nxos": ("port-channel", "Ethernet1/"),
    "eos": ("Port-Channel", "Ethernet"),
}
MODES = ("active", "passive")
LIMITS = (1, 4096, 65535)
PROFILES = (*SWITCHES, "iosxe_sdwan", "iosxr", "sonic", "vyos")


def replay(profile, original, changes):
    model = parse(profile, original)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    report = check_device(profile, original, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"}
    assert report.candidate.round_trip and report.readback.round_trip
    assert len(set(changes)) == len(changes) == (4 if profile == "vyos" else 3)
    for changed in changes:
        assert changed != original
        assert check_device(profile, original, readback=changed).comparison == "different"
    return {r["name"]: r["config"] for r in model[ROOT]["interfaces"]["interface"]}, report


def flipped(mode):
    return "passive" if mode == "active" else "active"


def switch_text(profile, mode, rate, count, minimum, priority):
    group, port = SWITCHES[profile]
    timer = "lacp timer" if profile == "eos" else "lacp rate"
    threshold = "lacp min-links" if profile == "nxos" else "port-channel min-links"
    lines = ["feature lacp"] if profile == "nxos" else []
    lines.extend(
        ("lacp system-priority 24576", f"interface {group}12", f" {threshold} {minimum}", "!")
    )
    for n in range(1, count + 1):
        lines.extend(
            (
                f"interface {port}{n}",
                f" channel-group 12 mode {mode}",
                f" {timer} {rate}",
                f" lacp port-priority {priority}",
                "!",
            )
        )
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize(
    "profile,mode,rate,count,minimum,priority",
    [
        values
        for values in product(SWITCHES, MODES, ("fast", "normal"), (1, 2, 3), (2, 3), LIMITS)
        if not (values[0] == "nxos" and values[2] == "normal")
    ],
)
def test_switch_selection_and_count(profile, mode, rate, count, minimum, priority):
    group, port = SWITCHES[profile]
    native = switch_text(profile, mode, rate, count, minimum, priority)
    cfg, report = replay(
        profile,
        native,
        [
            native.replace("mode " + mode, "mode " + flipped(mode), 1),
            native.replace(f"min-links {minimum}", f"min-links {5 - minimum}"),
            native.replace(f"port-priority {priority}", "port-priority 42", 1),
        ],
    )
    assert cfg[group + "12"]["lacp"] == {"profile": profile, "min-links": minimum}
    for n in range(1, count + 1):
        child = cfg[port + str(n)]
        assert child["channel-group"] == {"id": 12, "mode": mode}
        assert child["lacp"] == {"profile": profile, "rate": rate, "port-priority": priority}
    assert {i.code for i in report.candidate.unresolved} == (
        {"lacp-minimum-members"} if count < minimum else set()
    )
    assert "lacp-peer-and-platform-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    "profile,target,scope",
    [
        (p, t, s)
        for p, t, s in product(SWITCHES, PROFILES, ("global", "member", "aggregate"))
        if p != t
    ],
)
def test_explicit_switch_controls_cannot_disappear_on_other_profiles(profile, target, scope):
    group, port = SWITCHES[profile]
    threshold = "lacp min-links" if profile == "nxos" else "port-channel min-links"
    text = {
        "global": "lacp system-priority 128\n",
        "member": f"interface {port}1\n lacp port-priority 1024\n",
        "aggregate": f"interface {group}12\n {threshold} 2\n",
    }[scope]
    data = parse(profile, text)
    with pytest.raises(ConfigError):
        translate(target, data)


@pytest.mark.parametrize(
    "number,first,second,priority", list(product((1, 21, 128), MODES, MODES, (0, 32768, 65535)))
)
def test_managed_members_retain_peer_dependent_modes(number, first, second, priority):
    profile = "iosxe_sdwan"
    ports = ["GigabitEthernet0/1/2", "GigabitEthernet0/1/3"]
    native = f"lacp system-priority {priority}\n"
    for name, mode in zip(ports, (first, second), strict=True):
        native += f"interface {name}\n lacp port-priority {priority}\n channel-group {number} mode {mode}\n!\n"
    cfg, report = replay(
        profile,
        native,
        [
            native.replace(f"system-priority {priority}", "system-priority 42"),
            native.replace(f"port-priority {priority}", "port-priority 43", 1),
            native.replace("mode " + first, "mode " + flipped(first), 1),
        ],
    )
    for name, mode in zip(ports, (first, second), strict=True):
        assert cfg[name]["channel-group"] == {"id": number, "mode": mode}
        assert cfg[name]["managed-switching"] == {
            "profile": profile,
            "lacp-port-priority": priority,
        }
    assert (
        "sdwan-lan-switching-manager-preview-and-topology-review-required"
        in report.candidate.issues
    )


@pytest.mark.parametrize(
    "minimum,first,second,priority,short",
    list(product((1, 2), MODES, MODES, LIMITS, (False, True))),
)
def test_xr_period_and_member_selection(minimum, first, second, priority, short):
    native = f"interface Bundle-Ether20\n bundle minimum-active links {minimum}\n!\n"
    for n, mode in enumerate((first, second)):
        native += f"interface TenGigE0/0/0/{n}\n bundle id 20 mode {mode}\n bundle port-priority {priority}\n"
        if short:
            native += " lacp period short\n"
        native += "!\n"
    cfg, report = replay(
        "iosxr",
        native,
        [
            native.replace(
                f"minimum-active links {minimum}", f"minimum-active links {3 - minimum}"
            ),
            native.replace(f"port-priority {priority}", "port-priority 42", 1),
            native.replace("mode " + first, "mode " + flipped(first), 1),
        ],
    )
    assert cfg["Bundle-Ether20"]["iosxr-bundle"]["minimum-active-links"] == minimum
    for n, mode in enumerate((first, second)):
        child = cfg[f"TenGigE0/0/0/{n}"]
        expected = {"profile": "iosxr", "port-priority": priority}
        if short:
            expected["lacp-period-short"] = True
        assert child["iosxr-bundle-member"] == expected
        assert child["channel-group"] == {"id": 20, "mode": mode}
    assert "iosxr-bundle-hardware-review-required" in report.candidate.issues


def sonic_channel(minimum, state, ports):
    return json.dumps(
        {
            "PORTCHANNEL": {"PortChannel20": {"admin_status": state, "min_links": str(minimum)}},
            "PORTCHANNEL_MEMBER": {f"PortChannel20|Ethernet{n}": {} for n in ports},
        }
    )


@pytest.mark.parametrize(
    "minimum,state,ports", list(product((1, 2), ("up", "down"), ((0, 4), (4, 8), (0, 4, 8))))
)
def test_sonic_config_db_channel_and_sibling_members(minimum, state, ports):
    native = sonic_channel(minimum, state, ports)
    cfg, _ = replay(
        "sonic",
        native,
        [
            sonic_channel(3 - minimum, state, ports),
            sonic_channel(minimum, "down" if state == "up" else "up", ports),
            sonic_channel(minimum, state, (*ports[:-1], 12)),
        ],
    )
    parent = cfg["PortChannel20"]
    assert parent["min-links"] == minimum and parent["enabled"] == (state == "up")
    assert {k: v["aggregate-id"] for k, v in cfg.items() if k.startswith("Ethernet")} == {
        f"Ethernet{n}": "PortChannel20" for n in ports
    }
    assert json.loads(translate("sonic", parse("sonic", native))) == json.loads(native)


@pytest.mark.parametrize(
    "minimum,rate,policy,ports",
    list(
        product(
            (0, 1, 2),
            ("slow", "fast"),
            ("layer2", "layer2+3", "layer3+4", "encap2+3", "encap3+4"),
            (("eth1", "eth2"), ("eth2", "eth3")),
        )
    ),
)
def test_vyos_bond_preserves_explicit_zero_and_hash_policy(minimum, rate, policy, ports):
    native = "".join(
        f"set interfaces bonding bond0 {line}\n"
        for line in (
            "mode 802.3ad",
            f"member interface {ports[0]}",
            f"member interface {ports[1]}",
            f"min-links {minimum}",
            f"lacp-rate {rate}",
            f"hash-policy {policy}",
        )
    )
    other_hash = "layer2" if policy != "layer2" else "layer3+4"
    other_rate = "slow" if rate == "fast" else "fast"
    cfg, report = replay(
        "vyos",
        native,
        [
            native.replace(f"min-links {minimum}", f"min-links {(minimum + 1) % 3}"),
            native.replace(f"lacp-rate {rate}", f"lacp-rate {other_rate}"),
            native.replace(f"hash-policy {policy}", f"hash-policy {other_hash}"),
            native.replace(ports[1], "eth4"),
        ],
    )
    assert cfg["bond0"]["vyos-bonding"] == {
        "mode": "802.3ad",
        "min-links": minimum,
        "hash-policy": policy,
        "lacp-rate": rate,
        "bond-member": [{"interface": name} for name in ports],
    }
    assert "vyos-bond-peer-and-hardware-review-required" in report.candidate.issues
