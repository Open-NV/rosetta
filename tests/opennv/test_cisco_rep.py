"""Document-backed REP configuration, independent of physical topology checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.ethernet_pair import check_ethernet_pair
from opennv_rosetta.model import validate
from opennv_rosetta.openconfig import to_openconfig

BASE = Path(__file__).resolve().parents[2]
CASES = {
    (profile, row["id"].removeprefix(profile + "-rep-")): row["native"]
    for profile in ("ios", "iosxe")
    for row in json.loads((BASE / f"fixtures/hardware/{profile}.json").read_text())
    if row["feature"] == "Cisco REP"
}
LEFT = (BASE / "examples/ios-rep.cfg").read_text()
RIGHT = (BASE / "examples/iosxe-rep.cfg").read_text()


def config(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["rep"]


def stanza(text):
    return "interface GigabitEthernet1/0/1\n " + text.replace("\n", "\n ") + "\n!\n"


@pytest.mark.parametrize(("platform", "key"), CASES)
def test_synthetic_hardware_examples_have_no_elected_state(platform, key):
    native = CASES[platform, key]
    model = parse(platform, native)
    rendered = translate(platform, model)
    assert parse(platform, rendered) == model
    assert rendered.index("switchport mode trunk") < rendered.index("rep segment")
    result = check_device(platform, native, readback=rendered)
    assert "rep-hardware-and-segment-topology-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
    assert result.comparison in {"identical", "equivalent-model"}
    with pytest.raises(ConfigError):
        translate("iosxe" if platform == "ios" else "ios", model)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("native", ["rep admin vlan 222\n", stanza("rep segment 23")])
def test_an_openconfig_export_must_never_drop_ring_protection(platform, native):
    with pytest.raises(ConfigError):
        to_openconfig(parse(platform, native), platform=platform)


def test_explicit_edge_identity_and_timer_dimensions():
    assert config(parse("ios", LEFT)) == {
        "profile": "ios",
        "segment-id": 47,
        "role": "primary",
        "block": {"offset": -1, "vlans": "20-21"},
        "lsl-age-ms": 5000,
        "preempt-delay-s": 60,
    }
    member = config(parse("iosxe", CASES["iosxe", "boundary"]))
    assert member["role"] == "secondary" and member["no-neighbor"] and member["preferred"]
    fast = parse("iosxe", CASES["iosxe", "fast-timers"])
    assert config(fast)["lsl-age-ms"] == 200
    text = translate("iosxe", fast)
    assert text.index("lsl-retries 3") < text.index("lsl-age-timer 200")
    policy = config(parse("iosxe", CASES["iosxe", "append-vlans"]))
    assert policy["block"] == {"offset": 3, "vlans": "31-33,41"}


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "line",
    [
        "rep segment 0",
        "rep segment 1025",
        "rep segment 42 primary",
        "rep segment 42 no-neighbor",
        "rep segment 42 edge primary no-neighbor",
        "rep segment 42\nrep segment 42",
        "rep stcn stp",
        "rep segment 42\nrep stcn stp",
        "rep segment 42 edge\nrep stcn segment 1025",
        "rep segment 42 edge\nrep stcn segment 5-7,6",
        "rep segment 42 edge\nrep stcn interface Loopback1",
        "rep segment 42 edge\nrep block port 4 vlan all",
        "rep segment 42 edge\nrep preempt delay 30",
        "rep segment 42 edge primary\nrep preempt delay 14",
        "rep segment 42 edge primary\nrep preempt delay 301",
        "rep segment 42 edge primary\nrep block port -257 vlan all",
        "rep segment 42 edge primary\nrep block port 0 vlan all",
        "rep segment 42 edge primary\nrep block port 1 vlan all",
        "rep segment 42 edge primary\nrep block port 257 vlan all",
        "rep segment 42 edge primary\nrep block port id 12345678 vlan all",
        "rep segment 42 edge primary\nrep block port preferred vlan 4095",
        "rep segment 42 edge primary\nrep block port 2 vlan 2-4\nrep block port 4 vlan 7",
        "rep segment 42 edge primary\nrep block port 2 vlan 2-4\nrep block port 2 vlan 4",
        "rep segment 42\nrep lsl-age-timer 119",
        "rep segment 42\nrep lsl-age-timer 10001",
        "rep segment 42\nrep lsl-retries 2",
        "rep segment 42\nrep lsl-retries 11",
        "switchport mode access\nrep segment 42",
        "no switchport\nrep segment 42",
        "ip address 192.0.2.1 255.255.255.0\nrep segment 42",
        "channel-group 10 mode active\nrep segment 42",
        "rep preempt segment 42",
    ],
)
def test_reject_mixed_roles_limits_and_exec_commands(profile, line):
    with pytest.raises(ConfigError):
        parse(profile, stanza(line))


@pytest.mark.parametrize("profile", ["iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"])
def test_prevent_unverified_mapping(profile):
    with pytest.raises(ConfigError):
        parse(profile, stanza("rep segment 7"))
    with pytest.raises(ConfigError):
        translate(profile, parse("ios", LEFT))


@pytest.mark.parametrize("timer", [120, 200, 2999, 3001, 9999])
def test_classic_timer_steps_have_their_own_scope(timer):
    with pytest.raises(ConfigError):
        parse("ios", stanza(f"rep segment 1\nrep lsl-age-timer {timer}"))


@pytest.mark.parametrize("value", [0, 1, 4095])
def test_explicit_admin_vlan_limits(value):
    with pytest.raises(ConfigError):
        parse("iosxe", f"rep admin vlan {value}\n")


@pytest.mark.parametrize(
    "patch",
    [
        {"no-neighbor": False},
        {"block": {"offset": 1, "vlans": "20"}},
        {"block": {"preferred": False, "vlans": "20"}},
        {"block": {"offset": 3, "preferred": True, "vlans": "20"}},
        {"block": {"port-id": "not-an-id", "vlans": "all"}},
        {"role": "secondary"},
        {"notify-interface": "Port-channel2\nshutdown"},
        {"notify-segments": "1025"},
        {"lsl-retries": 5},
        {"profile": "iosxe"},
    ],
)
def test_structured_input_cannot_bypass_the_profile_or_role(patch):
    model = parse("ios", LEFT)
    config(model).update(patch)
    with pytest.raises(ConfigError):
        validate(model)


def test_two_edge_ports_on_one_device_are_distinct_from_peer_checks():
    full = CASES["ios", "two-edges"]
    report = check_device("ios", full)
    assert "rep-multiple-local-primary-edges" not in report.candidate.issues
    duplicate = full.replace("58 edge\n", "58 edge primary\n")
    assert "rep-multiple-local-primary-edges" in check_device("ios", duplicate).candidate.issues
    mixed = full.replace("58 edge\n", "58\n")
    assert "rep-mixed-local-edge-and-internal-ports" in check_device("ios", mixed).candidate.issues
    third = full + "interface GigabitEthernet1/0/3\n rep segment 58\n!\n"
    issues = check_device("ios", third).candidate.issues
    assert "rep-more-than-two-local-segment-ports" in issues
    assert "rep-trunk-mode-not-explicit" in issues


def test_adjacent_trunks_compare_only_declared_values():
    result = check_ethernet_pair("ios", LEFT, "iosxe", RIGHT)
    assert result.passed_pair_checks
    assert {"rep-admin-vlan", "rep-segment-id", "rep-lsl-age-ms"} <= set(result.compared)
    assert "rep-topology-and-failover-unverified" in result.reviews
    assert (
        "rep-segment-id"
        not in check_ethernet_pair(
            "ios", LEFT, "iosxe", RIGHT.replace(" rep segment 47\n rep lsl-age-timer 5000\n", "")
        ).compared
    )


@pytest.mark.parametrize(
    "before,after,issue",
    [
        ("admin vlan 210", "admin vlan 215", "rep-admin-vlan-mismatch"),
        ("segment 47", "segment 48", "rep-segment-id-mismatch"),
        ("5000", "6000", "rep-lsl-age-mismatch"),
        ("segment 47", "segment 47 edge no-neighbor", "rep-no-neighbor-facing-rep-port"),
    ],
)
def test_matching_trunks_do_not_hide_rep_misconfiguration(before, after, issue):
    result = check_ethernet_pair("ios", LEFT, "iosxe", RIGHT.replace(before, after))
    assert not result.passed_pair_checks
    assert result.issues == (issue,)


def test_limited_fragments_distinguish_absent_settings_from_conflicts():
    right = RIGHT.replace("rep admin vlan 210\n", "").replace(" rep lsl-age-timer 5000\n", "")
    result = check_ethernet_pair("ios", LEFT, "iosxe", right)
    assert not result.issues and not result.passed_pair_checks
    assert {"rep-admin-vlan-not-explicit-on-both", "rep-lsl-age-not-explicit-on-both"} <= set(
        result.reviews
    )
    restricted = LEFT.replace("20-22,210", "22")
    issues = check_device("ios", restricted).candidate.issues
    assert {"rep-admin-vlan-outside-trunk-review-required", "rep-block-vlans-outside-trunk"} <= set(
        issues
    )
