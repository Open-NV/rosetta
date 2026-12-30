"""Strict BFD Control packet codec and small asynchronous session model.

This module deals only in BFD payload bytes. A caller owns transport, timers,
and any interface/IP/UDP demultiplexing.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

PACKET_LENGTH = 24
DEFAULT_MIN_INTERVAL_US = 500_000
DEFAULT_DESIRED_MIN_TX_US = 1_000_000
DEFAULT_DETECT_MULT = 5
_HEADER = struct.Struct("!BBBBIIIII")


class BFDState(IntEnum):
    ADMIN_DOWN = 0
    DOWN = 1
    INIT = 2
    UP = 3


# The isolated cEOS interpreter predates dataclass slots.
@dataclass(frozen=True)
class ControlPacket:
    """The fixed 24-byte, unauthenticated BFD Control packet."""

    state: BFDState = BFDState.DOWN
    my_discriminator: int = 1
    your_discriminator: int = 0
    detect_mult: int = DEFAULT_DETECT_MULT
    desired_min_tx_us: int = DEFAULT_MIN_INTERVAL_US
    required_min_rx_us: int = DEFAULT_MIN_INTERVAL_US
    required_min_echo_rx_us: int = 0
    diagnostic: int = 0
    poll: bool = False
    final: bool = False
    control_plane_independent: bool = False

    def encode(self) -> bytes:
        _validate_packet(self)
        version_diag = (1 << 5) | self.diagnostic
        state_flags = (
            (int(self.state) << 6)
            | (int(self.poll) << 5)
            | (int(self.final) << 4)
            | (int(self.control_plane_independent) << 3)
        )
        return _HEADER.pack(
            version_diag,
            state_flags,
            self.detect_mult,
            PACKET_LENGTH,
            self.my_discriminator,
            self.your_discriminator,
            self.desired_min_tx_us,
            self.required_min_rx_us,
            self.required_min_echo_rx_us,
        )

    @classmethod
    def decode(cls, payload: bytes | bytearray | memoryview) -> ControlPacket:
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise TypeError("BFD payload must be bytes-like")
        if len(payload) != PACKET_LENGTH:
            raise ValueError("BFD Control payload must be exactly 24 bytes")
        version_diag, state_flags, detect_mult, length, my_disc, your_disc, tx, rx, echo_rx = (
            _HEADER.unpack(payload)
        )
        version = version_diag >> 5
        diagnostic = version_diag & 0x1F
        state_value = state_flags >> 6
        # Authentication, Demand, and Multipoint are outside this peer's scope.
        if state_flags & 0x07:
            raise ValueError("unsupported BFD flags (authentication, demand, or multipoint)")
        if version != 1 or length != PACKET_LENGTH:
            raise ValueError("unsupported BFD version or declared length")
        packet = cls(
            state=BFDState(state_value),
            my_discriminator=my_disc,
            your_discriminator=your_disc,
            detect_mult=detect_mult,
            desired_min_tx_us=tx,
            required_min_rx_us=rx,
            required_min_echo_rx_us=echo_rx,
            diagnostic=diagnostic,
            poll=bool(state_flags & 0x20),
            final=bool(state_flags & 0x10),
            control_plane_independent=bool(state_flags & 0x08),
        )
        # A remote system may offer a faster cadence. The relay schedules
        # transmissions and expiry using the larger of the two constraints.
        _validate_packet(packet, minimum_us=1)
        return packet


def _validate_packet(packet: ControlPacket, *, minimum_us=DEFAULT_MIN_INTERVAL_US) -> None:
    if not isinstance(packet.state, BFDState):
        raise ValueError("invalid BFD state")
    if packet.poll and packet.final:
        raise ValueError("Poll and Final cannot both be set")
    if not 0 <= packet.diagnostic <= 31:
        raise ValueError("diagnostic must fit in five bits")
    if not 1 <= packet.my_discriminator <= 0xFFFFFFFF:
        raise ValueError("My Discriminator must be nonzero and fit in 32 bits")
    if not 0 <= packet.your_discriminator <= 0xFFFFFFFF:
        raise ValueError("Your Discriminator must fit in 32 bits")
    if not 1 <= packet.detect_mult <= 255:
        raise ValueError("Detect Multiplier must be in 1..255")
    if not minimum_us <= packet.desired_min_tx_us <= 0xFFFFFFFF:
        raise ValueError("Desired Min TX outside the peer profile")
    if not minimum_us <= packet.required_min_rx_us <= 0xFFFFFFFF:
        raise ValueError("Required Min RX outside the peer profile")
    if not 0 <= packet.required_min_echo_rx_us <= 0xFFFFFFFF:
        raise ValueError("Required Min Echo RX must fit in 32 bits")


class BFDPeer:
    """One asynchronous BFD peer; scheduling and expiry are caller-owned."""

    def __init__(
        self,
        local_discriminator: int,
        *,
        min_interval_us: int = DEFAULT_MIN_INTERVAL_US,
        detect_mult: int = DEFAULT_DETECT_MULT,
    ) -> None:
        # Reuse packet validation for the configured wire values.
        ControlPacket(
            my_discriminator=local_discriminator,
            detect_mult=detect_mult,
            desired_min_tx_us=min_interval_us,
            required_min_rx_us=min_interval_us,
        ).encode()
        self.local_discriminator = local_discriminator
        self.min_interval_us = min_interval_us
        # RFC 5880 requires an initial transmit interval of at least 1s before
        # the session reaches Up. This peer keeps that interval after Up too.
        self.desired_min_tx_us = max(DEFAULT_DESIRED_MIN_TX_US, min_interval_us)
        self.detect_mult = detect_mult
        self.state = BFDState.DOWN
        self.peer_discriminator: int | None = None
        self._poll_pending = False

    def _packet(self, *, poll: bool = False, final: bool = False) -> bytes:
        return ControlPacket(
            state=self.state,
            my_discriminator=self.local_discriminator,
            your_discriminator=self.peer_discriminator or 0,
            detect_mult=self.detect_mult,
            desired_min_tx_us=self.desired_min_tx_us,
            required_min_rx_us=self.min_interval_us,
            poll=poll,
            final=final,
        ).encode()

    def start(self) -> bytes:
        """Create an initial Down packet for active startup or passive probing."""
        return self._packet()

    def send(self, *, poll: bool = False) -> bytes:
        """Build one scheduled control packet, optionally beginning a Poll."""
        if poll:
            self._poll_pending = True
        return self._packet(poll=self._poll_pending)

    def receive(self, payload: bytes | bytearray | memoryview) -> bytes | None:
        """Consume one peer payload and return an immediate response if needed.

        Responses are emitted for Poll and state changes. The transport owner
        should schedule ordinary periodic transmissions at its chosen cadence.
        """
        remote = ControlPacket.decode(payload)
        if remote.your_discriminator not in (0, self.local_discriminator):
            raise ValueError("packet is addressed to a different BFD discriminator")
        if remote.your_discriminator == 0 and remote.state not in (
            BFDState.DOWN,
            BFDState.ADMIN_DOWN,
        ):
            raise ValueError("zero Your Discriminator requires remote Down or AdminDown")
        if (
            self.peer_discriminator is not None
            and remote.my_discriminator != self.peer_discriminator
        ):
            raise ValueError("remote My Discriminator changed during the session")
        self.peer_discriminator = remote.my_discriminator

        old_state = self.state
        if remote.state == BFDState.ADMIN_DOWN:
            self.state = BFDState.DOWN
        elif self.state == BFDState.DOWN:
            if remote.state == BFDState.DOWN:
                self.state = BFDState.INIT
            elif remote.state == BFDState.INIT:
                self.state = BFDState.UP
        elif self.state == BFDState.INIT:
            if remote.state in (BFDState.INIT, BFDState.UP):
                self.state = BFDState.UP
            # INIT remains INIT while the peer still reports Down. The peer
            # has not yet observed this side's initialization packet.
        elif self.state == BFDState.UP and remote.state == BFDState.DOWN:
            self.state = BFDState.DOWN

        if remote.final and self._poll_pending:
            self._poll_pending = False
        state_changed = self.state != old_state
        if remote.poll:
            return self._packet(final=True)
        if state_changed:
            return self._packet()
        return None
