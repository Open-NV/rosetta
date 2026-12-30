# VyOS static BFD on isolated Ethernet

The [first trial](../../../fixtures/captures/vyos/bfd-static/trial-1/provenance.json)
ran the signed 2026.12.24-0014 rolling image on one virtual CPU.
The [candidate](candidate.set) supplies a 500 ms transmit and receive
interval, multiplier 5 and two static BFD clients. There is no explicit
peer definition. The only backup uses distance 200.

## What the guest did

Two internal QEMU hubs connect eth0 to eth2 and eth1 to eth3. The last
two ports move into a guest-only network namespace before the test.
The peer injects traffic from 203.0.113.2 through the router at
203.0.113.1. It distinguishes primary 192.0.2.1 and alternate 192.0.2.3
by the observed Ethernet destination and checks the replies. The
router's uplink is 192.0.2.2/29. Both gateways remain reachable on the
same Ethernet segment. Only BFD transmissions from the simulated peer
stop during interruption. ARP and the connected positive control continue.

The [observations](../../../fixtures/captures/vyos/bfd-static/trial-1/observations.json)
contain two FRR peer, selected route and kernel route samples in every
stable stage. Each row below reports returned probes out of those sent.

| Stage | BFD | 198.18.5.0/24 | 198.51.100.0/24 | Connected control |
|---|---|---|---|---|
| Initial silence | Down | Absent, 0/12 | Backup, 12/12 | 12/12 |
| Active | Up | Primary, 16/16 | Primary, 16/16 | 16/16 |
| Withdrawn | Down | Absent, 0/16 | Backup, 16/16 | 16/16 |
| Recovered | Up | Primary, 16/16 | Primary, 16/16 | 16/16 |

During interruption the floating route returned five probes on the
primary and nineteen on the backup. No single-path probe exited in
the following withdrawn stage. These stage totals measure software
forwarding through one VM. They cannot establish a convergence bound,
ASIC behavior, link independence, reboot persistence or hardware scale.

[Before](../../../fixtures/captures/vyos/bfd-static/trial-1/readback-1.set)
and [after](../../../fixtures/captures/vyos/bfd-static/trial-1/readback-2.set)
the packet sequence, the same eight statements were returned. The guest
sends only indices into the fixed candidate and masks indicating quoted
tokens. The host rejects unknown values, omissions and duplicate indices.
The staged decoder also requires the labeled states and packet totals.
The provenance pins the scripts and the deterministic probe archive.

## Reproduce

From the repository root with the local Python environment, Docker and
the pinned signed image available, run one phase at a time.

```sh
bash lab/vyos/run.sh bfd-static
```

Wait for removal of the lab container before the independent configuration
trial. Its [31 commands](../staticpaths/candidate.set) exercise IPv4, IPv6,
VRF lookup, interface-only paths, disabled paths and discard actions.

```sh
bash lab/vyos/run.sh staticpaths
```

The [second guest](../../../fixtures/captures/vyos/staticpaths/provenance.json)
retained all 31 scoped statements. The sanitizer exports allowlisted
lines in candidate order, retaining native quotes. No traffic or BFD
adjacency was measured in this guest. Keep the image, private scratch
directory and console transcript outside Git. The replay tests need no
VM, Docker daemon or console credentials.

```sh
python -m pytest -q tests/opennv/test_vyos_bfd_guest.py tests/opennv/test_vyos_static.py tests/opennv/test_vyos_interface_route.py tests/opennv/test_vyos_static_capture.py
```

See the [model and sources](../../../docs/bfd.md#vyos-route-clients-and-floating-paths)
for path grouping and release-specific limits.
