"""EOS attaches static translations to interfaces and preserves command direction."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references

ROOT_DIR = Path(__file__).resolve().parents[2]
CASES = {
    case["id"]: case["native"]
    for case in json.loads((ROOT_DIR / "fixtures/research/eos.json").read_text())
    if case["id"].startswith("eos-nat44-static-")
}
PORTS = CASES["eos-nat44-static-ports"]
FILTER = CASES["eos-nat44-static-filter"]


def rules(model, index=0):
    return model[ROOT]["interfaces"]["interface"][index]["config"]["eos-static-nat"]


def test_original_packet_and_changed_packet_stay_in_cli_order():
    model = parse("eos", PORTS)
    destination, source = rules(model)
    assert destination == {
        "position": 1,
        "direction": "destination",
        "original-address": "198.51.100.30",
        "original-port": 8443,
        "translated-address": "192.0.2.30",
        "translated-port": 443,
        "protocol": "tcp",
    }
    assert source == {
        "position": 2,
        "direction": "source",
        "original-address": "192.0.2.40",
        "original-port": 5300,
        "translated-address": "198.51.100.40",
        "translated-port": 1053,
        "protocol": "udp",
    }
    rendered = translate("eos", model)
    assert rendered.index("no switchport") < rendered.index("ip address") < rendered.index("ip nat")
    assert rendered.index("ip nat destination") < rendered.index("ip nat source")
    verified = check_device("eos", PORTS, readback=rendered)
    assert "eos-static-nat-platform-and-reverse-path-review-required" in verified.candidate.issues
    changed = PORTS.replace("8443", "9443")
    assert check_device("eos", PORTS, readback=changed).comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse("eos", changed), model)


def test_acl_and_direction_remain_on_the_right_interface():
    model = parse("eos", FILTER)
    assert rules(model)[0]["access-list"] == "PARTNERS"
    assert "access-list" not in rules(model, 1)[0]
    assert rules(model, 1)[0]["original-address"] == "198.51.100.55"
    assert not check_references(model)
    missing = FILTER.replace("access-list PARTNERS 198.", "access-list UNKNOWN 198.")
    assert [i.code for i in check_references(parse("eos", missing))] == ["nat-access-list"]
    mixed = (
        FILTER
        + "!\nip nat profile OUTBOUND\n ip nat source dynamic access-list PARTNERS overload\n"
    )
    combined = parse("eos", mixed)
    assert parse("eos", translate("eos", combined)) == combined


@pytest.mark.parametrize("direction", ["source", "destination"])
@pytest.mark.parametrize("proto", ["", " protocol tcp", " protocol udp"])
@pytest.mark.parametrize("ports", [False, True])
def test_optional_protocol_and_acl_are_independent_of_port_pair(direction, proto, ports):
    line = f"ip nat {direction} static 192.0.2.1"
    line += " 1" if ports else ""
    line += " access-list CLIENTS 198.51.100.20"
    line += " 65535" if ports else ""
    raw = "interface Ethernet3/1\n " + line + proto + "\n"
    model = parse("eos", raw)
    entry = rules(model)[0]
    assert ("protocol" in entry) == bool(proto)
    assert ("original-port" in entry) == ("translated-port" in entry) == ports
    assert line + proto + "\n" in translate("eos", model)


@pytest.mark.parametrize(
    "bad",
    [
        "192.0.2.1 1 198.51.100.1",
        "192.0.2.1 198.51.100.1 123",
        "192.0.2.1 0 198.51.100.1 80",
        "192.0.2.1 80 198.51.100.1 65536",
        "192.0.2.1 198.51.100.1 protocol sctp",
        "192.0.2.1 198.51.100.1 group 1",
        "2001:db8::1 198.51.100.1",
        "192.0.2.1 2001:db8::1",
        "192.0.2.1 192.0.2.999",
    ],
)
def test_invalid_or_unmodeled_static_rules_are_rejected(bad):
    with pytest.raises(ConfigError):
        parse("eos", "interface Ethernet1\n ip nat source static " + bad + "\n")


@pytest.mark.parametrize(
    "parent",
    [
        "",
        "interface Loopback1\n",
        "interface Ethernet1\n switchport\n",
        "interface Ethernet1\n switchport access vlan 10\n",
    ],
)
def test_require_supported_interface_parent(parent):
    with pytest.raises(ConfigError):
        parse("eos", parent + " ip nat source static 192.0.2.1 198.51.100.1\n")


def test_shared_port_requires_different_protocol_or_selector():
    same = PORTS + " ip nat destination static 198.51.100.30 8443 192.0.2.31 443 protocol tcp\n"
    with pytest.raises(ConfigError):
        parse("eos", same)
    separate = same.replace("192.0.2.31 443 protocol tcp", "192.0.2.31 443 protocol udp")
    assert len(rules(parse("eos", separate))) == 3


@pytest.mark.parametrize(
    "change", ["missing-port", "wrong-position", "wrong-family", "invalid-filter"]
)
def test_structured_edits_get_the_same_checks(change):
    model = parse("eos", PORTS)
    row = rules(model)[1]
    if change == "missing-port":
        del row["translated-port"]
    elif change == "wrong-position":
        row["position"] = 5
    elif change == "wrong-family":
        row["translated-address"] = "2001:db8::3"
    else:
        row["access-list"] = "BAD NAME"
    with pytest.raises(ConfigError):
        translate("eos", model)
