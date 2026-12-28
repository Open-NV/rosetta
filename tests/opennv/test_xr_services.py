"""IOS XR EFP, tag rewrite and attachment regression cases."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

SAMPLES = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    if " l2transport" in row["native"]
}
WIRE = SAMPLES["iosxr-ethernet-wan-efp-pseudowire"]
BRIDGE = SAMPLES["iosxr-access-vlan-bridge-port"]
QINQ = SAMPLES["iosxr-qinq-efp-subinterface"]


@pytest.mark.parametrize("key", sorted(SAMPLES))
def test_xr_services(key):
    native = SAMPLES[key]
    cfg = parse("iosxr", native)
    rendered = translate("iosxr", cfg)
    assert parse("iosxr", rendered) == cfg
    assert " l2transport" in rendered
    assert (
        "xr-ethernet-service-and-peer-review-required"
        in check_device("iosxr", native).candidate.issues
    )
    assert merge(cfg, cfg) == cfg
    with pytest.raises(ConfigError):
        translate("iosxe", cfg)


def test_tag_number_does_not_depend_on_subinterface_index():
    cfg = parse("iosxr", QINQ.replace(".100 l2transport", ".108 l2transport"))
    row = cfg[ROOT]["interfaces"]["interface"][0]
    assert row["name"].endswith(".108")
    assert row["config"]["xr-efp"] == {"match": "dot1q", "outer-id": 100, "inner-id": 200, "pop": 2}
    assert "encapsulation dot1q 100 second-dot1q 200" in translate("iosxr", cfg)


@pytest.mark.parametrize(
    "bad",
    [
        QINQ.replace("100 second", "4095 second"),
        QINQ.replace(" 200", " 0"),
        QINQ.replace(" 200", " 4095"),
        QINQ.replace(" second-dot1q 200", ""),
        QINQ.replace("10", "00"),
        QINQ.replace("pop 2", "pop 3"),
        QINQ.replace(" symmetric", ""),
        QINQ.replace("TenGigE", "Loopback"),
        QINQ.replace(".100 ", " "),
        QINQ.replace(" l2transport", ""),
        QINQ + "\n ipv4 address 192.0.2.2 255.255.255.0",
        QINQ + "\n encapsulation untagged",
        QINQ + "\n rewrite ingress tag pop 2 symmetric",
        QINQ + "\ninterface TenGigE0/0/0/0.100",
        WIRE.replace("pw-id 120", "pw-id 0"),
        WIRE.replace("pw-id 120", "pw-id 4294967296"),
        WIRE.replace("192.0.2.2", "192.0.2.300"),
        WIRE.replace("192.0.2.2", "224.0.0.1"),
        WIRE.replace("192.0.2.2", "127.0.0.1"),
        WIRE.replace("192.0.2.2", "0.0.0.0"),
        WIRE.replace("   interface TenGigE0/0/0/1.120\n", ""),
        WIRE.replace("   neighbor 192.0.2.2 pw-id 120\n", ""),
        WIRE.replace("   interface TenGigE0/0/0/1.120", "   interface TenGigE0/0/0/1.121"),
        WIRE + "   neighbor 192.0.2.3 pw-id 120\n",
        BRIDGE.replace("encapsulation untagged", "encapsulation dot1q 210-200"),
        BRIDGE.replace("encapsulation untagged", "encapsulation dot1q 210-210"),
        BRIDGE.replace(
            "encapsulation untagged",
            "encapsulation dot1q 200-210\n rewrite ingress tag pop 1 symmetric",
        ),
        BRIDGE + "\n   interface TenGigE0/0/0/1.100",
        BRIDGE.replace("LAB-BG", "INVALID;"),
        BRIDGE.replace(
            "encapsulation untagged", "encapsulation untagged\n rewrite ingress tag pop 1 symmetric"
        ),
    ],
)
def test_invalid_ethernet_services_rejected(bad):
    with pytest.raises(ConfigError):
        parse("iosxr", bad)


@pytest.mark.parametrize("second", ["dot1q 100", "dot1q 99-101", "dot1q 100 second-dot1q 200"])
def test_ambiguous_tags_same_parent_are_rejected(second):
    with pytest.raises(ConfigError):
        parse(
            "iosxr", QINQ + "\ninterface TenGigE0/0/0/0.101 l2transport\n encapsulation " + second
        )


def test_distinct_inner_tags_can_coexist_and_duplicate_pseudowires_cannot():
    other = QINQ.replace(".100 ", ".101 ").replace("second-dot1q 200", "second-dot1q 201")
    cfg = parse("iosxr", QINQ + "\n" + other)
    assert len(cfg[ROOT]["interfaces"]["interface"]) == 2
    other = WIRE.replace("0/0/0/1.120", "0/0/0/2.120").replace("SITE-A", "SITE-B")
    with pytest.raises(ConfigError):
        parse("iosxr", WIRE + other)
    pair = parse("iosxr", WIRE + other.replace("pw-id 120", "pw-id 121"))
    assert parse("iosxr", translate("iosxr", pair)) == pair


def test_omitted_peer_rejected_in_direct_model():
    cfg = parse("iosxr", WIRE)
    del cfg[ROOT]["xr-services"]["ethernet-service"][0]["neighbor"]
    with pytest.raises(ConfigError):
        validate(cfg)
