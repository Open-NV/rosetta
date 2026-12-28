from __future__ import annotations

import ipaddress
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
CAMPAIGN_DIR = ROOT / "lab" / "eos" / "campaign"
sys.path.insert(0, str(CAMPAIGN_DIR))

import run as campaign  # noqa: E402


def test_campaign_plan_is_static_unique_and_allowlisted():
    campaign.validate_cases()
    ids = [case["id"] for case in campaign.CASES]
    assert len(ids) >= 8
    assert len(ids) == len(set(ids))
    assert {
        "vlan-trunk",
        "prefix-route-map",
        "standalone-acls",
        "svi-acl-filters",
        "routed-port-setup",
        "routed-port-acl-ipv4",
        "routed-port-acl-ipv6",
        "vrf-isolated-svi",
        "dhcp-relay-svi",
        "passive-ospf-svi",
        "vrrp-svi",
    } <= set(ids)
    for case in campaign.CASES:
        assert case["expected"]
        assert all(
            "$" not in step["command"] and ";" not in step["command"] for step in case["steps"]
        )
    route_enable = next(case for case in campaign.CASES if case["id"] == "routing-enable")
    assert route_enable["steps"][1]["retries"] == 6
    assert route_enable["steps"][1]["retry_delay"] == 15
    record = campaign.new_case_report(route_enable)
    assert [step["command"] for step in record["commands"]] == ["configure", "ip routing"]
    assert record["expected_readback"] == ["ip routing"]


def test_plan_rejects_duplicate_ids_and_shell_metacharacters():
    duplicate = [
        {
            "id": "same-case",
            "steps": [{"command": "configure", "mode": "global"}],
            "expected": ["safe"],
        },
        {
            "id": "same-case",
            "steps": [{"command": "configure", "mode": "global"}],
            "expected": ["safe"],
        },
    ]
    with pytest.raises(ValueError, match="unique"):
        campaign.validate_cases(duplicate)

    unsafe = [
        {
            "id": "unsafe-case",
            "steps": [{"command": "show running-config | include bgp", "mode": "exec"}],
            "expected": ["safe"],
        }
    ]
    with pytest.raises(ValueError, match="static-input"):
        campaign.validate_cases(unsafe)


@pytest.mark.parametrize(
    "mode,prompt,expected",
    [
        ("exec", "ROSETTA#", True),
        ("global", "ROSETTA(config)#", True),
        ("interface", "ROSETTA(config-if-Vlan110)#", True),
        ("vlan", "ROSETTA(config-vlan-110)#", True),
        ("route-map", "ROSETTA(config-route-map-CAMPAIGN-POLICY)#", True),
        ("vrf", "ROSETTA(config-vrf-CAMPAIGN-VRF)#", True),
        ("ospf", "ROSETTA(config-router-ospf-25)#", True),
        ("acl4", "ROSETTA(config-acl-CAMPAIGN-ACL4)#", True),
        ("acl6", "ROSETTA(config-ipv6-acl-CAMPAIGN-ACL6)#", True),
        ("ipv6-pfx", "ROSETTA(config-ipv6-pfx)#", True),
        ("ipv6-pfx", "ROSETTA(config-ipv6-pfx-CAMPAIGN-V6)#", True),
        ("acl6", "ROSETTA(config-acl-CAMPAIGN-ACL6)#", False),
        ("acl4", "ROSETTA(config-acl-OTHER)#", False),
        ("global", "OTHER(config)#", False),
        ("interface", "ROSETTA(config)#", False),
    ],
)
def test_prompt_mode_guards(mode, prompt, expected):
    assert campaign.prompt_matches("ROSETTA", prompt, mode) is expected


@pytest.mark.parametrize(
    "config,expected",
    [
        ("hostname CEOS\n", None),
        ("router bgp 64512\n", "pre-existing BGP configuration"),
        ("vlan 110\n name LAB_CAMPAIGN_110\n", "pre-existing campaign object or VLAN"),
    ],
)
def test_fresh_guest_guard_rejects_bgp_and_campaign_collisions(config, expected):
    assert campaign.initial_config_conflict(config) == expected


