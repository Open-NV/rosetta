"""Cross-platform OpenConfig IPv4 primary and secondary address semantics."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
CASES = {
    row["platform"]: row
    for row in json.loads((BASE / "fixtures/openconfig-secondary.json").read_text())
}
PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos")
PRIMARY = "203.0.113.1/24"
SECONDARIES = ("192.0.2.1/24", "198.51.100.1/24")


def _address_rows(data):
    interface = data[INTERFACES]["interface"][0]
    unit = interface["subinterfaces"]["subinterface"][0]
    return unit["openconfig-if-ip:ipv4"]["addresses"]["address"]


def _roles(data):
    return {
        f"{row['ip']}/{row['config']['prefix-length']}": row["config"]["type"]
        for row in _address_rows(data)
    }


@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_primary_and_secondary_addresses_survive_cross_platform_matrix(source, target):
    original_port = CASES[source]["port"]
    native = parse(source, CASES[source]["native"])
    data = to_openconfig(native, platform=source)
    expected = {
        PRIMARY: "PRIMARY",
        SECONDARIES[0]: "SECONDARY",
        SECONDARIES[1]: "SECONDARY",
    }
    assert _roles(data) == expected

    # Reorder the keyed list so the primary appears last. Its role must not
    # depend on list position.
    rows = _address_rows(data)
    rows.reverse()
    assert _roles(data) == expected

    target_port = CASES[target]["port"]
    candidate = from_openconfig(data, platform=target, interface_map={original_port: target_port})
    rendered = translate(target, candidate)
    assert rendered.count(" secondary\n") == 2
    lines = [line for line in rendered.splitlines() if " address " in line]
    assert len(lines) == 3 and "203.0.113.1" in lines[0] and "secondary" not in lines[0]
    assert all(line.endswith(" secondary") for line in lines[1:])
    restored = to_openconfig(parse(target, rendered), platform=target)
    assert _roles(restored) == expected


@pytest.mark.parametrize("platform", ("sonic", "vyos"))
def test_multiple_ipv4_addresses_without_native_roles_are_rejected(platform):
    data = to_openconfig(parse("eos", CASES["eos"]["native"]), platform="eos")
    name = "Ethernet0" if platform == "sonic" else "eth0"
    with pytest.raises(ConfigError, match="Multiple IPv4"):
        from_openconfig(data, platform=platform, interface_map={"Ethernet1": name})

    candidate = from_openconfig(data)
    with pytest.raises(ConfigError, match="Multiple IPv4"):
        to_openconfig(candidate, platform=platform)


def example():
    return json.loads((BASE / "examples/eos-secondary.json").read_text())


@pytest.mark.parametrize(
    "change",
    [
        "none-primary",
        "double-primary",
        "implicit-conflict",
        "wrong-case",
        "duplicate",
        "wrong-key",
        "unmapped",
        "missing-prefix",
    ],
)
def test_invalid_or_ambiguous_address_cannot_translate(change):
    data = example()
    rows = _address_rows(data)
    if change == "none-primary":
        rows[0]["config"]["type"] = "SECONDARY"
    elif change == "double-primary":
        rows[1]["config"]["type"] = "PRIMARY"
    elif change == "implicit-conflict":
        del rows[1]["config"]["type"]
    elif change == "wrong-case":
        rows[0]["config"]["type"] = "primary"
    elif change == "duplicate":
        rows[1]["config"]["ip"] = rows[1]["ip"] = rows[2]["ip"]
        rows[1]["config"]["prefix-length"] = 26
    elif change == "wrong-key":
        rows[2]["ip"] = "192.0.2.66"
    elif change == "unmapped":
        rows[0]["config"]["description"] = "do not discard this"
    elif change == "missing-prefix":
        del rows[1]["config"]["prefix-length"]
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos")


def test_single_and_default_primary_are_equivalent():
    data = example()
    rows = _address_rows(data)
    explicit = from_openconfig(data)
    del rows[0]["config"]["type"]
    rows.insert(1, rows.pop(0))
    assert from_openconfig(data) == explicit
    rows[:] = [rows[1]]
    single = from_openconfig(data)
    rows[0]["config"]["type"] = "PRIMARY"
    assert from_openconfig(data) == single
    assert "type" not in _address_rows(to_openconfig(single, platform="eos"))[0]["config"]
    rows[0]["config"]["type"] = "SECONDARY"
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_tagged_examples_and_reverse_translation_match_on_disk():
    def read(name):
        return (BASE / "examples" / name).read_text()

    for source, target, before, after in (
        ("iosxe", "eos", "GigabitEthernet0/0/0", "Ethernet2"),
        ("eos", "iosxe", "Ethernet2", "GigabitEthernet0/0/0"),
    ):
        cfg = read(source + "-secondary.cfg")
        data = to_openconfig(parse(source, cfg), platform=source)
        assert data == json.loads(read(source + "-secondary.json"))
        mapped = from_openconfig(data, platform=target, interface_map={before: after})
        assert translate(target, mapped) == read(target + "-secondary.cfg")
        assert data == json.loads(read(source + "-secondary.json"))


def test_each_unit_can_change_primary_independently_and_keep_ipv6():
    cfg = (
        "interface Ethernet2\n ip address 198.51.100.10/28\n ip address 192.0.2.10/28 secondary\n"
        " ipv6 address 2001:db8:1::10/64\n!\n" + (BASE / "examples/eos-secondary.cfg").read_text()
    )
    data = to_openconfig(parse("eos", cfg), platform="eos")
    physical, tagged = data[INTERFACES]["interface"][0]["subinterfaces"]["subinterface"]
    assert [physical["index"], tagged["index"]] == [0, 17]
    rows = tagged["openconfig-if-ip:ipv4"]["addresses"]["address"]
    rows[0]["config"]["type"] = "SECONDARY"
    rows[2]["config"]["type"] = "PRIMARY"
    result = translate("eos", from_openconfig(data, platform="eos"))
    assert result.startswith(cfg.split("!")[0])
    assert " ip address 192.0.2.33/27\n" in result
    assert " ip address 203.0.113.161/27 secondary\n" in result
    rows[2]["config"]["type"] = "SECONDARY"
    with pytest.raises(ConfigError):
        from_openconfig(data)
