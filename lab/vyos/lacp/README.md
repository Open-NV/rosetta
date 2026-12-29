# VyOS 802.3ad Ethernet trial

Run `./lab/vyos/run.sh lacp` from the repository root after the [signed ISO setup](../README.md). Stop any other network guest first. The launcher runs a single vCPU under QEMU TCG with 2 GiB of guest memory, in a one-CPU container limited to 3 GiB with Docker networking disabled. The read-only ISO and [test bundle](bundle.py) are the only drives. No tap, bridge to the host, user network or external switch participates.

| Internal QEMU link | VyOS bond0 | Linux peer bond0 in a separate namespace |
| --- | --- | --- |
| 0 | eth0 | eth2 |
| 1 | eth1 | eth3 |
| Addresses | 192.0.2.10/30 | 192.0.2.9/30 |

The [eight native commands](candidate.set) include a minimum of one link, fast LACP, a layer 2+3 transmit hash and a history setting. See the [VyOS rolling guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html) and the [pinned command definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bonding.xml.in#L110-L143). The [offline variants](../../../tests/opennv/test_vyos_lacp_variants.py) exercise ten other combinations across five hash choices and two LACP rates. They have no live observations.

The [probe](probe.py) records an exact token match on the selected running configuration after commit. One Linux peer then negotiates 802.3ad over the two internal links. Before and after each set of pings, the [state check](projection.py) requires the expected member count and reciprocal actor and partner IDs, keys, port numbers, priorities and forwarding state. It reads [the Linux bonding status file](https://github.com/torvalds/linux/blob/v6.12/drivers/net/bonding/bond_procfs.c#L152-L241) at both ends. It also requires the lowered local interface to be down and checks any remaining actor state for that pair. The worker removes the temporary namespace on exit. The disposable guest is then stopped.

## Recorded trials

[Trial 1](../../../fixtures/captures/vyos/lacp/trial-1.json) used the default virtio link settings. All eight statements matched after commit. The state check timed out before the first traffic sample. The report records no replies or successful negotiation. A timeout alone cannot distinguish a parser mismatch from a negotiation failure.

The second boot used the same image, candidate and byte-identical guest test bundle. It advertised 1,000 Mb/s and full duplex on all four virtual adapters. [QEMU's virtio options](https://github.com/qemu/qemu/blob/v7.2.0/hw/net/virtio-net.c#L3271-L3291) and [Linux's duplex check](https://github.com/torvalds/linux/blob/v6.12/drivers/net/bonding/bond_3ad.c#L2458-L2491) motivated this change. The advertised speed is a virtual interface setting. These trials do not measure throughput or isolate the cause of the first timeout.

[Trial 2](../../../fixtures/captures/vyos/lacp/trial-2.json) reached reciprocal forwarding state on both members with three of three replies in each direction. After local eth0 was administratively lowered, the probe could not verify the single-member state within its observation window. It recorded no subsequent traffic result. Administrative shutdown inside the guest does not necessarily withdraw carrier at the other end of a virtual link.

## Simulated carrier changes

The [administrative-shutdown revision](https://github.com/Open-NV/rosetta/tree/b48de511b2aeb9c5ad7ad5195c782485b8451bfa/lab/vyos/lacp) preserves the original worker used in trials 1 and 2. The next revision keeps the same eight input commands and explicit link settings. Its [controller](carrier.tcl) uses QEMU's [set_link command](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html#command-QMP-net.set_link) through private pipes inside the container. It lowers carrier on both virtual adapters in one pair, then raises both before moving to the other pair. The guest's administrative configuration stays unchanged.

Each transition requires both QEMU acknowledgments, the expected carrier state at both ends, and a fresh reciprocal LACP check around the traffic samples. The monitor accepts only the four transitions in order. A request, an acknowledgment or an incomplete sample cannot certify the next phase. The 320-second worker budget bounds the entire sequence. Timeout or interruption can leave partial evidence. Only allowlisted markers, counts and hashes reach the reports. No console logs, live interface identities or images belong in source control.
