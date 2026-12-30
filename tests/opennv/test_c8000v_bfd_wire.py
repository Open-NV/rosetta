"""Offline tests for the strict C8000V Ethernet BFD wire peer."""

import pytest

from lab.c8000v.bfd_wire import BFDPeer, BFDState, ControlPacket


def test_control_packet_round_trip_is_fixed_24_byte_v1_no_auth():
    packet = ControlPacket(
        state=BFDState.INIT,
        my_discriminator=0x12345678,
        your_discriminator=0x87654321,
        poll=True,
        control_plane_independent=True,
        required_min_echo_rx_us=123_000,
    )
    wire = packet.encode()
    assert len(wire) == 24
    assert ControlPacket.decode(wire) == packet


@pytest.mark.parametrize(
    ("state", "state_octet"),
    [
        (BFDState.ADMIN_DOWN, 0x00),
        (BFDState.DOWN, 0x40),
        (BFDState.INIT, 0x80),
        (BFDState.UP, 0xC0),
    ],
)
def test_state_codes_match_rfc_wire_values(state, state_octet):
    wire = ControlPacket(state=state, my_discriminator=0x01020304).encode()
    assert wire[1] == state_octet
    assert ControlPacket.decode(wire).state is state


def test_literal_down_and_up_wire_vectors():
    down = bytes.fromhex("20 40 05 18 00000001 00000000 000f4240 0007a120 00000000")
    up = bytes.fromhex("20 c0 05 18 00000001 00000002 000f4240 0007a120 00000000")
    assert ControlPacket.decode(down).state is BFDState.DOWN
    assert ControlPacket.decode(up).state is BFDState.UP


@pytest.mark.parametrize(
    "payload",
    [b"", bytes(23), bytes(25), bytes([0x40]) + bytes(23), bytes([0x20, 0x04]) + bytes(22)],
)
def test_decode_rejects_wrong_length_version_and_auth(payload):
    with pytest.raises(ValueError):
        ControlPacket.decode(payload)


def test_encode_rejects_poll_and_final_together_and_subminimum_timers():
    with pytest.raises(ValueError):
        ControlPacket(poll=True, final=True).encode()
    with pytest.raises(ValueError):
        ControlPacket(desired_min_tx_us=499_999).encode()
    with pytest.raises(ValueError):
        ControlPacket(required_min_rx_us=499_999).encode()


def test_two_peers_establish_asynchronously_and_echo_is_not_transmitted():
    left = BFDPeer(0x11111111)
    right = BFDPeer(0x22222222)

    left_init = left.receive(right.start())
    assert left.state is BFDState.INIT
    assert left_init is not None
    assert ControlPacket.decode(left_init).state is BFDState.INIT
    assert ControlPacket.decode(left_init).desired_min_tx_us == 1_000_000
    assert ControlPacket.decode(left_init).required_min_rx_us == 500_000

    right_up = right.receive(left_init)
    assert right.state is BFDState.UP
    assert right_up is not None
    left_up = left.receive(right_up)
    assert left.state is BFDState.UP
    assert left_up is not None
    assert ControlPacket.decode(left_up).required_min_echo_rx_us == 0


def test_init_stays_init_while_peer_repeats_down():
    peer = BFDPeer(0x11111111)
    packet = ControlPacket(
        state=BFDState.DOWN,
        my_discriminator=0x22222222,
        your_discriminator=0x11111111,
    ).encode()
    assert peer.receive(packet) is not None
    assert peer.state is BFDState.INIT
    assert peer.receive(packet) is None
    assert peer.state is BFDState.INIT


def test_poll_gets_immediate_final_and_final_ends_local_poll():
    left = BFDPeer(1)
    right = BFDPeer(2)
    response = right.receive(
        ControlPacket(
            state=BFDState.DOWN,
            my_discriminator=1,
            your_discriminator=2,
            poll=True,
        ).encode()
    )
    assert response is not None
    final = ControlPacket.decode(response)
    assert final.final is True
    assert final.poll is False

    left.receive(right.start())
    poll = left.send(poll=True)
    assert ControlPacket.decode(poll).poll is True
    final_response = right.receive(poll)
    assert final_response is not None
    left.receive(final_response)
    assert ControlPacket.decode(left.send()).poll is False


def test_wrong_discriminator_and_zero_your_with_init_are_rejected():
    peer = BFDPeer(9)
    wrong_target = ControlPacket(my_discriminator=10, your_discriminator=8).encode()
    with pytest.raises(ValueError, match="different BFD discriminator"):
        peer.receive(wrong_target)
    invalid_zero = ControlPacket(state=BFDState.INIT, my_discriminator=10).encode()
    with pytest.raises(ValueError, match="zero Your Discriminator"):
        peer.receive(invalid_zero)


def test_initial_remote_can_offer_50ms_receive_without_speeding_local_transmit():
    down = bytes.fromhex("20 40 05 18 00000001 00000000 000f4240 0000c350 00000000")
    assert ControlPacket.decode(down).required_min_rx_us == 50_000
    response = ControlPacket.decode(BFDPeer(2).receive(down))
    assert response.desired_min_tx_us == 1_000_000
    assert response.required_min_rx_us == 500_000
