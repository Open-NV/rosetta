# BGP address families in VRFs

Rosetta keeps BGP address families in named routing contexts separate from the global BGP address families. Each `vrf-afi-safi` row is keyed by native profile, VRF name, and address-family name. Its networks, neighbors, and redistribution settings remain attached to that scope during parsing, validation, and rendering. A neighbor address can therefore appear globally and in a VRF with distinct remote autonomous-system values.

The parser and renderer support IPv4 and IPv6 VRF address families for classic IOS and autonomous IOS XE. Cisco IOS XE Catalyst SD-WAN (cEdge) supports IPv4 and IPv6 service-VPN address families using the `unicast` spelling. cEdge VRF identifiers must be numeric service VPN IDs from 1 through 511 or 513 through 65530; transport VPN 0 and management VPN 512 are excluded.

`redistribute omp` is accepted only for cEdge IPv4 BGP address families, globally or under a service VPN. An optional `route-map` can filter the imported OMP routes. Autonomous IOS and IOS XE profiles reject OMP redistribution, as do cEdge IPv6 families. The feature is associated with the Cisco SD-WAN BGP command reference and routing guide, where the command is documented in BGP address-family configuration mode and the VRF form is shown for service VPNs. The qualified command reference records qualification beginning with IOS XE Catalyst SD-WAN 17.2.1r.

Source references:

- [Cisco IOS XE Catalyst SD-WAN BGP Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)
- [Cisco IOS XE Catalyst SD-WAN Routing Configuration Guide, 26.x and later](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=157)
- [Cisco IOS XE IP Routing Configuration Guide: Configuring a Basic BGP Network](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-basic-net-0.html)

These mappings model configuration syntax, not BGP operational state. Platform release, device mode, VRF existence, interface membership, and route-map dependencies still need validation against the target. Translation between cEdge and autonomous profiles is rejected when the source row carries profile-specific semantics, so a service-VPN OMP rule is never flattened into an autonomous VRF.
