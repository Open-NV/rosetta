from __future__ import annotations

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


def _native(detail="prefix-delegation 2001:DB8:120::/56 00030001AABBCCDD iaid 0"):
    return "ipv6 dhcp pool SITE\n " + detail + "\n"


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "detail",
    [
        "prefix-delegation 2001:DB8:120::/56 00030001AABBCCDD iaid 0",
        "prefix-delegation 2001:db8:121::/56 00030001AABBCCDD iaid fFFFFFFf lifetime 60 60",
        "prefix-delegation 2001:db8:122::/56 00030001AABBCCDD lifetime infinite infinite",
        "prefix-delegation 2001:db8:123::/56 00030001AABBCCDD lifetime infinite 900",
        "prefix-delegation 2001:db8:124::/56 aabbcc",
        "prefix-delegation 2001:db8:125::/56 " + "ab" * 130,
    ],
)
def test_static_delegation_roundtrips_and_normalizes_duid_hex(platform, detail):
    candidate = parse(platform, _native(detail))
    row = candidate[ROOT]["dhcpv6"]["server-pool"][0]
    assert row["mode"] == "stateful"
    assert row["static-delegation"][0]["client-duid"] == detail.split()[2].lower()
    assert parse(platform, translate(platform, candidate)) == candidate


def test_same_duid_can_have_multiple_delegations_and_iaid_presence_is_preserved():
    native = _native(
        "prefix-delegation 2001:db8:120::/56 00030001AABBCCDD\n "
        "prefix-delegation 2001:db8:121::/56 00030001AABBCCDD iaid 0"
    )
    rows = parse("iosxe", native)[ROOT]["dhcpv6"]["server-pool"][0]["static-delegation"]
    assert len(rows) == 2
    by_prefix = {entry["prefix"]: entry for entry in rows}
    assert "iaid" not in by_prefix["2001:db8:120::/56"]
    assert by_prefix["2001:db8:121::/56"]["iaid"] == 0


@pytest.mark.parametrize(
    "lifetime",
    ["60 60", "4294967295 4294967295", "infinite infinite", "infinite 900"],
)
def test_static_delegation_lifetime_pairs(lifetime):
    row = parse(
        "iosxe",
        _native(f"prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime {lifetime}"),
    )[ROOT]["dhcpv6"]["server-pool"][0]
    entry = row["static-delegation"][0]
    assert entry["prefix"] == "2001:db8:120::/56"
    assert f"{entry['valid-lifetime']} {entry['preferred-lifetime']}" == lifetime


@pytest.mark.parametrize("lifetime", ["", " lifetime 7200 3600"])
def test_named_local_pool_delegation_roundtrips_with_optional_lifetimes(lifetime):
    native = (
        "ipv6 local pool BRANCH 2001:db8:1000::/40 56\n"
        "ipv6 dhcp pool SITE\n"
        f" prefix-delegation pool BRANCH{lifetime}\n"
    )
    candidate = parse("iosxe", native)
    row = candidate[ROOT]["dhcpv6"]["server-pool"][0]
    assert row["prefix-delegation"]["local-pool"] == "BRANCH"
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize(
    "detail",
    [
        "prefix-delegation 2001:db8:120::/56 00",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime 3600 infinite",
        "prefix-delegation 2001:db8:120::/56 " + "aa" * 131,
        "prefix-delegation 2001:db8:120::/56 xyz",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd iaid 4294967295",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd iaid 100000000",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd iaid 0x10",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd iaid abcdg",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime 59 60",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime 60 61",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime 60",
        "prefix-delegation 2001:db8:120::/56 00030001aabbccdd lifetime infinite",
    ],
)
def test_malformed_static_delegation_is_rejected(detail):
    with pytest.raises(ConfigError):
        parse("iosxe", _native(detail))


def test_overlaps_with_existing_prefixes_and_delegations_are_rejected():
    static = "prefix-delegation 2001:db8:120::/56 00030001aabbccdd\n"
    cases = (
        _native(static + " address prefix 2001:db8:120::/56 lifetime 3600 1800\n"),
        _native(static + " prefix-delegation 2001:db8:120::/56 00030001aabbccee\n"),
        _native(static + " prefix-delegation 2001:db8:120::/55 00030001aabbccee\n"),
        "ipv6 local pool BRANCH 2001:db8:1000::/40 56\n"
        "ipv6 dhcp pool SITE\n"
        " prefix-delegation pool BRANCH\n"
        " prefix-delegation 2001:db8:1000::/56 00030001aabbccdd\n",
    )
    for native in cases:
        with pytest.raises(ConfigError):
            parse("iosxe", native)


