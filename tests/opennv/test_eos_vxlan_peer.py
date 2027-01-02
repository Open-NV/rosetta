"""Exercise the VXLAN peer exchange with in-memory fake packet sockets."""

import pytest

from lab.eos.vxlan import peer
from lab.eos.vxlan.wire import unwrap, wrap

MAC = b"\x02\0\0\0\0\x01"
GATEWAY = b"\x02\0\0\0\0\x02"


class FakeSocket:
    def __init__(self, name, harness):
        self.name = name
        self.harness = harness
        self.queue = []

    def send(self, data):
        self.harness.sent(self, data)
        return len(data)

    def recvfrom(self, _size):
        return self.queue.pop(0), ("fake", 0, 0)


class Harness:
    def __init__(self, kind, translated, fault=None):
        self.kind = kind
        self.translated = translated
        self.fault = fault
        self.links = [FakeSocket(name, self) for name in peer.PORTS]
        self.responses = 0

    def sent(self, sock, data):
        if self.kind == "unmapped" and self.fault != "leak":
            return
        if self.fault == "missing":
            return
        payload = unwrap(data)[3] if sock is self.links[0] else data
        marker_end = payload.index(peer.MARK) + len(peer.MARK) + len(self.kind)
        vlan = payload[marker_end]
        if self.kind in ("inbound", "unmapped"):
            self.links[peer.ACCESS[vlan]].queue.append(payload)
            return
        dests = [peer.REMOTE[vlan]]
        if self.translated and (self.kind == "flood" or self.fault == "extra-peer"):
            dests.append(peer.SECOND)
        for destination in dests:
            target = self.links[0]
            vni = peer.VNI[vlan]
            if self.responses == 0:
                if self.fault == "wrong-vni":
                    vni = peer.VNI[130 if vlan == 120 else 120]
                if self.fault == "wrong-link":
                    target = self.links[1]
                if self.fault == "unknown-peer":
                    destination = "192.0.2.77"
            frame = wrap(payload, GATEWAY, MAC, peer.VTEP, destination, vni)
            target.queue.append(frame)
            if self.fault == "duplicate" and self.responses == 0:
                target.queue.append(frame)
            self.responses += 1


def install(monkeypatch, harness):
    ticks = [0.0]

    def fake_select(readers, _writers, _errors, timeout):
        ready = [sock for sock in readers if sock.queue]
        if not ready:
            ticks[0] += timeout
        return ready, [], []

    monkeypatch.setattr(peer.select, "select", fake_select)
    monkeypatch.setattr(peer.socket, "PACKET_OUTGOING", 4, raising=False)
    monkeypatch.setattr(peer.time, "monotonic", lambda: ticks[0])
    monkeypatch.setattr(peer.time, "sleep", lambda _seconds: None)
    return harness.links


@pytest.mark.parametrize("translated", [False, True])
@pytest.mark.parametrize("kind", ["flood", "inbound", "unmapped", "return"])
def test_exchange_delivers_expected_frames_in_both_modes(monkeypatch, kind, translated):
    harness = Harness(kind, translated)
    links = install(monkeypatch, harness)
    expected = 12 if kind == "flood" and translated else 6 if kind != "unmapped" else 0
    assert peer.exchange(links, kind, MAC, GATEWAY, translated) == expected


@pytest.mark.parametrize(
    "kind,fault",
    [
        ("flood", "wrong-vni"),
        ("flood", "wrong-link"),
        ("flood", "unknown-peer"),
        ("flood", "duplicate"),
        ("inbound", "missing"),
        ("unmapped", "leak"),
        ("return", "extra-peer"),
    ],
)
def test_reject_incorrect_delivery(monkeypatch, kind, fault):
    links = install(monkeypatch, Harness(kind, True, fault))
    with pytest.raises(ValueError, match="wrong link|missing"):
        peer.exchange(links, kind, MAC, GATEWAY, True)
