"""Public XR configuration, device review and paired Ethernet design checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.xr_iccp_pair import check_xr_iccp_pair

HARDWARE = Path(__file__).resolve().parents[2] / "fixtures/hardware/iosxr.json"
CASES = {row["id"]: row["native"] for row in json.loads(HARDWARE.read_text())}
LEFT, RIGHT = (CASES[f"iosxr-iccp-attachment-{n}"] for n in (1, 2))


def test_pair_and_public_projection():
    result = check_xr_iccp_pair(LEFT, RIGHT)
    assert result.passed_pair_checks and not result.issues
    assert "verify-ldp-reachability-and-iccp-synchronization" in result.reviews
    for native in LEFT, RIGHT:
        model = parse("iosxr", native)
        assert not check_references(model)
        rendered = translate("iosxr", model)
        assert rendered.index("redundancy iccp group") < rendered.index("interface Bundle-Ether")
        assert parse("iosxr", rendered) == model
        findings = check_device("iosxr", native, readback=rendered)
        assert not findings.passed_offline_checks
        assert "iosxr-iccp-ldp-and-peer-review-required" in findings.candidate.issues
        assert "iosxr-mlacp-peer-and-topology-review-required" in findings.candidate.issues
        for profile in ("ios", "iosxe", "eos", "sonic", "nxos", "vyos", "iosxe_sdwan"):
            with pytest.raises(ConfigError):
                translate(profile, model)
    with pytest.raises(ConfigError):
        merge(parse("iosxr", LEFT), parse("iosxr", RIGHT))


@pytest.mark.parametrize(
    ("before", "after", "issue"),
    [
        ("member neighbor 192.0.2.1", "member neighbor 192.0.2.7", "nonreciprocal-ldp-peers"),
        ("node 2", "node 1", "duplicate-mlacp-node"),
        ("system priority 10", "system priority 9", "iccp-system-priority-mismatch"),
        ("system mac 0200", "system mac 0600", "iccp-system-mac-mismatch"),
        ("mac-address 0200", "mac-address 0a00", "bundle-mac-mismatch"),
        ("router-id 192.0.2.2", "router-id 192.0.2.9", "right-backbone-ldp-identity"),
        ("mode active", "mode on", "right-requires-active-lacp-members"),
        (
            "bundle id 10 mode active\n no shutdown",
            "bundle id 10 mode active\n shutdown",
            "right-requires-active-lacp-members",
        ),
        ("mlacp iccp-group 10", "mlacp iccp-group 12", "right-bundle-group-binding"),
        ("suppress-flaps 300", "suppress-flaps 100", "right-bundle-timer-policy"),
        (
            "wait-while 100",
            "minimum-active links 2\n bundle wait-while 100",
            "right-insufficient-member-links",
        ),
        (" member neighbor 192.0.2.1\n", "", "right-incomplete-iccp-identity"),
        (" backbone interface TenGigE0/0/0/9\n", "", "right-requires-one-backbone"),
        ("mlacp node 2", "mlacp node PRIVATE", "right-invalid-configuration"),
    ],
)
def test_offline_pair_rejects_role_and_topology_errors(before, after, issue):
    assert before in RIGHT
    result = check_xr_iccp_pair(LEFT, RIGHT.replace(before, after))
    assert issue in result.issues and not result.passed_pair_checks
    assert "192.0.2" not in repr(result) and "PRIVATE" not in repr(result)


def test_mutually_consistent_but_unsuitable_pair():
    assert not check_xr_iccp_pair(LEFT, LEFT).passed_pair_checks
    assert not check_xr_iccp_pair("", None).passed_pair_checks
    assert not check_xr_iccp_pair(
        "interface Loopback0\n", "interface Loopback0\n"
    ).passed_pair_checks
    assert (
        "iccp-id-mismatch" in check_xr_iccp_pair(LEFT, RIGHT.replace("group 10", "group 11")).issues
    )
    assert (
        "mlacp-bundle-set-mismatch"
        in check_xr_iccp_pair(
            LEFT,
            RIGHT.replace("Bundle-Ether10", "Bundle-Ether11").replace("id 10 mode", "id 11 mode"),
        ).issues
    )


@pytest.mark.parametrize(
    "text",
    [
        "redundancy iccp group 10\n",
        "redundancy iccp group 0\n mlacp node 0\n",
        "redundancy iccp group 4294967296\n mlacp node 1\n",
        "redundancy iccp group 01\n mlacp node 0\n",
        "member neighbor 192.0.2.1\n",
        "interface TenGigE0/0/0/0\n mlacp port-priority 10\n",
        "interface Bundle-Ether10\n mlacp system mac 0200.0000.0011\n",
        "interface Bundle-Ether10\n mlacp port-priority 1\n mlacp port-priority 1\n",
        "redundancy iccp group 10\n mlacp node 1\nredundancy iccp group 10\n mlacp node 2\n",
    ],
)
def test_invalid_context_or_binding(text):
    with pytest.raises(ConfigError):
        parse("iosxr", text)


@pytest.mark.parametrize(
    "child",
    [
        "mlacp node 8",
        "mlacp node 00",
        "mlacp system priority 0",
        "mlacp system priority 65536",
        "mlacp system mac 0000.0000.0000",
        "mlacp system mac 0100.0000.0000",
        "member neighbor 192.0.2.1 vrf red",
        "member neighbor 2001:db8::1",
        "member neighbor 0.0.0.0",
        "member neighbor 224.0.0.1",
        "member neighbor 192.0.2.266",
        "member neighbor 192.0.2.1\n member neighbor 192.0.2.2",
        "member neighbor 192.0.2.2\n  mlacp node 2",
        "backbone interface TenGigE0/0/0/1\n backbone interface tengige 0/0/0/1",
        "backbone interface Loopback0",
        "isolation recovery-delay 65536",
        "mlacp iccp-group 10",
        "mlacp system priority 10\n mlacp system priority 11",
    ],
)
def test_invalid_group_child(child):
    with pytest.raises(ConfigError):
        parse("iosxr", "redundancy iccp group 10\n " + child + "\n")


def test_group_edges_and_unresolved_reference_reporting():
    native = """redundancy iccp group 4294967295
 mlacp node 0
 mlacp system priority 65535
 mlacp system mac 0000.0000.00AB
 backbone interface tengige 0/0/0/4
 backbone interface TenGigE0/0/0/5
 isolation recovery-delay 0
