# VyOS VXLAN and EVPN projection

This VyOS projection covers VXLAN device address and endpoint settings, single VXLAN device VLAN-to-VNI mappings, bridge membership, selected BGP L2VPN-EVPN controls, per-VNI route distinguisher and route targets, and Ethernet EVPN uplink markers. It leaves BGP system ASN, neighbors, address-family activation outside this projection.

The VXLAN interface documentation lists 24-bit VNIs, source address/interface, unicast remotes, multicast group, UDP port, external control-plane mode, neighbor suppression, and VLAN-to-VNI mappings. VyOS documents UDP 8472 as the Linux default and 4789 as the IANA-assigned port. The model preserves explicit port values and does not infer a default. A source address is required by the docs when using VXLAN through L2VPN/EVPN. Multicast mode requires a multicast underlay, which this parser does not configure.

The BGP EVPN projection preserves the `advertise-all-vni`, head-end replication, per-VNI RD, and per-VNI route-target import/export controls. It does not prove that the selected VyOS/FRR build supports the full topology, that BGP peers are active, or that a route target is allocated correctly. Ethernet EVPN uplink is represented as a separate interface marker. It does not model ESI, DF election, aliasing, or multihoming peer state.

Validation rejects unrecognized paths under these command roots, duplicate keyed values, malformed IPs, noncanonical numeric values, out-of-range VLAN/VNI/port values, and incomplete EVPN VNI records. Other VyOS commands remain available to the generic parser. The candidate uses documentation-only addresses and does not configure secrets or a live peer.

## References

- [VyOS VXLAN](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html)
- [VyOS Ethernet EVPN multihoming uplink](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)
- [VyOS BGP](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
