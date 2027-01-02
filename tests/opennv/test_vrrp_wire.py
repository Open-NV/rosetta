import ipaddress
import struct

import pytest

from lab.eos.vrrp.wire import MCAST_MAC, PEERS, Wire, checksum, classify


def advertisement(side="left", priority=None):
    source, expected = PEERS[side]
    priority = expected if priority is None else priority
    vrrp = bytearray(
        struct.pack(
            "!BBBBBBH4s8s",
            0x21,
            42,
            priority,
            1,
            0,
            1,
            0,
            ipaddress.IPv4Address("192.0.2.100").packed,
            b"\0" * 8,
        )
    )
    vrrp[6:8] = struct.pack("!H", checksum(vrrp))
    ip = bytearray(
        struct.pack(
            "!BBHHHBBH4s4s",
            0x45,
            0,
            40,
            9,
            0,
            255,
            112,
            0,
            ipaddress.IPv4Address(source).packed,
            ipaddress.IPv4Address("224.0.0.18").packed,
        )
    )
    ip[10:12] = struct.pack("!H", checksum(ip))
    frame = MCAST_MAC + bytes.fromhex("00005e00012a") + b"\x08\x00" + bytes(ip) + bytes(vrrp)
    return frame.ljust(60, b"\0")


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize("priority", [None, 0])
def test_accepts_only_pinned_vrrp_advertisements(side, priority):
    assert classify(advertisement(side, priority), side)


def test_rejects_other_side_and_invalid_ip_or_vrrp_checksums():
    frame = advertisement("left")
    assert not classify(frame, "right")
    bad_ip = bytearray(frame)
    bad_ip[24] ^= 1
    assert not classify(bytes(bad_ip), "left")
    bad_vrrp = bytearray(frame)
    bad_vrrp[40] ^= 1
    assert not classify(bytes(bad_vrrp), "left")


@pytest.mark.parametrize("offset,value", [(22, 64), (23, 17), (14, 0x46), (20, 0x20), (35, 43)])
def test_rejects_wrong_ttl_protocol_options_fragment_and_group(offset, value):
    frame = bytearray(advertisement())
    frame[offset] = value
    if 14 <= offset < 34:
        frame[24:26] = b"\x00\x00"
        frame[24:26] = struct.pack("!H", checksum(frame[14:34]))
    else:
        frame[40:42] = bytes(2)
        frame[40:42] = struct.pack("!H", checksum(frame[34:54]))
    assert not classify(bytes(frame), "left")


def test_rejects_bad_source_vip_and_nonzero_trailing_payload():
    frame = bytearray(advertisement())
    frame[26:30] = ipaddress.IPv4Address("192.0.2.99").packed
    frame[24:26] = bytes(2)
    frame[24:26] = struct.pack("!H", checksum(frame[14:34]))
    assert not classify(bytes(frame), "left")
    frame = bytearray(advertisement())
    frame[-1] = 1
    assert not classify(bytes(frame), "left")


def test_wire_rejects_invalid_or_duplicate_container_ids():
    with pytest.raises(ValueError):
        Wire("a" * 64, "a" * 64)
    with pytest.raises(ValueError):
        Wire("left; touch /tmp/nope", "right")


def test_guest_worker_source_compiles_and_reuses_packet_classifier():
    from lab.eos.vrrp.wire import _worker_source

    compile(_worker_source(), "<vrrp-worker>", "exec")


def test_unpadded_advertisement_from_virtual_ethernet():
    from lab.eos.vrrp.wire import destinations

    packet = bytes.fromhex(
        "01005e000012 00005e00012a 0800 45c0 0028 0001 0000 ff70 182d c000 0265 "
        "e000 0012 212a 7801 0001 a46e c000 0264 0000 0000 0000 0000"
    )
    assert destinations(packet, "left") == ("right",)
    assert not destinations(packet, "right")
    assert not destinations(packet, "host")
    wrong_vmac = packet[:11] + b"\x2b" + packet[12:]
    assert not destinations(wrong_vmac, "left")


def test_allow_only_synthetic_client_arp():
    from lab.eos.vrrp.wire import CLIENT_IP, CLIENT_MAC, GATEWAY_MAC, destinations

    header = bytes.fromhex("0806 0001 0800 0604")
    vip = bytes.fromhex("c0000264")
    lookup = (
        b"\xff" * 6 + CLIENT_MAC + header + b"\x00\x01" + CLIENT_MAC + CLIENT_IP + bytes(6) + vip
    )
    learned = (
        CLIENT_MAC + GATEWAY_MAC + header + b"\x00\x02" + GATEWAY_MAC + vip + CLIENT_MAC + CLIENT_IP
    )
    assert destinations(lookup, "host") == ("left", "right")
    assert destinations(learned, "left") == ("host",)
    assert not destinations(learned, "host")
    assert not destinations(lookup, "right")
    assert not destinations(lookup[:-1] + b"\x02", "host")


@pytest.mark.parametrize("reply", [True, False])
def test_echo_must_follow_the_test_path(reply):
    from lab.eos.vrrp.wire import CLIENT_IP, CLIENT_MAC, GATEWAY_MAC, SINK_IP, destinations

    body = bytearray(64)
    body[0] = 0 if reply else 8
    body[2:4] = struct.pack("!H", checksum(body))
    ip = bytearray(
        bytes.fromhex("450000540000400040010000")
        + (SINK_IP + CLIENT_IP if reply else CLIENT_IP + SINK_IP)
    )
    ip[10:12] = struct.pack("!H", checksum(ip))
    mac = CLIENT_MAC + GATEWAY_MAC if reply else GATEWAY_MAC + CLIENT_MAC
    frame = mac + b"\x08\x00" + bytes(ip + body)
    side = "left" if reply else "host"
    assert destinations(frame, side) == (("host",) if reply else ("left", "right"))
    assert not destinations(frame[:-1] + b"\x01", side)
    assert not destinations(frame, "host" if reply else "left")
