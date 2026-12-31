"""Native DHCP client scope, family prerequisites, and intentionally unverified outcomes."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

CORPUS = Path(__file__).parents[2] / "fixtures/research"


def cases():
    for profile in ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"]:
        for row in json.loads((CORPUS / f"{profile}.json").read_bytes()):
            if row["id"].startswith(profile.replace("_", "-") + "-address-client-"):
                yield pytest.param(profile, row["native"], id=row["id"])


@pytest.mark.parametrize("profile, native", list(cases()))
def test_client_family_and_profile_replay(profile, native):
    tree = parse(profile, native)
    config = tree[ROOT]["interfaces"]["interface"][0]["config"]
    client = config["address-client"]
    assert client["profile"] == profile
    assert bool(client.get("ipv4")) == any(
        row.strip().startswith(("ip address dhcp", "ipv4 address dhcp"))
        or (profile == "vyos" and row.endswith("address dhcp"))
        for row in native.splitlines()
    )
    assert bool(client.get("ipv6")) == ("ipv6 address dhcp" in native or "address dhcpv6" in native)
    assert bool(client.get("rapid-commit")) == ("rapid-commit" in native)
    assert bool(client.get("link-local-only")) == ("use-link-local-only" in native)
    assert all("/" in row for row in config.get("address", []))
    rendered = translate(profile, tree)
    assert parse(profile, rendered) == tree
    if profile == "nxos" and "ipv6" in client:
        assert rendered.index("use-link-local-only") < rendered.index("ipv6 address dhcp")
    review = check_device(profile, native)
    assert review.candidate.round_trip
    assert "dhcp-client-address-and-default-route-review-required" in review.candidate.issues
    if profile == "iosxe_sdwan":
        assert "sdwan-dhcp-client-manager-delivery-review-required" in review.candidate.issues
    assert not review.passed_offline_checks
    for target in ("sonic", "ios" if profile != "ios" else "iosxe"):
        with pytest.raises(ConfigError):
            translate(target, tree)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "interface Loopback0\n ip address dhcp"),
        (
            "ios",
            "interface GigabitEthernet0/1\n ip address dhcp\n ip address 192.0.2.2 255.255.255.0",
        ),
        ("iosxe", "interface GigabitEthernet1\n ip address dhcp\n ip address dhcp"),
        (
            "iosxe",
            "interface GigabitEthernet1\n ipv6 address dhcp rapid-commit\n ipv6 address dhcp",
        ),
        ("iosxe", "interface GigabitEthernet1\n ip address dhcp rapid-commit"),
        ("iosxe_sdwan", "interface GigabitEthernet1\n ip dhcp-client"),
        ("iosxe_sdwan", "interface GigabitEthernet1\n ipv6 address dhcp"),
        ("iosxr", "interface GigabitEthernet0/0/0/0\n ipv4 address dhcp"),
        ("iosxr", "interface MgmtEth0/RP0/CPU0/0\n ip address dhcp"),
        ("nxos", "interface Ethernet1/1.200\n ip address dhcp"),
        ("nxos", "interface Vlan4095\n ip address dhcp"),
        ("nxos", "interface Ethernet1/1\n ipv6 address dhcp"),
        ("nxos", "interface Ethernet1/1\n ipv6 address use-link-local-only"),
        ("nxos", "interface Ethernet1/1\n switchport\n ip address dhcp"),
        (
            "nxos",
            "interface Ethernet1/1\n no switchport\n ip address dhcp\n switchport mode access",
        ),
        (
            "nxos",
            "feature dhcp\ninterface Ethernet1/1\n ip address dhcp\ninterface Ethernet1/2\n ip dhcp relay address 192.0.2.8",
        ),
        ("nxos", "ip dhcp pool BRANCH\n network 192.0.2.0 255.255.255.0"),
        ("eos", "interface Ethernet1\n ipv6 address dhcp"),
        ("vyos", "set interfaces loopback lo address dhcp"),
        (
            "vyos",
            "set interfaces ethernet eth0 address dhcpv6\nset interfaces ethernet eth0 address dhcpv6",
        ),
        ("sonic", '{"INTERFACE":{"Ethernet0|dhcp":{}}}'),
    ],
)
def test_unqualified_dynamic_family_port_or_conflict_is_never_dropped(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native + "\n")


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"ipv4": False},
        {"ipv4": 1},
        {"ipv4": True, "rapid-commit": True},
        {"ipv4": True, "link-local-only": True},
        {"ipv4": True, "lease": "192.0.2.1"},
    ],
)
def test_external_model_cannot_inject_client_state_or_unrenderable_settings(values):
    tree = parse("ios", "interface GigabitEthernet0/1\n ip address dhcp\n")
    tree[ROOT]["interfaces"]["interface"][0]["config"]["address-client"] = {
        "profile": "ios",
        **values,
    }
    with pytest.raises(ConfigError):
        validate(tree)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "settings",
    [
        "ipv6 enable",
        "no ipv6 enable",
        "ipv6 address autoconfig",
        "no ipv6 address autoconfig",
        "ipv6 address autoconfig default",
        "ipv6 address autoconfig\n ipv6 enable",
        "ip address dhcp\n ipv6 address autoconfig default\n ipv6 enable",
        "ipv6 address 2001:db8:2::1/64\n ipv6 enable",
    ],
)
def test_ios_ipv6_autoconfiguration_is_separate_from_dhcp(profile, settings):
    text = f"interface GigabitEthernet2\n {settings}\n!\n"
    data = parse(profile, text)
    output = translate(profile, data)
    assert parse(profile, output) == data
    for line in settings.splitlines():
        assert output.splitlines().count(" " + line.strip()) == 1
    result = check_device(profile, text, readback=output).candidate
    assert result.round_trip
    assert ("dhcp-client-address-and-default-route-review-required" in result.issues) == (
        "dhcp" in settings
    )
    assert ("ipv6-autoconfig-default-route-review-required" in result.issues) == (
        "default" in settings
    )
    assert (
        "ipv6-interface-address-removal-review-required" in result.issues
    ) == settings.startswith("no ")
    for other in ("ios" if profile == "iosxe" else "iosxe", "iosxe_sdwan", "eos"):
        with pytest.raises(ConfigError):
            translate(other, data)


@pytest.mark.parametrize(
    "setting",
    [
        "ipv6 enable\n no ipv6 enable",
        "no ipv6 enable\n ipv6 address autoconfig",
        "ipv6 address autoconfig\n ipv6 address autoconfig default",
        "ipv6 address autoconfig default\n no ipv6 address autoconfig",
        "ipv6 address autoconfig default extra",
        "no ipv6 address autoconfig default",
        "no ipv6 address autoconfig\n ipv6 address 2001:db8:1::1/64",
        "ipv6 address dhcp\n no ipv6 enable",
        "switchport mode access\n ipv6 enable",
    ],
)
def test_ambiguous_or_unsupported_ipv6_acquisition_fails_closed(setting):
    with pytest.raises(ConfigError):
        parse("ios", f"interface GigabitEthernet2\n {setting}\n!\n")


def test_explicit_default_route_and_omission_compare_differently():
    text = "interface GigabitEthernet2\n ipv6 address autoconfig\n!\n"
    actual = text.replace("autoconfig", "autoconfig default")
    assert check_device("ios", text, readback=actual).comparison == "different"
    data = parse("ios", actual)
    cfg = data[ROOT]["interfaces"]["interface"][0]["config"]["address-client"]
    del cfg["autoconfig"]
    with pytest.raises(ConfigError):
        validate(data)
