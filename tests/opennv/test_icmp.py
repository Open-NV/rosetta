from __future__ import annotations

import pytest

from opennv_rosetta import ConfigError, icmp


@pytest.mark.parametrize(
    ("profile", "command", "expected"),
    [
        ("ios", "ip icmp rate-limit unreachable 1000", "ip icmp rate-limit unreachable 1000"),
        ("iosxe", "ip icmp rate-limit unreachable 500", "ip icmp rate-limit unreachable 500"),
        ("iosxe_sdwan", "ip icmp rate-limit unreachable 250", "ip icmp rate-limit unreachable 250"),
        ("iosxr", "icmp ipv4 rate-limit unreachable 1000", "icmp ipv4 rate-limit unreachable 1000"),
        ("nxos", "ip tcp path-mtu-discovery", "ip tcp path-mtu-discovery"),
        ("eos", "no ip icmp redirect", "no ip icmp redirect"),
    ],
)
def test_global_forms_validate_and_render_in_profile(profile, command, expected):
    system = {}
    assert icmp.global_command(profile, command, system)
    icmp.validate(system, [])
    assert icmp.global_lines(profile, system) == [expected]
    assert icmp.lines(profile, "Ethernet1", {}) == []


def test_unrelated_global_or_interface_commands_are_not_claimed():
    system = {}
    assert not icmp.global_command("ios", "ip route 192.0.2.0 255.255.255.0 Null0", system)
    assert not icmp.consume("ios", "GigabitEthernet0/0", "no ip redirects extra", {})
    assert system == {}


@pytest.mark.parametrize(
    ("profile", "command"),
    [
        ("ios", "icmp ipv4 rate-limit unreachable 10"),
        ("iosxr", "ipv4 icmp rate-limit unreachable 10"),
        ("nxos", "no ip tcp path-mtu-discovery"),
        ("eos", "ip icmp redirect"),
        ("ios", "ip icmp rate-limit unreachable 0"),
        ("ios", "ip icmp rate-limit unreachable 4294967296"),
        ("ios", "ip icmp rate-limit unreachable 10 extra"),
    ],
)
def test_wrong_profile_and_malformed_forms_fail_closed(profile, command):
    with pytest.raises(ConfigError):
        icmp.global_command(profile, command, {})


def test_duplicates_cross_profile_render_and_yang_shape_are_rejected():
    system = {}
    assert icmp.global_command("ios", "ip icmp rate-limit unreachable 1000", system)
    with pytest.raises(ConfigError):
        icmp.global_command("ios", "ip icmp rate-limit unreachable 500", system)
    with pytest.raises(ConfigError):
        icmp.global_lines("iosxe", system)
    with pytest.raises(ConfigError):
        icmp.validate({"icmp": {"profile": "ios", "unreachable-rate-ms": True}}, [])


def test_empty_and_wrongly_shaped_settings_reject():
    with pytest.raises(ConfigError):
        icmp.validate({"icmp": {"profile": "eos"}}, [])
    with pytest.raises(ConfigError):
        icmp.validate({"icmp": {"profile": "sonic", "enabled": True}}, [])


@pytest.mark.parametrize(
    "general,df", [(1, None), (None, 4294967295), (500, 1000), (4294967295, 1)]
)
def test_xr_independent_timers_and_profile_safety(general, df):
    from opennv_rosetta import ROOT, merge, parse, translate

    base = "icmp ipv4 rate-limit unreachable "
    commands = [
        base + qualifier + str(value) for value, qualifier in ((general, ""), (df, "DF ")) if value
    ]
    data = parse("iosxr", "\n".join(reversed(commands)))
    settings = data[ROOT]["system"]["config"]["icmp"]
    assert settings.get("unreachable-rate-ms") == general
    assert settings.get("unreachable-df-rate-ms") == df
    text = translate("iosxr", data)
    assert text.strip().splitlines() == commands
    assert parse("iosxr", text) == data
    for platform in ("ios", "iosxe", "iosxe_sdwan", "sonic", "vyos", "nxos", "eos"):
        with pytest.raises(ConfigError):
            translate(platform, data)
    with pytest.raises(ConfigError):
        parse("iosxr", text + "\n" + commands[0])
    with pytest.raises(ConfigError):
        merge(parse("iosxr", base + "24"), data)


@pytest.mark.parametrize(
    "suffix", ["DF 0", "DF 4294967296", "DF df 5", "DF -1", "DF 5 x", "DF 001"]
)
def test_xr_df_timer_rejects_malformed_values(suffix):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxr", "icmp ipv4 rate-limit unreachable " + suffix)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
@pytest.mark.parametrize(
    "command",
    [
        "ip icmp rate-limit unreachable log 0",
        "ip icmp rate-limit unreachable 2 log 3 4294967296",
        "ip icmp rate-limit unreachable df 1 log 1 1 1",
        "ip icmp rate-limit unreachable 2\nno ip icmp rate-limit unreachable",
        "ip icmp rate-limit unreachable 2\nip icmp rate-limit unreachable log",
    ],
)
def test_bad_thresholds_or_ambiguous_limits(profile, command):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse(profile, command)


@pytest.mark.parametrize("suffix", ["df 250", "250 log", "log 1200 120000"])
def test_managed_xe_has_a_separate_qualified_subset(suffix):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "ip icmp rate-limit unreachable " + suffix)
