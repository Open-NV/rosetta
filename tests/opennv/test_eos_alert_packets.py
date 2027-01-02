import pytest

from lab.eos.link.alert_packets import syslog, trap


def _length(size):
    if size < 0x80:
        return bytes((size,))
    raw = size.to_bytes((size.bit_length() + 7) // 8, "big")
    return bytes((0x80 | len(raw),)) + raw


def _tlv(tag, value):
    return bytes((tag,)) + _length(len(value)) + value


def _integer(value):
    size = max(1, (value.bit_length() + 8) // 8)
    return _tlv(0x02, value.to_bytes(size, "big", signed=True))


def _oid(arcs):
    encoded = bytearray()
    values = [40 * arcs[0] + arcs[1], *arcs[2:]]
    for value in values:
        chunks = [value & 0x7F]
        value >>= 7
        while value:
            chunks.append(0x80 | (value & 0x7F))
            value >>= 7
        encoded.extend(reversed(chunks))
    return _tlv(0x06, bytes(encoded))


TRAP_BINDING = (1, 3, 6, 1, 6, 3, 1, 1, 4, 1, 0)
LINK_DOWN = (1, 3, 6, 1, 6, 3, 1, 1, 5, 3)
LINK_UP = (1, 3, 6, 1, 6, 3, 1, 1, 5, 4)
IFINDEX = (1, 3, 6, 1, 2, 1, 2, 2, 1, 1)


def _varbind(name, value):
    return _tlv(0x30, _oid(name) + value)


def _packet(notification=LINK_DOWN, indices=(2,), community=b"public"):
    bindings = [_varbind(TRAP_BINDING, _oid(notification))]
    bindings.extend(_varbind(IFINDEX + (index,), _integer(index)) for index in indices)
    pdu = _integer(0) + _integer(0) + _integer(0) + _tlv(0x30, b"".join(bindings))
    body = _integer(1) + _tlv(0x04, community) + _tlv(0xA7, pdu)
    return _tlv(0x30, body)


@pytest.mark.parametrize(
    ("notification", "expected"), [(LINK_DOWN, (2, "down")), (LINK_UP, (2, "up"))]
)
def test_trap_decodes_link_notifications(notification, expected):
    assert trap(_packet(notification), b"public") == expected


def test_trap_ignores_unrelated_notification():
    assert trap(_packet((1, 3, 6, 1, 4, 1, 999, 0, 1)), b"public") is None


@pytest.mark.parametrize(
    "packet,community",
    [
        (_packet(), b"private"),
        (_packet(indices=()), b"public"),
        (_packet(indices=(2, 2)), b"public"),
        (_packet().replace(_oid(TRAP_BINDING), _oid(LINK_DOWN + (1,))), b"public"),
        (_packet(indices=(2, 3)), b"public"),
        (_packet() + b"x", b"public"),
        (b"\x30\x82\x00", b"public"),
    ],
)
def test_trap_rejects_bad_or_incomplete_link_packets(packet, community):
    with pytest.raises(ValueError):
        trap(packet, community)


def test_trap_rejects_ifindex_value_that_disagrees_with_oid():
    bindings = _varbind(TRAP_BINDING, _oid(LINK_DOWN)) + _varbind(IFINDEX + (2,), _integer(3))
    pdu = _integer(0) + _integer(0) + _integer(0) + _tlv(0x30, bindings)
    packet = _tlv(0x30, _integer(1) + _tlv(0x04, b"public") + _tlv(0xA7, pdu))
    with pytest.raises(ValueError):
        trap(packet, b"public")


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (
            b"<134>Jan  1 00:00:00 switch %LINEPROTO-5-UPDOWN: Line protocol on "
            b"Interface Ethernet1 (VRF default), changed state to down",
            (1, "down"),
        ),
        (
            b"%LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet4, changed state to up",
            (4, "up"),
        ),
    ],
)
def test_syslog_decodes_link_alert(message, expected):
    assert syslog(message) == expected


def test_syslog_ignores_unrelated_message():
    assert syslog(b"<134>Jan  1 host %LINK-3-UPDOWN: changed") is None


@pytest.mark.parametrize(
    "message",
    [
        b"%LINEPROTO-5-UPDOWN: Line protocol on Interface EthernetX, changed state to down",
        b"%LINEPROTO-5-UPDOWN: Interface Ethernet1 is down",
        b"%LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet1 (VRF default, changed state to down",
    ],
)
def test_syslog_rejects_malformed_link_alert(message):
    with pytest.raises(ValueError):
        syslog(message)
