"""Cross-site OTV configuration checks on synthetic isolated Ethernet cores."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.otv_overlay import check_unicast_overlay
from opennv_rosetta.xe_otv import validate

ROWS = {
    item["id"].removeprefix("iosxe-otv-unicast-"): item["native"]
    for item in json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/iosxe.json").read_text()
    )
    if item["id"].startswith("iosxe-otv-unicast-")
}
PRIMARY = ROWS["server-primary"]
SECONDARY = ROWS["server-secondary"]
CLIENT = ROWS["client-redundant"]
OTHER = ROWS["client-alternate-site"]
SERVERS = "192.0.2.1 192.0.2.2"


def test_single_server_with_self_reference_and_two_services():
    result = check_unicast_overlay(ROWS["server-self"], ROWS["client-single"])
    assert result.passed_overlay_checks and not result.issues
    assert len(result.reviews) == 3


def test_two_servers_and_two_clients_preserve_priority():
    assert check_unicast_overlay(PRIMARY, SECONDARY, CLIENT, OTHER).passed_overlay_checks
    for name, native in ROWS.items():
        parsed = parse("iosxe", native)
        assert parse("iosxe", translate("iosxe", parsed)) == parsed, name
        report = check_device("iosxe", native, readback=native)
        assert not report.passed_offline_checks and not report.candidate.unresolved
        assert (
            "xe-otv-unicast-server-path-mtu-and-ethernet-service-review-required"
            in report.candidate.issues
        )
    changed = CLIENT.replace(SERVERS, "192.0.2.2 192.0.2.1")
    assert check_device("iosxe", CLIENT, readback=changed).comparison == "different"
    assert (
        "server-selection-or-priority-mismatch"
        in check_unicast_overlay(
            PRIMARY,
            SECONDARY,
            CLIENT,
            changed.replace("192.0.2.3", "192.0.2.4").replace("0000.0000.0003", "0x4"),
        ).issues
    )


@pytest.mark.parametrize(
    "before,after,issue",
    [
        ("0000.0000.0003", "0x02", "duplicate-site-identifier"),
        ("Overlay1", "Overlay2", "overlay-id-mismatch"),
        ("192.0.2.3", "192.0.2.2", "duplicate-join-address"),
        ("192.0.2.3", "192.0.2.7", "invalid-join-ipv4-host"),
        ("192.0.2.3", "192.0.2.9", "one-connected-core-subnet-required"),
        ("mtu 1600", "mtu 1541", "insufficient-or-unknown-join-mtu"),
        (" mtu 1600\n", "", "insufficient-or-unknown-join-mtu"),
        (" ip address 192.0.2.3 255.255.255.248\n", "", "one-join-ipv4-address-required"),
        (" no shutdown\n", " shutdown\n", "explicitly-enabled-join-and-overlay-required"),
        ("bridge-domain 200", "bridge-domain 201", "extended-service-attachment-missing"),
        ("site bridge-domain 1", "site bridge-domain 200", "site-bridge-domain-extended"),
        ("site bridge-domain 1", "site bridge-domain 80", "site-hello-attachment-missing"),
        ("dot1q 100", "dot1q 111", "extended-service-attachment-missing"),
        (SERVERS, "192.0.2.1 192.0.2.6", "registration-does-not-match-server-joins"),
        (
            "otv use-adjacency-server " + SERVERS + " unicast-only",
            "otv control-group 239.1.1.1\n otv data-group 232.0.1.0/24",
            "unicast-overlay-required",
        ),
    ],
)
def test_mismatched_site_diagnostics_do_not_echo_config(before, after, issue):
    result = check_unicast_overlay(PRIMARY, SECONDARY, CLIENT.replace(before, after, 1))
    assert not result.passed_overlay_checks
    assert issue in result.issues
    assert all(value not in repr(result) for value in ("192.0.2.", "GigabitEthernet", "0000.0000"))


@pytest.mark.parametrize(
    "sites",
    [
        (),
        (CLIENT,),
        (PRIMARY, SECONDARY),
        (CLIENT, OTHER),
        (PRIMARY, "private data"),
        (PRIMARY, None),
    ],
)
def test_incomplete_membership_is_not_a_pass(sites):
    result = check_unicast_overlay(*sites)
    assert not result.passed_overlay_checks and "private data" not in repr(result)


@pytest.mark.parametrize(
    "value",
    [
        "0.0.0.0",
        "224.0.1.1",
        "255.255.255.255",
        "127.0.0.1",
        "169.254.1.1",
        "::1",
        "192.0.2.01",
        "192.0.2.1 192.0.2.1",
        SERVERS + " 192.0.2.3",
    ],
)
def test_invalid_registration_lists(value):
    with pytest.raises(ConfigError):
        parse("iosxe", CLIENT.replace(SERVERS, value))


@pytest.mark.parametrize(
    "extra",
    [
        "otv data-group 232.1.1.0/24",
        "otv control-group 239.1.1.1",
        "otv use-adjacency-server 192.0.2.1 unicast-only",
        "otv use-adjacency-server 192.0.2.1",
        "otv use-adjacency-server 192.0.2.1 backup 192.0.2.2 unicast-only",
    ],
)
def test_mixed_or_duplicate_control_plane(extra):
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            CLIENT.replace(
                " no ip address\n no shutdown\n otv join",
                f" no ip address\n no shutdown\n {extra}\n otv join",
            ),
        )


@pytest.mark.parametrize("bad", ["0000.0000.0000", "0001.0000.0001", "0x0", "0x100000000", "1234"])
def test_invalid_site_identifier(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", CLIENT.replace("0000.0000.0003", bad))


def test_documented_ranges_and_boolean_types():
    data = parse("iosxe", PRIMARY)[ROOT]["xe-otv"]
    data["site-bridge-domain"] = 4096
    data["site-identifier"] = "0xFFFFFFFF"
    row = data["overlay-interface"][0]
    row["overlay-service-instance"][0]["id"] = 8000
    validate(data)
    with pytest.raises(ConfigError):
        validate({**data, "site-bridge-domain": 4097})
    for bad in [False, 1, None]:
        with pytest.raises(ConfigError):
            validate({**data, "overlay-interface": [{**row, "adjacency-server": bad}]})
    row["overlay-service-instance"][0]["id"] = 8001
    with pytest.raises(ConfigError):
        validate(data)
