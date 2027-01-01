"""Catalyst 10G fiber pause directions collapse into OpenConfig only when equal."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_switching import ETHERNET

PORT = "TenGigabitEthernet1/2"
EOS_PORT = "Ethernet49"
PAUSE = "enable-flow-control"


@pytest.mark.parametrize("mode", ["on", "off"])
@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_native_10g_pause_round_trips_without_inventing_other_controls(mode, platform):
    native = f"interface {PORT}\n flowcontrol receive {mode}\n flowcontrol send {mode}\n description uplink\n"
    model = parse(platform, native)
    cfg = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["ethernet"] == {
        "profile": platform,
        "receive-pause": mode == "on",
        "send-pause": mode == "on",
    }
    assert cfg["description"] == "uplink"
    assert parse(platform, translate(platform, model)) == model


@pytest.mark.parametrize("direction", ["receive", "send"])
def test_one_direction_pause_is_preserved_natively_but_rejected_by_symmetric_openconfig(direction):
    native = f"interface {PORT}\n flowcontrol {direction} on\n"
    model = parse("iosxe", native)
    assert f"flowcontrol {direction} on" in translate("iosxe", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxe")


@pytest.mark.parametrize(
    "controls",
    [
        "flowcontrol receive desired\n",
        "flowcontrol send desired\n",
        "flowcontrol receive desired\n flowcontrol send on\n",
        "speed 10000\n flowcontrol send on\n",
        "flowcontrol send on\n speed 10000\n",
        "duplex full\n flowcontrol send on\n",
        "flowcontrol send off\n negotiation auto\n",
        "speed auto\n flowcontrol send on\n",
    ],
)
def test_ios_10g_rejects_non_fiber_pause_and_link_controls(controls):
    with pytest.raises(ConfigError):
        parse("ios", f"interface {PORT}\n {controls}")
    with pytest.raises(ConfigError):
        parse("iosxe", f"interface {PORT}\n {controls}")


@pytest.mark.parametrize(
    "name", ["TenGigabitEthernet1", "TenGigabitEthernet1/2/3", "tengigabitethernet1/2"]
)
def test_ios_10g_extension_requires_exact_slot_port_interface_spelling(name):
    with pytest.raises(ConfigError):
        to_openconfig(
            parse("ios", f"interface {name}\n flowcontrol receive on\n flowcontrol send on\n"),
            platform="ios",
        )


@pytest.mark.parametrize("enabled", [True, False])
def test_symmetric_openconfig_pause_maps_to_ios_10g_and_eos(enabled):
    source = parse(
        "iosxe",
        f"interface {PORT}\n flowcontrol receive {'on' if enabled else 'off'}\n flowcontrol send {'on' if enabled else 'off'}\n",
    )
    data = to_openconfig(source, platform="iosxe")
    fields = data[INTERFACES]["interface"][0][ETHERNET]["config"]
    assert fields == {PAUSE: enabled}
    snapshot = deepcopy(data)
    target = from_openconfig(data, platform="eos", interface_map={PORT: EOS_PORT})
    assert data == snapshot
    rendered = translate("eos", target)
    assert f"flowcontrol receive {'on' if enabled else 'off'}" in rendered
    assert f"flowcontrol send {'on' if enabled else 'off'}" in rendered
    eos_data = to_openconfig(parse("eos", rendered), platform="eos")
    assert eos_data[INTERFACES]["interface"][0][ETHERNET]["config"] == fields
    reverse = from_openconfig(eos_data, platform="iosxe", interface_map={EOS_PORT: PORT})
    reverse_rendered = translate("iosxe", reverse)
    assert f"interface {PORT}" in reverse_rendered
    assert f"flowcontrol receive {'on' if enabled else 'off'}" in reverse_rendered
    assert f"flowcontrol send {'on' if enabled else 'off'}" in reverse_rendered


def test_pause_omission_stays_omitted_and_unrelated_native_settings_are_kept():
    native = f"interface {PORT}\n description fiber uplink\n no shutdown\n"
    model = parse("ios", native)
    cfg = model[ROOT]["interfaces"]["interface"][0]["config"]
    assert "ethernet" not in cfg
    rendered = translate("ios", model)
    assert "description fiber uplink" in rendered
    assert "no shutdown" in rendered
    assert "flowcontrol" not in rendered


def test_existing_xe_receive_only_port_can_still_set_its_line_rate():
    source = f"interface {PORT}\n speed 10000\n flowcontrol receive on\n"
    model = parse("iosxe", source)
    assert parse("iosxe", translate("iosxe", model)) == model


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("send,receive", [("on", "off"), ("off", "on")])
def test_asymmetric_controls_have_no_single_boolean_equivalent(platform, send, receive):
    source = f"interface {PORT}\n flowcontrol send {send}\n flowcontrol receive {receive}\n"
    model = parse(platform, source)
    assert parse(platform, translate(platform, model)) == model
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=platform)
