from __future__ import annotations

from copy import deepcopy

import pytest

from lab.eos.lacp import invoke, minimum


def eos_objects(wanted=(2, 3)):
    actor = {
        "systemId": "6000,02-00-00-17-00-01",
        "portChannels": {"Port-Channel17": {"interfaces": {}}},
    }
    partner = {"portChannels": {"Port-Channel17": {"interfaces": {}}}}
    for number in (2, 3):
        active = number in wanted
        item = {
            "actorPortStatus": "bundled" if active else "individual",
            "partnerSystemId": "FFFF,02-00-00-17-00-01",
            "actorPortId": number,
            "partnerPortId": number - 1,
            "actorPortPriority": invoke.PRIORITY[number],
            "partnerPortPriority": 255,
            "actorOperKey": "0x0011",
            "partnerOperKey": "0x000f",
            "actorPortState": dict(invoke.STATE),
            "partnerPortState": dict(invoke.STATE),
        }
        if not active:
            item["actorPortState"]["collecting"] = False
            item["actorPortState"]["distributing"] = False
            item["partnerPortState"]["collecting"] = False
            item["partnerPortState"]["distributing"] = False
        actor["portChannels"]["Port-Channel17"]["interfaces"][f"Ethernet{number}"] = item
        partner["portChannels"]["Port-Channel17"]["interfaces"][f"Ethernet{number}"] = deepcopy(
            item
        )

    status = {
        "interfaceStatuses": {
            "Port-Channel17": {
                "vlanInformation": {"interfaceMode": "routed"},
                "lineProtocolStatus": "up" if wanted else "lowerLayerDown",
                "linkStatus": "connected" if wanted else "notconnect",
            }
        }
    }
    return actor, partner, status


def bond_output(wanted=(2, 3)):
    carrier = "up" if wanted else "down"
    prefix = (
        "Bonding Mode: IEEE 802.3ad Dynamic link aggregation\n"
        "LACP rate: fast\n"
        f"MII Status: {carrier}\n"
        f"System MAC address: {invoke.BOND_MAC}\n"
    )
    if wanted:
        prefix += f"Number of ports: {len(wanted)}\nPartner Key: 17\n"
    parts = []
    for number in (2, 3):
        active = number in wanted
        state = "up" if active else "down"
        extra = ""
        if active:
            extra = (
                "port state: 63\nport state: 63\n"
                "system priority: 65535\nsystem priority: 24576\n"
                f"port number: {number - 1}\nport number: {number}\n"
                f"port priority: 255\nport priority: {invoke.PRIORITY[number]}\n"
            )
        parts.append(f"Slave Interface: labsw{number}\nMII Status: {state}\n{extra}")
    return prefix + "".join(parts)


def test_eos_projection_accepts_two_members_and_single_member_states():
    for wanted in ((2, 3), (3,), (2,), ()):
        result = invoke.project_eos(*eos_objects(wanted), wanted)
        assert result["actor_collecting_distributing"] == list(wanted)
        assert result["partner_collecting_distributing"] == list(wanted)
        assert result["line_protocol"] == ("up" if wanted else "lowerLayerDown")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda actor, partner, status: actor.update(systemId="6001,02-00-00-17-00-01"),
        lambda actor, partner, status: actor["portChannels"]["Port-Channel17"]["interfaces"][
            "Ethernet2"
        ].update(actorPortPriority=7777),
        lambda actor, partner, status: actor["portChannels"]["Port-Channel17"]["interfaces"][
            "Ethernet2"
        ].update(actorOperKey="0x0012"),
        lambda actor, partner, status: actor["portChannels"]["Port-Channel17"]["interfaces"][
            "Ethernet2"
        ]["actorPortState"].update(collecting=False),
        lambda actor, partner, status: actor["portChannels"]["Port-Channel17"]["interfaces"][
            "Ethernet2"
        ]["actorPortState"].update(defaulted=True),
        lambda actor, partner, status: status["interfaceStatuses"]["Port-Channel17"].update(
            linkStatus="notconnect"
        ),
    ],
    ids=("identity", "priority", "key", "collecting", "stale-bit", "carrier"),
)
def test_eos_projection_rejects_inconsistent_member_or_aggregate(mutate):
    actor, partner, status = eos_objects()
    mutate(actor, partner, status)
    with pytest.raises(invoke.peer.CheckError):
        invoke.project_eos(actor, partner, status, (2, 3))


