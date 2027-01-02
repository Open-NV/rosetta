# Which provider carried the traffic?

A single Arista cEOSarm-lab 4.35.8M switch ran the [translation](../../../../examples/eos-bgp-failover.cfg) of an [IOS XE policy](../../../../examples/iosxe-bgp-failover.cfg) through [OpenConfig](trial-2/openconfig.json). The route with the higher local preference won even though the other route had a shorter AS path.

The two simulated eBGP neighbors advertised the same two IPv4 networks. The import policies allowed only `203.0.113.0/25`. Each neighbor had an outbound filter to prevent transit. The runner checked the selected BGP path and the installed next hop before and after sending traffic.

| Stage | Best route to 203.0.113.0/25 | Ethernet1 received | Ethernet2 received | Blocked packets received |
|---|---|---:|---:|---:|
| Only backup advertises | Backup | 0 | 3 | 0 |
| Primary also advertises | Primary | 3 | 0 | 0 |
| Primary withdraws | Backup | 0 | 3 | 0 |
| Primary advertises again | Primary | 3 | 0 | 0 |
| Both withdraw | No route | 0 | 0 | 0 |

Each row represents three UDP packets to `203.0.113.10` and three to `203.0.113.130` from a client on Ethernet3. The probes had distinct payloads for each stage. The neighbors saw no route exports. Check the [recorded paths and packet counts](trial-2/exchange.json) against the [configuration returned by EOS](trial-2/observed.cfg).

| Provider | Next hop | AS path | Import preference |
|---|---|---|---:|
| Primary | 192.0.2.102 | 64513 64513 | 200 |
| Backup | 192.0.2.106 | 64514 | 120 |

The first run stopped before traffic checks. The console displayed the best-path marker in a separate column. A [structured query](trial-1/backup-bgp.json) on that same switch showed the backup was selected. The [second run](trial-2/provenance.json) checked structured BGP and routing table fields in a fresh guest.

This test withdrew routes while both sessions remained connected. It checked one-way software forwarding after the routes settled. Physical link loss, packets in flight, convergence time, reverse traffic and hardware forwarding remain unverified. Only the Arista side ran on a virtual switch. The Cisco input and IPv6 preference variations have offline checks.

## Repeat the checks

Run these from the repository root with the development dependencies installed.

```sh
python -m pytest -q tests/opennv/test_eos_competing*.py
```

[Run the live experiment](../../../../lab/eos/policy/README.md#compare-two-providers) with a licensed local image or [check the policy without a switch](../../../../docs/openconfig-bgp-filters.md#check-which-provider-should-win).
