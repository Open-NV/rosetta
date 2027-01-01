import pytest

from opennv_rosetta import ConfigError, parse, translate


@pytest.mark.parametrize(
    ("platform", "activation"),
    [
        ("ios", "ip ospf 1 area 0"),
        ("iosxe", "ip ospf 1 area 0"),
        ("iosxe_sdwan", "ip ospf 1 area 0"),
        ("nxos", "ip router ospf 1 area 0"),
        ("eos", "ip ospf area 0"),
    ],
)
@pytest.mark.parametrize("controls_first", [True, False])
def test_ospfv2_ethernet_controls_render_in_the_attachment_stanza(
    platform, activation, controls_first
):
    controls = "ip ospf cost 45\n ip ospf network point-to-point"
    commands = controls + "\n " + activation if controls_first else activation + "\n " + controls
    doc = parse(platform, "interface Ethernet1\n " + commands)
    rendered = translate(platform, doc)
    assert rendered.count("interface Ethernet1") == 1
    assert " ip ospf cost 45" in rendered
    assert " ip ospf network point-to-point" in rendered
    assert parse(platform, rendered) == doc


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "interface Ethernet1\n ip ospf cost 0"),
        ("iosxe", "interface Ethernet1\n ip ospf cost 65536"),
        ("nxos", "interface Ethernet1/1\n ip ospf cost 45\n ip ospf cost 46"),
        (
            "eos",
            "interface Ethernet1\n ip ospf network point-to-point\n ip ospf network point-to-point",
        ),
    ],
)
def test_invalid_or_duplicate_ospfv2_ethernet_controls_are_rejected(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize(
    ("target", "port"),
    [("vyos", "eth1"), ("sonic", "Ethernet0"), ("iosxr", "GigabitEthernet0/0/0/1")],
)
def test_ospfv2_ethernet_controls_reject_targets_without_native_mapping(target, port):
    model = parse("ios", f"interface {port}\n ip ospf cost 45\n")
    with pytest.raises(ConfigError):
        translate(target, model)


def test_nxos_ospf_passive_and_timers_survive_with_interface_controls():
    native = """interface Ethernet1/1
 ip ospf cost 45
 ip router ospf 1 area 0
 ip ospf hello-interval 10
 ip ospf dead-interval 40
 no ip ospf passive-interface
"""
    doc = parse("nxos", native)
    rendered = translate("nxos", doc)
    assert " ip ospf cost 45" in rendered
    assert " ip ospf hello-interval 10" in rendered
    assert " ip ospf dead-interval 40" in rendered
    assert " no ip ospf passive-interface" in rendered
    assert parse("nxos", rendered) == doc
