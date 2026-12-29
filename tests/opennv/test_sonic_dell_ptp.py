import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_dell_ptp import ROOT, parse, render, validate

L2 = """ptp mode boundary-clock
ptp domain-profile default
ptp network-transport l2 multicast
ptp port add Eth 1/1
ptp port add Eth 1/2
"""
IPV4 = """ptp mode boundary-clock
ptp domain-profile default
ptp network-transport ipv4 multicast
interface Eth 1/99/2
 ip address 192.0.2.2/24
 exit
ptp source-interface Eth 1/99/2
ptp port add Eth 1/99/1
ptp port add Eth 1/99/2
"""


def test_l2_round_trip():
    got = parse(L2)
    assert got[ROOT]["profile"] == "dell-enterprise"
    assert got[ROOT]["port"] == [{"name": "Eth 1/1"}, {"name": "Eth 1/2"}]
    assert parse(render(got)) == got


def test_ipv4_multicast_round_trip():
    got = parse(IPV4)
    assert got[ROOT]["source-interface"] == {"name": "Eth 1/99/2", "address": "192.0.2.2/24"}
    assert parse(render(got)) == got


@pytest.mark.parametrize(
    "text",
    [
        L2.replace("boundary-clock", "ordinary-clock"),
        L2.replace(
            "ptp domain-profile default\n", "ptp domain-profile default\nptp mode ordinary-clock\n"
        ),
        L2.replace("Eth 1/2", "Eth 1/1"),
        L2.replace("Eth 1/1", "Eth 01/1"),
        IPV4.replace("192.0.2.2/24", "192.0.2.2"),
        IPV4.replace("192.0.2.2/24", "224.0.0.1/24"),
        IPV4.replace("Eth 1/99/2", "Eth 1/99/3", 1),
        L2 + "ptp port add Eth 1/2\n",
        L2.replace(
            "ptp domain-profile default\n",
            "ptp domain-profile default\nptp domain-profile default\n",
        ),
        L2.replace("ptp network-transport l2 multicast", "ptp network-transport ipv4 multicast"),
    ],
)
def test_parser_fails_closed(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_validate_rejects_raw_coercion_and_bad_source_membership():
    candidate = parse(IPV4)
    candidate[ROOT]["port"][0]["name"] = "Eth 1/99/2 "
    with pytest.raises(ConfigError):
        validate(candidate)
    candidate = parse(IPV4)
    candidate[ROOT]["source-interface"]["name"] = "Eth 1/99/9"
    with pytest.raises(ConfigError):
        validate(candidate)


def test_validate_rejects_l2_source_interface():
    candidate = parse(L2)
    candidate[ROOT]["source-interface"] = {"name": "Eth 1/1", "address": "192.0.2.1/24"}
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    "address", ["192.0.2.0/24", "192.0.2.255/24", "255.255.255.255/32", "240.0.0.1/24"]
)
def test_invalid_ptp_source_address(address):
    with pytest.raises(ConfigError):
        parse(IPV4.replace("192.0.2.2/24", address))


@pytest.mark.parametrize("native", [IPV4, L2, IPV4.replace("192.0.2.2/24", "192.0.2.0/31")])
def test_crlf_uses_the_same_typed_model(native):
    assert render(parse(native.replace("\n", "\r\n"))) == native
    with pytest.raises(ConfigError):
        parse(native.replace("\n", "\r"))


def test_ptp_port_capacity_applies_to_native_and_model():
    full = L2 + "".join(f"ptp port add Eth 1/{port}\n" for port in range(3, 41))
    model = parse(full)
    assert render(model) == full
    with pytest.raises(ConfigError):
        parse(full + "ptp port add Eth 1/41\n")
    model[ROOT]["port"].append({"name": "Eth 1/41"})
    with pytest.raises(ConfigError):
        render(model)
