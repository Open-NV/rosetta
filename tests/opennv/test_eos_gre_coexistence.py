"""Preserve contradictory evidence during parse and flag the combination for review."""

import pytest

from opennv_rosetta import check_device

GRE = "interface Tunnel10\n tunnel mode gre\n tunnel source Loopback0\n tunnel destination 192.0.2.30\n!\n"
MLAG = "mlag configuration\n domain-id LAB\n!\n"
VXLAN = "interface Vxlan1\n vxlan source-interface Loopback0\n vxlan udp-port 4789\n!\n"


@pytest.mark.parametrize("gre", [True, False])
@pytest.mark.parametrize("mlag", [True, False])
@pytest.mark.parametrize("vxlan", [True, False])
def test_combination_findings(gre, mlag, vxlan):
    body = (
        "interface Loopback0\n ip address 192.0.2.20/32\n!\n"
        + GRE * gre
        + VXLAN * vxlan
        + MLAG * mlag
    )
    report = check_device("eos", body)
    assert report.candidate.round_trip
    assert ("eos-gre-vxlan-coexistence-unsupported" in report.candidate.issues) is (gre and vxlan)
    assert ("eos-gre-mlag-coexistence-unsupported" in report.candidate.issues) is (gre and mlag)
    if mlag:
        assert {"multichassis-domain-or-trunk-missing", "mlag-control-endpoint-missing"} <= set(
            report.candidate.issues
        )
