"""Deterministic simulated-link coverage for the IOS XE idle NAT exercise."""

import socket
import struct

import pytest

from lab.c8000v import vrf_idle_peer as peer


def background_udp(src="198.51.100.1", dst="255.255.255.255", sport=67, dport=68, payload=b"other"):
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    return (
        b"\xff" * 6
        + peer.edge.ROUTER_MAC[peer.WAN]
        + b"\x08\x00"
        + peer.edge.datagram(socket.inet_aton(src), socket.inet_aton(dst), 17, udp, 64, 1)
    )


class SimLink:
    def __init__(self, side, state):
        self.side = side
        self.state = state

    @property
    def inbox(self):
        return self.state["inbox"][self.side]

    def send(self, data):
        trunk = peer.trunk
        if data[12:14] in (b"\x08\x06", b"\x81\x00") and b"\x08\x06" in data[:24]:
            vlan = int.from_bytes(data[14:16], "big") & 0x0FFF if data[12:14] == b"\x81\x00" else 0
            if data == trunk.arp(vlan):
                mac = peer.edge.ROUTER_MAC[self.side]
                host = data[6:12]
                offset = 12 + len(trunk.tag(vlan))
                body = data[offset + 8 :]
                reply = (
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
                self.state["inbox"][self.side].append(reply)
            return len(data)

        routed = data[12:14] != b"\x81\x00"
        offset = 14 if routed else 18
        payload = data[offset + 28 :]
        label = payload.split(b"vrf-", 1)[-1]
        vlan = int(label[:2])
        phase = label.split(b"-", 2)[-1].decode()
        reply = b"-reply-" in label
        step = next(self.state["steps"])
        assert (self.side, vlan, reply, phase) == step
        expected_port = (
            0 if not reply and phase in ("open", "resume") else self.state["ports"][vlan]
        )
        assert data == peer.frame(vlan, reply, expected_port, routed=False, phase=phase)
        if reply:
            port = int.from_bytes(data[offset + 22 : offset + 24], "big")
        else:
            port = self.state["ports"][vlan]
            if phase == "resume":
                port = self.state["resume_port"]
                self.state["ports"][vlan] = port

        if self.state["fault"] == "background":
            self.state["inbox"][peer.WAN].append(background_udp())
        if phase.startswith("stale"):
            if self.state["fault"] == "stale_delivery":
                response = peer.frame(vlan, True, port, routed=True, phase=phase)
                self.state["inbox"][peer.LAN].append(response)
            elif self.state["fault"] in ("malformed_udp", "unmarked_udp"):
                response = bytearray(peer.frame(vlan, True, port, routed=True, phase=phase))
                if self.state["fault"] == "malformed_udp":
                    response[42] ^= 0x01
                else:
                    response[46:] = b"x" * (len(response) - 46)
                self.state["inbox"][peer.LAN].append(bytes(response))
            return len(data)

        if self.state["fault"] == "drop_green" and vlan == 20 and phase.startswith("control"):
            return len(data)
        if self.state["fault"] == "nat_port_change" and phase == "active-1":
            port += 1
        if self.side == peer.LAN:
            response = peer.frame(vlan, False, port, routed=True, phase=phase)
            destination = peer.WAN
        else:
            response = peer.frame(vlan, True, port, routed=True, phase=phase)
            destination = peer.LAN
        if self.state["fault"] == "wrong_tag" and vlan == 20 and reply:
            response = response[:12] + peer.trunk.tag(10) + response[16:]
        if self.state["fault"] == "wrong_phase" and phase == "early":
            response = peer.frame(vlan, reply, port, routed=True, phase="other")
            destination = peer.LAN if reply else peer.WAN
        self.state["inbox"][destination].append(response)
        if self.state["fault"] == "late" and phase == "resume" and vlan == 10 and reply:
            self.state["inbox"][destination].append(response)
        return len(data)

    def recv(self, _size):
        return self.inbox.pop(0)


def _run(monkeypatch, fault=None, resume_port=5064):
    state = {
        "inbox": [[], []],
        "ports": {10: 5062, 20: 5063},
        "resume_port": resume_port,
        "fault": fault,
        "steps": iter(
            [
                (peer.LAN, 10, False, "open"),
                (peer.LAN, 20, False, "open"),
                (peer.WAN, 20, True, "open"),
                (peer.WAN, 10, True, "open"),
                (peer.WAN, 10, True, "early"),
            ]
            + [
                step
                for i in range(1, 13)
                for step in (
                    (peer.LAN, 20, False, f"active-{i}"),
                    (peer.WAN, 20, True, f"active-{i}"),
                )
            ]
            + [
                step
                for i in (1, 2)
                for step in (
                    (peer.WAN, 10, True, f"stale-{i}"),
                    (peer.WAN, 20, True, f"control-{i}"),
                )
            ]
            + [
                (peer.LAN, 10, False, "resume"),
                (peer.WAN, 20, True, "resume"),
                (peer.WAN, 10, True, "resume"),
            ]
        ),
    }
    now = [0.0]

    def fake_select(readers, _writers, _errors, timeout):
        ready = [link for link in readers if link.inbox]
        if not ready:
            now[0] += timeout or 0
        return ready, [], []

    monkeypatch.setattr(peer.trunk.select, "select", fake_select)
    monkeypatch.setattr(peer.trunk.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(peer.time, "monotonic_ns", lambda: int(now[0] * 1_000_000_000))
    report = peer.initial(b"simulated readback")
    peer.exercise([SimLink(peer.LAN, state), SimLink(peer.WAN, state)], report)
    assert next(state["steps"], None) is None
    return report


@pytest.mark.parametrize("resume_port", [5062, 5064])
def test_idle_peer_resumes_after_stale_timeout_with_same_or_new_port(monkeypatch, resume_port):
    report = _run(monkeypatch, resume_port=resume_port)
    assert report["ports"] == [5062, 5063, resume_port]
    assert report["complete"] is True
    assert report["final_quiet_ms"] == peer.QUIET * 1000
    assert report["events"][4][3] >= 5000
    assert all(row[6] is None for row in report["events"] if row[0].startswith("stale-"))
    assert peer.replay(peer.edge.encode(report), b"simulated readback")["complete"] is True


@pytest.mark.parametrize(
    "fault, message",
    [
        ("stale_delivery", "delivery to an idle public port"),
        ("malformed_udp", "invalid routed datagram"),
        ("unmarked_udp", "wrong PAT payload"),
        ("wrong_tag", "wrong UDP translation"),
        ("late", "unexpected UDP packet"),
        ("wrong_phase", "wrong UDP translation"),
        ("nat_port_change", "wrong UDP translation"),
        ("drop_green", "missing NAT control"),
    ],
)
def test_idle_exercise_fails_closed_on_forwarding_faults(monkeypatch, fault, message):
    with pytest.raises(ValueError, match=message):
        _run(monkeypatch, fault=fault)


def test_idle_replay_rejects_early_probe_or_short_silence(monkeypatch):
    report = _run(monkeypatch)
    capture = b"simulated readback"
    for delta in (-1, 1):
        changed = dict(report)
        changed["events"] = [row[:] for row in report["events"]]
        if delta < 0:
            changed["events"][4][3] = changed["events"][3][4] + 4999
        else:
            stale = next(row for row in changed["events"] if row[0] == "stale-1")
            stale[4] = stale[3] + 2999
        with pytest.raises(ValueError, match="invalid elapsed time"):
            peer.replay(peer.edge.encode(changed), capture)


def test_background_udp_does_not_restart_the_deadline_or_replace_controls(monkeypatch, capsys):
    report = _run(monkeypatch, fault="background")
    assert peer.replay(peer.edge.encode(report), b"simulated readback")["complete"]
    assert "other UDP packets outside test flows 36" in capsys.readouterr().out


def test_unrelated_udp_requires_all_identifiers_to_differ():
    ports = [5062, 5063]
    assert peer.unrelated_udp(background_udp(), ports)
    for packet in (
        background_udp(src="198.51.100.10"),
        background_udp(dst="192.0.2.21"),
        background_udp(sport=9500),
        background_udp(dport=45000),
        background_udp(sport=5062),
        background_udp(dport=5063),
        background_udp(payload=peer.edge.MARKER),
        background_udp()[:-1],
    ):
        assert not peer.unrelated_udp(packet, ports)
