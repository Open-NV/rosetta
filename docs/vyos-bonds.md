# VyOS bonding

The VyOS projection models parent bond interfaces in `interfaces.interface`.
IPv4/IPv6 addresses, MTU, description, and VRF remain properties of that parent.
Member links are explicit `ethN` or `lanN` names. The supported bond modes are
`802.3ad` and `active-backup`.

For `802.3ad`, the model supports member interfaces, `min-links` from 0 through
16, LACP rate `slow` or `fast`, the documented hash policies, and optional
system MAC. The local minimum cannot exceed the number of configured members.
For `active-backup`, it supports members and an optional primary member. LACP
options are rejected in active-backup mode, and `primary` is rejected for
802.3ad. Members cannot carry their own address, VRF, or nested bond settings.

The mode behavior and option scope follow the [VyOS rolling bonding guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html).
The pinned configuration tree is
`.lab-cache/sources/vyos-vyos-1x/interface-definitions/interfaces_bonding.xml.in`.
The CLI parser and renderer preserve only explicitly supplied settings, rather
than materializing VyOS defaults.

A [rolling image trial](../lab/vyos/bond/) confirmed an active-backup configuration
with two named interfaces and an IPv4 /30. The ordinary commit also retained the
history and recovery preferences. There was no timed commit or link failure.
The [saved readback](../fixtures/captures/vyos/bond/running-readback.set) is
checked against the original candidate on each regression run.

This validates configuration shape only. A successful parse or native readback
does not prove that the NICs support bonding, that the upstream LACP partner is
matched, or that failover traffic behaves correctly. Review switch-side LACP,
physical member state, NIC driver/kernel support, and expected failover before
deployment. Parent interface addressing is not evidence of reachability.

## Active-backup traffic

A [separate isolated trial](../lab/vyos/failover/) used two virtual links and a Linux bridge peer in the same guest. After the active link was taken down, the other member became active. The peer returned three replies at baseline, three after the switch and three after the original link returned. The [recorded counters](../fixtures/captures/vyos/failover/trial-2.json) describe reachability at these checkpoints. Loss during convergence, independent peer behavior and physical failover remain open.
