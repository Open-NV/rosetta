"""Receive a PREF64 advertisement from the fixed VyOS service on a second lab NIC."""

from __future__ import annotations

import socket
import sys
import time

if __package__:
    from ..pref64 import advertisement
    from ..pref64 import probe as fixed
else:  # ZIP entry point on the verified read-only guest disk.
    import advertisement
    import fixed

EXPECTED = {
    "2001:db8::/32": 65528,
    "2001:db8:4000::/40": 1200,
    "2001:db8:4800::/48": 65528,
    "2001:db8:5600::/56": 1800,
    "2001:db8:6400::/64": 65528,
    "64:ff9b::/96": 3600,
}


class ObservationError(Exception):
    """Only constant failure codes may cross the serial channel."""


def receive(listener):
    deadline = time.monotonic() + 55
    for _ in range(512):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        listener.settimeout(remaining)
        try:
            frame = listener.recv(4096)
        except TimeoutError:
            break
        # Ignore solicitations, unrelated multicasts and traffic sent by the listener.
        if (
            len(frame) < 55
            or frame[6:12] != bytes.fromhex("525400123456")
            or frame[20] != 58
            or frame[54] != 134
        ):
            continue
        try:
            options = advertisement.decode(frame)
        except ValueError:
            raise ObservationError("decode") from None
        if options.keys() != EXPECTED.keys():
            raise ObservationError("options")
        return options
    raise ObservationError("timeout")


def observe():
    initial = fixed.verify_preflight(paired=True)
    fixed.run(["ip", "link", "set", "dev", "eth1", "up"], "interfaces")
    # Start listening before the commit so the first unsolicited RA is queued.
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x86DD)) as listener:
        listener.bind(("eth1", 0x86DD))
        masks = fixed.configure_and_readback(initial)
        print(f"ROSETTA_PREF64_WIRE_READBACK {masks}", flush=True)
        options = receive(listener)
    encoded = ",".join(str(options[prefix]) for prefix in EXPECTED)
    print(f"ROSETTA_PREF64_WIRE_LIFETIMES {encoded}", flush=True)
    if options != EXPECTED:
        raise ObservationError("lifetime")


def main():
    print("\nROSETTA_STARTED", flush=True)
    try:
        observe()
    except fixed.Failed as failure:
        reason = failure.reason
    except ObservationError as failure:
        reason = str(failure)
    except OSError:
        reason = "capture"
    except Exception:
        reason = "internal"
    else:
        print("ROSETTA_PREF64_WIRE status=PASS")
        return 0
    print(f"ROSETTA_PREF64_WIRE status=FAIL reason={reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
