"""Explicit EOS STP mode, priorities, port controls and interface aliases."""

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set, initial_config_conflict
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate


def test_mst_instance_zero_and_other_instances_are_distinct():
    config = """spanning-tree mode mstp
spanning-tree mst 0 priority 0
spanning-tree mst 17 priority 4096
spanning-tree mst 4094 priority 61440
"""
    c = parse("eos", config)
    stp = c[ROOT]["system"]["config"]["eos-spanning-tree"]
    assert stp == {
        "mode": "mstp",
        "mst-priority": [
            {"instance": 0, "priority": 0},
            {"instance": 17, "priority": 4096},
            {"instance": 4094, "priority": 61440},
        ],
    }
    assert parse("eos", translate("eos", c)) == c
    assert check_device("eos", config).candidate.issues == (
        "eos-spanning-tree-topology-review-required",
    )
    with pytest.raises(ConfigError):
        merge(parse("eos", "spanning-tree mode none\n"), c)


@pytest.mark.parametrize("mode", ["rstp", "mstp", "rapid-pvst", "none"])
def test_mode_roundtrip(mode):
    s = f"spanning-tree mode {mode}\n"
    assert translate("eos", parse("eos", s)) == s


@pytest.mark.parametrize("option", ["", " edge", " network", " normal", " auto"])
@pytest.mark.parametrize("action", ["enable", "disable"])
def test_explicit_portfast_controls(option, action):
    s = f"interface ethernet 3\n spanning-tree portfast{option}\n spanning-tree bpduguard {action}\n"
    c = parse("eos", s)
    cfg = c[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["name"] == "Ethernet3"
    assert cfg["eos-portfast"] == (option.strip() or "enabled")
    assert cfg["eos-bpdu-guard"] == (action == "enable")
    assert parse("eos", translate("eos", c)) == c
    assert check_device("eos", s).candidate.issues == ("eos-spanning-tree-port-review-required",)


@pytest.mark.parametrize(
    "s",
    [
        "spanning-tree mode mstp",
        "spanning-tree mst 0 priority 0",
        "interface Ethernet1\n spanning-tree portfast",
        "interface Ethernet1\n spanning-tree bpduguard disable",
    ],
)
@pytest.mark.parametrize(
    "target", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "sonic", "vyos"]
)
def test_other_profiles_never_discard_or_reinterpret_eos_controls(target, s):
    with pytest.raises(ConfigError):
        translate(target, parse("eos", s + "\n"))


@pytest.mark.parametrize(
    "s",
    [
        "spanning-tree mst 4095 priority 4096",
        "spanning-tree mst 4 priority 4097",
        "spanning-tree mst 4 priority 65536",
        "spanning-tree mst 4 priority 4096\nspanning-tree mst 4 priority 4096",
        "spanning-tree mode rstp\nspanning-tree mst 1 priority 4096",
        "interface Ethernet1\n spanning-tree portfast edge\n spanning-tree portfast normal",
        "interface Ethernet1\n spanning-tree bpduguard enable\n spanning-tree bpduguard disable",
        "interface Ethernet1\n no switchport\n spanning-tree bpduguard enable",
        "interface Ethernet1.410\n encapsulation dot1q vlan 410\n spanning-tree portfast",
        "interface loopback 10 extra",
        "interface port-channel 1-2",
    ],
)
def test_bad_combinations_and_unsupported_ranges_are_rejected(s):
    with pytest.raises(ConfigError):
        parse("eos", s + "\n")


def test_campaign_targets_are_fixed_scoped_and_representable():
    _, plans, markers = get_case_set("eos-stp-v1")
    assert len(plans) == 6
    assert not initial_config_conflict("hostname LAB\n", markers)
    assert initial_config_conflict("interface Port-Channel20\n", markers)
    for plan in plans:
        expected = plan["expected"]
        source = "\n".join(expected) + "\n"
        assert filter_readback(source, expected) == (expected, [])
        c = parse("eos", source)
        assert parse("eos", translate("eos", c)) == c
        if expected[0].startswith("interface "):
            assert filter_readback(
                source.replace(expected[0], "interface Ethernet22"), expected
            ) == ([], expected)
    for original, canonical in [
        ("loopback 10", "Loopback10"),
        ("Port-channel 20", "Port-Channel20"),
    ]:
        assert parse("eos", f"interface {original}\n") == parse("eos", f"interface {canonical}\n")


def test_isolated_guest_retained_selected_settings_at_each_step():
    import json
    from pathlib import Path

    from lab.eos.campaign.validate_report import validate_report

    trial = Path(__file__).parents[2] / "fixtures/captures/eos/stp/trial-1.json"
    report = json.loads(trial.read_text())
    _, plans, _ = get_case_set("eos-stp-v1")
    assert report["case_set_id"] == "eos-stp-v1" and report["network_mode"] == "none"
    assert not report["raw_cli_output_retained"]
    assert report["overall_status"] == "passed"
    assert validate_report(trial) == [(p["id"], "passed", [], [], "roundtrip") for p in plans]
    # Each plan was read separately. Merging successive RSTP and MST states would be invalid.
    for plan, result in zip(plans, report["cases"], strict=True):
        observed = parse("eos", "\n".join(result["readback"]) + "\n")
        expected = parse("eos", "\n".join(plan["expected"]) + "\n")
        assert observed == expected == parse("eos", translate("eos", observed))
