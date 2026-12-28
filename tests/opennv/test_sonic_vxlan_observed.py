"""Observed CONFIG_DB VXLAN rows are checked against the pinned YANG shape."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/sonic"


@pytest.mark.parametrize("capture_name", ["sonic-vxlan-tunnel", "sonic-vxlan-evpn-vlan"])
@pytest.mark.parametrize("config_key", ["expected_config", "sanitized_readback_config"])
def test_observed_vxlan_map_omission_is_only_unverified_shape(capture_name, config_key):
    capture = json.loads((CAPTURES / f"{capture_name}.json").read_text())
    observed = capture[config_key]

    result = check_device("sonic", json.dumps(observed))

    assert result.passed_offline_checks is False
    assert result.candidate.issues == ("invalid-or-unsupported-configuration",)
    with pytest.raises(ConfigError, match="Invalid SONiC VLAN/VNI map value"):
        parse("sonic", json.dumps(observed))

    # Supplying the schema-required VLAN leaf and referenced VLAN row makes the
    # same VXLAN data a valid candidate. The capture omission is the blocker.
    repaired = json.loads(json.dumps(observed))
    map_row = repaired["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"]
    map_row["vlan"] = "Vlan120"
    repaired["VLAN"] = {"Vlan120": {"vlanid": "120"}}
    checked = check_device("sonic", json.dumps(repaired))
    assert checked.passed_offline_checks is True
