"""Exercise both lab observers using independently encoded datagrams and a fake clock."""

import struct
from ipaddress import IPv4Network
from types import SimpleNamespace

import pytest

from lab.eos.rip.export import peer_worker as eos
from lab.vyos.rip_export import export_peer as vyos

P24 = "203.0.113.0/24"
P25 = "198.51.100.128/25"
OTHER = "198.18.5.0/24"
FULL_REQUEST = bytes.fromhex("01 02 00 00") + bytes(19) + b"\x10"


def response(*routes):
    data = b"\x02\x02\x00\x00"
    for prefix, metric in routes:
        network = IPv4Network(prefix)
        data += struct.pack(
            "!HH4s4sII", 2, 0, network.network_address.packed, network.netmask.packed, 0, metric
        )
    return data


class Channel:
    def __init__(self, monkeypatch, worker, *frames):
        self.router = ("192.0.2.101" if worker is eos else "192.0.2.1", 520)
        self.frames = list(frames)
        self.clock = 1
        self.blocking = True
        self.requests = 0
        monkeypatch.setattr(worker, "select", SimpleNamespace(select=self.select))
        monkeypatch.setattr(worker, "time", SimpleNamespace(monotonic=lambda: self.clock))

    def setblocking(self, flag):
        self.blocking = flag

    def select(self, inputs, _write, _error, timeout):
        assert inputs == [self] and 0 <= timeout <= 1
        self.clock += timeout
        return ([self] if self.frames else [], [], [])

    def recvfrom(self, length):
        assert length == 505
        if not self.blocking:
            # No packets buffered across a commit in these simulated windows.
            raise BlockingIOError
        frame = self.frames.pop(0)
        if isinstance(frame, tuple):
            return frame
        return frame[:length], self.router

    def sendto(self, data, endpoint):
        assert endpoint == self.router and data == FULL_REQUEST
        self.requests += 1


def test_eos_distinguishes_no_update_live_and_poison_in_independent_frames(monkeypatch):
    first = response((P24, 1), (P25, 10))
    irrelevant = ((first, ("192.0.2.2", 520)), (first, ("192.0.2.101", 519)), FULL_REQUEST)
    assert eos.window(Channel(monkeypatch, eos, *irrelevant), "shutdown", 35) == ("00", [], 0)
    observer = Channel(monkeypatch, eos, *irrelevant, first, response((OTHER, 16), (P25, 15)))
    assert eos.window(observer, "active", 75) == ("11", [], 2)
    observer = Channel(monkeypatch, eos, response((P25, 16)), response((P24, 16)))
    assert eos.window(observer, "withdrawn", 35) == ("00", [P24, P25], 2)


@pytest.mark.parametrize("worker", [eos, vyos])
@pytest.mark.parametrize(
    "fault", ["reachable-forbidden", "duplicate", "short", "version", "metric", "oversize"]
)
def test_observer_rejects_untrustworthy_update_even_after_valid_responses(
    monkeypatch, worker, fault
):
    allowed = response((P24, 1))
    denied = OTHER if worker is eos else P25
    bad = {
        "reachable-forbidden": response((P24, 1), (denied, 15)),
        "duplicate": response((P24, 1), (P24, 16)),
        "short": allowed[:-1],
        "version": b"\x02\x01" + allowed[2:],
        "metric": response((P24, 17)),
        "oversize": allowed + bytes(500),
    }[fault]
    observer = Channel(monkeypatch, worker, allowed, allowed, allowed, bad)
    if worker is eos:
        with pytest.raises((ValueError, eos.rip.WorkerError)):
            eos.window(observer, "active", 75)
    else:
        with pytest.raises((ValueError, vyos.rip_peer.WorkerError)):
            vyos._observe(observer, "24", 18)


@pytest.mark.parametrize(("phase", "wanted", "other"), [("24", P24, P25), ("25", P25, P24)])
def test_vyos_only_counts_expected_source_and_nonreachable_complement(
    monkeypatch, phase, wanted, other
):
    reply = response((wanted, 15), (other, 16))
    wrong_source = (response((other, 1)), ("192.0.2.14", 520))
    observer = Channel(monkeypatch, vyos, FULL_REQUEST, wrong_source, reply, reply, reply)
    assert vyos._observe(observer, phase, 18) == (3, 3, 3, 0)
    assert observer.requests == 9


def test_explicit_poison_required_for_each_withdrawal(monkeypatch):
    empty = response((OTHER, 16))
    observer = Channel(monkeypatch, vyos, empty, empty, empty)
    assert vyos._observe(observer, "withdraw", 18) == (0, 3, 3, 0)
    observer = Channel(monkeypatch, vyos, response((P25, 16)), response((P25, 1)), empty)
    assert vyos._observe(observer, "withdraw", 18) == (1, 2, 3, 1)
    observer = Channel(monkeypatch, eos, empty, response((P25, 16)))
    assert eos.window(observer, "withdrawn", 35) == ("00", [P25], 2)
