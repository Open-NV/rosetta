"""RFC 8781 PREF64 validation and platform-specific RA command rendering."""

import pytest

from opennv_rosetta import ROOT, ConfigError, neighbor_discovery, parse, pref64, translate

HEADER = "interface Ethernet1\n"
PREFIX_LENGTHS = {
    32: "2001:db8::/32",
    40: "2001:db8:ab00::/40",
    48: "2001:db8:abcd::/48",
    56: "2001:db8:abcd:1200::/56",
    64: "2001:db8:abcd:1234::/64",
    96: "2001:db8:abcd:1234:5678:9abc::/96",
}


def projection(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["neighbor-discovery"]


@pytest.mark.parametrize("length,prefix", PREFIX_LENGTHS.items())
def test_pref64_prefix_accepts_rfc8781_lengths(length, prefix):
    assert pref64.prefix(prefix) == prefix
    assert int(prefix.rsplit("/", 1)[1]) == length


def test_pref64_prefix_returns_canonical_network_notation():
    assert pref64.prefix("2001:0DB8:0000:0000::/32") == "2001:db8::/32"
    assert pref64.prefix("64:FF9B:0000:0000:0000:0000:0000:0000/96") == "64:ff9b::/96"


@pytest.mark.parametrize(
    "value",
    [
        None,
        64,
        "",
        "2001:db8::",
        "2001:db8::1/32",  # host bits are forbidden
        "192.0.2.0/32",
        "2001:db8::/72",
        "2001:db8::/0",
        "fe80::%eth0/64",
        "2001:db8::/64 trailing",
        " 2001:db8::/32",
        "2001:db8::/32 ",
    ],
)
def test_pref64_prefix_rejects_malformed_or_unassigned_values(value):
    with pytest.raises(ConfigError):
        pref64.prefix(value)


@pytest.mark.parametrize("platform,keyword", [("eos", "pref64"), ("iosxe", "nat64-prefix")])
@pytest.mark.parametrize("prefix", PREFIX_LENGTHS.values())
def test_native_pref64_cli_roundtrips_for_supported_profiles(platform, keyword, prefix):
    native = f"{HEADER} ipv6 nd ra {keyword} {prefix}"
    model = parse(platform, native)
    assert projection(model) == {"pref64": prefix}
    assert f"ipv6 nd ra {keyword} {prefix}" in translate(platform, model)
    other = "iosxe" if platform == "eos" else "eos"
    translated = translate(other, model)
    other_keyword = "nat64-prefix" if other == "iosxe" else "pref64"
    assert f"ipv6 nd ra {other_keyword} {prefix}" in translated
    assert parse(other, translated) == model


@pytest.mark.parametrize(
    "platform,keyword",
    [("eos", "pref64"), ("iosxe", "nat64-prefix")],
)
@pytest.mark.parametrize(
    "suffix", ["", " 2001:db8::1/32", " 2001:db8::/72", " 2001:db8::/32 extra"]
)
def test_native_pref64_cli_rejects_missing_or_invalid_prefix(platform, keyword, suffix):
    with pytest.raises(ConfigError):
        parse(platform, f"{HEADER} ipv6 nd ra {keyword}{suffix}")


@pytest.mark.parametrize("platform", ["ios", "nxos", "iosxr", "iosxe_sdwan", "sonic", "vyos"])
def test_pref64_cli_does_not_parse_outside_supported_profiles(platform):
    assert neighbor_discovery.parse(platform, "ipv6 nd ra pref64 2001:db8::/32") is None
    assert neighbor_discovery.parse(platform, "ipv6 nd ra nat64-prefix 2001:db8::/32") is None


@pytest.mark.parametrize("target", ["ios", "nxos", "iosxr", "iosxe_sdwan", "sonic", "vyos"])
def test_pref64_model_cannot_render_to_unsupported_profile(target):
    model = parse("eos", HEADER + " ipv6 nd ra pref64 2001:db8::/32")
    with pytest.raises(ConfigError):
        translate(target, model)
