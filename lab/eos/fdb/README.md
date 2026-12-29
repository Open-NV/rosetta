# Static MAC forwarding on cEOSarm 4.35.8M

The [second trial](../../../fixtures/captures/eos/fdb/trial-2.json) reproduced an important change-control risk. Adding Ethernet3 to the group already using Ethernet4 and Ethernet5 retained both old ports. To reduce the set, review removal and recreation as one change. Removal can temporarily flood traffic to the VLAN. Rosetta never inserts that change automatically.

## What was measured

One isolated switch had an Ethernet2 sender in VLAN 314. Receivers on Ethernet3, Ethernet4 and Ethernet5 were in the same VLAN. Ethernet6 was in VLAN 315. Port-Channel21 and Port-Channel22 were empty trunks. Ethernet7 was reserved for logging overrides.

The [worker](frames.py) checks both ends of each private link. It uses experimental EtherType 0x88b5 and a fresh random marker. Each observation sends four distinct frames per destination and counts distinct sequence numbers on each receiver. Unexpected copies are counted separately. Each state has two running configuration projections and two traffic samples. The third trial also checks the multicast table and counts any new lines outside the selected configuration. No private packet bytes are stored.

| State in trial 2 | Unicast receivers | Ordinary multicast receivers | What changed |
|---|---|---|---|
| baseline | 3, 4, 5 | 3, 4, 5 | No static entry |
| one | 4 | 3 | Single targets |
| separated | none | 3, 5 | Drop unicast and add a port |
| range | none | 3, 4, 5 | Contiguous group |
| list | 5 | 3, 5 | Remove group before setting a shorter list |
| compact | 5 | 4, 5 | Recreate with reversed input order |
| mixed | 5 | 3, 4, 5 | Add 3 without deleting the old entry |
| single | 5 | 4 | Recreate with one port |
| aggregate | 5 | none | Only empty port-channels configured |
| combined | 5 | 3 | Ethernet3 and an empty port-channel |
| removed | 3, 4, 5 | 3, 4, 5 | Remove the static entries |

Each listed receiver got four copies per sample. The unknown-group control reached ports 3, 4 and 5 throughout trials 2 and 3. Port 6 got zero. No packet traversed an active aggregate. These observations do not qualify physical switching, line rate, a routed path or persistence across reload.

## Rejected assumptions

- [Trial 1](../../../fixtures/captures/eos/fdb/trial-1.json) has an all-zero baseline after 40 seconds and an incomplete selector for VLAN ranges, trunk ranges and short port lists. It is retained as negative evidence. Trial 2 waited 70 seconds and recognized those forms.
- Trial 2 read back the ordinary multicast destination `0300.0000.0314`. The two IP-mapped group entries were absent from the projection even though the CLI session recorded no rejection.
- [Trial 3](../../../fixtures/captures/eos/fdb/trial-3.json) repeated those commands with different destinations. Neither `0100.5e40.0301` nor `3333.ff00.0314` appeared in the selected configuration or multicast table. There were no additional unselected configuration lines. The Ethernet probes for both addresses still reached all three same-VLAN receivers. Rosetta excludes the mapped ranges on EOS pending separate qualification. These frames contained no IPv4 or IPv6 payload. Real IGMP, MLD and IP multicast behavior remain open.
- Global disable and both Ethernet7 link-status overrides appeared in repeat reads. Explicit resets removed the overrides in trial 3. No collector delivery was tested.

## Reproduction

Use the [lab prerequisites](../README.md) and an authorized local archive. The [history index](../../runner-history.json) ties each capture and worker digest to the exact Git revision. Trials 1 and 2 use the earlier three-target worker. The current probe uses five targets. [Plan 1](plan1.py) and [plan 2](plan2.py) retain the original command sequences. The [current plan](probe.py) includes both mapped groups.

Run from the repository root. Use a fresh external cache for each run. Stop any other lab first and verify cleanup before proceeding to another guest.

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh fdb
```

The runner uses a single CPU and no external network. It writes `captures/fdb/observations.json` below the selected cache. The completion field means all phases ran. Review the two sets of observations and all controls before making a forwarding claim. Recheck the committed results offline with `python -m pytest tests/opennv/test_eos_fdb_lab.py`. A checkout with Git history also supports `python tools/runner_history.py`.
