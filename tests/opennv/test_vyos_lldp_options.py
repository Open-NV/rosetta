"""Public parse/translate coverage for bounded VyOS LLDP options."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

VALID = """\
set service lldp
set service lldp management-address 192.0.2.10
set service lldp management-address 2001:db8::10
set service lldp snmp
set service lldp interface eth0 mode rx
set service lldp interface eth0 location coordinate-based latitude 37.524449N
set service lldp interface eth0 location coordinate-based longitude 122.267255W
set service lldp interface eth0 location coordinate-based datum NAD83
set service lldp interface eth0 location coordinate-based altitude -12
set service lldp interface eth2.40 location elin 0001234567890
"""


def test_options_roundtrip_with_mode_and_preserve_coordinate_and_elin_text():
    model = parse("vyos", VALID)
    system = model[ROOT]["system"]["config"]
    assert system["vyos-lldp-management-address"] == ["192.0.2.10", "2001:db8::10"]
    assert system["vyos-lldp-snmp"] is True
    assert system["vyos-lldp-location"] == [
        {
            "name": "eth0",
            "latitude": "37.524449N",
            "longitude": "122.267255W",
            "datum": "NAD83",
            "altitude": -12,
        },
        {"name": "eth2.40", "elin": "0001234567890"},
    ]
    rendered = translate("vyos", model)
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "before,after",
    [
        ("192.0.2.10", "192.0.2.10"),  # duplicate leaf-list entry
        ("37.524449N", "90.00001N"),
        ("37.524449N", "37.5E"),
        ("122.267255W", "180.0001W"),
        ("-12", "2147483648"),
        ("0001234567890", "123456789"),
    ],
)
def test_invalid_and_duplicate_values_are_rejected(before, after):
    native = VALID
    if before == after:
        native += "set service lldp management-address 192.0.2.10\n"
    else:
        native = native.replace(before, after, 1)
    with pytest.raises(ConfigError):
        parse("vyos", native)


@pytest.mark.parametrize(
    "native",
    [
        "set service lldp management-address 0.0.0.0\n",
        "set service lldp management-address 224.0.0.1\n",
        "set service lldp management-address ff02::1\n",
        "set service lldp interface eth0 location coordinate-based latitude 1N\n",
        "set service lldp interface eth0 location coordinate-based longitude 1E\n",
        "set service lldp interface eth0 location coordinate-based latitude 91N\n"
        "set service lldp interface eth0 location coordinate-based longitude 1E\n",
        "set service lldp interface eth0 location elin 1234567890\n"
        "set service lldp interface eth0 location elin 1234567891\n",
        "set service lldp interface eth0 location elin 1234567890\n"
        "set service lldp interface eth0\n",
        "set service lldp interface serial0 location elin 1234567890\n",
    ],
)
def test_invalid_locations_and_bare_port_conflicts_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)
