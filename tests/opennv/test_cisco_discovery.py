"""Keep global and per-port CDP separate from LLDP and spanning tree."""

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
)

CAMPUS = ("ios", "iosxe", "nxos")


@pytest.mark.parametrize("profile", CAMPUS)
@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("interval,hold", [(5, 10), (254, 255), (60, 180)])
def test_discovery_carries_explicit_global_and_port_states(profile, version, interval, hold):
    directive = "cdp advertise-v2" if version == 2 else "no cdp advertise-v2"
    model = parse(
        "ios",
        f"cdp run\n{directive}\ncdp timer {interval}\ncdp holdtime {hold}\n"
        "interface Ethernet1/1\n no cdp enable\ninterface Ethernet1/2\n cdp enable\n",
    )
    system = model[ROOT]["system"]["config"]
    assert system == {
        "cdp-enabled": True,
        "cdp-version": version,
        "cdp-timer": interval,
        "cdp-holdtime": hold,
    }
    ports = model[ROOT]["interfaces"]["interface"]
    assert [p["config"]["cdp-enabled"] for p in ports] == [False, True]
    result = translate(profile, model)
    if profile == "nxos":
        assert result.startswith(f"cdp enable\ncdp advertise v{version}\n")
    else:
        assert result.startswith(f"cdp run\n{directive}\n")
    assert parse(profile, result) == model
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


@pytest.mark.parametrize("profile", ["iosxr", "sonic", "vyos", "eos"])
def test_no_implicit_equivalence_to_lldp(profile):
    model = parse("ios", "no cdp run\ninterface Ethernet1\n cdp enable")
    with pytest.raises(ConfigError):
        translate(profile, model)


def test_managed_qualification_keeps_scopes_independent():
    text = "cdp run\ninterface GigabitEthernet2\n no cdp enable\nexit\n"
    assert render_cli_addon(parse_cli_addon(text)) == text
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "cdp timer 60")


@pytest.mark.parametrize("profile", CAMPUS)
@pytest.mark.parametrize(
    "source",
    [
        "cdp timer 4",
        "cdp timer 255",
        "cdp holdtime 9",
        "cdp holdtime 256",
        "cdp advertise v3",
        "spanning-tree vlan 12 priority 1",
        "spanning-tree vlan 12 priority 65535",
        "spanning-tree vlan 10-11 priority 4096\nspanning-tree vlan 11 priority 8192",
        "spanning-tree vlan 12-11 priority 0",
        "spanning-tree vlan 4095 priority 0",
        "spanning-tree mode mst\nspanning-tree vlan 12 priority 8192",
    ],
)
def test_invalid_cdp_or_stp_input_never_partially_translates(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


@pytest.mark.parametrize("profile", CAMPUS)
def test_per_vlan_bridge_priority_edit(profile):
    source = parse(profile, "spanning-tree mode rapid-pvst\nspanning-tree vlan 10-12,22 priority 0")
    patch = parse(profile, "spanning-tree vlan 11 priority 61440")
    model = merge(patch, source)
    assert model[ROOT]["system"]["config"]["vlan-priority"] == [
        {"vlan-id": n, "priority": 61440 if n == 11 else 0} for n in [10, 11, 12, 22]
    ]
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        merge(parse(profile, "spanning-tree mode mst"), model)
