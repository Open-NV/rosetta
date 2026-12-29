import copy

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import iosxe_eogre as eogre

ROOT = eogre.ROOT
MODEL = {
    ROOT: {
        "profile": "iosxe",
        "tunnel-id": 120,
        "virtual-mac": "0200.0000.0120",
        "address": {"ipv4": "192.0.2.9", "mask": "255.255.255.0"},
        "source": "Loopback2",
        "transport": "ipv4",
        "tunnel-key": 17,
        "vlan-id": 120,
    }
}
NATIVE = (
    "interface Tunnel120\n"
    " mac-address 0200.0000.0120\n"
    " ip address 192.0.2.9 255.255.255.0\n"
    " tunnel source Loopback2\n"
    " tunnel mode ethernet gre ipv4\n"
    " tunnel key 17\n"
    " tunnel vlan 120\n"
)


def test_parse_and_render_canonical_round_trip():
    assert eogre.parse(NATIVE) == MODEL
    assert eogre.render(MODEL) == NATIVE


def test_guide_spellings_and_reversed_mode_source_are_normalized():
    native = (
        "interface tunnel 120\n"
        " ip address dhcp\n"
        " tunnel mode ethernet gre ipv6\n"
        " tunnel source loopback 2\n"
        " tunnel key 17\n"
        " tunnel vlan 120\n"
    )
    parsed = eogre.parse(native)
    assert parsed[ROOT]["source"] == "Loopback2"
    assert parsed[ROOT]["address"] == {"dhcp": True}
    assert eogre.parse(eogre.render(parsed)) == parsed


@pytest.mark.parametrize(
    "bad",
    [
        NATIVE.replace("Tunnel120", "Tunnel0"),
        NATIVE.replace("tunnel key 17", "tunnel key 0"),
        NATIVE.replace("tunnel vlan 120", "tunnel vlan 4095"),
        NATIVE.replace("0200.0000.0120", "0100.0000.0120"),
        NATIVE.replace("255.255.255.0", "255.0.255.0"),
        NATIVE.replace("tunnel mode ethernet gre ipv4", "tunnel mode gre ipv4"),
        NATIVE + " shutdown\n",
        NATIVE.replace(" ip address", "  ip address"),
        NATIVE.replace("tunnel vlan 120\n", "tunnel vlan 120\n\n"),
        NATIVE.replace("17", "5" * 5000),
        NATIVE.replace("Tunnel120", "Tunnel" + "4" * 5000),
        NATIVE.replace("Loopback2", "Loopback" + "4" * 5000),
        NATIVE.replace("Loopback2", "Loopback02"),
        NATIVE.replace("Loopback2", "192.0.2.9"),
        NATIVE.replace("Loopback2", "240.0.0.2"),
        NATIVE.replace("Loopback2", "2001:db8::1%eth0").replace("gre ipv4", "gre ipv6"),
        NATIVE.replace("192.0.2.9", "192.0.2.255"),
        NATIVE.replace("255.255.255.0", "0.0.0.0"),
    ],
)
def test_parse_rejects_unsupported_or_malformed_input(bad):
    with pytest.raises(ConfigError):
        eogre.parse(bad)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda m: m[ROOT].update({"tunnel-id": True}),
        lambda m: m[ROOT].update({"tunnel-key": "17"}),
        lambda m: m[ROOT].update({"source": "2001:db8::9", "transport": "ipv4"}),
        lambda m: m[ROOT].update({"profile": "ios"}),
        lambda m: m[ROOT]["address"].update({"dhcp": True}),
        lambda m: m[ROOT].update({"source": "224.0.0.1"}),
        lambda m: m[ROOT].update({"unexpected": True}),
    ],
)
def test_validate_rejects_bad_typed_models(mutate):
    candidate = copy.deepcopy(MODEL)
    mutate(candidate)
    with pytest.raises(ConfigError):
        eogre.validate(candidate)


def test_numeric_source_family_must_match_mode():
    candidate = dict(MODEL)
    candidate[ROOT] = dict(MODEL[ROOT], source="2001:db8::9", transport="ipv6")
    assert eogre.validate(candidate)[ROOT]["source"] == "2001:db8::9"
    candidate[ROOT]["transport"] = "ipv4"
    with pytest.raises(ConfigError):
        eogre.validate(candidate)


@pytest.mark.parametrize("native", [NATIVE.rstrip("\n"), NATIVE.replace("\n", "\r\n")])
def test_eogre_line_endings(native):
    assert eogre.parse(native) == MODEL


@pytest.mark.parametrize(
    "source",
    [
        "Loopback02",
        "loopback2",
        "Loopback65536",
        "2001:db8::1% Ethernet7",
        "2001:db8::1%\nend",
        "2001:db8::1%eth0",
    ],
)
def test_render_invalid_source(source):
    model = copy.deepcopy(MODEL)
    model[ROOT]["source"] = source
    if ":" in source:
        model[ROOT]["transport"] = "ipv6"
    with pytest.raises(ConfigError):
        eogre.render(model)
