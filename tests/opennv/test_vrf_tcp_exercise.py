"""Exercise the four TCP clients without an emulator or a live interface."""

import pytest

from lab.c8000v import vrf_tcp_peer as peer

PORTS = {10: 5000, 20: 5001, 30: 5000, 40: 5000}


def exercise(monkeypatch, fault=None):
    trunk = peer.trunk
    # Model one read queue per emulated NIC. Let the real receiver decide
    # whether the ARP frames, empty TCP ACKs and tagged data count.
    queues = [[], []]
    steps = iter(peer.ORDER)
    now = 0.0

    class Link:
        def __init__(self, side):
            self.side = side

        def send(self, packet):
            offset = 16 if self.side == peer.LAN else 12
            if packet[offset : offset + 2] == b"\x08\x06":
                vlan = int.from_bytes(packet[14:16], "big") if self.side == peer.LAN else 0
                assert packet == trunk.arp(vlan)
                if fault != "arp" or vlan != 40:
                    mac = peer.edge.ROUTER_MAC[self.side]
                    host = packet[6:12]
                    body = packet[offset + 8 :]
                    queues[self.side].append(
                        host
                        + mac
                        + trunk.tag(vlan)
                        + trunk.ARP
                        + b"\0\2"
                        + mac
                        + body[18:22]
                        + host
                        + body[8:12]
                    )
                return len(packet)
            vlan, step = next(steps)
            assert self.side == (peer.WAN if step in peer.REPLIES else peer.LAN)
            port = PORTS[10] if fault == "collision" else PORTS[vlan]
            assert packet == peer.frame(vlan, step, port, routed=False)
            routed = peer.frame(vlan, step, port, routed=True)
            if (vlan, step) == (30, "syn") and fault == "pool":
                routed = peer.frame(40, step, port, routed=True)
            if (vlan, step) == (40, "syn-ack") and fault == "drop":
                return len(packet)
            if (vlan, step) == (20, "response"):
                if fault == "vlan":
                    routed = routed[:12] + trunk.tag(10) + routed[16:]
                if fault == "mac":
                    routed = trunk.MAC[10] + routed[6:]
            queues[1 - self.side].append(routed)
            if fault == "late" and (vlan, step) == (40, "close-ack"):
                queues[1 - self.side].append(routed)
            return len(packet)

        def recv(self, size):
            return queues[self.side].pop(0)

    def select(readers, writers, errors, timeout):
        nonlocal now
        ready = [link for link in readers if queues[link.side]]
        if not ready:
            now += timeout
        return ready, [], []

    monkeypatch.setattr(trunk.select, "select", select)
    monkeypatch.setattr(trunk.time, "monotonic", lambda: now)
    report = peer.initial(b"test")
    peer.exercise([Link(0), Link(1)], report)
    assert next(steps, None) is None
    return peer.replay(peer.edge.encode(report), b"test")


def test_same_port_on_distinct_pool_addresses(monkeypatch):
    result = exercise(monkeypatch)
    assert result["arp_confirmed"] == [0, 10, 20, 30, 40]
    assert result["bindings"] == [
        [10, "198.51.100.1", 5000],
        [20, "198.51.100.1", 5001],
        [30, "198.51.100.31", 5000],
        [40, "198.51.100.41", 5000],
    ]
    assert len(result["observed"]) == 36


@pytest.mark.parametrize(
    "fault, error",
    [
        ("arp", "missing tagged LAN"),
        ("pool", "wrong public address"),
        ("collision", "same public endpoint"),
        ("vlan", "wrong TCP session"),
        ("mac", "wrong TCP session"),
        ("drop", "missing translated TCP"),
        ("late", "late or duplicate"),
    ],
)
def test_reject_broken_tcp_exchanges(monkeypatch, fault, error):
    with pytest.raises(ValueError, match=error):
        exercise(monkeypatch, fault)
