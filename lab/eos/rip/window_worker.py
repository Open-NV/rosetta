"""Measure a fixed isolated exchange, including unexpected live exports."""

import select
import time


def sample(rip):
    rip.verify_namespace_interface()
    with rip.open_rip_socket() as sock:
        started = time.monotonic()
        updates = []
        for _ in range(5):
            rip.send_prefix(sock, 1, "b")
            print("EVENT pair_sent", flush=True)
            limit = time.monotonic() + 6
            while time.monotonic() < limit:
                wait = max(0, limit - time.monotonic())
                if not select.select([sock], [], [], wait)[0]:
                    continue
                data, source = sock.recvfrom(rip.MAX_PACKET + 1)
                if source != (rip.EOS_IP, rip.RIP_PORT):
                    continue
                command, rows = rip.parse_rip_packet(data)
                if command == 1:
                    rip.send_prefix(sock, 1, "b")
                    continue
                live = {prefix for prefix, metric in rows if metric < 16}
                allowed = set(rip.FILTERED_EOS_PREFIXES.values())
                if live - allowed or len(updates) >= 64:
                    raise ValueError("unexpected live export or excess updates")
                if live:
                    updates.append(
                        (
                            int((time.monotonic() - started) * 1000),
                            int(rip.FILTERED_EOS_PREFIXES["a"] in live),
                            int(rip.FILTERED_EOS_PREFIXES["b"] in live),
                        )
                    )
        rip.send_prefix(sock, 16, "b")
        print("EVENT pair_withdrawn", flush=True)
        for ms, first, second in updates:
            print("LIVE %d %d%d" % (ms, first, second), flush=True)
        print("EVENT completed", flush=True)
