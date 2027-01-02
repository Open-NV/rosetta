"""Offline wire checks for the small lab EVPN peer codec."""

import struct

import pytest

from lab.eos.vxlan import evpn_wire as wire


def test_open_advertises_l2vpn_evpn_and_checks_peer_as():
    message = wire.open_message(64512, "192.0.2.102")
    assert message[:16] == b"\xff" * 16
    assert struct.unpack("!HB", message[16:19]) == (len(message), 1)
    wire.check_open(message[19:], 64512)
    with pytest.raises(ValueError, match="peer AS"):
        wire.check_open(message[19:], 64513)


def test_mac_route_is_mac_only_and_carries_rt_vni_and_vxlan():
    message = wire.mac_update(
        "192.0.2.102:120", "64512:10120", bytes.fromhex("001122334455"), 10120, "192.0.2.102"
    )
    observed = wire.parse_mac_update(message[19:])
    assert bytes.fromhex("030c000000000008") in message
    assert observed == {
        "rd": "192.0.2.102:120",
        "targets": ["64512:10120"],
        "mac": bytes.fromhex("001122334455"),
        "vni": 10120,
        "next_hop": "192.0.2.102",
        "local_pref": 100,
    }


def test_mac_withdraw_and_imet_announce_withdraw_use_evpn_mp_attributes():
    for message in (
        wire.mac_update(
            "64512:120",
            "64512:10120",
            b"\x00\x11\x22\x33\x44\x55",
            10120,
            "192.0.2.102",
            withdraw=True,
        ),
        wire.imet_update("64512:120", "64512:10120", 10120, "192.0.2.102"),
        wire.imet_update("64512:120", "64512:10120", 10120, "192.0.2.102", withdraw=True),
    ):
        assert message[:16] == b"\xff" * 16
        assert message[18] == 2
        assert struct.unpack("!H", message[16:18])[0] == len(message)


def test_receive_is_bounded_and_validates_header():
    class Sock:
        def __init__(self, data):
            self.data = data

        def recv(self, count):
            result, self.data = self.data[:count], self.data[count:]
            return result

    assert wire.recv_message(Sock(wire.keepalive())) == (4, b"")
    with pytest.raises(ValueError, match="length or type"):
        wire.recv_message(Sock(b"\xff" * 16 + struct.pack("!HB", 5000, 4)))
    with pytest.raises(ValueError, match="closed"):
        wire.recv_message(Sock(b""))


def test_parse_rejects_corrupt_route_and_vni_inputs():
    message = wire.mac_update(
        "64512:120", "64512:10120", bytes.fromhex("001122334455"), 10120, "192.0.2.102"
    )
    with pytest.raises(ValueError):
        wire.parse_mac_update(message[19:-1])
    with pytest.raises(ValueError, match="VNI"):
        wire.mac_update("64512:120", "64512:10120", b"\x00" * 6, 0, "192.0.2.102")
