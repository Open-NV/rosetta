"""Native BFD and IS-IS must survive whole-device translation in their own scopes."""

import csv
import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    merge,
    parse,
    parse_xr_session,
    translate,
    validate,
)
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
with (BASE / "inventory/research-map.psv").open() as stream:
    IDS = {r[0] for r in csv.reader(stream, delimiter="|") if r[1] == "BFD"}
CASES = [
    (p, case)
    for p in PLATFORMS
    if p != "sonic"
    for case in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
    if case["id"] in IDS
]


@pytest.mark.parametrize("profile,case", CASES, ids=[c["id"] for _, c in CASES])
def test_bfd_documentation_vectors(profile, case):
    text = case["native"]
    if case["id"] == "iosxr-bfd-interface":
        assert profile == "iosxr" and text.rstrip().endswith("commit")
        with pytest.raises(ConfigError):
            parse(profile, text)
        data = parse_xr_session(text).candidate
    else:
        data = parse(profile, text)
    assert data == merge(data, data)
    rendered = translate(profile, data)
    assert "commit" not in rendered
    assert parse(profile, rendered) == data
    routing = data[ROOT]["routing"]
    if case["id"] == "eos-bfd-static-tracked-two-links":
        # Route clients can request BFD without a manual neighbor or timers.
        assert profile == "eos" and "bfd" not in routing
        assert len(routing["static-route"]) == 2
        assert all(
            path["profile"] == profile and path["track-bfd"] is True
            for path in routing["static-route"]
        )
        assert "bfd static neighbor" not in rendered and rendered.count(" track bfd") == 2
    else:
        assert routing["bfd"]["setting"] and all(
            setting["profile"] == profile for setting in routing["bfd"]["setting"]
        )
    if profile == "vyos":
        require_valid(rendered)
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, data)


@pytest.mark.parametrize(
    "os,word,low,high",
    [("ios", "min_rx", 3, 999), ("nxos", "min_rx", 1, 999), ("eos", "min-rx", 3, 60000)],
)
def test_asymmetric_timer_limits(os, word, low, high):
    def config(tx, rx, mult):
        return f"interface Ethernet1/2\n bfd interval {tx} {word} {rx} multiplier {mult}\n"

    for values in ((50, high, low), (high, 50, 50)):
        data = parse(os, config(*values))
        assert parse(os, translate(os, data)) == data
    for values in (
        (49, 50, low),
        (50, 49, low),
        (high + 1, 50, low),
        (50, high + 1, low),
        (50, 50, low - 1),
        (50, 50, 51),
    ):
        with pytest.raises(ConfigError):
            parse(os, config(*values))


def test_eos_shared_interface_has_one_header():
    data = parse(
        "eos",
        """router isis EAST
 net 49.0001.0000.0000.0001.00
 address-family ipv4 unicast
interface ethernet 3
 no switchport
 ip address 192.0.2.1/30
 bfd interval 250 min-rx 320 multiplier 4
 isis enable EAST
 isis metric 50
""",
    )
    rendered = translate("eos", data)
    assert rendered.count("interface Ethernet3\n") == 1
    assert parse("eos", rendered) == data
    assert rendered.index("no switchport") < rendered.index("bfd interval")
    del data[ROOT]["interfaces"]
    with pytest.raises(ConfigError):
        validate(data)


def test_ospf_binding_has_one_process_and_requires_it():
    data = parse("iosxe", "router ospf 120\n router-id 192.0.2.4\n bfd all-interfaces")
    assert translate("iosxe", data).count("router ospf 120") == 1
    del data[ROOT]["routing"]["ospfv2-process"]
    with pytest.raises(ConfigError):
        validate(data)


def test_xr_enable_only_and_mode_with_both_families():
    data = parse(
        "iosxr",
        "interface Bundle-Ether20\n bfd address-family ipv6 fast-detect\n bfd mode ietf\n bfd address-family ipv4 fast-detect",
    )
    assert parse("iosxr", translate("iosxr", data)) == data
    data[ROOT]["routing"]["bfd"]["setting"][0]["ipv6-fast-detect"] = False
    with pytest.raises(ConfigError):
        validate(data)


