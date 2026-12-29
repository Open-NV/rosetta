"""A group MAC has a set of L2 targets. A unicast entry has just one action."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.static_fdb import normalize_mac

GROUP = "0300.0000.0314"
COMMAND = f"mac address-table static {GROUP} vlan 314 interface "


def base(*names):
    return "vlan 314\n" + "".join(
        f"interface {name}\n switchport\n switchport mode access\n switchport access vlan 314\n!\n"
        for name in names
    )


EOS = base("Ethernet3", "Ethernet4", "Ethernet5", "Port-Channel21")


@pytest.mark.parametrize(
    "profile,scope,outputs,ports",
    [
        ("ios", base("GigabitEthernet0/1"), "gigabitethernet 0/1", ["GigabitEthernet0/1"]),
        (
            "iosxe",
            base("GigabitEthernet1/0/1", "GigabitEthernet1/0/2"),
            "GigabitEthernet1/0/2 gigabitethernet 1/0/1",
            ["GigabitEthernet1/0/1", "GigabitEthernet1/0/2"],
        ),
        ("eos", EOS, "ethernet 3-5", ["Ethernet3", "Ethernet4", "Ethernet5"]),
        ("eos", EOS, "Ethernet3,5", ["Ethernet3", "Ethernet5"]),
        ("eos", EOS, "Port-Channel21 ethernet 3", ["Ethernet3", "Port-Channel21"]),
        ("eos", EOS, "Ethernet4", ["Ethernet4"]),
        ("eos", EOS, "Ethernet3-4,5", ["Ethernet3", "Ethernet4", "Ethernet5"]),
    ],
)
def test_multicast_ports(profile, scope, outputs, ports):
    raw = scope + COMMAND + outputs + "\n"
    candidate = parse(profile, raw)
    assert candidate[ROOT]["static-fdb"] == {
        "profile": profile,
        "entry": [{"mac-address": GROUP, "vlan": 314, "multicast-interface": ports}],
    }
    assert parse(profile, translate(profile, candidate)) == candidate
    review = check_device(profile, raw).candidate
    assert review.round_trip and not review.passed
    assert "static-multicast-replication-and-snooping-review-required" in review.issues
    for other in ("nxos", "sonic", "iosxr", "vyos", "iosxe_sdwan", "ios", "eos", "iosxe"):
        if other != profile:
            with pytest.raises(ConfigError):
                translate(other, candidate)


@pytest.mark.parametrize(
    "target",
    [
        "Ethernet3 Ethernet3",
        "Ethernet3 ethernet 3",
        "Ethernet3-5,4",
        "Ethernet5-3",
        "Ethernet3-",
        "Ethernet4-4",
        "Ethernet3,,5",
        "Ethernet0",
        "Ethernet03",
        "Ethernet3-9999",
        "Ethernet3-" + ("9" * 5000),
        "Ethernet3/4",
        "Ethernet3-6",
        "Ethernet3Ethernet4",
        "Ethernet3 junk",
        "Ethernet3 drop",
        "Ethernet3 Port-Channel22",
    ],
)
def test_bad_or_unresolved_egress(target):
    with pytest.raises(ConfigError):
        parse("eos", EOS + COMMAND + target + "\n")


@pytest.mark.parametrize(
    "mac",
    ["0000.0000.0000", "ffff.ffff.ffff", "0100.5e00.0001", "0180.c200.000e", "0200.0000.0314"],
)
def test_restricted_macs_and_unicast_lists(mac):
    with pytest.raises(ConfigError):
        parse("eos", EOS + COMMAND.replace(GROUP, mac) + "Ethernet3 Ethernet4\n")
    with pytest.raises(ConfigError):
        normalize_mac(GROUP)


def test_order_is_set_semantics_but_each_vlan_mac_pair_must_be_unique():
    entries = EOS + COMMAND + "Ethernet3 Ethernet4\n"
    model = parse("eos", entries)
    assert parse("eos", EOS + COMMAND + "Ethernet4 Ethernet3\n") == model
    assert merge(model, model) == model
    with pytest.raises(ConfigError):
        merge(model, parse("eos", EOS + COMMAND + "Ethernet4\n"))
    with pytest.raises(ConfigError):
        parse("eos", entries + COMMAND + "Et4-5\n")
    assert parse("eos", entries + COMMAND + "Ethernet5\n") == parse(
        "eos", EOS + COMMAND + "Et3-5\n"
    )
    assert parse("eos", EOS + COMMAND + "Et3\n" + COMMAND + "Po21\n") == parse(
        "eos", EOS + COMMAND + "Port-Channel21 Ethernet3\n"
    )
    for other in (
        "no switchport",
        "channel-group 13 mode active",
        "vrf BLUE",
        "switchport access vlan 315",
    ):
        with pytest.raises(ConfigError):
            parse(
                "eos",
                entries.replace(
                    "interface Ethernet4\n switchport\n", f"interface Ethernet4\n {other}\n"
                ),
            )


@pytest.mark.parametrize(
    "change",
    [
        {"drop": True},
        {"interface": "Ethernet3"},
        {"multicast-interface": []},
        {"multicast-interface": ["Ethernet3", "Ethernet3"]},
        {"multicast-interface": ["Ethernet3", "ethernet3"]},
        {"multicast-interface": ["Ethernet3", "Port-Channel22"]},
        {"multicast-interface": "Ethernet3"},
        {"mac-address": "0200.0000.0314", "multicast-interface": ["Ethernet3"]},
        {"multicast-interface": ["Ethernet3"], "drop": True},
        {"multicast-interface": ["Ethernet3"], "interface": "Ethernet4"},
    ],
)
def test_typed_destination_choice(change):
    candidate = deepcopy(parse("eos", EOS + COMMAND + "Ethernet4\n"))
    row = candidate[ROOT]["static-fdb"]["entry"][0]
    del row["multicast-interface"]
    row.update(change)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_scope_and_multicast_drop():
    for profile, port in (
        ("nxos", "Ethernet1/3"),
        ("ios", "GigabitEthernet0/1"),
        ("iosxe", "GigabitEthernet1/0/3"),
        ("eos", "Ethernet4"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, base(port) + COMMAND.replace("interface ", "drop\n"))
    with pytest.raises(ConfigError):
        parse("nxos", base("Ethernet1/3") + COMMAND + "Ethernet1/3\n")
    raw = base("FastEthernet0/1", "FastEthernet0/2") + COMMAND + "FastEthernet0/1 FastEthernet0/2\n"
    ios = parse("ios", raw.replace("mac address-table", "mac-address-table"))
    assert parse("ios", translate("ios", ios)) == ios == parse("ios", raw)
    with pytest.raises(ConfigError):
        parse("iosxe", raw.replace("mac address-table", "mac-address-table"))


def test_nexus_dotted_shorthand_stays_nexus_specific():
    raw = base("Ethernet1/2") + COMMAND.replace(GROUP, "1.B.1") + "ethernet 1/2\n"
    model = parse("nxos", raw)
    assert "0001.000b.0001" in translate("nxos", model)
    assert parse("nxos", translate("nxos", model)) == model
    for profile in ("ios", "iosxe", "eos"):
        with pytest.raises(ConfigError):
            parse(profile, raw)


@pytest.mark.parametrize(
    "mac", ["0100.5e40.0301", "0100.5e7f.ffff", "3333.ff00.0314", "3333.0000.0001"]
)
def test_eos_mapped_mac_trial_mismatch_is_blocked_in_both_directions(mac):
    with pytest.raises(ConfigError):
        parse("eos", EOS + COMMAND.replace(GROUP, mac) + "Et3,5\n")
    candidate = parse("eos", EOS + COMMAND + "Ethernet4\n")
    candidate[ROOT]["static-fdb"]["entry"][0]["mac-address"] = mac
    with pytest.raises(ConfigError):
        translate("eos", candidate)
