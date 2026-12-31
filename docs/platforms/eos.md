# Arista EOS

EOS is a Linux-based network operating system whose user-facing configuration is hierarchical CLI and whose feature coverage depends on the switch family, forwarding ASIC, EOS release, and license. The Arista manual is release- and hardware-aware; examples below are representative CLI fragments, not a promise that a command is supported on every EOS SKU. Use an EOS release matching the target product and check the platform-specific command support and licensing before translating a feature.

[DirectFlow](../eos-directflow.md) covers persistent forwarding rules, priorities, timeouts, rewrites and a hardware test plan.

[Check a tagged MACsec pair](../macsec-pair.md#arista-eos-on-a-tagged-ethernet-handoff) or [review the cEOS port-security and profile trials](../../lab/eos/ethernet_security/README.md).

[Check zero-touch provisioning](../eos-host.md) to compare a saved flash setting with the mode reported by EOS or to translate a USB provisioning file.

## Lab and validation constraints

- vEOS-lab is useful for control-plane and configuration-shape exercises, but it does not model every physical ASIC, front-panel port, transceiver, timing behavior, or hardware-offloaded feature. Do not infer physical-switch support from a successful virtual configuration.
- EOS command grammar and feature behavior move across release trains. These examples use broadly established EOS syntax; verify commands against the target release manual and CLI help.
- MACsec is a notable hardware and license boundary. Arista documents point-to-point MKA operation, static SAK for cases where MKA is unsuitable, and platform/license requirements. Test the peer, cipher, link, and key lifecycle on actual supported hardware. Never copy fixture keys to a real network.
- L2 VLAN/trunk, L3 SVI, routed port, VRF, BGP, ACL, port-channel, MLAG, and route-map examples each depend on the expected interface and topology being present. MLAG additionally requires a correctly paired peer-link/keepalive design.

## Native configuration examples

The fixtures in [`fixtures/research/eos.json`](../../fixtures/research/eos.json) are small standalone fragments with documentation URLs and explicit assumptions. The expanded set covers access/trunk VLANs, SVIs, routed ports and subinterfaces, LAG/MLAG, IPv4/IPv6 BGP and EVPN, route policy, ACLs, VRFs, OSPF, VRRP, STP, LLDP, NTP, syslog, sFlow, QoS and MACsec. Examples intentionally use documentation address space and placeholder lab credentials.

## Sources

- [EOS 4.37 user manual](https://www.arista.com/en/um-eos/eos-user-manual) (release-specific navigation and platform support)
- [EOS VLANs](https://www.arista.com/en/um-eos/eos-vlans)
- [EOS IPv4](https://www.arista.com/en/um-eos/eos-ipv4)
- [EOS BGP](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)
- [EOS data plane security and MACsec](https://www.arista.com/en/um-eos/eos-data-plane-security)
- [EOS VXLAN](https://www.arista.com/en/um-eos/eos-vxlan)
