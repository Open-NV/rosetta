# IOS XR EVPN EVI, Ethernet segment, and VXLAN subset

The typed subset covers global EVPN EVI identifiers, the EVI BGP route-target import/export lists, the `advertise-mac` flag, a Bundle-Ether EVPN Ethernet segment with a type-0 identifier and ES import route target, NVE interface VXLAN settings, and bridge-domain EVI/member-VNI association. A VXLAN bridge domain may use `member vni` without an EVI when that VNI is configured on an NVE interface. The subset deliberately leaves `router bgp`, the L2VPN EVPN address family, neighbors, and unrelated EVPN/L2VPN commands to other parsers.

An NVE entry requires a `Loopback` source interface and at least one individual VNI-to-multicast-group mapping. VNI ranges and multicast ranges are not accepted. A VNI and multicast group cannot be reused by another NVE interface. The source loopback must be defined and have unicast reachability to remote VTEPs, and the multicast underlay must provide Bidir PIM or PIM sparse mode. The typed projection checks syntax and local uniqueness; it does not establish those external prerequisites or hardware support.

The `member vni` bridge-domain form is documented for the ASR 9000 VXLAN gateway and DCI workflows. The EVI-plus-VNI form is retained for DCI associations; the VNI-only form requires a matching NVE membership. An EVI must be mapped to a bridge domain for service forwarding, and advertised MAC routes require `advertise-mac`; route-target policy and the BGP EVPN control plane must agree across peers. An Ethernet segment must use the same ESI and import route target on each participating PE. Single-active mode directs a VLAN service through one PE at a time and has failover consequences.

## References

- [ASR 9000 IOS XR 26.x EVPN features](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/evpn-features.html)
- [Cisco 8000 IOS XR EVPN configuration guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/evpn/25xx/configuration/guide/b-evpn-cg-cisco8000-25xx.pdf)
- [ASR 9000 IOS XR 24.x VXLAN implementation guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/implementing-VxLAN.html)

These are source-backed configuration candidates, not hardware or forwarding qualification.
