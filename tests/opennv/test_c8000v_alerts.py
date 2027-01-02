"""Offline checks for the second-port IOS XE receiver, state controls and rollback."""

import hashlib
import struct

import pytest

from lab.c8000v import alert_peer as peer
from lab.c8000v.rip_peer import checksum, datagram

KEY = b"fixture"
LINK = b"<187>124: %LINK-3-UPDOWN: Interface GigabitEthernet1, changed state to down"
LINE = b"<189>125: %LINEPROTO-5-UPDOWN: Line protocol on Interface GigabitEthernet1, changed state to up"


def frame(proto, data):
    return peer.ETHERNET + datagram(peer.ADDRESSES[:4], peer.ADDRESSES[4:], proto, data, 255, 1)


def udp(data, destination=514):
    header = struct.pack("!HHHH", 49153, destination, len(data) + 8, 0)
    check = checksum(peer.ADDRESSES + b"\0\x11" + header[4:6] + header + data)
    return frame(17, header[:6] + struct.pack("!H", check or 65535) + data)


def trap(direction):
    def item(tag, value):
        return bytes([tag, len(value)]) + value

    # SNMPv2-MIB::snmpTrapOID.0 = linkDown or linkUp, IF-MIB::ifIndex.1 = 1
    ident = bytes.fromhex("060a2b06010603010104010006092b06010603010105") + bytes([direction])
    index = bytes.fromhex("060a2b060102010202010101020101")
    binds = item(48, item(48, ident) + item(48, index))
    pdu = item(167, bytes.fromhex("020101020100020100") + binds)
    return udp(item(48, b"\x02\x01\x01" + item(4, KEY) + pdu), 162)


def test_correlate_only_the_correct_port_and_collector():
    assert peer.decode(trap(3), KEY, 1) == ("snmp", "down")
    assert peer.decode(trap(4), KEY, 1) == ("snmp", "up")
    assert peer.decode(udp(LINK), KEY, 1) == ("link", "down")
    assert peer.decode(udp(LINE), KEY, 1) == ("lineproto", "up")
    assert peer.decode(udp(LINK.replace(b"Ethernet1", b"Ethernet2")), KEY, 1) is None
    assert peer.decode(udp(LINK, 1514), KEY, 1) is None
    assert peer.decode(udp(b"%SYS-5-CONFIG_I: changed"), KEY, 1) is None
    with pytest.raises(ValueError, match="index"):
        peer.decode(trap(3), KEY, 2)
    with pytest.raises(ValueError, match="community"):
        peer.decode(trap(3), b"unrelated", 1)


def test_only_valid_control_probes_count():
    echo = b"\x08\x00\x00\x00\x00\x01\x00\x02"
    packet = frame(1, echo[:2] + struct.pack("!H", checksum(echo)) + echo[4:])
    assert peer.decode(packet, KEY, 1) == ("echo", None)
    with pytest.raises(ValueError, match="probe"):
        peer.decode(packet[:-1] + b"\x03", KEY, 1)


@pytest.mark.parametrize(
    "packet",
    [
        udp(LINK)[:-1],
        udp(LINK)[:-1] + b"x",
        udp(LINK.replace(b"down", b"unknown")),
        b"\x01" + udp(LINK)[1:],
        udp(LINK)[:24] + b"\x00\x00" + udp(LINK)[26:],
    ],
)
def test_never_count_malformed_messages_as_silence(packet):
    with pytest.raises(ValueError):
        peer.decode(packet, KEY, 1)


def report():
    phases = {}
    for name in ("before", "snmp-off", "logging-off", "both-off", "restored"):
        snmp = name not in ("snmp-off", "both-off")
        log = name not in ("logging-off", "both-off")
        phases[name] = {"snmp_enabled": snmp, "logging_enabled": log}
        for state in ("down", "up"):
            phases[name][state] = {
                "confirmed": state,
                "echo": 1,
                "snmp": int(snmp),
                "link": int(log),
                "lineproto": int(log),
            }
    return {
        "phases": phases,
        "ifindex": 1,
        "seconds_per_transition": 15,
        "quiet_seconds": 4,
        "unexpected": [],
        "edge_sha256": hashlib.sha256(b"readback").hexdigest(),
    }


@pytest.mark.parametrize(
    "phase,field,value",
    [
        ("before", "link", 0),
        ("before", "lineproto", 0),
        ("snmp-off", "snmp", 1),
        ("snmp-off", "link", 0),
        ("logging-off", "snmp", 0),
        ("logging-off", "lineproto", 1),
        ("both-off", "echo", 0),
        ("both-off", "snmp", 1),
        ("restored", "snmp", 0),
        ("restored", "link", 2),
        ("restored", "confirmed", "down"),
    ],
)
def test_reject_missing_or_swapped_events_and_dead_collector(phase, field, value):
    result = report()
    peer.verify(result, b"readback")
    result["phases"][phase]["up"][field] = value
    with pytest.raises(ValueError):
        peer.verify(result, b"readback")


def test_require_correct_interface_and_configuration():
    result = report()
    with pytest.raises(ValueError):
        peer.verify(result, b"other")
    result["ifindex"] = True
    with pytest.raises(ValueError):
        peer.verify(result, b"readback")


def test_late_messages_are_recorded_but_never_credited(monkeypatch):
    class Receiver:
        def recv(self, size):
            return udp(LINE)

    ready = iter([([1], [], []), ([], [], [])])
    monkeypatch.setattr(peer.select, "select", lambda *_: next(ready))
    unexpected = []
    counts = peer.observe(Receiver(), KEY, 1, None, 4, unexpected, "before snmp-off/down")
    assert not any(counts.values())
    assert unexpected == [{"window": "before snmp-off/down", "channel": "lineproto", "state": "up"}]
    sample = report()
    sample["unexpected"] = unexpected
    with pytest.raises(ValueError):
        peer.verify(sample, b"readback")


def test_device_assigned_interface_index_can_vary():
    sample = report()
    sample["ifindex"] = 101
    peer.verify(sample, b"readback")
    for value in (0, -1, 2147483648, None, "1"):
        sample["ifindex"] = value
        with pytest.raises(ValueError):
            peer.verify(sample, b"readback")
