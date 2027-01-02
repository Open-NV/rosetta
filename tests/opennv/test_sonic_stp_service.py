"""Keep database storage, startup and STP operational state independently checkable."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.stp import probe
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

CAPTURE = Path(__file__).parents[2] / "fixtures/captures/sonic/stp-service/observation.json"


def test_sonic_vs_stp_service_before_and_after_the_seven_table_example():
    row = json.loads(CAPTURE.read_text())
    payload = probe.SAMPLE.read_bytes()
    assert row["schema"] == "opennv-rosetta-sonic-stp-service/v1"
    assert row["image"] == probe.IMAGE
    assert row["network"] == "none" and row["removed"] is True and row["privileged"] is False
    assert row["input_sha256"] == probe.DIGEST == hashlib.sha256(payload).hexdigest()
    tables = json.loads(payload)
    assert row["fields_match"] == {
        table: {key: dict.fromkeys(fields, True) for key, fields in rows.items()}
        for table, rows in tables.items()
    }
    assert sum(len(fields) for rows in tables.values() for fields in rows.values()) == 18
    for name, count in (("before", 0), ("after", 4)):
        state = row[name]
        assert state["processes"] == []
        assert state["executables"] == ["stpmgrd"]
        assert state["supervisor"] == {
            "lldpd": "RUNNING",
            "redis-server": "RUNNING",
            "start.sh": "EXITED",
            "orchagent": "EXITED",
        }
        assert state["stp_key_counts"] == {"APPL_DB": 0, "CONFIG_DB": count, "STATE_DB": 0}
    model = parse("sonic", payload.decode())
    assert not check_references(model)
    assert json.loads(translate("sonic", model)) == tables
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="sonic")


@pytest.mark.parametrize(
    "parent,expected",
    [
        ("VLAN", "sonic-stp-vlan"),
        ("VLAN_MEMBER", "sonic-stp-vlan-port-membership"),
        ("STP_PORT", "sonic-stp-vlan-port-interface"),
        ("STP_VLAN", "sonic-stp-vlan-port-instance"),
        ("PORT", "sonic-stp-port"),
    ],
)
def test_partial_configs_identify_each_missing_declaration(parent, expected):
    native = json.loads(probe.SAMPLE.read_text())
    native.pop(parent)
    candidate = parse("sonic", json.dumps(native))
    assert expected in {issue.code for issue in check_references(candidate)}


def test_cost_needs_matching_port_and_vlan_not_just_a_member_somewhere():
    native = json.loads(probe.SAMPLE.read_text())
    native["VLAN_MEMBER"] = {"Vlan53|Ethernet4": {"tagging_mode": "untagged"}}
    candidate = parse("sonic", json.dumps(native))
    assert "sonic-stp-vlan-port-membership" in {i.code for i in check_references(candidate)}


@pytest.mark.parametrize("parent,key", [("STP_PORT", "Ethernet0"), ("STP_VLAN", "Vlan53")])
def test_cost_below_disabled_parent_is_preserved_with_a_warning(parent, key):
    native = json.loads(probe.SAMPLE.read_text())
    native[parent][key]["enabled"] = "false"
    text = json.dumps(native)
    review = check_device("sonic", text)
    assert "sonic-stp-vlan-port-disabled-parent-review-required" in review.candidate.issues
    assert json.loads(translate("sonic", parse("sonic", text))) == native