def test_readback_returns_only_exact_allowlisted_lines_and_missing_statements():
    config = """vlan 110
 name LAB_CAMPAIGN_110
vlan 120
 name unrelated
router bgp 64512
"""
    actual, missing = campaign.filter_readback(
        config,
        ["vlan 110", "name LAB_CAMPAIGN_110", "vlan 120", "name LAB_CAMPAIGN_120"],
    )
    assert actual == ["vlan 110", "name LAB_CAMPAIGN_110", "vlan 120"]
    assert missing == ["name LAB_CAMPAIGN_120"]
    assert "router bgp 64512" not in actual
    assert "name unrelated" not in actual


def test_ipv6_prefix_list_is_scoped_under_eos_prefix_list_parent():
    case = next(case for case in campaign.CASES if case["id"] == "prefix-route-map")
    assert ("ipv6 prefix-list CAMPAIGN-V6", "ipv6-pfx") in [
        (step["command"], step["mode"]) for step in case["steps"]
    ]
    assert ("seq 10 permit 2001:db8:110::/64", "ipv6-pfx") in [
        (step["command"], step["mode"]) for step in case["steps"]
    ]
    config = "ipv6 prefix-list CAMPAIGN-V6\n seq 10 permit 2001:db8:110::/64\n"
    expected = case["expected"][1:3]
    actual, missing = campaign.filter_readback(config, expected)
    assert actual == expected
    assert missing == []


def test_default_vrf_svi_networks_do_not_overlap():
    case_ids = ("svi-ipv4-ipv6", "dhcp-relay-svi", "passive-ospf-svi", "vrrp-svi")
    networks = []
    for case_id in case_ids:
        case = next(case for case in campaign.CASES if case["id"] == case_id)
        header = next(line for line in case["expected"] if line.startswith("interface Vlan"))
        address = next(line for line in case["expected"] if line.startswith("ip address "))
        networks.append(
            (header, ipaddress.ip_interface(address.removeprefix("ip address ")).network)
        )
    for i, (left_name, left_network) in enumerate(networks):
        for right_name, right_network in networks[i + 1 :]:
            assert not left_network.overlaps(right_network), (left_name, right_name)


def test_readback_does_not_match_a_child_under_the_wrong_parent_or_duplicate_it():
    config = """interface Vlan110
 description LAB-CAMPAIGN-IP
interface Vlan120
 ip address 192.0.2.110/24
"""
    actual, missing = campaign.filter_readback(
        config,
        ["interface Vlan110", "description LAB-CAMPAIGN-IP", "ip address 192.0.2.110/24"],
    )
    assert actual == ["interface Vlan110", "description LAB-CAMPAIGN-IP"]
    assert missing == ["ip address 192.0.2.110/24"]

    repeated, repeated_missing = campaign.filter_readback(
        "interface Vlan110\n description LAB-CAMPAIGN-IP\n description LAB-CAMPAIGN-IP\n",
        ["interface Vlan110", "description LAB-CAMPAIGN-IP"],
    )
    assert repeated == ["interface Vlan110", "description LAB-CAMPAIGN-IP"]
    assert repeated_missing == []


def test_campaign_report_is_mode_0600_and_external(tmp_path, monkeypatch):
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path / "cache"))
    path = campaign.save_report(
        {"overall_status": "mismatches", "cases": [], "raw_cli_output_retained": False}
    )
    assert path.is_relative_to(tmp_path / "cache")
    assert path.stat().st_mode & 0o777 == 0o600
    assert json.loads(path.read_text(encoding="utf-8"))["raw_cli_output_retained"] is False


def test_svi_acl_attachment_failures_are_independent():
    cases = {case["id"]: case for case in campaign.CASES}
    for key, command in (
        ("svi-acl-filters", "ip access-group CAMPAIGN-ACL4 in"),
        ("svi-acl-ipv6", "ipv6 access-group CAMPAIGN-ACL6 in"),
    ):
        assert [s["command"] for s in cases[key]["steps"]] == [
            "configure",
            "interface Vlan110",
            command,
        ]
        assert cases[key]["expected"] == ["interface Vlan110", command]


