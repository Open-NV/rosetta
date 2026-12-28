"""Ensure platform-bound Ethernet configuration survives the full device model."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2] / "fixtures"


def source(platform, key, group="research"):
    return next(
        r["native"]
        for r in json.loads((BASE / group / f"{platform}.json").read_text())
        if r["id"] == key
    )


EDGE = source("iosxe", "iosxe-otv-multicast-overlay-edge")
FEX = source("nxos", "nxos-n9k-hardware-fex-uplink", "hardware")


def test_overlay_join_and_service_classifier_keep_separate_ownership():
    model = parse("iosxe", EDGE)
    rendered = translate("iosxe", model)
    assert parse("iosxe", rendered) == model
    d = model[ROOT]
    (overlay,) = d["xe-otv"]["overlay-interface"]
    assert overlay["overlay-service-instance"] == [{"id": 20, "vlan": 20, "bridge-domain": 20}]
    assert overlay["no-ip-address"] is True
    assert d["ethernet-services"]["no-ipv4-interface"] == ["GigabitEthernet0/0/0"]
    assert rendered.splitlines().count(" service instance 20 ethernet") == 2
    assert rendered.splitlines().count(" ip pim passive") == 1
    report = check_device("iosxe", EDGE).candidate
    assert report.round_trip and not report.unresolved and not report.passed
    other = check_device(
        "iosxe",
        EDGE.replace(
            "otv join-interface GigabitEthernet0/0/2", "otv join-interface GigabitEthernet0/0/9"
        ),
    ).candidate
    assert {ref.code for ref in other.unresolved} == {"xe-otv-join-interface"}
    with pytest.raises(ConfigError):
        translate("ios", model)


def test_explicit_shutdown_is_distinct_from_omission():
    raw = source("iosxe", "iosxe-otv-overlay-multicast")
    candidate = parse("iosxe", raw)
    assert "enabled" not in candidate[ROOT]["xe-otv"]["overlay-interface"][0]
    shut = raw.replace(" otv vpn-name", " shutdown\n otv vpn-name")
    assert " shutdown\n" in translate("iosxe", parse("iosxe", shut))
    assert check_device("iosxe", raw, readback=shut).comparison == "different"


def test_service_only_overlay_does_not_invent_a_join():
    raw = source("iosxe", "iosxe-otv-overlay-vlan-service-instance")
    model = parse("iosxe", raw)
    assert translate("iosxe", model).strip() == raw.strip()
    assert not check_device("iosxe", raw).passed_offline_checks


@pytest.mark.parametrize(
    "before,after",
    [
        ("ip pim passive", "ip pim passive\n ip pim sparse-mode"),
        ("ip pim passive", "ip pim passive\n ip pim dr-priority 20"),
        (
            "otv data-group 232.10.0.0/28",
            "otv data-group 232.10.0.0/28\n otv data-group 232.10.0.8/29",
        ),
        ("239.1.1.1", "232.1.1.1"),
        ("239.1.1.1", "224.0.0.1"),
        ("Overlay1", "Overlay" + "1" * 5000),
        ("otv vpn-name", "otv isis priority 128\n otv vpn-name"),
        (
            "GigabitEthernet0/0/0\n no ip address",
            "GigabitEthernet0/0/0\n ip address 192.0.2.3 255.255.255.0\n no ip address",
        ),
        (
            "bridge-domain 20\ninterface GigabitEthernet0/0/0",
            "bridge-domain 20\n  bridge-domain 30\ninterface GigabitEthernet0/0/0",
        ),
    ],
)
def test_incompatible_overlay_and_ethernet_modes_reject(before, after):
    assert before in EDGE
    with pytest.raises(ConfigError):
        parse("iosxe", EDGE.replace(before, after))


@pytest.mark.parametrize(
    "name", ["Ethernet1/2", "Ethernet 1/2", "ethernet1/2", "Port-channel101", "port-channel 101"]
)
def test_fabric_owner_and_uplink_share_one_interface(name):
    cfg = FEX.replace("port-channel101", name)
    model = parse("nxos", cfg)
    rendered = translate("nxos", model)
    assert parse("nxos", rendered) == model and rendered.count("interface ") == 1
    report = check_device("nxos", cfg)
    assert report.candidate.round_trip
    assert "nxos-fex-parent-hardware-and-association-review-required" in report.candidate.issues
    assert not report.passed_offline_checks


@pytest.mark.parametrize(
    "field",
    [
        "no switchport",
        "switchport access vlan 17",
        "switchport mode trunk",
        "ip address 192.0.2.1/30",
    ],
)
def test_fex_rejects_mixed_roles(field):
    with pytest.raises(ConfigError):
        parse("nxos", FEX.replace(" switchport\n", " " + field + "\n"))


def test_supplicant_needs_external_pki_even_when_references_match():
    raw = source("vyos", "vyos-eapol-ca-client-pki-references")
    report = check_device("vyos", raw, readback=raw)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert {i.code for i in report.candidate.unresolved} == {
        "vyos-eapol-ethernet-interface",
        "vyos-eapol-external-ca",
        "vyos-eapol-external-certificate-and-key",
    }
    assert "LAB-CLIENT" not in repr(report)
    with_port = check_device("vyos", "set interfaces ethernet eth0 address 192.0.2.1/30\n" + raw)
    assert {r.code for r in with_port.candidate.unresolved} == {
        "vyos-eapol-external-ca",
        "vyos-eapol-external-certificate-and-key",
    }
    with pytest.raises(ConfigError):
        translate("eos", parse("vyos", raw))


def test_static_pinning_is_distinct_from_bundled_attachment():
    report = check_device("nxos", FEX)
    assert "nxos-fex-static-pinning-on-port-channel-review-required" in report.candidate.issues
    example = source("nxos", "nxos-fex-static-pinning-4", "hardware")
    assert check_device("nxos", example).candidate.issues == (
        "nxos-fex-parent-hardware-and-association-review-required",
    )
    bad = check_device("nxos", example.replace("max-links 4", "max-links 8"))
    assert "nxos-fex-static-link-count-mismatch" in bad.candidate.issues
    absent = check_device("nxos", example.split("interface Ethernet")[0])
    assert "nxos-fex-no-fabric-attachment" in absent.candidate.issues
