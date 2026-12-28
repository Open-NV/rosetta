from copy import deepcopy

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

EDGE = "iosxe_sdwan"
MSDP = """sdwan
 multicast address-family ipv4 vrf 61
  spt-only
  msdp-interworking
"""
REPLICATOR = """sdwan
 multicast
  address-family ipv4 vrf 62
   replicator threshold 5000
"""
SERVICE = """vrf definition 62
 address-family ipv4
 exit-address-family
!
ip multicast-routing vrf 62 distributed
interface GigabitEthernet3
 vrf forwarding 62
 ip address 192.0.2.62 255.255.255.0
 ip pim sparse-mode
 ip igmp version 3
!
"""


def roundtrip(text):
    model = parse(EDGE, text)
    assert normalized(parse(EDGE, translate(EDGE, model))) == normalized(model)
    return model


def test_service_vrf_replicator_and_native_multicast():
    model = roundtrip(SERVICE + REPLICATOR)
    device = model[ROOT]
    assert device["sd-wan"]["multicast-vpn"] == [
        {"vrf": "62", "replicator": True, "replicator-threshold": 5000}
    ]
    assert device["multicast"]["profile"] == EDGE
    assert device["multicast"]["multicast-instance"] == [
        {"vrf": "62", "family": "ipv4", "routing": "distributed"},
        {
            "vrf": "default",
            "family": "ipv4",
            "multicast-link": [
                {"interface": "GigabitEthernet3", "pim-mode": "sparse-mode", "version": 3}
            ],
        },
    ]
    assert device["interfaces"]["interface"][0]["config"]["vrf"] == "62"
    assert check_references(model) == ()
    report = check_device(EDGE, SERVICE + REPLICATOR)
    assert report.candidate.round_trip
    assert "sdwan-multicast-manager-and-topology-review-required" in report.candidate.issues


def test_msdp_cli_template_and_closed_world_dependencies():
    model = roundtrip(MSDP)
    assert model[ROOT]["sd-wan"]["multicast-vpn"] == [
        {"vrf": "61", "spt-only": True, "msdp-interworking": True}
    ]
    assert " multicast address-family ipv4 vrf 61\n  spt-only\n  msdp-interworking" in translate(
        EDGE, model
    )
    assert {issue.code for issue in check_references(model)} == {
        "sdwan-multicast-vrf",
        "sdwan-multicast-routing",
        "sdwan-msdp-service-pim",
    }
    complete = SERVICE.replace("62", "61") + MSDP
    assert check_references(roundtrip(complete)) == ()
    report = check_device(EDGE, complete, readback=complete)
    assert report.candidate.round_trip
    assert not report.passed_offline_checks
    assert (
        "sdwan-msdp-interworking-peer-and-cli-template-review-required" in report.candidate.issues
    )
    assert "sdwan-msdp-spt-only" in {
        issue.code for issue in check_references(roundtrip(MSDP.replace("  spt-only\n", "")))
    }


def test_service_binding_does_not_resolve_to_another_vrf():
    wrong = SERVICE.replace("vrf forwarding 62", "vrf forwarding 63")
    codes = {issue.code for issue in check_references(roundtrip(wrong + REPLICATOR))}
    assert {"sdwan-multicast-interface-vrf", "sdwan-multicast-interface-routing"} <= codes
    unbound = SERVICE.replace(" vrf forwarding 62\n", "")
    codes = {issue.code for issue in check_references(roundtrip(unbound + REPLICATOR))}
    assert "sdwan-multicast-interface-vrf" in codes


def test_pure_replicator_igmp_versions_and_keyed_merge():
    bare = REPLICATOR.replace(" threshold 5000", "")
    model = roundtrip(SERVICE.split("interface ")[0] + bare)
    assert check_references(model) == ()
    assert model[ROOT]["sd-wan"]["multicast-vpn"][0] == {"vrf": "62", "replicator": True}
    v2 = roundtrip(SERVICE.replace("version 3", "version 2") + REPLICATOR)
    assert v2[ROOT]["multicast"]["multicast-instance"][1]["multicast-link"][0]["version"] == 2
    combined = merge(parse(EDGE, MSDP), parse(EDGE, REPLICATOR))
    assert {row["vrf"] for row in combined[ROOT]["sd-wan"]["multicast-vpn"]} == {"61", "62"}
    assert normalized(parse(EDGE, translate(EDGE, combined))) == normalized(combined)


@pytest.mark.parametrize("platform", sorted(set(PLATFORMS) - {EDGE}))
@pytest.mark.parametrize("text", [MSDP, REPLICATOR])
def test_reject_overlay_in_other_profiles(platform, text):
    with pytest.raises(ConfigError):
        parse(platform, text)
    with pytest.raises(ConfigError):
        translate(platform, parse(EDGE, text))


@pytest.mark.parametrize(
    "text",
    [
        "sdwan\n multicast",
        "sdwan\n multicast\n  address-family ipv4 vrf 1",
        "sdwan\n multicast\n  address-family ipv6 vrf 1\n   replicator",
        REPLICATOR.replace("vrf 62", "vrf 0"),
        REPLICATOR.replace("vrf 62", "vrf 512"),
        REPLICATOR.replace("vrf 62", "vrf 65531"),
        REPLICATOR.replace("vrf 62", "vrf 062"),
        REPLICATOR.replace("vrf 62", "vrf BLUE"),
        REPLICATOR.replace("threshold 5000", "threshold 4294967296"),
        REPLICATOR.replace("threshold 5000", "threshold -1"),
        REPLICATOR.replace("threshold 5000", "threshold 05000"),
        REPLICATOR.replace("threshold 5000", "threshold"),
        REPLICATOR.replace("replicator", "no replicator"),
        REPLICATOR + "   replicator\n",
        REPLICATOR + " multicast address-family ipv4 vrf 62\n  spt-only\n",
        MSDP.replace("  spt-only", "  no spt-only"),
        MSDP.replace("  msdp-interworking", "  ip msdp peer 192.0.2.1"),
        "sdwan\n omp\n  address-family ipv4\n   msdp-interworking",
        "sdwan\n multicast\n  replicator",
        "ip multicast-routing vrf 62",
        "ip multicast-routing distributed",
        "ip multicast-routing vrf 0 distributed",
        "interface GigabitEthernet3\n ip pim dense-mode",
        "interface GigabitEthernet3\n ip igmp version 1",
        "ip pim sparse-mode",
        "ip igmp version 3",
        "ip msdp peer 192.0.2.1 connect-source GigabitEthernet3",
    ],
)
def test_reject_unqualified_multicast_shapes(text):
    with pytest.raises(ConfigError):
        parse(EDGE, text)


def test_model_validation_rejects_unrepresentable_values():
    model = parse(EDGE, REPLICATOR)
    for mutation in (
        {"vrf": "512", "replicator": True},
        {"vrf": "62", "replicator": False},
        {"vrf": "62", "replicator-threshold": 1000},
        {"vrf": "62", "msdp-interworking": False},
        {"vrf": "62"},
    ):
        bad = deepcopy(model)
        bad[ROOT]["sd-wan"]["multicast-vpn"] = [mutation]
        with pytest.raises(ConfigError):
            validate(bad)
