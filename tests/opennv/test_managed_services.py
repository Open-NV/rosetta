"""Keep the same virtual services distinct across candidate and readback."""

from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

SOURCE = (Path(__file__).parents[2] / "fixtures/devices/managed/service-vpn.cfg").read_text()
EDGE = "iosxe_sdwan"


def test_service_vpns_round_trip_with_manager_review_required():
    data = parse(EDGE, SOURCE)
    assert parse(EDGE, translate(EDGE, data)) == data
    vrfs = {r["name"]: r["config"] for r in data[ROOT]["network-instances"]["network-instance"]}
    assert vrfs["62"]["vpn-targets"]["profile"] == EDGE
    assert vrfs["34"] == {"name": "34", "address-family": ["ipv6"]}
    check = check_device(EDGE, SOURCE, readback="!\n" + SOURCE)
    assert check.comparison == "equivalent-model"
    assert not check.candidate.unresolved
    assert not check.passed_offline_checks
    assert set(check.candidate.issues) >= {
        "sdwan-l3vpn-manager-preview-and-route-exchange-review-required",
        "vpn-route-leak-and-reachability-review-required",
        "sdwan-multicast-manager-and-topology-review-required",
        "sdwan-nat-manager-preview-and-forwarding-review-required",
    }


@pytest.mark.parametrize(
    "old,new",
    [
        ("site-id 462", "site-id 463"),
        ("rd 64512:62", "rd 64512:63"),
        ("export 64512:62", "export 64512:72"),
        ("import 64512:81", "import 64512:82"),
        ("replicator threshold 5000", "replicator threshold 5001"),
        ("2001:db8:6603::/64", "2001:db8:6604::/64"),
        ("outside 2001:db8:6602::/64", "outside 2001:db8:6605::/64"),
        ("remote-as 64513", "remote-as 64514"),
        ("ip igmp version 3", "ip igmp version 2"),
        ("color biz-internet restrict", "color biz-internet"),
        ("advertise connected", "advertise static"),
    ],
)
def test_detect_one_independent_change_per_readback(old, new):
    assert SOURCE.count(old) == 1
    check = check_device(EDGE, SOURCE, readback=SOURCE.replace(old, new))
    assert check.comparison == "different"
    assert not check.passed_offline_checks


def test_incomplete_vrf_and_autonomous_mode_fail_closed():
    report = check_device(EDGE, SOURCE.replace("definition 34", "definition 35"))
    assert {"managed-nat66-route-vrf", "managed-nat66-vrf", "interface-vrf"} <= {
        i.code for i in report.candidate.unresolved
    }
    with pytest.raises(ConfigError):
        parse("iosxe", SOURCE)
    with pytest.raises(ConfigError):
        translate("iosxe", parse(EDGE, SOURCE))
