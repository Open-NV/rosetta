"""Classic IOS IR800 hardware examples and offline checks for guest safety."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, iox, parse, translate, validate
from opennv_rosetta.model import merge
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
EXPECTED = json.loads((BASE / "fixtures/hardware-baseline/ios.json").read_bytes())
CASES = {
    c["id"]: c
    for c in json.loads((BASE / "fixtures/hardware/ios.json").read_text())
    if c["id"].startswith("ios-ir8") and c["feature"] == "Application hosting"
}


def refs(text):
    return {row.code for row in check_references(parse("ios", text))}


@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_hardware_examples_round_trip_offline_but_always_require_review(case):
    native = case["native"]
    data = parse("ios", native)
    assert data == EXPECTED[case["id"]]["typed"]
    rendered = translate("ios", data)
    assert parse("ios", rendered) == data
    assert data[ROOT]["iox"]["profile"] == "ios"
    report = check_device("ios", native, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"}
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert "cisco-iox-platform-support-and-capacity-review-required" in report.candidate.issues
    for target in ("iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, data)
    with pytest.raises(ConfigError):
        to_openconfig(data, platform="ios")


def test_all_scheduler_choices_represent_vds_rather_than_guest_share():
    models = [
        iox.parse("ios", c["native"])
        for c in CASES.values()
        if c["native"].startswith("iox hypervisor sched-policy ")
    ]
    assert sorted(m["vds-cpu-percent"] for m in models) == list(range(10, 100, 10))
    assert (
        iox.render("ios", {"profile": "ios", "vds-cpu-percent": 90})
        == "iox hypervisor sched-policy 90\n"
    )


@pytest.mark.parametrize("minutes", range(1, 16))
def test_explicit_recovery_timer_and_reinstallation_warning(minutes):
    command = f"iox recovery-enable {minutes}\n"
    settings = iox.parse("ios", command)
    assert settings["recovery"] == {"enabled": True, "timeout-minutes": minutes}
    assert iox.render("ios", settings) == command
    assert (
        "ios-iox-recovery-may-reinstall-guest-os" in check_device("ios", command).candidate.issues
    )


def test_recovery_omitted_off_and_implicit_timeout_are_distinct():
    source = "iox hdm-enable\n"
    off = source + "no iox recovery-enable\n"
    implicit = source + "iox recovery-enable\n"
    explicit = source + "iox recovery-enable 5\n"
    assert "recovery" not in iox.parse("ios", source)
    assert iox.parse("ios", off)["recovery"] == {"enabled": False}
    assert iox.parse("ios", implicit)["recovery"] == {"enabled": True}
    assert all(
        iox.render("ios", iox.parse("ios", text)) == text
        for text in (source, off, implicit, explicit)
    )
    assert (
        "ios-iox-recovery-may-reinstall-guest-os" not in check_device("ios", off).candidate.issues
    )
    assert (
        "ios-iox-host-device-management-package-required"
        in check_device("ios", source).candidate.issues
    )
    assert check_device("ios", implicit, readback=explicit).comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse("ios", explicit), parse("ios", off))


def test_port_and_aaa_references_must_match_the_local_definition():
    link = "iox client enable interface GigabitEthernet5\n"
    other = "interface GigabitEthernet2\n ipv6 enable\n!\n"
    assert refs(other + link) == {"ios-iox-client-interface"}
    port = "interface GigabitEthernet5\n shutdown\n!\n"
    assert refs(port + link) == {"ios-iox-client-port-active", "ios-iox-client-ipv6"}
    for v6 in ("ipv6 enable", "ipv6 address autoconfig", "ipv6 address 2001:db8:5::1/64"):
        assert not refs(port.replace("shutdown", "no shutdown\n " + v6) + link)
    login = "iox aaa authentication GUEST\n"
    assert refs(login) == {"ios-iox-login-list", "ios-iox-aaa-new-model"}
    source = "aaa new-model\naaa authentication login OTHER local\n"
    assert "ios-iox-login-list" in refs(source + login)
    assert not refs(source.replace("OTHER", "GUEST") + login)
    assert "ios-iox-login-list" in refs(
        source.replace("authentication login OTHER", "authorization exec GUEST") + login
    )


@pytest.mark.parametrize(
    "name", ["ios-ir809-iox-client-ipv4-ipv6", "ios-ir829-iox-client-ipv4-ipv6"]
)
def test_internal_port_with_guest_pool_does_not_claim_a_dhcp_client(name):
    native = CASES[name]["native"]
    data = parse("ios", native)[ROOT]
    client = data["interfaces"]["interface"][0]
    assert (
        client["name"]
        == data["iox"]["client-interface"]
        == ("GigabitEthernet2" if "809" in name else "GigabitEthernet5")
    )
    assert client["config"]["address-client"] == {
        "profile": "ios",
        "autoconfig": True,
        "ipv6-enable": True,
    }
    assert not refs(native)
    assert data["cisco-dhcp"]["pool"][0]["default-router"] == ["192.0.2.1"]
    assert (
        "dhcp-client-address-and-default-route-review-required"
        not in check_device("ios", native).candidate.issues
    )


@pytest.mark.parametrize(
    "bad",
    [
        "iox",
        "no iox",
        "iox hdm-enable\nno iox hdm-enable",
        "iox recovery-enable 0",
        "iox recovery-enable 05",
        "iox recovery-enable 16",
        "iox recovery-enable\nno iox recovery-enable",
        "no iox recovery-enable 5",
        "iox recovery-enable 15\niox recovery-enable 15",
        "iox hypervisor sched-policy 25",
        "iox hypervisor sched-policy 100",
        "iox hypervisor sched-policy 0",
        "iox client enable interface GigabitEthernet1",
        "iox client enable interface GigabitEthernet2.10",
        "iox client enable interface GigabitEthernet2\niox client enable interface GigabitEthernet5",
        "iox aaa authentication GUEST extra",
        "interface GigabitEthernet5\n iox hdm-enable",
        "iox hypervisor password PRIVATE",
        "iox host exec PRIVATE",
        "guest-os 1 start",
        "iox hdm-enable\niox unknown PRIVATE",
    ],
)
def test_unsupported_or_ambiguous_ios_input_fails_without_echo(bad):
    with pytest.raises(ConfigError) as exc:
        parse("ios", bad + "\n")
    assert "PRIVATE" not in str(exc.value)


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"enabled": True},
        {"hdm-enabled": 1},
        {"vds-cpu-percent": 37},
        {"vds-cpu-percent": True},
        {"client-interface": "GigabitEthernet5\nshutdown"},
        {"authentication-list": "bad list"},
        {"recovery": {}},
        {"recovery": {"enabled": False, "timeout-minutes": 5}},
        {"recovery": {"enabled": True, "timeout-minutes": True}},
        {"recovery": {"enabled": True, "other": 1}},
        {"guest-package": "unsupported"},
    ],
)
def test_external_data_cannot_inject_guest_settings(values):
    data = {"profile": "ios", **values}
    with pytest.raises(ConfigError):
        iox.render("ios", data)
    with pytest.raises(ConfigError):
        validate({ROOT: {"iox": data}})


@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
def test_ir800_settings_do_not_apply_to_xe(profile):
    with pytest.raises(ConfigError):
        parse(profile, "iox hdm-enable\n")
    with pytest.raises(ConfigError):
        validate(
            {ROOT: {"iox": {"profile": profile, "enabled": True, "recovery": {"enabled": True}}}}
        )


def test_ir800_controls_cannot_satisfy_an_ios_xe_app_prerequisite():
    data = parse("iosxe", "app-hosting appid LAB-APP\n app-vnic management guest-interface 0\n")
    data[ROOT]["iox"] = iox.parse("ios", "iox hdm-enable\n")
    with pytest.raises(ConfigError, match="same Cisco profile"):
        validate(data)
