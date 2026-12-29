"""Distribution CLI edits must retain their scope, polarity, time units and keys."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli
from opennv_rosetta import parse as parse_device
from opennv_rosetta import sonic_snooping as igmp

SOURCE = Path(__file__).parents[2] / "fixtures/distribution/sonic-supermicro.json"
CASES = json.loads(SOURCE.read_text())
HEADER = "interface Vlan 20\n"
PREFIX = " ip igmp snooping"
FULL = (
    HEADER
    + """ ip igmp snooping
 ip igmp snooping querier
 ip igmp snooping version 3
 ip igmp snooping query-interval 125
 ip igmp snooping last-member-query-interval 1000
 ip igmp snooping query-max-response-time 10
 ip igmp snooping mrouter interface Ethernet0
 ip igmp snooping static-group 239.10.0.1 interface PortChannel2
 ip igmp snooping static-group 239.10.0.1 interface Ethernet8
interface Vlan 42
 no ip igmp snooping querier
 no ip igmp snooping version
 no ip igmp snooping static-group 239.10.0.1 interface PortChannel2
"""
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_distribution_native_round_trip_only_under_explicit_profile(case):
    assert case["feature"] == "Snooping"
    assert case["source"].startswith("https://www.supermicro.com/")
    assert "Supermicro" in case["scope"] and "1.0" in case["scope"]
    assert case["assumption"] and case["verification"]
    native = case["native"]
    model = igmp.parse(native)
    assert model == case["expected"]
    assert model[igmp.ROOT]["profile"] == "supermicro-enterprise-advanced"
    assert igmp.render(model) == native + "\n"
    assert igmp.parse(igmp.render(model)) == model
    with pytest.raises(ConfigError):
        parse_device("sonic", native)


def test_preserve_order_units_memberships_and_no_forms():
    model = igmp.parse(FULL.replace("\n", "\r\n"))
    assert igmp.render(model) == FULL
    first, second = model[igmp.ROOT]["vlan"]
    assert [first["id"], second["id"]] == [20, 42]
    commands = first["command"]
    assert [c["position"] for c in commands] == list(range(1, 10))
    assert commands[3]["query-interval-s"] == 125
    assert commands[4]["last-member-interval-ms"] == 1000
    assert commands[5]["max-response-s"] == 10
    assert [r["interface"] for r in commands[-2:]] == ["PortChannel2", "Ethernet8"]
    assert all(r["operation"] == "remove" for r in second["command"])
    assert "version" not in second["command"][1]
    assert second["command"][2]["group"] == "239.10.0.1"


@pytest.mark.parametrize(
    "key,low,high",
    [
        ("query-interval", 1, 18000),
        ("last-member-query-interval", 100, 25500),
        ("query-max-response-time", 1, 25),
        ("version", 1, 3),
    ],
)
def test_timers_and_versions_and_explicit_resets(key, low, high):
    clean = HEADER + " no ip igmp snooping " + key + "\n"
    assert igmp.render(igmp.parse(clean)) == clean
    for value in (low, high):
        native = f"{HEADER}{PREFIX} {key} {value}\n"
        assert igmp.render(igmp.parse(native)) == native
    for bad in (str(low - 1), str(high + 1), "1.5", "-1", "01", "0x02", "", "65536"):
        with pytest.raises(ConfigError):
            igmp.parse(f"{HEADER}{PREFIX} {key} {bad}\n")
    with pytest.raises(ConfigError):
        igmp.parse(clean.rstrip() + " " + str(low))


@pytest.mark.parametrize("vlan", [1, 2, 100, 4094])
def test_legal_vlan_and_explicit_disable(vlan):
    native = f"interface Vlan {vlan}\n no ip igmp snooping\n"
    assert igmp.render(igmp.parse(native)) == native


@pytest.mark.parametrize(
    "text",
    [
        "",
        "!",
        "interface Vlan 1",
        PREFIX,
        HEADER + PREFIX.lstrip(),
        HEADER + PREFIX + "\r",
        "interface Vlan 0\n" + PREFIX,
        "interface Vlan 4095\n" + PREFIX,
        "interface Vlan 020\n" + PREFIX,
        "interface Ethernet0\n" + PREFIX,
        "interface Vlan 20-40\n" + PREFIX,
        HEADER + " ip igmp",
        HEADER + " ipv6 mld snooping",
        HEADER + " ip igmp snooping snooping",
        HEADER + " no ip igmp snooping\n" + PREFIX + " querier",
        HEADER + PREFIX + "\n" + PREFIX,
        HEADER + PREFIX + "\n" + HEADER + PREFIX,
        HEADER + PREFIX + " version 3\n no ip igmp snooping version",
        HEADER + PREFIX + " fast-leave extra",
        HEADER + PREFIX + " fast-leave\n no ip igmp snooping fast-leave",
        HEADER + PREFIX + " mrouter Ethernet4",
        HEADER + PREFIX + " mrouter interface PortChannel0",
        HEADER + PREFIX + " mrouter interface Ethernet02",
        HEADER + PREFIX + " mrouter interface Vlan20",
        HEADER + PREFIX + " static-group 192.0.2.1 interface Ethernet1",
        HEADER + PREFIX + " static-group ff02::1 interface Ethernet1",
        HEADER + PREFIX + " static-group 255.255.255.255 interface Ethernet1",
        HEADER
        + PREFIX
        + " static-group 239.1.1.1 interface Ethernet1\n"
        + PREFIX
        + " static-group 239.1.1.1 interface Ethernet1",
        HEADER
        + PREFIX
        + " mrouter interface Ethernet4\n no ip igmp snooping mrouter interface Ethernet4",
        HEADER + PREFIX + "\n exit",
        HEADER + PREFIX + ";\n",
        HEADER + PREFIX + "\x00",
        HEADER + "\tip igmp snooping",
        HEADER + PREFIX + " querier\ninterface Vlan 21",
        "{}",
    ],
)
def test_reject_bad_scope_untyped_shapes_and_conflicting_edits(text):
    with pytest.raises(ConfigError):
        igmp.parse(text)


@pytest.mark.parametrize(
    "key,value",
    [
        ("profile", "sonic"),
        ("vlan", None),
        ("vlan", []),
        ("vlan", {}),
        ("vlan", [{}]),
        ("vlan", [True]),
        ("vlan", [{"id": 2, "command": []}]),
        ("network", "lab"),
    ],
)
def test_invalid_root_and_collections_are_not_projected(key, value):
    doc = igmp.parse(FULL)
    doc[igmp.ROOT][key] = value
    with pytest.raises(ConfigError):
        igmp.render(doc)


@pytest.mark.parametrize(
    "index,key,value",
    [
        (0, "position", 2),
        (0, "position", True),
        (0, "group", "239.0.0.1"),
        (0, "interface", "Ethernet0"),
        (1, "kind", "snooping"),
        (1, "operation", "delete"),
        (2, "operation", "remove"),
        (2, "version", True),
        (2, "version", "2"),
        (2, "version", 4),
        (3, "query-interval-s", 0),
        (3, "max-response-s", 2),
        (4, "last-member-interval-ms", 25501),
        (5, "max-response-s", 26),
        (6, "interface", "Ethernet0\n exit"),
        (7, "group", "224.0.0.999"),
        (7, "group", "10.0.0.1"),
        (7, "interface", "Ethernet8"),
        (7, "kind", "mrouter"),
        (7, "secret", "value"),
    ],
)
def test_mutated_model_must_not_change_or_drop_information(index, key, value):
    edited = deepcopy(igmp.parse(FULL))
    edited[igmp.ROOT]["vlan"][0]["command"][index][key] = value
    with pytest.raises(ConfigError):
        igmp.render(edited)


def test_explicit_cli_round_trip_and_safe_error(tmp_path, monkeypatch, capsys):
    path = tmp_path / "input.txt"

    def invoke(action, payload):
        path.write_text(payload)
        monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path)])
        cli.main()
        return capsys.readouterr().out

    data = invoke("parse-supermicro-igmp", FULL)
    assert json.loads(data) == igmp.parse(FULL)
    assert invoke("translate-supermicro-igmp", data) == FULL
    for action, body in [
        ("parse-supermicro-igmp", HEADER + " invalid sensitive-lab-token"),
        ("translate-supermicro-igmp", '{"sensitive-lab-token":1,"sensitive-lab-token":2}'),
    ]:
        with pytest.raises(SystemExit) as error:
            invoke(action, body)
        assert error.value.code == 2
        captured = capsys.readouterr()
        assert not captured.out
        assert "sensitive-lab-token" not in captured.err


@pytest.mark.parametrize("separator", ["!\n ", " !\n ", "  "])
def test_a_new_command_cannot_borrow_a_closed_or_nested_scope(separator):
    with pytest.raises(ConfigError):
        igmp.parse(HEADER + PREFIX + "\n" + separator + "ip igmp snooping querier\n")


def test_separate_stanzas_and_noncanonical_spacing_normalize_once():
    native = "interface Vlan 1\n  ip igmp snooping\n!\ninterface Vlan 2\n ip igmp snooping   version 2\n!"
    assert igmp.render(igmp.parse(native)) == (
        "interface Vlan 1\n ip igmp snooping\ninterface Vlan 2\n ip igmp snooping version 2\n"
    )


def test_vendor_corpus_covers_all_kinds_and_both_operations_without_duplicates():
    keys = {
        "snooping",
        "querier",
        "fast-leave",
        "mrouter",
        "static-group",
        "version",
        "query-interval",
        "last-member-query-interval",
        "query-max-response-time",
    }
    assert len({c["id"] for c in CASES}) == len(CASES) == len({c["native"] for c in CASES})
    pairs = {
        (x["kind"], x["operation"])
        for c in CASES
        for v in c["expected"][igmp.ROOT]["vlan"]
        for x in v["command"]
    }
    assert pairs == {(kind, operation) for kind in keys for operation in ("set", "remove")}
