import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT


@pytest.mark.parametrize(
    ("command", "value"),
    [
        ("no bgp default ipv4-unicast", False),
        ("bgp default ipv4-unicast", True),
    ],
)
def test_eos_bgp_default_ipv4_unicast_round_trip(command, value):
    source = f"router bgp 64512\n {command}\n neighbor 192.0.2.102 remote-as 64513\n"
    model = parse("eos", source)
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    assert tuning == {"profile": "eos", "default-ipv4-unicast": value}
    rendered = translate("eos", model)
    assert rendered.index(" " + command) < rendered.index("neighbor 192.0.2.102")
    assert parse("eos", rendered) == model


def test_eos_bgp_default_ipv4_unicast_omission_stays_omitted():
    model = parse("eos", "router bgp 64512\n neighbor 192.0.2.102 remote-as 64513\n")
    assert "process-tuning" not in model[ROOT]["routing"]["bgp"]["config"]
    assert "bgp default ipv4-unicast" not in translate("eos", model)


@pytest.mark.parametrize(
    "source",
    [
        "no bgp default ipv4-unicast\nrouter bgp 64512\n",
        "router bgp 64512\n no bgp default ipv4-unicast\n bgp default ipv4-unicast\n",
        "router bgp 64512\n no bgp default ipv4-unicast\n no bgp default ipv4-unicast\n",
    ],
)
def test_eos_bgp_default_ipv4_unicast_rejects_bad_scope_or_duplicates(source):
    with pytest.raises(ConfigError):
        parse("eos", source)


def test_eos_bgp_default_ipv4_unicast_cannot_render_to_another_platform():
    model = parse("eos", "router bgp 64512\n no bgp default ipv4-unicast\n")
    with pytest.raises(ConfigError):
        translate("nxos", model)
