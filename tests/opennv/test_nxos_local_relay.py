"""Local-host DHCP relay is distinct from an IP literal or a configured server."""

from copy import deepcopy

import pytest

from opennv_rosetta import ConfigError, dhcp_relay, parse, translate, validate

HEADER = "feature dhcp\n"
ROOT = "opennv-rosetta:device"


def scope(name="Ethernet1/10", server="localhost", client=None, target=None):
    body = f"interface {name}\n"
    if client:
        body += f" vrf member {client}\n"
    body += f" ip dhcp relay address {server}"
    if target:
        body += f" use-vrf {target}"
    return body + "\n"


@pytest.mark.parametrize("name", ["Vlan123", "Ethernet1/10", "Ethernet1/2/1"])
@pytest.mark.parametrize("target", [None, "SERVICES"])
def test_preserve_local_destination(name, target):
    source = HEADER + scope(name, target=target)
    candidate = parse("nxos", source)
    row = candidate[ROOT]["dhcp-relay"]["relay"][0]
    assert row["local-guest"] is True and "servers" not in row
    assert row.get("server-vrf") == target
    result = translate("nxos", candidate)
    assert result.count("feature dhcp") == 1
    assert source in result
    assert parse("nxos", result) == candidate
    relay = dhcp_relay.parse("nxos", source)
    assert dhcp_relay.parse("nxos", dhcp_relay.render("nxos", relay)) == relay
    with pytest.raises(ConfigError):
        dhcp_relay.render("eos", relay)


def test_two_client_vrfs_same_server_and_one_remote_relay():
    source = (
        HEADER
        + scope("Vlan120", client="BLUE", target="SERVICES")
        + scope("Vlan121", client="SERVICES")
        + scope("Vlan122", server="198.51.100.12", target="GREEN")
    )
    candidate = parse("nxos", source)
    result = translate("nxos", candidate)
    assert result.count("localhost") == 2 and result.count("use-vrf SERVICES") == 1
    assert result.count("vrf member BLUE") == 1
    assert parse("nxos", result) == candidate


@pytest.mark.parametrize(
    "bad",
    [
        scope(),
        HEADER + scope(server="127.0.0.1"),
        HEADER + scope(server="localhost.localdomain"),
        HEADER + scope(server="LOCALHOST"),
        HEADER + scope("Vlan4095"),
        HEADER + scope("loopback0"),
        HEADER + scope().replace(" ip dhcp", " switchport\n ip dhcp"),
        HEADER + scope() + " ip dhcp relay address localhost\n",
        HEADER + scope() + " ip dhcp relay address 192.0.2.2\n",
        HEADER + scope(server="192.0.2.3") + " ip dhcp relay address localhost\n",
        HEADER + scope(target="RED") + scope("Vlan77", target="BLUE"),
        HEADER + scope(client="RED") + scope("Vlan77", client="BLUE"),
        HEADER + scope() + scope("Vlan77", target="BLUE"),
    ],
)
def test_reject_ambiguous_unsupported_and_pre_migration_variants(bad):
    with pytest.raises(ConfigError):
        parse("nxos", bad)


@pytest.mark.parametrize(
    "changed",
    [
        {"local-guest": False},
        {"local-guest": 1},
        {"local-guest": "true"},
        {"servers": ["192.0.2.2"]},
        {"profile": "eos"},
        {"interface-vrf": "CLIENT"},
    ],
)
def test_mutations_cannot_turn_keyword_into_remote_relay(changed):
    candidate = parse("nxos", HEADER + scope())
    modified = deepcopy(candidate)
    modified[ROOT]["dhcp-relay"]["relay"][0].update(changed)
    with pytest.raises(ConfigError):
        validate(modified)
    assert translate("nxos", candidate).count("localhost") == 1
