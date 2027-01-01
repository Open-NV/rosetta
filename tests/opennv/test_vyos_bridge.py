"""Integrated VyOS bridge, access, anycast and VLAN checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
CASES = {
    row["id"]: row["native"]
    for row in json.loads((REPO / "fixtures/research/vyos.json").read_text())
    if "set interfaces bridge " in row["native"]
}
ANYCAST = CASES["vyos-anycast-gateway-pseudo-ethernet"]
PORT = "set interfaces bridge br10 member interface eth0"
VLAN = "set interfaces bridge br10 enable-vlan"
STP = "set interfaces bridge br10 stp"


def roundtrip(native):
    require_valid(native)
    model = parse("vyos", native)
    rendered = translate("vyos", model)
    require_valid(rendered)
    assert parse("vyos", rendered) == model
    assert merge(model, model) == model
    return model


@pytest.mark.parametrize("case", sorted(CASES))
def test_bridge_examples(case):
    model = roundtrip(CASES[case])
    if case == "vyos-vxlan-svd-evpn-vni":
        assert model[ROOT]["vyos-vxlan"]["bridge"] == [{"name": "br110", "member": ["vxlan10"]}]
        with pytest.raises(ConfigError):
            translate("iosxe", model)
    elif case == "vyos-bridge-igmp-snooping":
        assert model[ROOT]["multicast"]["snooping-bridge"][0]["snooping"]
    else:
        assert any("vyos-bridge" in row["config"] for row in model[ROOT]["interfaces"]["interface"])
        with pytest.raises(ConfigError):
            translate("iosxe", model)


def test_integrated_access_lab_and_missing_interface_review():
    native = (REPO / "lab/vyos/access/candidate.set").read_text()
    device = roundtrip(native)[ROOT]
    assert {"interfaces", "vyos-bridge-filter", "sflow"} <= device.keys()
    bridge = device["interfaces"]["interface"][0]
    assert bridge["name"] == "br10"
    assert bridge["config"]["address"] == ["192.0.2.10/29"]
    assert [item["interface"] for item in bridge["config"]["vyos-bridge"]["bridge-member"]] == [
        "eth0",
        "eth1",
    ]
    check = check_device("vyos", native)
    assert check.candidate.round_trip and not check.passed_offline_checks
    assert "vyos-bridge-vlan-and-loop-review-required" in check.candidate.issues
    assert {issue.code for issue in check.candidate.unresolved} == {
        "sflow-interface",
        "bridge-member-interface",
    }
    standalone = (
        native
        + "set interfaces ethernet eth0 description 'LAB-A'\nset interfaces ethernet eth1 description 'LAB-B'\n"
    )
    assert not check_device("vyos", standalone).candidate.unresolved


@pytest.mark.parametrize(
    "tail",
    [
        ["member interface eth0", "member interface eth0"],
        ["member interface eth0 bpdu-guard"],
        ["member interface eth0 native-vlan 10"],
        ["member interface eth0 allowed-vlan 10-20"],
        ["member interface br10"],
        ["member interface eth0.4095"],
        ["member interface eth0.0"],
        ["member interface eth0 cost 100"],
        ["enable-vlan", "member interface eth0 allowed-vlan 20-10"],
        [
            "enable-vlan",
            "member interface eth0 allowed-vlan 100-200",
            "member interface eth0 allowed-vlan 200-250",
        ],
        ["enable-vlan", "member interface eth0 native-vlan 4095"],
        ["enable-vlan", "member interface eth0 allowed-vlan 100-100"],
        ["enable-vlan", "member interface eth0 allowed-vlan 4095"],
        ["enable-vlan", "member interface eth0 allowed-vlan 0"],
        ["enable-vlan", "vif 0 address 192.0.2.10/24"],
        ["enable-vlan", "vif 100 address 192.0.2.10"],
        ["vif 100 address 192.0.2.10/24"],
        ["stp", "priority 1234"],
        ["stp", "hello-time 0"],
        ["stp", "hello-time 11"],
        ["stp", "max-age 41"],
        ["stp", "forwarding-delay 201"],
        ["stp", "member interface eth0 bpdu-guard", "member interface eth0 root-guard"],
        ["stp", "member interface eth0 cost 0"],
        ["stp", "member interface eth0 priority 64"],
        ["protocol 802.1x"],
        ["igmp snooping", "enable-vlan", "member interface eth0 allowed-vlan 4096"],
    ],
)
def test_bridge_invalid(tail):
    with pytest.raises(ConfigError):
        parse("vyos", "\n".join("set interfaces bridge br10 " + entry for entry in tail))


@pytest.mark.parametrize(
    "other",
    [
        PORT.replace("br10", "br11"),
        "set interfaces ethernet eth0 address 192.0.2.1/24",
        "set interfaces bonding bond0 mode active-backup\nset interfaces bonding bond0 member interface eth0",
        "set interfaces bridge br11 igmp snooping\nset interfaces bridge br11 member interface eth0",
    ],
)
def test_conflicting_member_ownership(other):
    with pytest.raises(ConfigError):
        parse("vyos", PORT + "\n" + other)


@pytest.mark.parametrize(
    "bad",
    [
        ANYCAST.replace("02:00", "ff:00"),
        ANYCAST.replace("02:00:00:00:01:00", "00:00:00:00:00:00"),
        ANYCAST.replace("source-interface br100", "source-interface eth1"),
        ANYCAST.replace("source-interface br100", "source-interface br200"),
        ANYCAST.replace("source-interface br100", "source-interface br100.10"),
        ANYCAST.replace("peth100", "br20"),
        ANYCAST.splitlines()[0] + "\n" + "\n".join(ANYCAST.splitlines()[1:3]),
        ANYCAST.rsplit("\n", 1)[0],
    ],
)
def test_anycast_requires_bridge_and_mac(bad):
    with pytest.raises(ConfigError):
        parse("vyos", bad)


def test_membership_replacement_requires_review():
    with pytest.raises(ConfigError):
        merge(parse("vyos", PORT.replace("eth0", "eth1")), parse("vyos", PORT))


def test_bridge_options_round_trip_without_inferred_igmp():
    text = "\n".join(
        [
            STP,
            VLAN,
            PORT,
            PORT + " cost 200",
            PORT + " priority 16",
            PORT + " root-guard",
            PORT + " allowed-vlan 4090-4094",
            PORT + " disable-learning",
            "set interfaces bridge br10 priority 32768",
            "set interfaces bridge br10 hello-time 2",
        ]
    )
    device = roundtrip(text)
    assert "igmp" not in translate("vyos", device)
    row = device[ROOT]["interfaces"]["interface"][0]
    row["config"]["vyos-bridge"]["stp"] = False
    with pytest.raises(ConfigError):
        validate(device)


def test_full_bridge_with_snooping_has_one_owner_regardless_of_line_order():
    for commands in (
        [PORT, VLAN, "set interfaces bridge br10 igmp snooping"],
        [VLAN, "set interfaces bridge br10 igmp snooping", PORT],
    ):
        model = roundtrip("\n".join(commands))
        assert "multicast" not in model[ROOT]
        assert translate("vyos", model).count("igmp snooping") == 1


@pytest.mark.parametrize(
    "family,key", [("ip", "ipv4-source-validation"), ("ipv6", "ipv6-source-validation")]
)
def test_vif_policy_does_not_override_bridge_or_sibling(family, key):
    candidate = (
        "\n".join(
            (
                VLAN,
                f"set interfaces bridge br10 {family} source-validation strict",
                f"set interfaces bridge br10 vif 120 {family} source-validation disable",
                "set interfaces bridge br10 vif 120 ip enable-proxy-arp",
                "set interfaces bridge br10 vif 122 ip proxy-arp-pvlan",
                "set interfaces bridge br10 vif 120 address 192.0.2.1/24",
                "set interfaces bridge br10 vif 120 address 2001:db8::1/64",
            )
        )
        + "\n"
    )
    model = roundtrip(candidate)
    bridge = model[ROOT]["interfaces"]["interface"][0]["config"]["vyos-bridge"]
    assert bridge[key] == "strict" and "proxy-arp-pvlan" not in bridge
    assert bridge["bridge-vif"] == [
        {
            "vlan-id": 120,
            key: "disabled",
            "enable-proxy-arp": True,
            "vif-address": ["192.0.2.1/24", "2001:db8::1/64"],
        },
        {"vlan-id": 122, "proxy-arp-pvlan": True},
    ]
    assert "urpf-return-path-review-required" in check_device("vyos", candidate).candidate.issues
    with pytest.raises(ConfigError):
        translate("eos", model)


def test_local_proxy_and_ordinary_proxy_have_different_risks():
    def codes(key):
        return set(check_device("vyos", CASES["vyos-isolation-" + key]).candidate.issues)

    routed = "vyos-isolated-members-routed-path-review-required"
    normal = "vyos-bridge-proxy-arp-route-review-required"
    assert routed not in codes("gateway")
    assert normal in codes("routed-proxy") and routed not in codes("routed-proxy")
    assert routed in codes("local-proxy") and normal not in codes("local-proxy")
    assert {normal, routed} <= codes("both-proxies")
    different = CASES["vyos-isolation-gateway"] + "set interfaces bridge br99 ip proxy-arp-pvlan\n"
    assert routed not in check_device("vyos", different).candidate.issues


@pytest.mark.parametrize(
    "tail",
    [
        "ip proxy-arp-pvlan enable",
        "ipv6 proxy-arp-pvlan",
        "ip source-validation any",
        "vif 120 ip enable-arp-ignore false",
        "vif 120 ip source-validation disabled",
        "vif 4095 ip proxy-arp-pvlan",
        "vif 12",
        "vif 120 ip enable-proxy-arp command",
    ],
)
def test_invalid_bridge_controls_are_rejected(tail):
    with pytest.raises(ConfigError):
        parse("vyos", VLAN + "\nset interfaces bridge br10 " + tail + "\n")


def test_bridge_controls_reject_unset_flags_and_empty_vif():
    candidate = VLAN + "\nset interfaces bridge br10 vif 123 ip proxy-arp-pvlan\n"
    with pytest.raises(ConfigError):
        parse("vyos", candidate + candidate.splitlines()[-1] + "\n")
    model = roundtrip(candidate)
    vif = model[ROOT]["interfaces"]["interface"][0]["config"]["vyos-bridge"]["bridge-vif"][0]
    vif["proxy-arp-pvlan"] = False
    with pytest.raises(ConfigError):
        validate(model)
    del vif["proxy-arp-pvlan"]
    with pytest.raises(ConfigError):
        validate(model)
