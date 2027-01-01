"""Replay the bounded cEOS Private VLAN forwarding observation."""

import hashlib
import json
from pathlib import Path

from lab.eos.pvlan_forwarding.probe import PLAN, passed, selected_config

CAPTURE = Path(__file__).parents[2] / "fixtures/captures/eos/pvlan/forwarding-1.json"
INCONCLUSIVE = Path(__file__).parents[2] / "fixtures/captures/eos/pvlan/forwarding-0.json"
RESTORED = Path(__file__).parents[2] / "fixtures/captures/eos/pvlan/forwarding-2.json"


def test_private_vlan_forwarding_capture_is_valid_and_sanitized():
    data = json.loads(CAPTURE.read_text())
    assert data["platform"] == "Arista cEOS 4.35.8M"
    assert data["raw_cli_output_retained"] is False
    assert data["measurement_valid"] is True
    assert data["complete"] is False
    assert set(data["forwarding"]) == {
        "isolated_a_to_b",
        "isolated_b_to_a",
        "isolated_a_to_primary",
        "primary_to_isolated_a",
    }
    assert data["forwarding"] == {
        "isolated_a_to_b": 0,
        "isolated_b_to_a": 0,
        "isolated_a_to_primary": 8,
        "primary_to_isolated_a": 8,
    }
    assert data["positive_control_before_passed"] is True
    assert data["positive_control_after_restore"] == {}
    assert data["restoration"]["container_removed_by_launcher"] is True
    assert data["restoration"]["error_type"] == "StepError"


def test_earlier_private_vlan_trial_is_kept_as_inconclusive():
    data = json.loads(INCONCLUSIVE.read_text())
    assert data["trial_status"] == "inconclusive-positive-controls-failed"
    assert data["complete"] is False
    assert data["positive_control_before_passed"] is False


def test_restored_private_vlan_trial_has_stanza_scoped_readback_and_controls():
    data = json.loads(RESTORED.read_text())
    assert data["platform"] == "Arista cEOS 4.35.8M"
    assert data["complete"] is True
    assert data["measurement_valid"] is True
    assert (
        data["worker_sha256"]
        == hashlib.sha256(
            (Path(__file__).parents[2] / "lab/eos/pvlan_forwarding/frames.py").read_bytes()
        ).hexdigest()
    )
    assert data["plan_sha256"] == hashlib.sha256(json.dumps(PLAN).encode()).hexdigest()
    assert data["readback_missing_by_context"] == {}
    assert data["readback_by_context"]["interface Ethernet2"] == ["switchport access vlan 320"]
    assert data["readback_by_context"]["interface Ethernet3"] == ["switchport access vlan 320"]
    assert data["positive_control_before_passed"] is True
    assert data["positive_control_before"] == {
        "isolated_a_to_b": 8,
        "isolated_b_to_a": 8,
        "isolated_a_to_primary": 8,
        "primary_to_isolated_a": 8,
    }
    assert data["forwarding"] == {
        "isolated_a_to_b": 0,
        "isolated_b_to_a": 0,
        "isolated_a_to_primary": 8,
        "primary_to_isolated_a": 8,
    }
    assert data["positive_control_after_restore_passed"] is True
    assert data["positive_control_after_restore"] == data["positive_control_before"]
    assert data["restoration"]["pvlan_lines_absent"] is True
    assert data["restoration"]["baseline_empty"] is True
    assert data["restoration"]["container_removed_by_launcher"] is True


def test_result_requires_both_isolation_and_a_working_primary_path():
    for record in (INCONCLUSIVE, CAPTURE):
        assert not passed(json.loads(record.read_text()))
    trial = json.loads(RESTORED.read_text())
    assert passed(trial)
    for key, value in trial["forwarding"].items():
        changed = {**trial["forwarding"], key: 8 - value}
        assert not passed({**trial, "forwarding": changed})


def test_matching_access_lines_must_belong_to_the_right_port():
    observed = selected_config(
        "interface Ethernet2\n switchport access vlan 320\n"
        "interface Ethernet3\n switchport access vlan 310\n"
        "interface Ethernet5\n switchport access vlan 320\n"
    )
    assert observed["interface Ethernet2"] == ["switchport access vlan 320"]
    assert not observed["interface Ethernet3"]
    assert "interface Ethernet5" not in observed
