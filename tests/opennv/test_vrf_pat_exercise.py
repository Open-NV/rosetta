"""Deterministic link simulation for the isolated VRF PAT exchange."""

import pytest

from lab.c8000v import vrf_pat_peer as peer

ALLOCATED = {10: 5062, 20: 5063}


class FakeLink:
    def __init__(self, side, behavior="normal"):
        self.side = side
        self.behavior = behavior
        self.inbox = []
        self.other = None

    def send(self, data):
        # Answer the ARP requests from the three lab endpoints.
        if (data[12:14] == b"\x81\x00" and data[16:18] == b"\x08\x06") or data[
            12:14
        ] == b"\x08\x06":
            offset = 16 if data[12:14] == b"\x81\x00" else 12
            if (
                data[offset : offset + 2] == b"\x08\x06"
                and data[offset + 8 : offset + 10] == b"\0\1"
            ):
                vlan = int.from_bytes(data[14:16], "big") & 0x0FFF if offset == 16 else 0
                if self.behavior == "arp_timeout" and vlan == 20:
                    return len(data)
                router = peer.edge.ROUTER_MAC[peer.LAN if vlan else peer.WAN]
                host = peer.MAC[vlan]
                client_ip = peer.socket.inet_aton(peer.CLIENT if vlan else peer.edge.REMOTE)
                gateway_ip = peer.socket.inet_aton("192.0.2.1" if vlan else peer.edge.PUBLIC)
                self.inbox.append(
                    host
                    + router
                    + peer.tag(vlan)
                    + peer.ARP
                    + b"\0\2"
                    + router
                    + gateway_ip
                    + host
                    + client_ip
                )
                return len(data)

        if b"vrf-" not in data:
            return len(data)
        tagged = data[12:14] == b"\x81\x00"
        vlan = int.from_bytes(data[14:16], "big") & 0x0FFF if tagged else None
        if self.side == peer.LAN and vlan in (10, 20):
            target_vlan = vlan
            target_port = ALLOCATED[target_vlan]
            response = peer.frame(target_vlan, False, target_port, routed=True)
            destination = self.other
        elif self.side == peer.WAN:
            dport = int.from_bytes(data[36:38], "big")
            target_vlan = next((v for v, p in ALLOCATED.items() if p == dport), 10)
            if dport == peer.unused(list(ALLOCATED.values())):
                if self.behavior == "leak":
                    self.other.inbox.append(peer.frame(10, True, dport, routed=True))
                return len(data)
            response = peer.frame(target_vlan, True, ALLOCATED[target_vlan], routed=True)
            destination = self.other
        else:
            return len(data)

        if self.behavior == "missing_reply" and target_vlan == 10 and self.side == peer.WAN:
            return len(data)
        if self.behavior == "swap_vlan" and target_vlan == 10 and self.side == peer.WAN:
            response = peer.frame(20, True, ALLOCATED[20], routed=True)
        elif self.behavior == "wrong_port" and target_vlan == 10:
            response = peer.frame(10, self.side == peer.WAN, ALLOCATED[10] + 1, routed=True)
        elif self.behavior == "wrong_mac" and target_vlan == 10 and self.side == peer.WAN:
            response = bytes([response[0] ^ 1]) + response[1:]
        elif self.behavior == "missing_vlan" and target_vlan == 10 and self.side == peer.WAN:
            response = response[:12] + response[16:]
        destination.inbox.append(response)
        if self.behavior == "late" and self.side == peer.WAN and target_vlan == 10:
            destination.inbox.append(response)
        return len(data)

    def recv(self, _size):
        return self.inbox.pop(0)


def _links(behavior="normal"):
    lan, wan = FakeLink(peer.LAN, behavior), FakeLink(peer.WAN, behavior)
    lan.other, wan.other = wan, lan
    return [lan, wan]


def _run(monkeypatch, behavior="normal"):
    links = _links(behavior)
    now = [0.0]

    def fake_select(readers, _writers, _errors, timeout):
        ready = [link for link in readers if link.inbox]
        if not ready:
            now[0] += timeout or 0
        return ready, [], []

    monkeypatch.setattr(peer.select, "select", fake_select)
    monkeypatch.setattr(peer.time, "monotonic", lambda: now[0])
    report = {"ports": [0, 0], "observed": [], "complete": False}
    peer.exercise(links, report)
    return report


def test_exercise_accepts_arp_and_both_identical_client_tuples(monkeypatch):
    report = _run(monkeypatch)
    assert report["arp_confirmed"] == [0, 10, 20]
    assert report["ports"] == [ALLOCATED[10], ALLOCATED[20]]
    assert report["complete"] is True
    assert [(row[0], row[1]) for row in report["observed"]] == [
        (10, "request"),
        (20, "request"),
        (20, "reply"),
        (10, "reply"),
    ]


@pytest.mark.parametrize(
    "behavior,error",
    [
        ("swap_vlan", "wrong address"),
        ("wrong_port", "one public port"),
        ("wrong_mac", "wrong address"),
        ("missing_vlan", "unexpected VLAN"),
        ("missing_reply", "no translated packet"),
        ("leak", "unassigned public port"),
        ("arp_timeout", "missing tagged LAN or WAN ARP"),
        ("late", "late or duplicate"),
    ],
)
def test_exercise_fails_closed_on_wrong_or_missing_forwarding(monkeypatch, behavior, error):
    with pytest.raises(ValueError, match=error):
        _run(monkeypatch, behavior)
