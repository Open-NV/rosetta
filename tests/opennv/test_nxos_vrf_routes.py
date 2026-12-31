import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.references import check_references


def test_nxos_management_route_context_round_trip():
    native = """interface mgmt0
 vrf member management
 ip address 192.0.2.10/24
 no shutdown
vrf context management
 ip route 0.0.0.0/0 192.0.2.1
"""
    candidate = parse("nxos", native)
    route = candidate[ROOT]["routing"]["vrf-static-route"][0]
    assert route == {
        "vrf": "management",
        "prefix": "0.0.0.0/0",
        "next-hop": "192.0.2.1",
        "profile": "nxos",
    }
    rendered = translate("nxos", candidate)
    assert "vrf context management\n ip route 0.0.0.0/0 192.0.2.1\n" in rendered
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize("case_id", ["nxos-management-mgmt0-vrf", "nxos-ip-route-management-vrf"])
def test_existing_management_route_examples(case_id):
    path = Path(__file__).parents[2] / "fixtures" / "research" / "nxos.json"
    examples = json.loads(path.read_text())
    native = next(example["native"] for example in examples if example["id"] == case_id)
    candidate = parse("nxos", native)
    assert candidate[ROOT]["routing"]["vrf-static-route"][0]["profile"] == "nxos"
    assert "ip route 0.0.0.0/0 192.0.2.1" in translate("nxos", candidate)


def test_nxos_management_route_does_not_require_redeclaring_builtin_vrf():
    candidate = parse("nxos", "vrf context management\n ip route 0.0.0.0/0 192.0.2.1")
    candidate[ROOT].pop("network-instances")
    validate(candidate)
    assert not check_references(candidate)


@pytest.mark.parametrize(
    "native",
    [
        "vrf context Blue\n ip route 0.0.0.0/0 192.0.2.1 vrf management",
        "vrf context management\n ipv6 route ::/0 2001:db8::1",
    ],
)
def test_nxos_unmodeled_scoped_route_context_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_nxos_management_route_cannot_be_translated_as_another_profile():
    candidate = parse("nxos", "vrf context management\n ip route 0.0.0.0/0 192.0.2.1")
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_other_profile_vrf_routes_cannot_be_assigned_nxos_management_semantics():
    candidate = parse("iosxe", "ip route vrf management 0.0.0.0 0.0.0.0 192.0.2.1")
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_named_vrf_default_route_does_not_become_management_or_global():
    native = "vrf context Blue\n ip route 0.0.0.0/0 192.0.2.1"
    candidate = parse("nxos", native)
    assert candidate[ROOT]["routing"] == {
        "vrf-static-route": [{"vrf": "Blue", "prefix": "0.0.0.0/0", "next-hop": "192.0.2.1"}]
    }
    assert parse("nxos", translate("nxos", candidate)) == candidate
    del candidate[ROOT]["network-instances"]
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_builtin_and_named_routes_without_duplicating_a_vrf():
    candidate = parse(
        "nxos",
        """vrf context management
 ip route 0.0.0.0/0 192.0.2.1
 ip route 203.0.113.0/24 192.0.2.2
vrf context Blue
 ip route 0.0.0.0/0 192.0.2.3
ip route 0.0.0.0/0 192.0.2.4
""",
    )
    output = translate("nxos", candidate)
    assert output.count("vrf context management\n") == 1
    assert parse("nxos", output) == candidate
    with pytest.raises(ConfigError):
        translate("eos", candidate)
