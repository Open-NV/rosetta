"""Fixed synthetic IPv4 peer for the C8000V EPC ACL capture experiment."""

import sys
import time
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import acl_portable_peer
else:
    # The lab invokes this file directly with python3 -I.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import acl_portable_peer

Endpoints = acl_portable_peer.Endpoints
POINTS = ("IN1", "OUT2", "REV2")
GROUPS = ("warm", "control", "match")
FORWARD = "udp-5305"
WRONG_SOURCE = "wrong-source"
REVERSE = "reverse"
COUNT_INDEX = {
    FORWARD: acl_portable_peer.CASES.index(FORWARD),
    WRONG_SOURCE: acl_portable_peer.CASES.index(WRONG_SOURCE),
    REVERSE: acl_portable_peer.CASES.index(REVERSE),
}


def matching_case(point):
    return REVERSE if point == "REV2" else FORWARD


def send_group(endpoint, point, group):
    phase = f"epc-{point}-{group}"
    match = matching_case(point)
    attempt = 1
    if group == "warm":
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            seen = {case for family, case, _ in endpoint.received if family == "ipv4"}
            if {FORWARD, REVERSE} <= seen:
                break
            for case in (FORWARD, REVERSE):
                if case not in seen:
                    endpoint.send(phase, "ipv4", case, attempt)
            endpoint.listen(0.25, phase)
            attempt += 1
        return

    cases = (
        (match,)
        if group == "match"
        else tuple(case for case in (FORWARD, WRONG_SOURCE, REVERSE) if case != match)
    )
    total = 3 if group == "match" else 2
    for case in cases:
        for attempt in range(1, total + 1):
            endpoint.send(phase, "ipv4", case, attempt)
            endpoint.listen(0.08, phase)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in POINTS or sys.argv[2] not in GROUPS:
        return 2
    point, group = sys.argv[1:]
    phase = f"epc-{point}-{group}"
    with ExitStack() as stack:
        endpoint = Endpoints(stack)
        send_group(endpoint, point, group)
        endpoint.listen(1, phase)
    counts = [endpoint.counts[COUNT_INDEX[case]] for case in (FORWARD, WRONG_SOURCE, REVERSE)]
    print("wire|{}|{}|{}|{}|{}|{}".format(point, group, *counts, int(endpoint.duplicates)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
