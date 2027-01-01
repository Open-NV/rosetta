"""SONiC port MAC learning mode has a bounded CONFIG_DB enum."""

import json

import pytest

from opennv_rosetta import ROOT as MODEL_ROOT
from opennv_rosetta import ConfigError, parse, translate, validate

LEARN_MODES = ("drop", "disable", "hardware", "cpu_trap", "cpu_log", "notification")


@pytest.mark.parametrize("mode", LEARN_MODES)
def test_sonic_port_learn_mode_is_typed_and_round_trips(mode):
    native = {"PORT": {"Ethernet8": {"learn_mode": mode}}}

    model = parse("sonic", json.dumps(native))
    interface = model[MODEL_ROOT]["interfaces"]["interface"][0]
    assert interface["config"]["sonic-learn-mode"] == mode
    validate(model)
    assert json.loads(translate("sonic", model)) == native


@pytest.mark.parametrize("bad", [None, True, 1, "disabled", "software", "hardware-learning", ""])
def test_bad_sonic_port_learn_modes_are_rejected(bad):
    native = {"PORT": {"Ethernet8": {"learn_mode": bad}}}

    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_sonic_vlan_member_does_not_accept_port_learn_mode():
    native = {"VLAN_MEMBER": {"Vlan10|Ethernet8": {"learn_mode": "disable"}}}

    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_sonic_port_learn_mode_cannot_be_translated_to_another_platform():
    model = parse("sonic", '{"PORT":{"Ethernet8":{"learn_mode":"disable"}}}')

    with pytest.raises(ConfigError, match="SONiC port learn mode"):
        translate("ios", model)


def test_sonic_port_learn_mode_is_limited_to_physical_ports_in_typed_models():
    model = parse("sonic", '{"PORT":{"Ethernet8":{"learn_mode":"disable"}}}')
    model[MODEL_ROOT]["interfaces"]["interface"][0]["name"] = "PortChannel8"

    with pytest.raises(ConfigError):
        validate(model)
