# Static NAT on virtual Arista EOS

**The switch saved four static NAT rules. The packet tests failed whenever a rule was active.** The tests used one isolated cEOSarm-lab 4.35.8M container at a time. No experimental packets left the container.

## What the switch saved

Each [configuration check](trial-1/readback.json) added one rule on routed Ethernet1, then compared that interface and the new rule with the running configuration. All four checks passed. Rosetta could read, write and read the saved rules again. The [trial record](trial-1/provenance.json) identifies the image and runner.

| Direction | Original | Translated | Protocol |
|---|---|---|---|
| Source | 192.0.2.10 | 198.51.100.10 | Address only |
| Destination | 198.51.100.20 | 192.0.2.20 | Address only |
| Destination | 198.51.100.30 port 8443 | 192.0.2.30 port 443 | TCP |
| Source | 192.0.2.40 port 5300 | 198.51.100.40 port 1053 | UDP |

The [earlier profile trial](../routing-features/README.md#trial-two) used a different feature. The same image version reported the dynamic NAT profile command unavailable.

## What the peers received

The [traffic configuration](../../../../lab/eos/link/nat-static.cfg) uses Ethernet1 for the inside network and Ethernet2 for the WAN. We applied the rules to Ethernet2. Both possible destinations are reachable without NAT, so a packet delivered unchanged is distinguishable from one the peer never saw.

Each round sends three probes for each of four cases.

- Source address `192.0.2.53` should become `198.51.100.53` with source NAT active. The adjacent source `192.0.2.54` should stay unchanged.
- Destination `192.0.2.55:5300` should become `192.0.2.56:53` with destination NAT active. Port 5301 should stay unchanged.

| Rules in effect | First guest | Second guest |
|---|---:|---:|
| None at startup | 12 of 12 arrived | 12 of 12 arrived |
| Both rules | 0 of 12 | 0 of 12 |
| Both removed | 12 of 12 | 12 of 12 |
| Source only | Skipped | 0 of 12 |
| Source removed | Skipped | 12 of 12 |
| Destination only | Skipped | 0 of 12 |
| Destination removed | Skipped | 12 of 12 |

The [first trial](traffic-1/observations.json) compared both rules together. A [fresh guest](traffic-2/observations.json) repeated those rounds, then checked each rule individually. The test verified the selected configuration and learned both gateway MAC addresses before sending each round. With either rule active, even the comparison traffic went unseen. None of the successful deliveries required a translation.

An unseen probe means no marked packet arrived within the two-second observation window. The endpoint also checked for late deliveries, duplicates and socket drops. These observations do not locate the point of loss or establish behavior on physical EOS switches. Before deployment, repeat the checks on the intended platform, inspect forwarding counters and verify actual translations and replies. The [first](traffic-1/provenance.json) and [second](traffic-2/provenance.json) run records identify the exact lab revisions.

## Reproduce the checks

From the repository root, validate the saved configuration checks and replay the two packet trials. The packet replays are expected to return a nonzero status when deliveries differ from the rules. The regression tests check the recorded discrepancies separately.

```sh
saved=fixtures/captures/eos/nat-static
python lab/eos/campaign/validate_report.py "$saved/trial-1/readback.json"
python -m lab.eos.link.nat_traffic --replay-initial "$saved/traffic-1/observations.json"
python -m lab.eos.link.nat_traffic --replay "$saved/traffic-2/observations.json"
```

To repeat the [live lab](../../../../lab/eos/README.md) with a licensed image, use a fresh external cache for each command. The fixed campaign checks the four CLI examples. The second command runs the extended traffic trial. The guest is removed on exit, including a failed traffic comparison.

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh campaign-nat-static
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh nat-traffic
```