def test_routed_port_acl_probe_is_additive_and_independent():
    cases = {case["id"]: case for case in campaign.CASES}
    setup = cases["routed-port-setup"]
    setup_commands = [step["command"] for step in setup["steps"]]
    assert setup_commands == [
        "configure",
        "interface Ethernet2",
        "description LAB-CAMPAIGN-ROUTED-ACL",
        "no switchport",
        "ip address 198.51.100.0/31",
        "ipv6 address 2001:db8:220::1/127",
        "no shutdown",
    ]
    for case_id, command in (
        ("routed-port-acl-ipv4", "ip access-group CAMPAIGN-ACL4 in"),
        ("routed-port-acl-ipv6", "ipv6 access-group CAMPAIGN-ACL6 in"),
    ):
        case = cases[case_id]
        assert [step["command"] for step in case["steps"]] == [
            "configure",
            "interface Ethernet2",
            command,
        ]
        assert case["expected"] == ["interface Ethernet2", command]


@pytest.mark.parametrize(
    "message,reason,attempts",
    [
        ("% Invalid input", "invalid_input", 1),
        ("% Incomplete command", "incomplete_command", 1),
        ("% Ambiguous command", "ambiguous_command", 1),
        ("% Unavailable command", "unavailable_command", 3),
        ("\n\t %   Unavailable command", "unavailable_command", 3),
        ("% Error", "error", 1),
    ],
)
def test_cli_rejection_reason_is_allowlisted_and_bounded(monkeypatch, message, reason, attempts):
    class FakePty:
        master = os.open(os.devnull, os.O_WRONLY)

        def wait_prompt(self, timeout):
            return "ROSETTA(config-if-Et2)#", f"ip access-group LAB in\n{message}"

    cli = campaign.CampaignCli.__new__(campaign.CampaignCli)
    cli.pty = FakePty()
    cli.deadline = time.monotonic() + 20
    cli.last_attempts = 0
    cli.hostname = "ROSETTA"
    monkeypatch.setattr(campaign.time, "sleep", lambda _: None)
    try:
        with pytest.raises(campaign.StepError) as caught:
            cli.command("ip access-group LAB in", "interface")
    finally:
        os.close(cli.pty.master)
    assert caught.value.category == "cli_rejected"
    assert caught.value.reason == reason
    assert cli.last_attempts == attempts


@pytest.mark.parametrize("case_id", ["community-filter", "as-path-filter"])
def test_eos_filter_checks_require_both_global_and_route_map_scope(case_id):
    from opennv_rosetta import parse, translate

    plan = next(c for c in campaign.CASES if c["id"] == case_id)
    expected = plan["expected"]
    native = "".join(
        ("   " if parent else "") + line + "\n"
        for parent, line in campaign.expected_scopes(expected)
    )
    model = parse("eos", native)
    assert parse("eos", translate("eos", model)) == model
    assert campaign.filter_readback(native, expected) == (expected, [])
    wrong = "unrelated\n   " + native.replace(expected[1], "route-map WRONG permit 20")
    assert campaign.filter_readback(wrong, expected) == ([], expected)


@pytest.mark.parametrize(
    ("prompt", "response", "failure"),
    [
        ("(config-pmap-copp-system-policy)#", "% Invalid input", "cli_rejected"),
        (
            "(config-pmap-copp-system-policy)#",
            "% Feature not supported on this platform",
            "cli_rejected",
        ),
        ("(config-pmap-copp-system-policy)#", "platform\nnot supported", "unexpected_prompt"),
        ("(config-pmap-copp-system-policy)#", "", "unexpected_prompt"),
        ("(config-pmap-c-copp-system-policy-copp-system-arp)#", "", "unexpected_prompt"),
        ("(config-pmap-c-copp-system-policy-copp-system-lldp)#", "", None),
    ],
)
def test_copp_class_change_requires_correct_prompt_and_actual_error(prompt, response, failure):
    class FakePty:
        master = os.open(os.devnull, os.O_WRONLY)

        def wait_prompt(self, timeout):
            return "ROSETTA" + prompt, response

    cli = campaign.CampaignCli.__new__(campaign.CampaignCli)
    cli.pty = FakePty()
    cli.deadline = time.monotonic() + 20
    cli.hostname = "ROSETTA"
    try:
        if failure:
            with pytest.raises(campaign.StepError) as caught:
                cli.command("class copp-system-lldp", "copp-lldp")
            assert caught.value.category == failure
            if failure == "cli_rejected":
                assert caught.value.reason == (
                    "unsupported_platform" if "not supported" in response else "invalid_input"
                )
        else:
            cli.command("class copp-system-lldp", "copp-lldp")
        assert cli.last_attempts == 1
    finally:
        os.close(cli.pty.master)
