# Can isolated hosts still reach one another through their gateway?

Use `python -m lab.batch --vyos bridgeproxy` from the repository root with
the [VyOS lab prerequisites](../README.md). The launcher runs the [repeated test](repeated.py)
in an isolated guest. It reuses the [first probe](probe.py) for setup,
configuration readback and cleanup.

The [starting bridge](candidate.set) isolates eth0 and eth1. A client in
a separate network namespace on each link has an address in the same
subnet as the bridge. Each stage commits the settings, checks the configured
ports and gateway, then clears the clients' neighbor caches.

| Stage | Local proxy ARP | Checks |
| --- | --- | --- |
| `baseline` | Absent | Verify client isolation and gateway reachability. |
| `proxy_arp_pvlan` | Enabled | Check whether both clients can reach one another. |
| `reverted` | Removed | Check that direct isolation returns. |

The four bits in each row represent A to B, B to A, A to gateway, B to
gateway. A one indicates a successful ping. The first measurement follows
the cache flush. The next two repeat the pings without flushing. The last
of those sends B to A first. In the final `_arp` row a one means that
the client's neighbor entry for that target contains the bridge MAC.
Only comparisons are saved. No console log, hardware address or credentials
are needed for offline replay.

A first-ping difference keeps the experiment marked as a mismatch even
when later pings match. The [original trial](../../../fixtures/captures/vyos/bridgeproxy/trial-1.json)
contains only one measurement per stage. The decoder checks the original
bundle digest separately from the repeated test. See the [traffic results](../../../docs/port-isolation.md#vyos-bridge-ip-settings)
before interpreting a nonzero result.
