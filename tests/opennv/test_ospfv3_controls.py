"""Independent link-level expectations, boundary checks and inherited OSPFv3 settings."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

EDGE = "iosxe_sdwan"
PLATFORMS = ("ios", "iosxe", EDGE, "nxos", "eos", "iosxr", "vyos")
CONTROLS = {
    "network": "broadcast",
    "cost": 37,
    "priority": 0,
    "hello-interval": 3,
    "dead-interval": 17,
    "retransmit-interval": 7,
    "transmit-delay": 2,
}


def native(profile, commands):
    if profile == "vyos":
        return "".join(f"set protocols ospfv3 interface eth0 {command}\n" for command in commands)
    if profile == "iosxr":
        head = "router ospfv3 BLUE\n area 7\n  interface TenGigE0/0/0/1\n"
        return head + "".join("   " + command + "\n" for command in commands)
    port, prefix = {
        "ios": ("GigabitEthernet0/1", "ipv6 ospf"),
        "iosxe": ("GigabitEthernet1", "ospfv3 61"),
        EDGE: ("GigabitEthernet1", "ospfv3 61 ipv6"),
        "nxos": ("Ethernet1/1", "ospfv3"),
        "eos": ("Ethernet1", "ospfv3"),
    }[profile]
    lines = ["interface " + port]
    for command in commands:
        if profile == "eos" and command.startswith("retransmit-interval "):
            command = "ipv6 " + command
        lines.append(f" {prefix} {command}")
    return "\n".join(lines) + "\n"


def controls(profile, model):
    root = model[ROOT]
    if profile in ("iosxr", "vyos"):
        row = root["routing"]["ospfv3-process"][0]
        if profile == "vyos":
            return row["ospfv3-link"][0]
        return row["area"][0]["area-interface"][0]
    block = root["interfaces"]["interface"][0]["config"]["ospfv3"]
    if profile in ("iosxe", EDGE):
        return block["ospfv3-options"][0]
    return block


@pytest.mark.parametrize("profile", PLATFORMS)
@pytest.mark.parametrize("reverse", [True, False])
def test_controls_and_presence(profile, reverse):
    values = dict(CONTROLS)
    if profile == EDGE:
        del values["cost"], values["transmit-delay"]
    if profile == "eos":
        values["network"] = "point-to-point"
    commands = [f"{k} {v}" for k, v in values.items()]
    if reverse:
        commands.reverse()
    source = native(profile, commands).replace("\n", "\r\n")
    document = parse(profile, source)
    link = controls(profile, document)
    values["network-type"] = values.pop("network")
    assert {k: link[k] for k in values} == values
    assert not {"passive", "bfd", "mtu-ignore", "ifmtu", "instance-id"}.intersection(link)
    rendered = translate(profile, document)
    if profile == "vyos":
        require_valid(rendered)
    assert parse(profile, rendered) == document
    assert parse(profile, native(profile, reversed(commands))) == document
    assert check_device(profile, source, readback=rendered).comparison in {
        "identical",
        "equivalent-model",
    }
    changed = check_device(
        profile,
        source,
        readback=rendered.replace("priority 0", "priority 1").replace(
            "priority '0'", "priority '1'"
        ),
    )
    assert changed.comparison == "different"
    assert not changed.passed_offline_checks


@pytest.mark.parametrize("profile", PLATFORMS)
@pytest.mark.parametrize(
    "key",
    [
        "priority",
        "hello-interval",
        "dead-interval",
        "retransmit-interval",
        "cost",
        "transmit-delay",
    ],
)
def test_near_bounds_and_duplicate_fields(profile, key):
    if profile == EDGE and key in ("cost", "transmit-delay"):
        with pytest.raises(ConfigError):
            parse(profile, native(profile, [f"{key} 5"]))
        return
    lower, upper = (0, 255) if key == "priority" else (1, 65535)
    for value in (lower, upper):
        model = parse(profile, native(profile, [f"{key} {value}"]))
        assert controls(profile, model)[key] == value
        assert parse(profile, translate(profile, model)) == model
        controls(profile, model)[key] = upper + 1
        with pytest.raises(ConfigError):
            validate(model)
    for value in (lower - 1, upper + 1, "01", "+1", "1.5", "1 extra", "9" * 100):
        with pytest.raises(ConfigError):
            parse(profile, native(profile, [f"{key} {value}"]))
    for value in (lower, upper):
        with pytest.raises(ConfigError):
            parse(profile, native(profile, [f"{key} {lower}", f"{key} {value}"]))


@pytest.mark.parametrize("profile", PLATFORMS)
def test_network_mode_boundaries(profile):
    for mode in ("broadcast", "point-to-point", "point-to-multipoint"):
        allowed = mode != "point-to-multipoint" or profile in {"ios", "iosxe", "iosxr"}
        if profile == "eos":
            allowed = mode == "point-to-point"
        if profile == EDGE:
            allowed = mode == "broadcast"
        source = native(profile, ["network " + mode])
        if allowed:
            assert controls(profile, parse(profile, source))["network-type"] == mode
        else:
            with pytest.raises(ConfigError):
                parse(profile, source)
    for line in ("network-type broadcast", "network point-point", "network point-to-point extra"):
        with pytest.raises(ConfigError):
            parse(profile, native(profile, [line]))


@pytest.mark.parametrize(
    "profile,command",
    [
        ("eos", "ospfv3 retransmit-interval 7"),
        ("nxos", "ospfv3 ipv6 retransmit-interval 7"),
        ("nxos", "ipv6 ospf hello-interval 7"),
        (EDGE, "ospfv3 hello-interval 7"),
        (EDGE, "ospfv3 7 hello-interval 7"),
        (EDGE, "ospfv3 7 ipv4 hello-interval 7"),
        (EDGE, "ipv6 ospf hello-interval 7"),
        ("ios", "ospfv3 7 ipv6 hello-interval 7"),
        ("ios", "ospfv3 7 dead-interval 65336"),
        ("iosxe", "ospfv3 7 ipv4 hello-interval 7"),
        ("iosxr", "ospfv3 cost 17"),
    ],
)
def test_wrong_interface_dialect(profile, command):
    with pytest.raises(ConfigError):
        parse(profile, "interface Ethernet1\n " + command)


def test_nested_xr_defaults_are_not_materialized_on_the_link():
    source = """router ospfv3 CORE
 cost 51
 hello-interval 4
 dead-interval 20
 area 0
  cost 10
  interface Bundle-Ether5
   hello-interval 6
  !
  interface Bundle-Ether6
   cost 50
  !
 !
 area 10
  interface TenGigE0/0/0/1
 !
