"""Administrative link settings and readback differ from physical behavior."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT, validate

FIXTURES = Path(__file__).parents[2] / "fixtures"


def interface(profile, text):
    model = parse(profile, text)
    assert parse(profile, translate(profile, model)) == model
    return model[ROOT]["interfaces"]["interface"][0]["config"]


@pytest.mark.parametrize(
    ("profile", "native", "settings"),
    [
        (
            "ios",
            "interface GigabitEthernet0/1\n speed 100\n duplex half\n udld port aggressive\n flowcontrol receive off",
            {"speed-mbps": 100, "duplex": "half", "udld": "aggressive", "receive-pause": False},
        ),
        (
            "iosxe",
            "interface GigabitEthernet1/0/3\n port-settings speed 1000 duplex full autoneg enable",
            {"speed-mbps": 1000, "duplex": "full", "autonegotiation": True, "port-settings": True},
        ),
        (
            "iosxe_sdwan",
            "interface GigabitEthernet0/0/2\n negotiation auto\n no shutdown",
            {"autonegotiation": True},
        ),
        (
            "nxos",
            "feature udld\ninterface ethernet 1/11\n udld aggressive\n negotiate auto 25000\n fec rs-ieee",
            {"udld": "aggressive", "speed-mbps": 25000, "autonegotiation": True, "fec": "rs-ieee"},
        ),
        (
            "iosxr",
            "interface HundredGigE0/0/0/3\n carrier-delay down 10 up 2147483647",
            {"carrier-down-ms": 10, "carrier-up-ms": 2147483647},
        ),
        ("iosxr", "interface TenGigE0/0/0/3\n flow-control ingress", {"receive-pause": True}),
        (
            "eos",
            "interface Ethernet49/1\n speed forced 40gfull\n flowcontrol receive on\n flowcontrol send off",
            {
                "autonegotiation": False,
                "speed-mbps": 40000,
                "duplex": "full",
                "receive-pause": True,
                "send-pause": False,
            },
        ),
        ("eos", "interface Ethernet8\n speed 100full", {"speed-mbps": 100, "duplex": "full"}),
        (
            "vyos",
            "set interfaces ethernet eth0 speed auto\nset interfaces ethernet eth0 duplex auto\nset interfaces ethernet eth0 disable-flow-control",
            {"speed-auto": True, "duplex": "auto", "disable-flow-control": True},
        ),
    ],
)
def test_link_settings_do_not_infer_other_port_controls(profile, native, settings):
    assert interface(profile, native)["ethernet"] == {"profile": profile, **settings}
    result = check_device(profile, native, readback=native)
    assert result.comparison == "identical"
    assert "ethernet-port-and-peer-review-required" in result.candidate.issues
    assert not result.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("ios" if profile != "ios" else "iosxe", parse(profile, native))


@pytest.mark.parametrize(("profile", "low", "high"), [("ios", 30, 599), ("iosxe", 300, 3600)])
def test_dom_polling_is_platform_specific(profile, low, high):
    prefix = "transceiver type all\n monitoring interval "
    for t in (low, high):
        model = parse(profile, prefix + str(t))
        assert model[ROOT]["system"]["config"]["ethernet"]["dom-interval-s"] == t
        assert parse(profile, translate(profile, model)) == model
    for bad in (low - 1, high + 1):
        with pytest.raises(ConfigError):
            parse(profile, prefix + str(bad))


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "transceiver type all"),
        ("ios", "interface Loopback0\n speed 100"),
        ("ios", "interface GigabitEthernet0/1.5\n speed 100"),
        ("ios", "interface GigabitEthernet0/1\n speed 1000\n duplex half"),
        ("ios", "interface GigabitEthernet0/1\n speed auto\n speed 1000"),
        ("iosxe", "udld message time 91"),
        ("iosxe", "udld message time 7\nudld message time 7"),
        ("iosxe", "interface GigabitEthernet1/0/2\n duplex full\n port-settings autoneg enable"),
        ("iosxe", "interface GigabitEthernet1/0/2\n port-settings duplex full speed 1000"),
        ("iosxe_sdwan", "interface GigabitEthernet0/0/2.10\n port-settings autoneg enable"),
        ("iosxr", "interface HundredGigE0/0/0/1\n carrier-delay up 4 up 5"),
        ("iosxr", "interface HundredGigE0/0/0/1\n carrier-delay up 5\n carrier-delay down 4"),
        ("iosxr", "interface HundredGigE0/0/0/1\n carrier-delay down 2147483648"),
        ("eos", "interface Ethernet1\n flowcontrol send on\n flowcontrol send off"),
        ("eos", "interface Ethernet1\n speed forced 40ghalf"),
        ("eos", "interface Ethernet1\n speed forced 40gfull extra"),
        ("eos", "link tracking group LAB\nlink tracking group LAB"),
        ("nxos", "interface Ethernet1/1\n flowcontrol send on"),
        ("nxos", "interface Ethernet1/1\n negotiate auto 25001"),
        ("vyos", "set interfaces ethernet eth0 vif 40 speed 1000"),
        ("vyos", "set interfaces ethernet eth0 'speed 1000'"),
        ("sonic", '{"PORT":{"Ethernet8":{"fast_linkup":true}}}'),
        ("sonic", '{"PORT":{"Ethernet8":{"link_training":"true"}}}'),
        ("sonic", '{"SWITCH_FAST_LINKUP":{"GLOBAL":{"guard_time":"256"}}}'),
        ("sonic", '{"SWITCH_FAST_LINKUP":{"local":{"guard_time":"1"}}}'),
        ("sonic", '{"INTERFACE":{"Ethernet8":{"mpls":"on"}}}'),
        ("sonic", '{"INTERFACE":{"Ethernet8":{"mpls":"enable","extra":"foo"}}}'),
    ],
)
def test_malformed_or_incompatible_settings_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_candidate_must_be_representable_in_native_syntax():
    model = parse("nxos", "interface Ethernet1/11\n negotiate auto 25000")
    settings = model[ROOT]["interfaces"]["interface"][0]["config"]["ethernet"]
    settings["speed-mbps"] = 1000
    with pytest.raises(ConfigError):
        validate(model)
    settings["speed-mbps"] = 25000
    settings["fec"] = "standard"
    with pytest.raises(ConfigError):
        validate(model)


def test_link_dependencies_and_effective_timer_limits():
    tracking = "track E3 interface ethernet 3 line-protocol\ninterface Ethernet4\n link tracking group LAB downstream"
    result = check_device("eos", tracking)
    assert {i.code for i in result.candidate.unresolved} == {
        "eos-track-interface",
        "eos-link-tracking-group",
    }
    complete = (
        "link tracking group LAB\ninterface Ethernet3\n link tracking group LAB upstream\n!\n"
        + tracking
    )
    assert not check_device("eos", complete).candidate.unresolved
    report = check_device("nxos", "interface Ethernet1/11\n udld aggressive")
    assert "nxos-udld-feature-missing" in report.candidate.issues
    report = check_device("iosxr", "interface HundredGigE0/0/0/2\n carrier-delay up 0")
    assert "iosxr-carrier-delay-below-effective-minimum" in report.candidate.issues


@pytest.mark.parametrize("case_id", ["sonic-fast-linkup-port", "sonic-mpls-interface-enable"])
def test_sonic_saved_rows_use_strict_strings_and_match(case_id):
    path = FIXTURES / "captures/sonic/campaigns/sonic-research-21" / (case_id + ".json")
    capture = json.loads(path.read_text())
    native = json.dumps(capture["expected_config"])
    actual = json.dumps(capture["sanitized_readback_config"])
    assert not capture["issues"]
    assert json.loads(translate("sonic", parse("sonic", native))) == json.loads(actual)
    assert check_device("sonic", native, readback=actual).comparison == "identical"


def test_sonic_l3_mpls_and_port_controls_share_a_port_without_table_loss():
    tables = {
        "PORT": {
            "Ethernet8": {
                "speed": "100000",
                "autoneg": "off",
                "fast_linkup": "false",
                "link_training": "on",
            }
        },
        "INTERFACE": {
            "Ethernet8": {"mpls": "disable", "vrf_name": "VrfLAB"},
            "Ethernet8|192.0.2.1/31": {},
        },
    }
    native = json.dumps(tables)
    cfg = interface("sonic", native)
    assert cfg["sonic-mpls-enabled"] is False and cfg["sonic-link-training"] is True
    assert json.loads(translate("sonic", parse("sonic", native))) == tables


@pytest.mark.parametrize("case_id", ["sonic-storm-broadcast", "sonic-storm-unknown"])
def test_saved_sonic_storm_controls_retain_units_and_distinct_flood_categories(case_id):
    path = FIXTURES / "captures/sonic/campaigns/sonic-services-37" / (case_id + ".json")
    capture = json.loads(path.read_text())
    model = parse("sonic", json.dumps(capture["expected_config"]))
    assert not capture["issues"]
    assert json.loads(translate("sonic", model)) == capture["sanitized_readback_config"]
    limits = model[ROOT]["sonic-storm-control"]["storm-limit"]
    for limit in limits:
        native_key = limit["interface"] + "|" + limit["traffic-type"]
        assert capture["expected_config"]["PORT_STORM_CONTROL"][native_key] == {
            "kbps": str(limit["rate-kbps"])
        }


@pytest.mark.parametrize(
    ("port", "rate"),
    [
        ("Ethernet8|unknown", "123"),
        ("Vlan8|broadcast", "5"),
        ("Ethernet8|broadcast", "100000001"),
        ("Ethernet8|broadcast", 1000),
    ],
)
def test_sonic_storm_invalid_values_are_not_coerced(port, rate):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"PORT_STORM_CONTROL": {port: {"kbps": rate}}}))
