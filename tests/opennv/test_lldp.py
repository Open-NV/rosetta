"""Directional LLDP settings, real database values and profile limits."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.vyos_paths import require_valid

FIX = Path(__file__).parents[2] / "fixtures"


@pytest.mark.parametrize(
    "p, raw",
    [
        ("ios", "lldp timer 4"),
        ("iosxe", "lldp timer 65535"),
        ("ios", "lldp reinit 1"),
        ("iosxe", "lldp reinit 6"),
        ("iosxr", "lldp\n reinit 6"),
        ("iosxr", "lldp\n timer 65535"),
        ("iosxr", "interface TenGigE0/0/0/0\n lldp"),
        ("iosxr", "interface TenGigE0/0/0/0.1\n lldp\n  transmit disable"),
        ("iosxr", "interface TenGigE0/0/0/0\n lldp\n  receive enable"),
        ("iosxr", "lldp\n holdtime 0\n holdtime 20"),
        ("nxos", "feature lldp\nno feature lldp"),
        ("nxos", "lldp timer 255"),
        ("nxos", "lldp holdtime 256"),
        ("nxos", "lldp reinit 11"),
        ("nxos", "lldp holdtime 9"),
        ("nxos", "lldp run"),
        ("eos", "lldp holdtime 37"),
        ("eos", "lldp timer 32769"),
        ("eos", "lldp timer reinitialization 21"),
        ("eos", "lldp hold-time 9"),
        ("eos", "no lldp tlv transmit chassis-id"),
        ("eos", "lldp tlv transmit port-vlan\nno lldp tlv transmit port-vlan"),
        ("iosxe_sdwan", "lldp timer 15"),
        ("sonic", '{"LLDP":{"GLOBAL":{"mode":"BOTH"}}}'),
        ("sonic", '{"LLDP_PORT":{"Ethernet0":{"mode":"rx"}}}'),
        ("sonic", '{"LLDP_PORT":{"Ethernet0":{}}}'),
        ("sonic", '{"LLDP":{"GLOBAL":{"hello_time":"255"}}}'),
        ("vyos", "set service lldp interface eth0 mode tx-rx"),
        ("vyos", "set service lldp interface eth0\nset service lldp interface eth0 mode rx"),
    ],
)
def test_reject_invalid_commands(p, raw):
    with pytest.raises(ConfigError):
        parse(p, raw + "\n")


@pytest.mark.parametrize(
    "p,raw",
    [
        ("ios", "lldp timer 65534\nlldp holdtime 0\nlldp reinit 2\n"),
        ("iosxe", "lldp timer 5\nlldp holdtime 65535\nlldp reinit 5\n"),
        ("iosxr", "lldp\n timer 5\n holdtime 0\n reinit 5\n!\n"),
        ("nxos", "lldp timer 254\nlldp holdtime 255\nlldp reinit 10\n"),
        ("eos", "lldp timer 32768\nlldp hold-time 65535\nlldp timer reinitialization 20\n"),
    ],
)
def test_native_boundaries_are_explicit(p, raw):
    assert translate(p, parse(p, raw)) == raw


def test_nexus_disable_is_preserved():
    assert translate("nxos", parse("iosxe", "no lldp run\n")) == "no feature lldp\n"


@pytest.mark.parametrize("mode", ["rx", "tx", "rx-tx", "disable"])
def test_vyos_named_mode_is_not_the_global_service(mode):
    raw = f"set service lldp interface eth0 mode {mode}\n"
    require_valid(raw)
    candidate = parse("vyos", raw)
    assert translate("vyos", candidate) == raw
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform="vyos")


def test_sonic_observed_modes_do_not_disappear():
    directory = FIX / "captures/sonic/campaigns/sonic-lldp-10"
    rows = json.loads((directory / "manifest.json").read_bytes())["cases"]
    assert len(rows) == 10
    for row in rows:
        case = json.loads((directory / (row["case_id"] + ".json")).read_bytes())
        assert row["status"] == case["status"] == "passed"
        native = case["sanitized_readback_config"]
        assert native == case["expected_config"]
        candidate = parse("sonic", json.dumps(native))
        assert candidate == parse("sonic", translate("sonic", candidate))
        system = candidate[ROOT]["system"]["config"]
        if (
            "lldp-mode" in system
            or "lldp-multiplier" in system
            or any("mode" in x for x in system.get("lldp-port", []))
        ):
            with pytest.raises(ConfigError):
                to_openconfig(candidate, platform="sonic")
        else:
            oc = to_openconfig(candidate, platform="sonic")
            assert from_openconfig(oc, platform="sonic") == candidate