!
"""
    model = parse("iosxr", source)
    row = model[ROOT]["routing"]["ospfv3-process"][0]
    assert row["cost"] == 51
    assert row["area"][0] == {
        "id": 0,
        "cost": 10,
        "area-interface": [
            {"name": "Bundle-Ether5", "hello-interval": 6},
            {"name": "Bundle-Ether6", "cost": 50},
        ],
    }
    assert row["area"][1] == {"id": 10, "area-interface": [{"name": "TenGigE0/0/0/1"}]}
    assert translate("iosxr", model) == source.replace("TenGigE0/0/0/1\n", "TenGigE0/0/0/1\n  !\n")
    with pytest.raises(ConfigError):
        parse("iosxr", source.replace("hello-interval 6", "hello-interval 20"))
    with pytest.raises(ConfigError):
        merge(parse("iosxr", "router ospfv3 CORE\n area 0\n  dead-interval 5"), model)
    updated = merge(parse("iosxr", "router ospfv3 CORE\n area 0\n  cost 27"), model)
    assert translate("iosxr", updated) == translate("iosxr", model).replace("cost 10", "cost 27")
    row["profile"] = "nxos"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "option", ["passive", "mtu-ignore", "bfd", "instance-id 0", "instance-id 255", "ifmtu 1400"]
)
def test_vyos_link_only_fields(option):
    source = native("vyos", [option])
    doc = parse("vyos", source)
    require_valid(translate("vyos", doc))
    assert translate("vyos", doc) == source
    if " " not in option:
        controls("vyos", doc)[option] = False
        with pytest.raises(ConfigError):
            validate(doc)


@pytest.mark.parametrize(
    "option",
    [
        "passive false",
        "instance-id 256",
        "instance-id -1",
        "ifmtu 0",
        "ifmtu 65536",
        "bfd bad",
        "bfd profile",
    ],
)
def test_vyos_rejects_invalid_operands(option):
    with pytest.raises(ConfigError):
        parse("vyos", native("vyos", [option]))


@pytest.mark.parametrize("name", ["pppoe0", "Serial0", "ATM0", "POS0/0/0/0", "s0/0"])
def test_ospfv3_references_do_not_reintroduce_non_ethernet_links(name):
    with pytest.raises(ConfigError):
        parse("vyos", native("vyos", ["passive"]).replace("eth0", name))
    with pytest.raises(ConfigError):
        parse("iosxr", native("iosxr", ["cost 15"]).replace("TenGigE0/0/0/1", name))


def _link_subsets():
    """Generate an independent presence matrix, including isolated controls."""
    for profile in PLATFORMS:
        fields = dict(CONTROLS)
        if profile == EDGE:
            del fields["cost"], fields["transmit-delay"]
        if profile == "eos":
            fields["network"] = "point-to-point"
        for mask in range(1, 1 << len(fields)):
            subset = {
                key: value for bit, (key, value) in enumerate(fields.items()) if mask & (1 << bit)
            }
            yield pytest.param(profile, subset, id=f"{profile}-link-{mask:02x}")


@pytest.mark.parametrize("profile,fields", list(_link_subsets()))
def test_all_control_subsets_preserve_omission_order_and_values(profile, fields):
    commands = [f"{key} {value}" for key, value in fields.items()]
    source = native(profile, commands)
    document = parse(profile, source)
    link = controls(profile, document)
    expected = {
        ("network-type" if key == "network" else key): value for key, value in fields.items()
    }
    assert {
        k: v for k, v in link.items() if k not in {"name", "profile", "process", "scope"}
    } == expected
    assert parse(profile, native(profile, reversed(commands)).replace("\n", "\r\n")) == document
    assert parse(profile, translate(profile, document)) == document
    if profile == "eos":
        # Compare the separately observed spelling for all controls except retransmission.
        alternative = "".join(
            line.replace(" ospfv3 ", " ipv6 ospf ") if "retransmit-interval" not in line else line
            for line in source.splitlines(keepends=True)
        )
        alt_doc = parse(profile, alternative)
        alias = controls(profile, alt_doc)
        assert alias.get("eos-ipv6-ospf", {}) == {
            k: v for k, v in expected.items() if k != "retransmit-interval"
        }
        assert alias.get("retransmit-interval") == expected.get("retransmit-interval")
        assert parse(profile, translate(profile, alt_doc)) == alt_doc