def test_yang_bfd_empty_and_cross_profile_overlay_fail():
    with pytest.raises(ConfigError):
        validate({ROOT: {"routing": {"bfd": {"setting": []}}}})
    nxos = parse("nxos", "interface Ethernet1/2\n bfd interval 300 min_rx 350 multiplier 4")
    ios = parse("ios", "interface Ethernet1/2\n bfd interval 300 min_rx 350 multiplier 4")
    with pytest.raises(ConfigError):
        merge(ios, nxos)


def test_vyos_both_families_profile_controls_and_references():
    commands = """set protocols bfd peer 192.0.2.2 multihop
set protocols bfd peer 192.0.2.2 minimum-ttl 250
set protocols bfd peer 192.0.2.2 source address 192.0.2.1
set protocols bfd peer 192.0.2.2 profile DC
set protocols bfd peer 2001:db8::2 source address 2001:db8::1
set protocols bfd peer 2001:db8::2 source interface eth0
set protocols bfd peer 2001:db8::2 passive
set protocols bfd peer 2001:db8::2 shutdown
set protocols bfd peer 2001:db8::2 vrf BLUE
set protocols bfd peer 192.0.2.3 echo-mode
set protocols bfd peer 192.0.2.3 interval echo-interval 150
"""
    data = parse("vyos", commands)
    assert {r.code for r in check_references(data)} == {
        "bfd-profile",
        "bfd-source-interface",
        "bfd-vrf",
    }
    data = parse(
        "vyos",
        commands
        + "set protocols bfd profile DC interval receive 200\nset interfaces ethernet eth0 address 2001:db8::1/64",
    )
    assert check_references(data, implicit_vrfs=("BLUE",)) == ()
    rendered = translate("vyos", data)
    require_valid(rendered)
    assert parse("vyos", rendered) == data


@pytest.mark.parametrize(
    "suffix",
    [
        "interval multiplier 1",
        "interval multiplier 256",
        "interval transmit 9",
        "interval receive 60001",
        "source address 2001:db8::1",
        "minimum-ttl 200",
        "multihop",
        "interval echo-interval 60001",
        "multihop\nset protocols bfd peer 192.0.2.2 source address 192.0.2.1\nset protocols bfd peer 192.0.2.2 echo-mode",
    ],
)
def test_invalid_vyos_peers(suffix):
    with pytest.raises(ConfigError):
        parse("vyos", "set protocols bfd peer 192.0.2.2 " + suffix)


def test_xr_metric_must_not_leak_across_address_families():
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            """router isis CORE
 net 49.0001.0000.0000.0004.00
 address-family ipv4 unicast
 address-family ipv6 unicast
 interface Bundle-Ether10
  address-family ipv4 unicast
   metric 20
  address-family ipv6 unicast
""",
        )


def test_ambiguous_isis_activation_does_not_bind_first_process():
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            """router isis EAST
 net 49.0001.0000.0000.0001.00
router isis WEST
 net 49.0001.0000.0000.0002.00
interface Ethernet1/1
 ip router isis EAST
 ip router isis WEST
 isis metric 25
""",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_cisco_level_two_only_circuit_survives(profile):
    native = """router isis CORE
 net 49.0001.0000.0000.0001.00
 metric-style wide
interface GigabitEthernet1
 ip router isis CORE
 isis circuit-type level-2-only
"""
    result = translate(profile, parse(profile, native))
    assert " isis circuit-type level-2-only\n" in result
    assert result.count("interface GigabitEthernet1\n") == 1


def test_vyos_process_level_and_interface_circuit_have_distinct_spellings():
    base = "set protocols isis net 49.0001.0000.0000.0002.00\n"
    commands = (
        base
        + "set protocols isis level level-2\nset protocols isis interface eth0 circuit-type level-2-only\n"
    )
    rendered = translate("vyos", parse("vyos", commands))
    require_valid(rendered)
    assert rendered == commands
    for arg in ("is-type level-2", "level level-2-only", "interface eth0 circuit-type level-2"):
        with pytest.raises(ConfigError):
            parse("vyos", base + "set protocols isis " + arg)
