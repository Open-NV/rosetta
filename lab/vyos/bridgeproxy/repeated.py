"""Repeat the cold test, reverse the order and inspect only ARP ownership bits."""

import json
from pathlib import Path

if __package__:
    from . import probe
else:
    import probe


def single(ns, address, bridge_mac):
    entries = json.loads(probe.run(["ip", "-n", ns, "-j", "neigh", "show", "to", address], "peer"))
    return int(any(row.get("lladdr") == bridge_mac for row in entries))


def observe(stage):
    # Keep the original first pings exactly as measured by the single-shot trial.
    probe.flush_neighbors()
    a, b = "rosetta-proxy-a", "rosetta-proxy-b"
    gw, left, right = "192.0.2.1", "192.0.2.2", "192.0.2.3"
    paths = [(a, right), (b, left), (a, gw), (b, gw)]
    for suffix, order in (("", (0, 1, 2, 3)), ("_warm", (0, 1, 2, 3)), ("_reverse", (1, 0, 3, 2))):
        values = [0] * 4
        for i in order:
            values[i] = probe.ping(*paths[i])
        print("\nROSETTA_PROXY", stage + suffix, *values, flush=True)
    mac = Path("/sys/class/net/br70/address").read_text().strip()
    bits = [single(ns, address, mac) for ns, address in paths]
    print("\nROSETTA_PROXY", stage + "_arp", *bits, flush=True)


if __name__ == "__main__":
    # Reuse the exact initial probe's preflight, commands, topology and cleanup.
    probe.measure = observe
    probe.main()
