"""IOS EFP and managed IOS XE named EVC typed coverage."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2] / "fixtures"


def sample(platform, name):
    rows = json.loads((BASE / f"research/{platform}.json").read_text())
    return next(row["native"] for row in rows if row["id"] == name)


def test_ios_qinq_service_instance_fixture_round_trips():
    native = sample("ios", "ios-qinq-service-instance")
    candidate = parse("ios", native)
    typed = candidate[ROOT]["ethernet-services"]["service-instance"][0]
    assert typed["interface"] == "GigabitEthernet0/1"
    assert typed["id"] == 25
    assert typed["outer-vlan"] == 125 and typed["inner-vlan"] == 25
    assert not check_references(candidate)
    assert parse("ios", translate("ios", candidate)) == candidate
    broken = json.loads(json.dumps(candidate))
    broken[ROOT]["ethernet-services"]["service-instance"][0]["interface"] = "GigabitEthernet0/2"
    with pytest.raises(ConfigError):
        validate(broken)


def test_ethernet_service_instances_support_bridge_domain_and_symmetric_rewrite():
    native = (
        "interface GigabitEthernet0/1\n service instance 101 ethernet\n"
        "  encapsulation dot1q 125 second-dot1q 25\n"
        "  rewrite ingress tag pop 2 symmetric\n  bridge-domain 200"
    )
    candidate = parse("iosxe", native)
    rendered = translate("iosxe", candidate)
    assert "rewrite ingress tag pop 2 symmetric" in rendered
    assert "bridge-domain 200" in rendered
    assert parse("iosxe", rendered) == candidate


def test_managed_xe_evc_fixture_reuses_existing_evc_name_registry():
    native = sample("iosxe_sdwan", "iosxe-sdwan-evc-name")
    candidate = parse("iosxe_sdwan", native)
    assert candidate[ROOT]["ethernet-oam"]["cfm-evc"] == ["LAB-ACCESS"]
    assert translate("iosxe_sdwan", candidate).strip() == "ethernet evc LAB-ACCESS"


def test_rewrite_requires_qinq_and_duplicate_service_instance_keys_fail():
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "interface GigabitEthernet0/1\n service instance 1 ethernet\n  rewrite ingress tag pop 2 symmetric",
        )
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "interface GigabitEthernet0/1\n service instance 1 ethernet\n"
            "  encapsulation dot1q 100\n service instance 1 ethernet\n  encapsulation dot1q 101",
        )


def test_ethernet_service_subset_cannot_be_rendered_under_another_profile():
    candidate = parse(
        "ios",
        "interface GigabitEthernet0/1\n service instance 1 ethernet\n"
        "  encapsulation dot1q 100 second-dot1q 200",
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
