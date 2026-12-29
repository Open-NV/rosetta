# Two-member Ethernet LACP and routed traffic

A fresh cEOSarm-lab 4.35.8M guest owns all ports, routes and peer namespaces in this test. The Linux kernel provides a single 802.3ad peer and a routed endpoint. No other network OS is needed. The guest has no Docker network attachment. Use a disposable Docker environment that permits the existing privileged cEOS runner, Ethernet veth pairs, network namespaces and kernel bonding. Keep vendor files and raw console output private.

| Segment | EOS | Linux inside the disposable guest |
| --- | --- | --- |
| Near side | Ethernet2 and Ethernet3 in Port-Channel17, 192.0.2.105/30 | Both peer ends in bond0, 192.0.2.106/30 |
| Far side | Ethernet4, 198.51.100.1/30 | Separate namespace, 198.51.100.2/30 |

The [baseline plan](../campaign/lacp-peer-v1.json) sets system priority 24576 and member priorities 4096 and 8192. Both members use active LACP and fast timers. The [threshold plan](../campaign/lacp-minimum-v1.json) adds a minimum of two and sets the global review interval to zero. Both settings change together. The trial cannot isolate the effect of the timer.

## Replay

Run from the repository root with the development dependencies installed. This path requires no images or network access.

```sh
python -m pytest -q tests/opennv/test_lacp_captures.py tests/opennv/test_eos_lacp_peer.py
```

For a new live run, follow the [EOS lab instructions](../README.md) and verify the pinned local archive. Stop other network guests first. Use a fresh private capture directory for each run. The runner cleans up its recorded guest on exit. Check that it has gone before launching the next mode.

```sh
set -eu
umask 077
bash lab/eos/run.sh verify
for mode in lacp-peer lacp-minimum
do
    test -z "$(docker ps -aq --filter name=opennv-rosetta-lab)"
    out="$(mktemp -d)"
    printf 'Private results in %s\n' "$out"
    ROSETTA_CACHE_DIR="$out" bash lab/eos/run.sh "$mode"
    test -z "$(docker ps -aq --filter name=opennv-rosetta-lab)"
done
```

The worker verifies guest ownership and command readback, checks LACP state, then changes the administrative state of the Linux member ends. It only probes after observing the required state. The baseline compares EOS actor and partner selection with Linux bonding state, including synchronization, collecting and distributing. It checks peer identity, keys, priorities and port IDs. The threshold worker checks the surviving peer end separately from aggregate status.

## Observations

The [first command run](../../../fixtures/captures/eos/lacp/trial-1.json) was exploratory. The [second run](../../../fixtures/captures/eos/lacp/trial-2.json) matched the commands and [completed four checkpoints](../../../fixtures/captures/eos/lacp/incomplete-2.json). The worker expected the wrong status for total loss and stopped before confirming recovery. The subsequent worker checks the observed `lowerLayerDown` state explicitly.

The [third command run](../../../fixtures/captures/eos/lacp/trial-3.json) and [baseline traffic record](../../../fixtures/captures/eos/lacp/failover-3.json) cover the complete sequence. Each entry gives the number of replies out of three probes.

| Step | Collecting and distributing | Far to bond | Bond to far | Far to its gateway |
| --- | --- | --- | --- | --- |
| Baseline | 2, 3 | 3 | 3 | Unmeasured |
| Disable peer 2 | 3 | 3 | 3 | Unmeasured |
| Restore peer 2 | 2, 3 | 3 | 3 | Unmeasured |
| Disable peer 3 | 2 | 3 | 3 | Unmeasured |
| Disable both | Neither | 0 | Unmeasured | 3 |
| Restore both | 2, 3 | 3 | 3 | Unmeasured |

The [threshold command run](../../../fixtures/captures/eos/lacp/minimum-1.json) and [threshold traffic record](../../../fixtures/captures/eos/lacp/threshold-1.json) cover three steps. Far-to-bond replies were 3, 0 and 3 before, during and after loss of peer 2. The far gateway responded to all nine probes. EOS reported `lowerLayerDown` and `notconnect` during the interruption even with peer 3 administratively enabled.

The reports bind each successful traffic run to its command capture and worker source by SHA-256. They contain selected assertions and counts. They do not establish packet loss during convergence, per-flow hashing, line rate, ASIC behavior, fallback operation, or performance across physical peers. See [LACP validation](../../../docs/lacp.md) for the checks that remain.
