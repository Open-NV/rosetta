"""An independent Ethernet heartbeat and compatible reload settings for an MLAG pair."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.peer_check import check_pair
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures/hardware/eos.json"
CASES = {r["id"]: r["native"] for r in json.loads(FIXTURES.read_text())}
A, B = (CASES["eos-mlag-routed-heartbeat-" + side] for side in ("a", "b"))


def test_direct_heartbeat_paths_in_both_directions_keep_live_reviews():
    for left, right in ((A, B), (B, A)):
        model = parse("eos", left)
        assert not check_references(model)
        assert parse("eos", translate("eos", model)) == model
        result = check_pair("eos", left, right)
        assert result.passed_pair_checks and not result.issues
        assert "mlag-heartbeat-reachability-review-required" in result.reviews
        assert "mlag-reload-and-convergence-review-required" in result.reviews
        assert "multichassis-peer-review-required" in check_device("eos", left).candidate.issues


@pytest.mark.parametrize(
    "original,changed",
    [
        ("198.51.100.1", "198.51.100.2"),
        ("198.51.100.1", "192.0.2.1"),
        ("198.51.100.1", "198.51.100.3"),
        ("198.51.100.2/30", "198.51.100.2/31"),
        ("198.51.100.2/30", "198.51.100.2/29"),
        ("no switchport", "switchport mode access"),
        ("no shutdown", "shutdown"),
        ("no shutdown", ""),
        ("mlag 300", "mlag 301"),
        ("non-mlag 320", "non-mlag 321"),
        (" reload-delay mode lacp standby", ""),
        (" peer-address heartbeat 198.51.100.1", ""),
    ],
)
def test_one_side_changes_fail_in_both_orders(original, changed):
    modified = B.replace(original, changed)
    assert modified != B
    for left, right in ((A, modified), (modified, A)):
        assert not check_pair("eos", left, right).passed_pair_checks


@pytest.mark.parametrize(
    "value,issue",
    [("infinity", "mlag-indefinite-reload-holdoff"), ("0", "mlag-standby-holdoff-not-explicit")],
)
def test_same_risky_delay_on_both_sides_needs_direct_review(value, issue):
    rows = [x.replace("mlag 300", "mlag " + value) for x in (A, B)]
    assert issue in check_pair("eos", *rows).issues


def test_heartbeat_vrf_requires_declaration_and_an_interface_in_that_scope():
    def scoped(text):
        return text.replace("100.2\n reload-delay", "100.2 vrf HB\n reload-delay").replace(
            "100.1\n reload-delay", "100.1 vrf HB\n reload-delay"
        )

    assert {r.code for r in check_references(parse("eos", scoped(A)))} == {"mlag-heartbeat-vrf"}
    rows = ["vrf instance HB\n" + scoped(t) for t in (A, B)]
    assert not check_pair("eos", *rows).passed_pair_checks
    bound = [t.replace(" no switchport", " no switchport\n vrf HB") for t in rows]
    assert check_pair("eos", *bound).passed_pair_checks


@pytest.mark.parametrize("side", ["a", "b"])
@pytest.mark.parametrize("vid,name,port_channel", [(4094, "rosetta-peer", 10), (3010, "PEER2", 27)])
def test_protected_peer_vlan_uses_actual_configured_names_and_expanded_members(
    side, vid, name, port_channel
):
    text = (
        CASES[f"eos-hw-mlag-peer-{side}-redundancy"]
        .replace("4094", str(vid))
        .replace("rosetta-peer", name)
    )
    text = text.replace("Port-Channel10", f"Port-Channel{port_channel}").replace(
        "channel-group 10", f"channel-group {port_channel}"
    )
    model = parse("eos", text)
    assert check_references(model) == ()
    output = translate("eos", model)
    assert output.count(f"vlan {vid}\n") == 1
    assert output.count(f"trunk group {name}\n") == 2
    assert output.count(f"channel-group {port_channel} mode active") == 2
    assert "Ethernet1-2" not in output
    assert parse("eos", output) == model
    assert (
        "eos-vlan-control-and-loop-prevention-review-required"
        in check_device("eos", text).candidate.issues
    )


def test_wrong_or_extended_control_trunk_group_needs_review():
    text = CASES["eos-hw-mlag-peer-a-redundancy"]
    missing = text.replace("switchport trunk group rosetta-peer", "switchport trunk group WRONG")
    assert {r.code for r in check_references(parse("eos", missing))} == {"eos-trunk-group-name"}
    shared = (
        text
        + "\ninterface Port-Channel120\n switchport mode trunk\n switchport trunk group rosetta-peer\n"
    )
    for bad in [missing, shared]:
        assert (
            "mlag-control-group-not-confined-to-peer-link"
            in check_device("eos", bad).candidate.issues
        )


def test_stp_exception_on_nonexistent_non_peer_vlan_detected():
    text = CASES["eos-hw-mlag-peer-a-redundancy"].replace("vlan-id 4094", "vlan-id 200")
    assert {r.code for r in check_references(parse("eos", text))} == {"eos-spanning-tree-vlan"}
    assert "mlag-stp-disabled-outside-control-vlan" in check_device("eos", text).candidate.issues