!
redundancy iccp group 7
 mlacp node 7
 member neighbor 192.0.2.42
!
interface Bundle-Ether10
 mlacp iccp-group 99
 mac-address 0000.0000.00CD
"""
    model = parse("iosxr", native)
    group = model[ROOT]["xr-iccp"]["iccp-group"][0]
    assert group["system-mac"] == "0000.0000.00ab"
    assert group["backbone-interface"] == ["TenGigE0/0/0/4", "TenGigE0/0/0/5"]
    assert parse("iosxr", translate("iosxr", model)) == model
    assert {i.code for i in check_references(model)} == {
        "xr-iccp-member-neighbor",
        "xr-iccp-backbone-interface",
        "xr-mlacp-iccp-group",
    }
    group["id"] = True
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("suppression", [0, 99, 100, 101, 2000])
def test_timer_recommendations_are_not_grammar_constraints(suppression):
    native = LEFT.replace("suppress-flaps 300", f"suppress-flaps {suppression}")
    result = check_device("iosxr", native, readback=translate("iosxr", parse("iosxr", native)))
    assert ("iosxr-lacp-suppression-and-wait-timer-review-required" in result.candidate.issues) == (
        suppression <= 100
    )


@pytest.mark.parametrize("cmd,disabled", [("nsr disable", True), ("no nsr disable", False)])
def test_process_nsr_and_transport_switchover_are_independent(cmd, disabled):
    native = f"nsr process-failures switchover\nrouter bgp 64512\n {cmd}\n bgp graceful-restart\n"
    model = parse("iosxr", native)
    config = model[ROOT]["routing"]["bgp"]["config"]
    assert config["iosxr-nsr-disabled"] is disabled and config["iosxr-graceful-restart"]
    assert model[ROOT]["chassis-control"]["nsr-process-failure-switchover"]
    rendered = translate("iosxr", model)
    assert parse("iosxr", rendered) == model
    assert (
        "iosxr-bgp-nsr-state-synchronization-review-required"
        in check_device("iosxr", native, readback=rendered).candidate.issues
    )
    alone = parse("iosxr", f"router bgp 64512\n {cmd}\n")
    for profile in ["eos", "iosxe", "sonic", "vyos", "nxos"]:
        with pytest.raises(ConfigError):
            translate(profile, alone)


@pytest.mark.parametrize(
    "text",
    [
        "nsr disable",
        "router bgp 64512\n nsr process-failures switchover",
        "router bgp 64512\n nsr disable\n no nsr disable",
        "router bgp 64512\n address-family ipv4 unicast\n  nsr disable",
    ],
)
def test_reject_wrong_nsr_scope(text):
    with pytest.raises(ConfigError):
        parse("iosxr", text)
