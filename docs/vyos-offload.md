# VyOS Ethernet offload and firewall flowtables

A successful commit can leave requested features inactive. The [first live boot](../fixtures/captures/vyos/offload/trial-1.json) returned all seven statements. Its driver state and final kernel table identity were inconclusive. On the [second boot](../fixtures/captures/vyos/offload/repeat/provenance.json), the same seven statements returned and the observations below were complete.

| eth0 feature | Candidate | Before | After |
|---|---|---|---|
| Scatter-gather (SG) | on | off | off |
| TCP segmentation (TSO) | on | off | off |
| Generic segmentation (GSO) | on | off, requested on | off, requested on |
| Generic receive (GRO) | on | off | on |

The baseline already carried a GSO request. Its origin and the reason three flags stayed off are unknown. All four virtual driver readings lacked a fixed marker. The isolated virtio guest had no connected peer. There were no flowtables before commit. The kernel then showed one table for each of `ip` and `ip6` in `vyos_filter`, named `VYOS_FLOWTABLE_LABFLOW` with hook `ingress`, priority zero and device `eth0`. These observations cover table creation and the reported flags. The test supplied no enrollment rule, test traffic or hardware.

## Configuration and reference checks

The [Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) and [pinned CLI definitions](https://raw.githubusercontent.com/vyos/vyos-1x/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in) inform the Ethernet controls. The model retains explicit switchdev requests and the RX, SG, GSO, TSO, GRO, LRO, RPS, RFS and hardware TC offload settings. Device checks flag unconfirmed prerequisites, large receive offload on a forwarding path, hardware dependencies and missing software fallback. Driver capability and reported state must be verified independently.

The [flowtable guide](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html) describes interface membership, software and hardware paths and state-policy or forward-rule enrollment. The [flowtable template](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/firewall/nftables-offload.j2) defines the name prefix and ingress hook. The [firewall template](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/firewall/nftables.j2) creates both IP families. These pinned sources guide the checks. The guest version is recorded separately.

[Research examples](../fixtures/research/vyos.json) include tagged Ethernet, bonds, logical tunnels over Ethernet, explicit software and hardware modes, descriptions, state policy and IPv4/IPv6 TCP and UDP rules. Verify each tunnel and its return path independently. A referenced port or external dependency may remain unresolved. In hardware mode Rosetta checks for a matching hardware TC request per port. The fixed test profile accepts enrollment in forward rules only and flags missing state checks and missing corresponding acceptance. Review the entire rule order because subsequent packets can bypass later processing. An absent mode stays absent in the output.

## Qualification outstanding

Use the [sealed lab plan](../lab/vyos/offload/) to reproduce the configuration and driver readings. On supported physical Ethernet ports, capture initial and effective flags, link and driver versions, the NIC and firmware, and both directions of the traffic path. Verify hardware counters and fallback under load, policy behavior for allowed and denied flows, connection teardown, rollback, and behavior after a cold boot. Keep flow enrollment, successful forwarding and actual hardware acceleration separate in the evidence ledger.
