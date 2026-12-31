# VyOS BGP filters on two private Ethernet links

[Trial 2](../../../fixtures/captures/vyos/bgp-transit/trial-2/provenance.json) ran VyOS rolling 2026.12.24-0014. The virtual router accepted both permitted routes and rejected both blocked routes. Its peer saw only the permitted exports, saw both withdrawn, and received both again after restoration.

The same packet counts were observed for IPv4 and IPv6. Each cell shows packets received out of eight sent **per family**. The directly connected destination checks that the path was working throughout.

| Peer action | Direct address | Permitted destination | Blocked destination |
|---|---:|---:|---:|
| Before advertising | 8 | 0 | 0 |
| Advertise both routes | 8 | 8 | 0 |
| Withdraw both | 8 | 0 | 0 |
| Advertise both again | 8 | 8 | 0 |

[Route and packet observations](../../../fixtures/captures/vyos/bgp-transit/trial-2/observations.json) · [Initial 50 commands](../../../fixtures/captures/vyos/bgp-transit/trial-2/initial.set) · [48 after removal](../../../fixtures/captures/vyos/bgp-transit/trial-2/removed.set) · [50 after restoration](../../../fixtures/captures/vyos/bgp-transit/trial-2/replaced.set)

[Trial 1](../../../fixtures/captures/vyos/bgp-transit/trial-1/provenance.json) confirmed the initial configuration. The test peer then passed the entire routing table to a function that expected one address family. We reproduced this offline and added a regression test. Trial 2 used a new guest with the same settings and the corrected peer.

These results cover one software release and eight route decisions. The test did not reboot VyOS, measure convergence time, test physical forwarding or use production traffic.

## What the test checks

The [two IOS XE examples](../../../docs/openconfig-bgp-filters.md) supply the neighbor policies. [Before boot](../filter_review/preflight.py), Rosetta translates them through OpenConfig and compares all 38 [VyOS commands](../filter_review/candidate.set) with the reviewed file. The [12 lab commands](support.set) add four Ethernet addresses, four static discard routes and four BGP network statements. See the VyOS guides to [BGP](https://docs.vyos.io/en/1.5/configuration/protocols/bgp.html) and [static routes](https://docs.vyos.io/en/1.5/configuration/protocols/static.html).

One VyOS guest uses two private Ethernet links. The sender and peer run in separate network namespaces inside the guest.

```text
sender (eth3) --- (eth1) VyOS AS 64512 (eth0) --- (eth2) peer AS 64513
```

The peer advertises two routes per address family. One matches a deny rule and the broader permit rule. The deny rule must win. VyOS also has two local routes per family, of which the peer should receive only one.

| Route | IPv4 | IPv6 |
|---|---|---|
| Import | `203.0.113.0/25` | `2001:db8:110::/64` |
| Reject on import | `203.0.113.128/25` | `2001:db8:111::/64` |
| Export | `198.51.100.0/25` | `2001:db8:210::/64` |
| Withhold on export | `198.51.100.128/25` | `2001:db8:211::/64` |

The sender targets the peer's directly connected address and an address in each advertised network. The receiver checks the source, sequence number and hop count. The direct address must remain reachable even when the peer withdraws both routes. The test then removes and restores the two permitted local network statements. It checks the exports seen by the peer while the underlying discard routes stay in place.

## Reproduce

From the repository root, follow the [VyOS lab setup](../commit_review/README.md#reproduction) for the helper image, signed ISO and Python environment. Stop other network labs first. Use a new private output directory. The launcher prompts for the live CD password and removes the container on exit.

```sh
bash lab/vyos/bgp_transit/run.sh "$HOME/rosetta-bgp-trial"
```

After a successful exit, check the saved events offline using the same checkout.

```sh
python3 - <<'PY'
from pathlib import Path
from lab.vyos.bgp_transit.report import replay

events = (Path.home() / "rosetta-bgp-trial" / "progress").read_text()
observations, configs = replay(events)
print(observations["stages"]["restored"])
PY
```

The guest records only known command indexes, quote positions, route states and packet counts. The [offline tests](../../../tests/opennv/test_vyos_bgp_transit.py) reconstruct each configuration, check both ends against Rosetta's predicted decisions and reject incomplete or inconsistent trials. Keep the private directory outside the repository.
