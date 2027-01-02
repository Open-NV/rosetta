"""Replay saved switch settings through the bundled OpenConfig data model."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_switching import AGGREGATION, ETHERNET, SWITCHED

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures"
LAB = CAPTURES / "sonic/campaigns/sonic-oc-vlan-8"
SOURCES = json.loads((BASE / "fixtures/openconfig-vlan-sources.json").read_text())
EXAMPLES = BASE / "examples"
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1/0/2",
    "iosxe_sdwan": "GigabitEthernet0/1/0",
    "nxos": "Ethernet1/12",
    "eos": "Ethernet1",
    "sonic": "Ethernet4",
}


def source(data):
    return to_openconfig(parse(data["platform"], data["native"]), platform=data["platform"])


def config(data):
    entry = data[INTERFACES]["interface"][0]
    return entry[AGGREGATION if AGGREGATION in entry else ETHERNET][SWITCHED]["config"]


def test_ethernet_trunk_uses_selected_lines_returned_by_ceos():
    capture = json.loads((CAPTURES / "eos/campaign/trial-7.json").read_text())
    eos = next(c for c in capture["cases"] if c["id"] == "vlan-trunk")
    assert eos["status"] == "passed" and not eos["missing"]
    native = (EXAMPLES / "eos-vlan-trunk.cfg").read_text()
    assert native == SOURCES[0]["native"]
    assert [line.strip() for line in native.splitlines()] == eos["readback"]
    oc = json.loads((EXAMPLES / "eos-vlan-trunk.json").read_text())
    assert source(SOURCES[0]) == oc
    assert config(oc) == {
        "interface-mode": "TRUNK",
        "native-vlan": 150,
        "trunk-vlans": [110, 120, 130, 140, 150],
    }
    sonic = json.loads((EXAMPLES / "sonic-vlan-trunk.json").read_text())
    assert (
        sonic
        == json.loads((LAB / "sonic-oc-vlan-eos-readback.json").read_text())[
            "sanitized_readback_config"
        ]
    )
    assert sonic["VLAN_MEMBER"] == {
        f"Vlan{i}|Ethernet0": {"tagging_mode": "untagged" if i == 150 else "tagged"}
        for i in (110, 120, 130, 140, 150)
    }


def test_exact_campaign_input_set_and_image():
    plan = json.loads((BASE / "lab/sonic/campaign-oc-vlan-8.json").read_text())
    manifest = json.loads((LAB / "manifest.json").read_text())
    assert manifest["passed"] == len(SOURCES) == 8 and manifest["failed"] == 0
    assert (
        plan["source_fixture_ids"]
        == [case["id"] for case in SOURCES]
        == [row["case_id"] for row in manifest["cases"]]
    )
    for key in (
        "artifact_sha256",
        "image_config_id",
        "build_label",
        "source_revision",
        "campaign_id",
    ):
        assert manifest[key] == plan[key]
    assert (
        sum(
            len(
                json.loads((LAB / (row["id"] + ".json")).read_text())["sanitized_readback_config"][
                    "VLAN_MEMBER"
                ]
            )
            for row in SOURCES
        )
        == 28
    )


@pytest.mark.parametrize("row", SOURCES, ids=lambda row: row["id"])
def test_openconfig_translation_matches_guest_in_both_directions(row):
    record = json.loads((LAB / (row["id"] + ".json")).read_text())
    research = next(
        c
        for c in json.loads((BASE / "fixtures/research/sonic.json").read_text())
        if c["id"] == row["id"]
    )
    oc = source(row)
    original = deepcopy(oc)
    native = json.loads(
        translate(
            "sonic", from_openconfig(oc, platform="sonic", interface_map=row["interface_map"])
        )
    )
    assert oc == original
    assert record["status"] == "passed" and not record["issues"]
    assert record["input_sha256"] == hashlib.sha256(canonical_input(native)).hexdigest()
    assert (
        native
        == json.loads(research["native"])
        == record["expected_config"]
        == record["sanitized_readback_config"]
    )
    returned = to_openconfig(
        parse("sonic", json.dumps(record["sanitized_readback_config"])), platform="sonic"
    )
    reverse = {v: k for k, v in row["interface_map"].items()}
    back = from_openconfig(returned, platform=row["platform"], interface_map=reverse)
    rendered = translate(row["platform"], back)
    assert to_openconfig(parse(row["platform"], rendered), platform=row["platform"]) == oc


@pytest.mark.parametrize("profile", PORTS)
@pytest.mark.parametrize("index", [1, 3])
def test_access_and_trunk_profiles(profile, index):
    row = SOURCES[index]
    data = source(row)
    if index == 3:
        assert config(data) == {
            "interface-mode": "TRUNK",
            "native-vlan": 211,
            "trunk-vlans": ["210..212", "314..316"],
        }
    else:
        assert config(data) == {"interface-mode": "ACCESS", "access-vlan": 120}
    src = next(iter(row["interface_map"]))
    candidate = from_openconfig(data, platform=profile, interface_map={src: PORTS[profile]})
    if profile == "iosxe_sdwan":
        assert candidate[ROOT]["system"]["config"]["managed-switching"] == {
            "profile": "iosxe_sdwan"
        }
        with pytest.raises(ConfigError):
            translate("iosxe", candidate)
    actual = translate(profile, candidate)
    restored = to_openconfig(parse(profile, actual), platform=profile)
    expected = deepcopy(data)
    port = expected[INTERFACES]["interface"][0]
    port["name"] = port["config"]["name"] = PORTS[profile]
    assert restored == expected


def test_unordered_adjacent_intervals_are_one_vlan_set():
    data = source(SOURCES[3])
    config(data)["trunk-vlans"] = [315, 316, 314, "211..212", 210]
    candidate = from_openconfig(data)
    assert (
        candidate[ROOT]["interfaces"]["interface"][0]["config"]["trunk-allowed"]
        == "210-212,314-316"
    )
    assert to_openconfig(candidate) == source(SOURCES[3])


@pytest.mark.parametrize(
    "values",
    [
        [],
        [0],
        [4095],
        [True],
        ["21"],
        ["10..10"],
        ["11..10"],
        ["010..20"],
        ["1..4095"],
        ["210..212", 211],
        [210, 210],
        ["210..211", "211..213"],
    ],
)
def test_refuse_invalid_or_overlapping_membership(values):
    data = source(SOURCES[3])
    config(data)["trunk-vlans"] = values
    with pytest.raises(ConfigError):
        from_openconfig(data)


@pytest.mark.parametrize(
    "cmd",
    [
        "switchport trunk allowed vlan none",
        "switchport mode trunk\n switchport trunk allowed vlan none",
        "switchport mode access",
        "switchport access vlan 30",
        "no switchport\n switchport mode trunk",
        "switchport mode trunk\n switchport nonegotiate",
    ],
)
def test_refuse_ambiguous_or_unrepresented_native_settings(cmd):
    with pytest.raises(ConfigError):
        to_openconfig(
            parse("iosxe", "interface GigabitEthernet1/0/1\n " + cmd + "\n!\n"), platform="iosxe"
        )


@pytest.mark.parametrize(
    "change",
    [
        "key",
        "extra",
        "mixed",
        "wrong-type",
        "unit",
        "missing-vlan",
        "state",
        "wrong-instance",
        "name",
        "unknown",
    ],
)
def test_refuse_loss_or_ambiguity(change):
    data = source(SOURCES[1])
    item = data[INTERFACES]["interface"][0]
    instance = data[INSTANCES]["network-instance"][0]
    if change == "key":
        instance["vlans"]["vlan"][0]["config"]["vlan-id"] = 200
    elif change == "extra":
        item[ETHERNET]["config"] = {"auto-negotiate": True}
    elif change == "mixed":
        config(data)["native-vlan"] = 120
    elif change == "wrong-type":
        item["config"]["type"] = "iana-if-type:softwareLoopback"
    elif change == "unit":
        item["subinterfaces"] = {"subinterface": [{"index": 0, "config": {"index": 0}}]}
    elif change == "missing-vlan":
        del config(data)["access-vlan"]
    elif change == "state":
        item["state"] = deepcopy(item["config"])
    elif change == "wrong-instance":
        instance["config"]["type"] = "openconfig-network-instance-types:L3VRF"
    elif change == "name":
        instance["name"] = "OTHER"
    else:
        item[ETHERNET][SWITCHED]["config"]["unknown-option"] = 1
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_vrf_and_vlan_database_keep_separate_instances():
    raw = "vrf definition RED\n!\nvlan 20\n name GUEST\n!\ninterface GigabitEthernet1/0/1\n switchport mode access\n switchport access vlan 20\n!\ninterface GigabitEthernet1/0/2\n vrf forwarding RED\n ip address 192.0.2.1 255.255.255.252\n!\n"
    oc = to_openconfig(parse("iosxe", raw), platform="iosxe")
    rows = oc[INSTANCES]["network-instance"]
    assert {r["name"] for r in rows} == {"default", "RED"}
    rows.reverse()
    candidate = from_openconfig(oc, platform="iosxe")
    assert "vrf forwarding RED" in translate("iosxe", candidate)


@pytest.mark.parametrize("profile", ["iosxr", "vyos"])
def test_no_unverified_switchport_target(profile):
    with pytest.raises(ConfigError):
        from_openconfig(
            source(SOURCES[1]),
            platform=profile,
            interface_map={
                "GigabitEthernet1/0/2": "eth0" if profile == "vyos" else "GigabitEthernet0/0/0/1"
            },
        )


def test_real_sonic_vlan_admin_state_is_not_lost_on_cli_targets():
    observed = json.loads((CAPTURES / "sonic/sonic-vlan-members.json").read_text())[
        "sanitized_readback_config"
    ]
    oc = to_openconfig(parse("sonic", json.dumps(observed)), platform="sonic")
    assert oc[INSTANCES]["network-instance"][0]["vlans"]["vlan"][0]["config"]["status"] == "ACTIVE"
    assert json.loads(translate("sonic", from_openconfig(oc, platform="sonic"))) == observed
    with pytest.raises(ConfigError):
        from_openconfig(oc, platform="eos")


def test_bundle_names_and_interface_kind_must_survive_translation():
    oc = source(SOURCES[5])
    assert oc[INTERFACES]["interface"][0]["config"]["type"] == "iana-if-type:ieee8023adLag"
    with pytest.raises(ConfigError):
        from_openconfig(oc, platform="sonic", interface_map={"Port-Channel12": "Ethernet0"})
    target = from_openconfig(
        oc, platform="sonic", interface_map={"Port-Channel12": "PortChannel0012"}
    )
    assert "Vlan401|PortChannel0012" in json.loads(translate("sonic", target))["VLAN_MEMBER"]
    assert config(to_openconfig(target, platform="sonic")) == config(oc)


@pytest.mark.parametrize("selection", ["all", "10,20", "1-4094"])
def test_cli_complete_and_explicit_trunk_lists(selection):
    raw = f"interface Ethernet1\n switchport mode trunk\n switchport trunk allowed vlan {selection}\n!"
    data = to_openconfig(parse("eos", raw), platform="eos")
    full = selection != "10,20"
    assert config(data)["trunk-vlans"] == (["1..4094"] if full else [10, 20])
    target = translate(
        "nxos", from_openconfig(data, platform="nxos", interface_map={"Ethernet1": "Ethernet1/2"})
    )
    assert f"switchport trunk allowed vlan {'all' if full else '10,20'}" in target
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="sonic", interface_map={"Ethernet1": "Ethernet4"})


@pytest.mark.parametrize("selection", [None, [1, 20], [20], [20, 30]])
def test_sonic_refuses_ambiguous_or_missing_membership(selection):
    raw = "vlan 1\n!\nvlan 20\n!\ninterface Ethernet4\n switchport mode trunk\n!"
    data = to_openconfig(parse("eos", raw), platform="eos")
    assert config(data) == {"interface-mode": "TRUNK"}
    if selection:
        config(data)["trunk-vlans"] = selection
        if selection == [20]:
            config(data)["native-vlan"] = 20
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="sonic")


def test_sonic_priority_tags_and_vlan_one_are_not_treated_as_a_native_vlan():
    for vid, tag in [(120, "priority_tagged"), (1, "tagged")]:
        example = {
            "VLAN": {f"Vlan{vid}": {"vlanid": str(vid)}},
            "VLAN_MEMBER": {f"Vlan{vid}|Ethernet0": {"tagging_mode": tag}},
        }
        candidate = parse("sonic", json.dumps(example))
        with pytest.raises(ConfigError):
            to_openconfig(candidate, platform="sonic")


def test_a_switched_parent_cannot_also_own_a_routed_subinterface():
    raw = "interface Ethernet1\n switchport mode access\n switchport access vlan 10\n!\ninterface Ethernet1.20\n encapsulation dot1q vlan 20\n!"
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", raw), platform="eos")


def test_managed_switching_preserves_stp_and_rejects_other_unmapped_controls():
    raw = SOURCES[4]["native"] + "spanning-tree mode rapid-pvst\n"
    original = parse("iosxe_sdwan", raw)
    mapped = to_openconfig(original, platform="iosxe_sdwan")
    assert mapped["openconfig-spanning-tree:stp"]["global"]["config"]["enabled-protocol"] == [
        "openconfig-spanning-tree-types:RAPID_PVST"
    ]
    assert mapped[INSTANCES] == source(SOURCES[4])[INSTANCES]
    extra = parse("iosxe_sdwan", raw + "lacp system-priority 1234\n")
    with pytest.raises(ConfigError):
        to_openconfig(extra, platform="iosxe_sdwan")
    assert (
        original[ROOT]["system"]["config"]["managed-switching"]["spanning-tree-mode"]
        == "rapid-pvst"
    )