def test_static_delegation_requires_stateful_mode_and_profile_scope():
    candidate = parse("iosxe", _native())
    for other in ("eos", "ios", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(other, candidate)
    del candidate[ROOT]["dhcpv6"]["server-pool"][0]["mode"]
    with pytest.raises(ConfigError):
        validate(candidate)


def test_ill_typed_static_delegation_model_is_rejected():
    candidate = parse("iosxe", _native())
    pool = candidate[ROOT]["dhcpv6"]["server-pool"][0]
    pool["static-delegation"] = [{"prefix": "2001:db8:120::/56", "client-duid": [1, 2, 3]}]
    with pytest.raises(ConfigError):
        validate(candidate)
    candidate = parse("iosxe", _native())
    candidate[ROOT]["dhcpv6"]["server-pool"][0]["static-delegation"][0]["valid-lifetime"] = 60
    with pytest.raises(ConfigError):
        validate(candidate)
    candidate = parse("iosxe", _native())
    candidate[ROOT]["dhcpv6"]["server-pool"][0]["static-delegation"][0]["client-duid"] = "not-hex"
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    "changes",
    [
        {"iaid": False},
        {"iaid": "0"},
        {"iaid": -1},
        {"iaid": 1 << 32},
        {"valid-lifetime": 60},
        {"preferred-lifetime": "infinite"},
        {"valid-lifetime": "3600", "preferred-lifetime": 900},
        {"client-duid": "00030001aabbccd"},
        {"prefix": "2001:db8:120::1/56"},
        {"prefix": "::ffff:c000:200/120"},
        {"prefix": "::1/128"},
        {"prefix": "ff02::/64"},
        {"prefix": "fe80::/64"},
        {"unknown": "field"},
    ],
)
def test_bad_structured_binding_fails_before_render(changes):
    candidate = parse("iosxe", _native())
    candidate[ROOT]["dhcpv6"]["server-pool"][0]["static-delegation"][0].update(changes)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_reject_static_allocation_inside_vpn_pool():
    vpn = (
        "ipv6 local pool VPN 2001:db8:120::/48 64\n"
        "crypto ikev2 authorization policy REMOTE\n ipv6 pool VPN\n!\n"
    )
    parse("iosxe", vpn + _native().replace("120::", "121::"))
    with pytest.raises(ConfigError, match="Overlapping"):
        parse("iosxe", vpn + _native())


def test_many_client_prefixes_with_a_late_cross_pool_collision():
    bindings = [
        {"prefix": f"2001:db8:1:{i:x}::/64", "client-duid": f"000300010200{i:08x}"}
        for i in range(1, 4097)
    ]
    pool = {"profile": "iosxe", "mode": "stateful", "dns-server": []}
    addresses = [{"prefix": f"2001:db8:2:{i:x}::/64"} for i in range(1, 4097)]
    candidate = {
        ROOT: {
            "dhcpv6": {
                "server-pool": [
                    {**pool, "name": "CLIENTS", "static-delegation": bindings},
                    {**pool, "name": "ADDRESSES", "address-prefix": addresses},
                ]
            }
        }
    }
    validate(candidate)
    for collision in ("2001:db8:1:1000::/80", "2001:db8:1::/48"):
        addresses[-1]["prefix"] = collision
        with pytest.raises(ConfigError, match="overlaps"):
            validate(candidate)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "text,number",
    [
        ("10", 16),
        ("00000010", 16),
        ("aB", 171),
        ("80000000", 2147483648),
        ("FFFFFFFF", 4294967295),
    ],
)
def test_cli_ids_are_hex_even_without_letters(platform, text, number):
    native = _native(f"prefix-delegation 2001:db8:120::/56 00030001020000000011 iaid {text}")
    candidate = parse(platform, native)
    entry = candidate[ROOT]["dhcpv6"]["server-pool"][0]["static-delegation"][0]
    assert entry["iaid"] == number
    assert f" iaid {number:08X}\n" in translate(platform, candidate)
