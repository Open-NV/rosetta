import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.filter_native import FilterNative
from opennv_rosetta.model import ConfigError
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.openconfig_packet_filters import unpack


def _native_filters():
    native = FilterNative()
    commands = [
        "set firewall ipv4 name WEB4 rule 10 action accept",
        "set firewall ipv4 name WEB4 rule 10 protocol tcp",
        "set firewall ipv4 name WEB4 rule 10 source address 192.0.2.0/24",
        "set firewall ipv4 name WEB4 rule 10 destination port 443",
        "set firewall ipv4 name WEB4 rule 20 action drop",
        "set firewall ipv4 name WEB4 rule 20 protocol all",
        "set firewall ipv6 name WEB6 rule 10 action accept",
        "set firewall ipv6 name WEB6 rule 10 protocol udp",
        "set firewall ipv6 name WEB6 rule 10 destination address 2001:db8:1::/48",
        "set firewall ipv6 name WEB6 rule 10 source port 1000-2000",
        "set firewall ipv6 name WEB6 rule 20 action drop",
        "set firewall ipv6 name WEB6 rule 20 protocol all",
    ]
    for command in commands:
        assert native.vyos(command)
    return native.data()


def test_dual_family_round_trip_with_explicit_sequences_and_terminal_drop():
    filters = _native_filters()
    groups, links = unpack(filters, "vyos")
    assert not links
    assert [
        (group["family"], group["name"], group["type"], group["platform"]) for group in groups
    ] == [
        ("ipv4", "WEB4", "extended", "vyos"),
        ("ipv6", "WEB6", "extended", "vyos"),
    ]
    assert groups[0]["access-entry"][0] == {
        "position": 1,
        "sequence": 10,
        "action": "permit",
        "protocol": "tcp",
        "source": {"prefix": "192.0.2.0/24"},
        "destination": {"any": True},
        "destination-port": {"operator": "eq", "first": 443},
    }
    assert groups[1]["access-entry"][0]["source-port"] == {
        "operator": "range",
        "first": 1000,
        "last": 2000,
    }
    data = to_openconfig({ROOT: {"packet-filters": filters}}, platform="vyos")
    native = translate("vyos", from_openconfig(data, platform="vyos"))
    assert to_openconfig(parse("vyos", native), platform="vyos") == data


def test_rejects_default_action_and_missing_terminal_drop():
    filters = _native_filters()
    filters["access-list"][0]["default-action"] = "drop"
    with pytest.raises(ConfigError):
        to_openconfig({ROOT: {"packet-filters": filters}}, platform="vyos")
    filters = _native_filters()
    filters["access-list"][0]["rule"].pop()
    with pytest.raises(ConfigError):
        to_openconfig({ROOT: {"packet-filters": filters}}, platform="vyos")


@pytest.mark.parametrize("problem", ("nonterminal", "prefix", "flags", "ordering"))
def test_rejects_unrepresentable_policy(problem):
    filters = _native_filters()
    rules = filters["access-list"][0]["rule"]
    if problem == "nonterminal":
        rules.append(dict(rules[0], sequence=30))
    elif problem == "prefix":
        rules[-1]["match"].append({"kind": "destination-prefix", "value": "198.51.100.0/24"})
    elif problem == "flags":
        rules[0]["match"].append({"kind": "tcp-flag", "value": "syn"})
    elif problem == "ordering":
        rules[0]["sequence"] = 30
    with pytest.raises(ConfigError):
        to_openconfig({ROOT: {"packet-filters": filters}}, platform="vyos")
