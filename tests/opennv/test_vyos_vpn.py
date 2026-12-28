from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_vpn import Projection, render, validate

IPV4 = """set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast export vpn
set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast import vpn
set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast label vpn export 'auto'
set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast rd vpn export '192.0.2.10:420'
set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast route-target vpn export '64512:420'
set vrf name 'BLUE_LAB' protocols bgp address-family ipv4-unicast route-target vpn import '64512:420'
"""

IPV6 = """set vrf name 'BLUE_V6' protocols bgp address-family ipv6-unicast export vpn
set vrf name 'BLUE_V6' protocols bgp address-family ipv6-unicast import vpn
set vrf name 'BLUE_V6' protocols bgp address-family ipv6-unicast rd vpn export '64512:620'
set vrf name 'BLUE_V6' protocols bgp address-family ipv6-unicast route-target vpn both '64512:620 192.0.2.6:20'
"""


def project(native):
    projection = Projection("vyos")
    for statement in inspect("vyos", native).statements:
        projection.consume(statement)
    return projection.data()


def test_existing_ipv4_route_target_case_is_scoped_and_round_trips():
    data = project(IPV4)
    assert data == {
        "profile": "vyos",
        "vpn-family": [
            {
                "vrf": "BLUE_LAB",
                "family": "ipv4-unicast",
                "export-vpn": True,
                "import-vpn": True,
                "export-label": "auto",
                "rd": "192.0.2.10:420",
                "route-target-export": ["64512:420"],
                "route-target-import": ["64512:420"],
            }
        ],
    }
    assert project(render("vyos", data)) == data


def test_existing_research_case_projects_only_vrf_vpn_policy_lines():
    root = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    rows = json.loads(root.read_text(encoding="utf-8"))
    case = next(row for row in rows if row["id"] == "vyos-bgp-l3vpn-route-target")
    projection = Projection("vyos")
    consumed = 0
    for statement in inspect("vyos", case["native"]).statements:
        consumed += projection.consume(statement)
    data = projection.data()
    assert consumed == 6
    assert data["vpn-family"][0]["vrf"] == "BLUE_LAB"
    assert data["vpn-family"][0]["route-target-import"] == ["64512:420"]


def test_ipv6_and_route_target_both_expand_to_separate_import_export_lists():
    data = project(IPV6)
    row = data["vpn-family"][0]
    assert row["family"] == "ipv6-unicast"
    assert row["route-target-import"] == ["64512:620", "192.0.2.6:20"]
    assert row["route-target-export"] == ["64512:620", "192.0.2.6:20"]
    assert project(render("vyos", data)) == data


def test_non_vpn_bgp_and_vrf_commands_remain_available_to_other_projections():
    statement = inspect(
        "vyos",
        "set vrf name BLUE protocols bgp address-family ipv4-unicast network 192.0.2.0/24\n",
    ).statements[0]
    projection = Projection("vyos")
    assert not projection.consume(statement)
    assert projection.data() is None


@pytest.mark.parametrize(
    "native",
    [
        "set vrf name BLUE protocols bgp address-family ipv4-unicast route-target vpn import 'bad'\n",
        "set vrf name BLUE protocols bgp address-family ipv4-unicast route-target vpn import '64512:1 64512:1'\n",
        "set vrf name BLUE protocols bgp address-family ipv4-unicast rd vpn export '2001:db8::1:1'\n",
        "set vrf name BLUE protocols bgp address-family ipv4-unicast label vpn export '1048576'\n",
    ],
)
def test_duplicate_or_invalid_route_policy_input_is_rejected(native):
    with pytest.raises(ConfigError):
        project(native)


def test_export_requires_rd_and_export_target():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "vyos",
                "vpn-family": [{"vrf": "BLUE", "family": "ipv4-unicast", "export-vpn": True}],
            }
        )


def test_route_target_encoding_bounds_follow_extended_community_widths():
    valid = "set vrf name BLUE protocols bgp address-family ipv4-unicast route-target vpn import '65535:4294967295 65536:65535 192.0.2.1:65535'\n"
    assert len(project(valid)["vpn-family"][0]["route-target-import"]) == 3
    invalid = "set vrf name BLUE protocols bgp address-family ipv4-unicast route-target vpn import '65536:65536'\n"
    with pytest.raises(ConfigError):
        project(invalid)


def test_cross_profile_render_and_unknown_typed_fields_are_rejected():
    data = project(IPV4)
    with pytest.raises(ConfigError):
        render("iosxe", data)
    with pytest.raises(ConfigError):
        validate({**data, "rd": "64512:1"})
