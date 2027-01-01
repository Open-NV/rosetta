import json

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


def sonic(fields):
    return json.dumps({"LLDP": {"GLOBAL": fields}})


def test_sonic_lldp_global_identity_fields_roundtrip_exactly():
    config = {
        "system_name": "edge 01",
        "system_description": "Aggregation switch, rack #2 (west)",
        "supp_mgmt_address_tlv": False,
        "supp_system_capabilities_tlv": True,
    }
    model = parse("sonic", sonic(config))
    system = model[ROOT]["system"]["config"]
    assert system["lldp-system-name"] == config["system_name"]
    assert system["lldp-system-description"] == config["system_description"]
    assert system["lldp-suppress-mgmt-address-tlv"] is False
    assert system["lldp-suppress-system-capabilities-tlv"] is True
    assert json.loads(translate("sonic", model)) == {"LLDP": {"GLOBAL": config}}


def test_omitted_suppression_fields_remain_omitted():
    model = parse("sonic", sonic({"supp_mgmt_address_tlv": False}))
    system = model[ROOT]["system"]["config"]
    assert system["lldp-suppress-mgmt-address-tlv"] is False
    assert "lldp-suppress-system-capabilities-tlv" not in system
    assert json.loads(translate("sonic", model)) == {
        "LLDP": {"GLOBAL": {"supp_mgmt_address_tlv": False}}
    }


@pytest.mark.parametrize("value", ["bad\nvalue", "bad\rvalue", "bad\x00value", "bad\x7fvalue"])
def test_lldp_identity_rejects_control_characters(value):
    with pytest.raises(ConfigError):
        parse("sonic", sonic({"system_description": value}))


def test_lldp_identity_fields_reject_other_platform_translation():
    model = parse("sonic", sonic({"system_name": "edge-01"}))
    with pytest.raises(ConfigError):
        translate("eos", model)
