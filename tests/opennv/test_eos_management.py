import json
from pathlib import Path

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import ReferenceIssue, check_references
from opennv_rosetta.render import normalized, translate

FIXTURES = Path(__file__).parents[2] / "fixtures/research/eos.json"
IDS = {
    "eos-management-vrf-http-api",
    "eos-mgmt-ssh-access-list",
    "eos-ssh-session-limit",
    "eos-eapi-https",
}
CASES = [case for case in json.loads(FIXTURES.read_text()) if case["id"] in IDS]

COMBINED = """vrf instance LAB-VRF
!
ip access-list LAB-MGMT
   10 permit ip 192.0.2.0/24 any
!
management ssh
   idle-timeout 5
   connection limit 20
   connection per-host 4
   ip access-group LAB-MGMT in
!
management api http-commands
   protocol https port 8443
   protocol https certificate
   no shutdown
   vrf LAB-VRF
      no shutdown
      ip access-group LAB-MGMT
"""


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_qualified_management_fragments(case):
    native = case["native"]
    candidate = parse("eos", native)
    rendered = translate("eos", candidate)
    assert normalized(parse("eos", rendered)) == normalized(candidate)
    checked = check_device("eos", native)
    assert checked.candidate.round_trip
    assert any("review-required" in code for code in checked.candidate.issues)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_combined_management_configuration_and_references():
    candidate = parse("eos", COMBINED)
    data = candidate[ROOT]
    assert data["console"]["line"] == [
        {
            "name": "management-ssh",
            "idle-timeout-minutes": 5,
            "ssh-connection-limit": 20,
            "ssh-per-host-limit": 4,
            "ssh-ipv4-access-list": "LAB-MGMT",
        }
    ]
    assert data["trust-profiles"]["http-commands"] == {
        "https-enabled": True,
        "https-port": 8443,
        "request-client-certificate": True,
        "enabled": True,
        "vrf": [{"name": "LAB-VRF", "enabled": True, "ipv4-access-list": "LAB-MGMT"}],
    }
    rendered = translate("eos", candidate)
    assert rendered.count("management api http-commands\n") == 1
    assert rendered.count("management ssh\n") == 1
    assert normalized(parse("eos", rendered)) == normalized(candidate)
    assert check_references(candidate) == ()
    assert check_device("eos", COMBINED).candidate.issues == (
        "console-access-review-required",
        "eos-http-api-vrf-and-service-acl-review-required",
        "eos-ssh-access-and-session-review-required",
        "management-api-exposure-review-required",
        "tls-trust-anchor-and-peer-validation-review-required",
    )


def test_service_acl_and_vrf_unresolved_are_reported_without_names():
    source = """management ssh
   ip access-group LAB-SSH in
   ipv6 access-group LAB-SSH6 in
management api http-commands
   vrf LAB-VRF
      ip access-group LAB-API
"""
    candidate = parse("eos", source)
    assert set(check_references(candidate)) == {
        ReferenceIssue("eos-ssh-ipv4-acl", 1),
        ReferenceIssue("eos-ssh-ipv6-acl", 1),
        ReferenceIssue("eos-http-api-ipv4-acl", 1),
        ReferenceIssue("eos-http-api-vrf", 1),
    }


@pytest.mark.parametrize(
    "native",
    [
        "management ssh\n  connection limit 0",
        "management ssh\n  connection per-host 21",
        "management ssh\n  connection limit 101",
        "management ssh\n  connection",
        "management ssh\n  connection limit 20 per-host 4",
        "management ssh\n  connection limit 20\n  connection limit 30",
        "management ssh\n  ip access-group LAB out",
        "management ssh\n  ip access-group LAB in\n  ip access-group OTHER in",
        "management console\n  connection limit 20",
        "management console\n  ip access-group LAB in",
        "management ssh\n  vrf Mgmt\n    connection limit 20",
        "management api http-commands\n  protocol https port 0",
        "management api http-commands\n  protocol https port 65536",
        "management api http-commands\n  protocol https port 443\n  no protocol https",
        "management api http-commands\n  no protocol https\n  protocol https certificate",
        "management api http-commands\n  protocol https certificate secret",
        "management api http-commands\n  vrf MGMT\n    protocol https",
        "management api http-commands\n  vrf MGMT\n    no shutdown\n  vrf MGMT\n    shutdown",
        "management api http-commands\n  vrf MGMT\n    service SECRET",
        "management api http-commands\n  protocol https\nmanagement api http-commands\n  shutdown",
    ],
)
def test_invalid_or_unsupported_management_commands_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("eos", native + "\n")


@pytest.mark.parametrize(
    "native",
    [
        "management ssh\n   connection limit 50\n",
        "management ssh\n   connection limit 100\n   connection per-host 20\n",
        "management ssh\n   connection per-host 4\n",
        "management ssh\n   connection limit 20\n   connection per-host 4\n",
        "management api http-commands\n   shutdown\n",
        "management api http-commands\n   no protocol https\n",
        "management api http-commands\n   vrf default\n      shutdown\n",
        "management api http-commands\n   vrf MGMT\n      ipv6 access-group LAB6\n",
    ],
)
def test_individual_explicit_api_and_ssh_settings(native):
    candidate = parse("eos", native)
    assert normalized(parse("eos", translate("eos", candidate))) == normalized(candidate)
