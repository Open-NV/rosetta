from __future__ import annotations

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT

NATIVE = """\
dcbx application iscsi priority 4
dcbx application ether 1536 priority 3
dcbx application tcp-sctp 65535 priority 2
dcbx application udp 3260 priority 1
dcbx application tcp-sctp-udp 443 priority 0
dcbx ets qos map cos 0 traffic-class 0
dcbx ets qos map cos 7 traffic-class 7
dcbx ets traffic-class 0 bandwidth 0
dcbx ets traffic-class 7 bandwidth 100
interface Ethernet1
   dcbx mode ieee
interface Ethernet2
   dcbx mode cee
interface Ethernet3
   dcbx mode none
"""


def test_eos_dcbx_native_configuration_round_trips():
    model = parse("eos", NATIVE)
    assert "eos-dcbx" in model[ROOT]
    rendered = translate("eos", model)
    assert parse("eos", rendered) == model


@pytest.mark.parametrize(
    "text",
    [
        "dcbx application iscsi priority 8\n",
        "dcbx application ether 1535 priority 3\n",
        "dcbx application ether 65536 priority 3\n",
        "dcbx application tcp-sctp 0 priority 3\n",
        "dcbx application udp 65536 priority 3\n",
        "dcbx application tcp-sctp-udp 3260 priority 8\n",
        "dcbx application unsupported priority 3\n",
        "dcbx ets qos map cos 8 traffic-class 0\n",
        "dcbx ets qos map cos 0 traffic-class 8\n",
        "dcbx ets traffic-class 8 bandwidth 20\n",
        "dcbx ets traffic-class 0 bandwidth 101\n",
        "dcbx application ether priority 3\n",
        "dcbx ets qos map cos 0 traffic-class\n",
        "dcbx ets traffic-class zero bandwidth 10\n",
        "interface Ethernet1\n   dcbx mode invalid\n",
        "interface Ethernet1\n   dcbx mode ieee\n   dcbx mode cee\n",
        "interface Port-Channel1\n   dcbx mode ieee\n",
        "interface Management1\n   dcbx mode ieee\n",
        "interface Ethernet1\n   dcbx mode ieee\ninterface Ethernet1\n   dcbx mode cee\n",
        # A shorthand range and an explicit child that overlap are ambiguous.
        "interface Ethernet1-3\n   dcbx mode ieee\ninterface Ethernet2\n   dcbx mode cee\n",
    ],
)
def test_invalid_incomplete_malformed_or_ambiguous_native_config_fails(text):
    with pytest.raises(ConfigError):
        parse("eos", text)


def test_eos_dcbx_model_is_rejected_by_other_platform_translator():
    model = parse("eos", NATIVE)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "text",
    [
        "dcbx application iscsi priority 1\ndcbx application iscsi priority 1",
        "dcbx application udp 4791 priority 3\ndcbx application udp 4791 priority 4",
        "dcbx application iscsi priority 4\ndcbx application tcp-sctp 3260 priority 4",
        "dcbx application tcp-sctp 860 priority 4\ndcbx application iscsi priority 0",
        "dcbx application ether 01536 priority 4",
        "dcbx ets qos map cos 2 traffic-class 1\ndcbx ets qos map cos 2 traffic-class 2",
        "dcbx ets traffic-class 1 bandwidth 20\ndcbx ets traffic-class 1 bandwidth 25",
        "interface Ethernet1.20\n dcbx mode ieee",
        "interface Ethernet1\n dcbx application iscsi priority 3",
        "interface Ethernet1\n dcbx ets traffic-class 7 bandwidth 25",
        "no dcbx application",
        "default dcbx application tcp-sctp 3260 priority",
        "dcbx mode ieee",
        "interface Ethernet1\n no dcbx mode",
    ],
)
def test_unsupported_config_edits_and_conflicting_entries_are_rejected(text):
    with pytest.raises(ConfigError):
        parse("eos", text + "\n")


@pytest.mark.parametrize(
    "setting",
    [
        {"iscsi-priority": True},
        {"iscsi-priority": 8},
        {"dcbx-application": [{"selector": "udp", "protocol-id": True, "priority": 0}]},
        {"dcbx-application": [{"selector": "ether", "protocol-id": 1535, "priority": 2}]},
        {"dcbx-application": [{"selector": "udp", "protocol-id": 1, "priority": 7, "extra": 1}]},
        {"dcbx-application": []},
        {"ets-map": [{"cos": False, "traffic-class": 0}]},
        {"ets-bandwidth": [{"traffic-class": 2, "percent": 101}]},
        {"interface": [{"name": "Ethernet1\nshutdown", "mode": "ieee"}]},
        {"interface": [{"name": "Ethernet1", "mode": "both"}]},
        {"profile": "ios"},
        {},
    ],
)
def test_invalid_model_never_renders(setting):
    with pytest.raises(ConfigError):
        translate("eos", {ROOT: {"eos-dcbx": {"profile": "eos", **setting}}})


def test_render_merges_shared_ethernet_settings_and_reproduces_cli_examples():
    import json
    from pathlib import Path

    base = Path(__file__).resolve().parents[2]
    cfg = (base / "examples/eos-iscsi.cfg").read_text()
    data = json.loads((base / "examples/eos-iscsi.json").read_text())
    assert parse("eos", cfg) == data
    assert parse("eos", translate("eos", data)) == data
    for example in json.loads((base / "fixtures/hardware/eos.json").read_text()):
        if not example["id"].startswith("eos-storage-"):
            continue
        model = parse("eos", example["native"])
        rendered = translate("eos", model)
        assert rendered.count("interface Ethernet1\n") == 1
        assert " dcbx mode ieee\n" in rendered and " priority-flow-control on\n" in rendered
        assert parse("eos", rendered) == model


def test_compare_shorthand_to_two_priorities_without_erasing_original_syntax():
    from opennv_rosetta.device_check import check_device

    short = "dcbx application iscsi priority 0\n"
    ports = "dcbx application tcp-sctp 3260 priority 0\ndcbx application tcp-sctp 860 priority 0\n"
    result = check_device("eos", short, readback=ports)
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    assert translate("eos", parse("eos", short)) == short
    assert translate("eos", parse("eos", ports)) == ports
    for wrong in [
        ports.splitlines()[0] + "\n",
        ports.replace("860 priority 0", "860 priority 1"),
        ports.replace("tcp-sctp", "tcp-sctp-udp"),
    ]:
        assert check_device("eos", short, readback=wrong).comparison == "different"


def test_check_disabled_lldp_only_on_participating_interfaces_and_ets_total():
    from opennv_rosetta.device_check import check_device

    cfg = (
        "no lldp run\ndcbx ets traffic-class 1 bandwidth 70\n"
        "dcbx ets traffic-class 7 bandwidth 40\ninterface Ethernet1\n no lldp receive\n dcbx mode ieee\n"
    )
    issues = check_device("eos", cfg).candidate.issues
    assert "dcbx-lldp-globally-disabled" in issues
    assert "dcbx-lldp-direction-disabled" in issues
    assert "dcbx-ets-bandwidth-over-100-percent" in issues
    disabled = cfg.replace("mode ieee", "mode none").replace("bandwidth 40", "bandwidth 30")
    assert check_device("eos", disabled).candidate.issues == (
        "dcbx-lldp-peer-and-queue-review-required",
    )
