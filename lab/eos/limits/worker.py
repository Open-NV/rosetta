"""Fixed IPv4 update sequence for a disposable, disconnected cEOS peer."""

import time

PREFIXES = tuple(f"203.0.113.{n}/26" for n in (0, 64, 128, 192))
STEPS = (("one", 0), ("two", 1), ("three", 2), ("repeat", 2), ("excess", 3))


def overflow(codec, conn, state, timeout=6):
    """Read the original session before attempting any withdrawals on it."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        message = codec.recv_when_ready(conn, 0.4)
        if message is None:
            continue
        kind, data = message
        if kind == 3:
            # RFC 4486 assigns code 6, subcode 1 to the maximum-prefix Cease.
            # A generic Cease is evidence of closure only.
            if len(data) < 2 or data[:2] not in (b"\x06\x01", b"\x06\x00"):
                raise codec.BgpError("unexpected notification")
            return "maximum_cease" if data[1] == 1 else "generic_cease"
        codec.handle_message(conn, message, state)
    return "no_cease_in_window"


def exercise(codec):
    with codec.connect_peer() as conn:
        codec.establish(conn)
        codec.event("bgp_established")
        state = {"saw_eos_prefix": False}
        end = time.monotonic() + 35
        while not state["saw_eos_prefix"]:
            if time.monotonic() >= end:
                raise codec.BgpError("local control prefix was not announced")
            msg = codec.recv_when_ready(conn, 1)
            if msg is not None:
                codec.handle_message(conn, msg, state)
        codec.event("control_prefix")
        for stage, index in STEPS:
            codec.wait_control(conn, stage, state, 25)
            if not state["saw_eos_prefix"]:
                raise codec.BgpError("control prefix withdrawn")
            conn.sendall(codec.make_update(PREFIXES[index]))
            codec.event(stage)
        signal = overflow(codec, conn, state)
        codec.event(signal)
        if signal == "no_cease_in_window":
            # A response to each change on this same TCP session is required.
            for stage, indices in (
                ("remove_one", [1]),
                ("drain", [0, 2, 3]),
                ("retry", [3]),
                ("empty", [3]),
            ):
                codec.wait_control(conn, stage, state, 30)
                packet = codec.make_update if stage == "retry" else codec.make_withdrawal
                for index in indices:
                    conn.sendall(packet(PREFIXES[index]))
                codec.event(stage)
            codec.wait_control(conn, "finish", state, 25)
            if not state["saw_eos_prefix"]:
                raise codec.BgpError("lost control prefix")
        codec.event("completed")
