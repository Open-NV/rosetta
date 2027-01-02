"""Interface-address static port forwarding on IOS and IOS XE."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
PORT_FORWARD_IDS = {
    "ios": "ios-nat44-interface-forward",
    "iosxe": "iosxe-nat44-interface-forward",
}


def fragment(profile: str) -> str:
    cases = json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
    return next(case["native"] for case in cases if case["id"] == PORT_FORWARD_IDS[profile])


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_static_forwarding_uses_wan_interface_without_inventing_an_address(profile):
    native = fragment(profile)
    model = parse(profile, native)
    device = model[ROOT]
    mappings = device["nat44"]["static-mapping"]
    assert mappings == [
        {
            "protocol": "tcp",
            "local-address": "192.0.2.10",
            "local-port": 443,
            "global-interface": "GigabitEthernet0/1",
            "global-port": 8443,
            "position": 1,
        },
        {
            "protocol": "udp",
            "local-address": "192.0.2.11",
            "local-port": 443,
            "global-interface": "GigabitEthernet0/1",
            "global-port": 8443,
            "position": 2,
        },
    ]
    assert all("global-address" not in row for row in mappings)
    assert not check_references(model)

    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    assert check_device(profile, native, readback=rendered).passed_offline_checks

    missing_target = native.replace("GigabitEthernet0/1 8443", "Loopback99 8443")
    missing_model = parse(profile, missing_target)
    assert "nat-static-interface" in {issue.code for issue in check_references(missing_model)}


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "replacement",
    [
        "ip nat inside source static tcp 192.0.2.10 443 198.51.100.1 8443",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/0 8443",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 9443",
        "ip nat inside source static tcp 192.0.2.20 443 interface GigabitEthernet0/1 8443",
    ],
)
def test_forwarding_host_port_and_target_changes_are_visible(profile, replacement):
    native = fragment(profile)
    changed = native.replace(
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443",
        replacement,
        1,
    )
    report = check_device(profile, native, readback=changed)
    assert report.comparison == "different"
    if "GigabitEthernet0/0" in replacement:
        assert "nat44-static-uses-inside-address-review-required" in report.readback.issues


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "native",
    [
        "ip nat inside source static 192.0.2.10 interface GigabitEthernet0/1",
        "ip nat inside source static tcp 192.0.2.10 443 interface 198.51.100.10 8443",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443 extendable",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 65536",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443 198.51.100.1",
        "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443\n"
        "ip nat inside source static tcp 192.0.2.11 444 interface GigabitEthernet0/1 8443",
    ],
)
def test_rejects_missing_protocol_mixed_target_and_duplicate_public_protocol_port(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_other_profiles_cannot_render_interface_static_forwarding(profile):
    model = parse(profile, fragment(profile))
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_address_and_interface_are_mutually_exclusive_in_structured_data(profile):
    model = parse(profile, fragment(profile))
    row = model[ROOT]["nat44"]["static-mapping"][0]
    row["global-address"] = "198.51.100.1"
    with pytest.raises(ConfigError):
        validate(model)
    del row["global-address"], row["global-interface"]
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_fixed_address_forward_retains_explicit_extendable(profile):
    base = "ip nat inside source static tcp 192.0.2.10 443 198.51.100.1 8443"
    native = base + " extendable"
    model = parse(profile, native)
    (mapping,) = model[ROOT]["nat44"]["static-mapping"]
    assert mapping["extendable"] is True
    assert translate(profile, model).strip() == native
    assert check_device(profile, native, readback=base).comparison == "different"


def test_bulk_allocation_does_not_guess_an_interface_address():
    hardware = json.loads((BASE / "fixtures/hardware/iosxe.json").read_text())
    pool = next(case["native"] for case in hardware if case["id"] == "iosxe-cgn-bpa-pool-export")
    with pytest.raises(ConfigError, match="interface address"):
        parse(
            "iosxe",
            pool.rstrip()
            + "\nip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet0/1 8443\n",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_fixed_port_and_interface_port_can_claim_the_same_public_service(profile):
    collision = (
        fragment(profile) + "ip nat inside source static tcp 192.0.2.99 443 198.51.100.1 8443\n"
    )
    issue = "nat44-interface-and-address-port-overlap-review-required"
    assert issue in check_device(profile, collision).candidate.issues
    distinct = collision.replace("198.51.100.1 8443", "198.51.100.1 9443")
    assert check_device(profile, distinct).passed_offline_checks
