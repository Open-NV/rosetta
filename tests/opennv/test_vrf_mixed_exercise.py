"""Run the same interleaved exchange against private, in-memory Ethernet queues."""

import socket

import pytest

from lab.c8000v import vrf_mixed_peer as lab

PORTS = {10: 5062, 20: 5063}


def run(monkeypatch, fault, phase=""):
    peer = lab.peer
    order = iter(lab.ORDER)
    now = [0.0]

    class Link:
        def __init__(self, side):
            self.side = side
            self.queue = []

        def send(self, data):
            tag = int.from_bytes(data[14:16], "big") if data[12:14] == b"\x81\x00" else 0
            offset = 12 + len(peer.tag(tag))
            if data[offset : offset + 8] == peer.ARP:
                body = data[offset + 8 :]
                host = socket.inet_ntoa(body[8:12])
                assert data[6:12] == lab.HOSTS[tag, host]
                if fault != "missing-arp" or host != lab.CLIENT or tag != 20:
                    mac = lab.edge.ROUTER_MAC[self.side]
                    self.queue.append(
                        body[2:8]
                        + mac
                        + peer.tag(tag)
                        + peer.ARP
                        + b"\x00\x02"
                        + mac
                        + body[18:22]
                        + body[2:12]
                    )
                return len(data)
            kind, vlan = next(order)
            assert tag == (0 if kind in lab.INBOUND else vlan)
            assert data == lab.frame(kind, vlan, PORTS[vlan], routed=False, phase=phase)
            if fault == "silent" and kind == "boundary":
                return len(data)
            if fault == "missing" and kind == "answer":
                return len(data)
            if fault == "swap" and kind == "request":
                vlan = 30 - vlan
            if fault == "wrong-address" and kind == "boundary":
                kind = "reuse"
            port = PORTS[vlan]
            if fault == "collision" and kind == "open":
                port = PORTS[10]
            if fault == "changed-port" and kind == "reuse":
                port += 500
            routed = lab.frame(kind, vlan, port, routed=True, phase=phase)
            output = links[1 - self.side]
            output.queue.append(routed)
            if fault == "late" and kind == "again" and vlan == 10:
                output.queue.append(routed)
            return len(data)

        def recv(self, _size):
            return self.queue.pop(0)

    def select(readers, _write, _error, remaining):
        ready = [link for link in readers if link.queue]
        if not ready:
            now[0] += remaining
        return ready, [], []

    links = [Link(peer.LAN), Link(peer.WAN)]
    monkeypatch.setattr(peer.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(peer.select, "select", select)
    report = lab.initial(b"filtered")
    lab.exercise(links, report, phase=phase)
    assert next(order, None) is None
    return report


@pytest.mark.parametrize("fault,control", [(None, "untranslated"), ("silent", "silent")])
def test_same_source_port_stays_distinct_across_both_vrfs(monkeypatch, fault, control):
    report = run(monkeypatch, fault)
    assert report == lab.expected([5062, 5063], [control, control], b"filtered")
    assert report["arp_confirmed"] == 7


@pytest.mark.parametrize(
    "fault,error",
    [
        ("missing-arp", "ARP"),
        ("swap", "Wrong delivery"),
        ("collision", "separate public PAT ports"),
        ("missing", "Missing answer"),
        ("wrong-address", "Wrong delivery"),
        ("changed-port", "Wrong delivery"),
        ("late", "Duplicate or late"),
    ],
)
def test_fail_on_an_unexpected_packet_or_binding(monkeypatch, fault, error):
    with pytest.raises(ValueError, match=error):
        run(monkeypatch, fault)


def test_acl_changes_do_not_reuse_previous_packet_evidence(monkeypatch):
    expected = lab.expected_filter([5062, 5063], b"filtered")
    for row in expected["phases"]:
        fault = "silent" if row["outbound_acl"] else None
        report = run(monkeypatch, fault, row["phase"])
        assert report == row["packets"]
    digests = [row["packets"]["observed"][0][2] for row in expected["phases"]]
    assert len(set(digests)) == 3


@pytest.mark.parametrize("vlan", [10, 20])
def test_udp_acl_boundary_and_reverse_destination(vlan):
    for kind, source, port in (
        ("boundary", "192.0.2.127", 45000),
        ("open", "198.51.100.1", PORTS[vlan]),
        ("answer", lab.static.PUBLIC[vlan], 45000),
    ):
        routed = lab.frame(kind, vlan, PORTS[vlan], routed=True)
        assert routed[12:14] == b"\x08\x00"
        assert socket.inet_ntoa(routed[26:30]) == source
        assert int.from_bytes(routed[34:36], "big") == port
        assert socket.inet_ntoa(routed[30:34]) == "198.51.100.10"
    for kind, destination in (("request", "192.0.2.21"), ("return", "192.0.2.128")):
        routed = lab.frame(kind, vlan, PORTS[vlan], routed=True)
        assert routed[12:16] == lab.peer.tag(vlan)
        assert socket.inet_ntoa(routed[34:38]) == destination
        assert int.from_bytes(routed[40:42], "big") == 45000
