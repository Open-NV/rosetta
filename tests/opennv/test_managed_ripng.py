"""Managed IOS XE supports the qualified default-VRF RIPng interface subset."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta import validate as validate_device
from opennv_rosetta.rip import render
from opennv_rosetta.rip import validate as validate_rip

PROFILE = "iosxe_sdwan"
PROCESS = "sdwan"
BASE = {
    "profile": PROFILE,
    "rip-process": [
        {
            "id": PROCESS,
            "family": "ipv6",
            "vrf": "default",
            "syntax": "ripng",
            "rip-interface": [{"name": "GigabitEthernet2", "enabled": True}],
        }
    ],
}


def source(*options, process=PROCESS, enable=True):
    lines = [f"ipv6 router rip {process}", "interface GigabitEthernet2"]
    if enable:
        lines.append(f" ipv6 rip {process} enable")
    lines.extend(f" ipv6 rip {process} {option}" for option in options)
    return "\n".join(lines) + "\n"


def model(*, profile=PROFILE, process=PROCESS, link=None):
    data = copy.deepcopy(BASE)
    data["profile"] = profile
    data["rip-process"][0]["id"] = process
    data["rip-process"][0]["rip-interface"] = [
        link or {"name": "GigabitEthernet2", "enabled": True}
    ]
    return data


def device_rip(data):
    return data[ROOT]["rip"]


def test_managed_ripng_controls_parse_validate_render_and_roundtrip():
    native = source("metric-offset 16", "summary-address 2001:db8:1200::/40")
    parsed = parse(PROFILE, native)
    expected = model(
        link={
            "name": "GigabitEthernet2",
            "enabled": True,
            "metric-offset": 16,
            "summary-address": "2001:db8:1200::/40",
        }
    )
    assert device_rip(parsed) == expected
    assert validate_device(parsed) == parsed
    assert validate_rip(expected) == expected

    rendered = translate(PROFILE, parsed)
    assert "ipv6 router rip sdwan\n" in rendered
    assert (
        "interface GigabitEthernet2\n"
        " ipv6 rip sdwan enable\n"
        " ipv6 rip sdwan metric-offset 16\n"
        " ipv6 rip sdwan summary-address 2001:db8:1200::/40\n"
    ) in rendered
    assert device_rip(parse(PROFILE, rendered)) == expected
    assert render(PROFILE, expected).endswith("\n")


@pytest.mark.parametrize("offset", [1, 16])
def test_managed_ripng_metric_offset_boundaries(offset):
    assert device_rip(parse(PROFILE, source(f"metric-offset {offset}"))) == model(
        link={"name": "GigabitEthernet2", "enabled": True, "metric-offset": offset}
    )


def test_managed_ripng_minimal_enable_has_no_optional_controls():
    data = parse(PROFILE, source())
    assert device_rip(data) == model()
    text = translate(PROFILE, data)
    assert " ipv6 rip sdwan enable\n" in text
    assert "metric-offset" not in text and "summary-address" not in text


def test_managed_ripng_normalizes_expanded_native_prefix_to_canonical_model():
    parsed = parse(PROFILE, source("summary-address 2001:0db8:1200:0000::/40"))
    expected = model(
        link={
            "name": "GigabitEthernet2",
            "enabled": True,
            "summary-address": "2001:db8:1200::/40",
        }
    )
    assert device_rip(parsed) == expected
    assert "summary-address 2001:db8:1200::/40" in translate(PROFILE, parsed)


def test_autonomous_ripng_keeps_custom_instance_names():
    native = source(process="CUSTOM-V6")
    parsed = parse("iosxe", native)
    (process,) = device_rip(parsed)["rip-process"]
    assert process["id"] == "CUSTOM-V6"
    assert "ipv6 router rip CUSTOM-V6" in translate("iosxe", parsed)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "field,value,option",
    [
        ("metric-offset", 1, "metric-offset 1"),
        ("summary-address", "2001:db8:1200::/40", "summary-address 2001:db8:1200::/40"),
    ],
)
def test_ripng_new_controls_are_managed_only(profile, field, value, option):
    candidate = model(
        profile=profile, link={"name": "GigabitEthernet2", "enabled": True, field: value}
    )
    with pytest.raises(ConfigError):
        validate_rip(candidate)
    with pytest.raises(ConfigError):
        render(profile, candidate)
    with pytest.raises(ConfigError):
        parse(profile, source(option))


@pytest.mark.parametrize(
    "offset",
    ["0", "17", "-1", "1.5", "x"],
)
def test_managed_ripng_rejects_invalid_native_metric_offsets(offset):
    with pytest.raises(ConfigError):
        parse(PROFILE, source(f"metric-offset {offset}"))


@pytest.mark.parametrize("offset", [0, 17, True, "1"])
def test_managed_ripng_rejects_invalid_model_metric_offsets(offset):
    candidate = model(link={"name": "GigabitEthernet2", "enabled": True, "metric-offset": offset})
    with pytest.raises(ConfigError):
        validate_rip(candidate)


@pytest.mark.parametrize(
    "prefix",
    [
        "2001:db8:1201::/40",  # host bits set
        "192.0.2.0/24",  # wrong family
        "2001:db8:1200::/129",
        "2001:db8:1200::/40x",
    ],
)
def test_managed_ripng_requires_canonical_strict_ipv6_network(prefix):
    with pytest.raises(ConfigError):
        parse(PROFILE, source(f"summary-address {prefix}"))
    candidate = model(link={"name": "GigabitEthernet2", "enabled": True, "summary-address": prefix})
    with pytest.raises(ConfigError):
        validate_rip(candidate)


def test_managed_ripng_direct_model_rejects_noncanonical_prefix():
    candidate = model(
        link={
            "name": "GigabitEthernet2",
            "enabled": True,
            "summary-address": "2001:0db8:1200:0000::/40",
        }
    )
    with pytest.raises(ConfigError):
        validate_rip(candidate)


@pytest.mark.parametrize("process", ["CUSTOM", "SDWAN", "default"])
def test_managed_ripng_rejects_other_instance_names(process):
    with pytest.raises(ConfigError):
        parse(PROFILE, source(process=process))
    candidate = model(process=process)
    with pytest.raises(ConfigError):
        validate_rip(candidate)


@pytest.mark.parametrize("option", ["metric-offset 1", "summary-address 2001:db8:1200::/40"])
def test_managed_ripng_controls_require_interface_enable(option):
    with pytest.raises(ConfigError):
        parse(PROFILE, source(option, enable=False))
    link = {"name": "GigabitEthernet2"}
    if option.startswith("metric"):
        link["metric-offset"] = 1
    else:
        link["summary-address"] = "2001:db8:1200::/40"
    candidate = model(link=link)
    with pytest.raises(ConfigError):
        validate_rip(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("option", ["metric-offset 1", "summary-address 2001:db8:1200::/40"])
def test_autonomous_ripng_does_not_leak_managed_cli_controls(profile, option):
    with pytest.raises(ConfigError):
        parse(profile, source(option))