def test_eos_projection_rejects_inactive_member_still_bundled():
    actor, partner, status = eos_objects((3,))
    actor["portChannels"]["Port-Channel17"]["interfaces"]["Ethernet2"]["actorPortStatus"] = (
        "bundled"
    )
    with pytest.raises(invoke.peer.CheckError, match="inactive port"):
        invoke.project_eos(actor, partner, status, (3,))


def test_bond_projection_accepts_aggregate_and_withdrawn_member():
    assert invoke.project_bond(bond_output(), (2, 3)) == [2, 3]
    assert invoke.project_bond(bond_output((3,)), (3,)) == [3]
    assert invoke.project_bond(bond_output(()), ()) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda text: text.replace(invoke.BOND_MAC, "02:00:00:17:00:02"),
        lambda text: text.replace("port priority: 4096", "port priority: 4097"),
        lambda text: text.replace("Partner Key: 17", "Partner Key: 18"),
        lambda text: text.replace("port state: 63", "port state: 61", 1),
        lambda text: text.replace("MII Status: up\n", "MII Status: down\n", 1),
    ],
    ids=("identity", "priority", "key", "collecting-state", "carrier"),
)
def test_bond_projection_rejects_inconsistent_peer_state(mutate):
    with pytest.raises(invoke.peer.CheckError):
        invoke.project_bond(mutate(bond_output()), (2, 3))


def test_bond_projection_rejects_inactive_member_with_carrier():
    stale = bond_output((3,)).replace(
        "Slave Interface: labsw2\nMII Status: down\n",
        "Slave Interface: labsw2\nMII Status: up\n",
    )
    with pytest.raises(invoke.peer.CheckError, match="withdrawn member"):
        invoke.project_bond(stale, (3,))


def test_ping_requires_one_well_formed_three_packet_summary(monkeypatch):
    monkeypatch.setattr(
        invoke,
        "execute",
        lambda *args, **kwargs: "3 packets transmitted, 2 packets received, 33% packet loss\n",
    )
    assert invoke.ping("owned", invoke.FAR, "labsw4", "192.0.2.106") == 2

    monkeypatch.setattr(
        invoke,
        "execute",
        lambda *args, **kwargs: (
            "3 packets transmitted, 2 packets received\n3 packets transmitted, 3 packets received\n"
        ),
    )
    with pytest.raises(invoke.peer.CheckError, match="missing ICMP result"):
        invoke.ping("owned", invoke.FAR, "labsw4", "192.0.2.106")


def test_minimum_down_details_requires_two_member_threshold_and_one_live_peer():
    status = {
        "interfaceStatuses": {
            "Port-Channel17": {
                "vlanInformation": {"interfaceMode": "routed"},
                "lineProtocolStatus": "lowerLayerDown",
                "linkStatus": "notconnect",
            }
        }
    }
    assert minimum.down_details(status, [{"BROADCAST"}, {"BROADCAST", "UP", "LOWER_UP"}]) == {
        "line_protocol": "lowerLayerDown",
        "link_status": "notconnect",
        "peer_admin_up": [3],
    }


@pytest.mark.parametrize(
    "field,value,flags",
    [
        ("lineProtocolStatus", "up", [{"BROADCAST"}, {"UP", "LOWER_UP"}]),
        ("linkStatus", "connected", [{"BROADCAST"}, {"UP", "LOWER_UP"}]),
        ("interfaceMode", "bridged", [{"BROADCAST"}, {"UP", "LOWER_UP"}]),
        ("lineProtocolStatus", "down", [{"UP"}, {"UP", "LOWER_UP"}]),
        ("lineProtocolStatus", "down", [{"BROADCAST"}, {"BROADCAST"}]),
    ],
    ids=("threshold", "link", "mode", "first-peer-up", "second-peer-down"),
)
def test_minimum_down_details_rejects_wrong_threshold_or_member_flags(field, value, flags):
    status = {
        "interfaceStatuses": {
            "Port-Channel17": {
                "vlanInformation": {"interfaceMode": "routed"},
                "lineProtocolStatus": "lowerLayerDown",
                "linkStatus": "notconnect",
            }
        }
    }
    if field == "interfaceMode":
        status["interfaceStatuses"]["Port-Channel17"]["vlanInformation"][field] = value
    else:
        status["interfaceStatuses"]["Port-Channel17"][field] = value
    with pytest.raises(invoke.peer.CheckError):
        minimum.down_details(status, flags)
