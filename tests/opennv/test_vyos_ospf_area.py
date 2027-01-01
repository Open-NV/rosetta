"""VyOS native OSPFv2 per-interface area and network type settings."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


@pytest.mark.parametrize(
    ("area_text", "area_value"),
    [("0", 0), ("0.0.0.0", 0), ("42", 42), ("192.0.2.7", 3221225991), ("4294967295", 4294967295)],
)
def test_vyos_interface_area_decimal_and_dotted_forms_round_trip(area_text, area_value):
    native = f"set protocols ospf interface eth1 area {area_text}"
    model = parse("vyos", native)
    process = model[ROOT]["routing"]["ospfv2-process"][0]
    assert process["vyos-ospf-interface"] == [{"name": "eth1", "area": area_value}]
    assert parse("vyos", translate("vyos", model)) == model


def test_vyos_interface_area_and_point_to_point_compose_with_cost_and_timers():
    native = "\n".join(
        [
            "set protocols ospf interface eth1 area 0.0.0.45",
            "set protocols ospf interface eth1 network point-to-point",
            "set protocols ospf interface eth1 cost 30",
            "set protocols ospf interface eth1 hello-interval 5",
            "set protocols ospf interface eth1 dead-interval 20",
        ]
    )
    model = parse("vyos", native)
    process = model[ROOT]["routing"]["ospfv2-process"][0]
    assert process["vyos-ospf-interface"] == [
        {
            "name": "eth1",
            "area": 45,
            "point-to-point": True,
            "cost": 30,
            "hello-interval": 5,
            "dead-interval": 20,
        }
    ]
    rendered = translate("vyos", model)
    assert "set protocols ospf interface eth1 area 45" in rendered
    assert "set protocols ospf interface eth1 network point-to-point" in rendered
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "native",
    [
        "set protocols ospf interface eth1 area 4294967296",
        "set protocols ospf interface eth1 area 0.0.0.256",
        "set protocols ospf interface eth1 area 1.2.3",
        "set protocols ospf interface eth1 area -1",
        "set protocols ospf interface eth1 area 0\nset protocols ospf interface eth1 area 1",
        "set protocols ospf interface eth1 network broadcast",
        "set protocols ospf interface eth1 network point-to-multipoint",
        "set protocols ospf interface eth1 network point-to-point\nset protocols ospf interface eth1 network point-to-point",
    ],
)
def test_vyos_interface_area_and_network_reject_invalid_or_duplicate_forms(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)
