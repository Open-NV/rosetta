"""IPv6 interface timers retain units, omission and explicitly disabled flags."""

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate

PROFILES = ("ios", "iosxe", "nxos", "eos", "iosxr")
HEADER = "interface Ethernet1\n"


def projection(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["neighbor-discovery"]


@pytest.mark.parametrize("source", PROFILES)
def test_units_and_false_preserved_across_native_spellings(source):
    stem = "ra-" if source in ("nxos", "iosxr") else "ra "
    text = (
        HEADER
        + f""" ipv6 nd {stem}interval 120
 ipv6 nd {stem}lifetime 600
 ipv6 nd reachable-time 25000
 ipv6 nd ns-interval 3000
 ipv6 nd managed-config-flag
 no ipv6 nd other-config-flag
"""
    )
    model = parse(source, text)
    assert projection(model) == {
        "max-interval-s": 120,
        "router-lifetime-s": 600,
        "reachable-ms": 25000,
        "solicitation-interval-ms": 3000,
        "managed-address": True,
        "other-configuration": False,
    }
    for target in PROFILES:
        native = translate(target, model)
        assert parse(target, native) == model
        assert "no ipv6 nd other-config-flag" in native
    for target in ("iosxe_sdwan", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


def test_distinct_minimum_and_zero_default_router_lifetime():
    data = parse("ios", HEADER + " ipv6 nd ra interval 120 90\n ipv6 nd ra lifetime 120\n")
    assert "ipv6 nd ra-interval 120 min 90" in translate("nxos", data)
    assert "ipv6 nd ra interval 120 90" in translate("eos", data)
    with pytest.raises(ConfigError):
        translate("iosxr", data)
    patch = parse("nxos", HEADER + " ipv6 nd ra-lifetime 0")
    result = merge(patch, data)
    assert projection(result) == {
        "max-interval-s": 120,
        "min-interval-s": 90,
        "router-lifetime-s": 0,
    }
    assert "ipv6 nd ra lifetime 0" in translate("iosxe", result)
    assert projection(data)["router-lifetime-s"] == 120
    with pytest.raises(ConfigError):
        merge(parse("ios", HEADER + " ipv6 nd ra lifetime 100"), data)


def test_unsupported_numeric_domain_at_target():
    model = parse("ios", HEADER + " ipv6 nd ns-interval 750")
    with pytest.raises(ConfigError):
        translate("eos", model)


@pytest.mark.parametrize(
    "platform,command",
    [
        ("ios", "ra interval 3"),
        ("ios", "ra interval 1801"),
        ("ios", "ra interval 120 91"),
        ("ios", "ra interval 120 2"),
        ("ios", "ra lifetime 9001"),
        ("ios", "ra lifetime 119\n ipv6 nd ra interval 120"),
        ("ios", "ra interval 120\n ipv6 nd ra interval 120"),
        ("ios", "ra interval msec 1000"),
        ("ios", "ra interval 100 min 30"),
        ("iosxe", "ns-interval 0"),
        ("nxos", "ra-interval 120 60"),
        ("nxos", "ra interval 120"),
        ("eos", "reachable-time 3600001"),
        ("eos", "ns-interval 999"),
        ("iosxr", "ra-interval 120 min 40"),
        ("iosxr", "ra lifetime 1800"),
        ("iosxr", "ra-interval 120 40"),
        ("iosxe_sdwan", "ra interval 300"),
    ],
)
def test_strict_units_dialects_and_timer_combinations(platform, command):
    with pytest.raises(ConfigError):
        parse(platform, HEADER + " ipv6 nd " + command)


def test_lone_minimum_is_ambiguous():
    data = parse("ios", HEADER + " ipv6 nd ra interval 900 300")
    del projection(data)["max-interval-s"]
    with pytest.raises(ConfigError):
        validate(data)
