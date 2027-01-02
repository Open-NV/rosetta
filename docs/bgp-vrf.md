# BGP address families in VRFs

For NX-OS, see [neighbors, prefix filters and OpenConfig in separate routing tables](nxos-bgp-vrf.md).
For IOS XR, see [provider sessions and customer VRFs](iosxr-l3vpn.md).
For Arista, the [isolated cEOS cases](eos-routed-vrf.md) show where the
RD and VPNv4 targets belong in the BGP VRF hierarchy.

Rosetta keeps BGP address families in named routing contexts separate from the global BGP address families. For the IOS family, each `vrf-afi-safi` row is keyed by native profile, VRF name, and address-family name. Its networks, neighbors, and redistribution settings remain attached to that scope during parsing, validation, and rendering. A neighbor address can therefore appear globally and in a VRF with distinct remote autonomous-system values.

The parser and renderer support IPv4 and IPv6 VRF address families for classic IOS and autonomous IOS XE. Cisco IOS XE Catalyst SD-WAN (cEdge) supports IPv4 and IPv6 service-VPN address families using the `unicast` spelling. cEdge VRF identifiers must be numeric service VPN IDs from 1 through 511 or 513 through 65530; transport VPN 0 and management VPN 512 are excluded.

`redistribute omp` is accepted only for cEdge IPv4 BGP address families, globally or under a service VPN. An optional `route-map` can filter the imported OMP routes. Autonomous IOS and IOS XE profiles reject OMP redistribution, as do cEdge IPv6 families. The feature is associated with the Cisco SD-WAN BGP command reference and routing guide, where the command is documented in BGP address-family configuration mode and the VRF form is shown for service VPNs. The qualified command reference records qualification beginning with IOS XE Catalyst SD-WAN 17.2.1r.

Source references:

- [Cisco IOS XE Catalyst SD-WAN BGP Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)
- [Cisco IOS XE Catalyst SD-WAN Routing Configuration Guide, 26.x and later](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=157)
- [Cisco IOS XE IP Routing Configuration Guide: Configuring a Basic BGP Network](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_irg-basic-net-0.html)

These mappings model configuration syntax, not BGP operational state. Platform release, device mode, VRF existence, interface membership, and route-map dependencies still need validation against the target. Translation between cEdge and autonomous profiles is rejected when the source row carries profile-specific semantics, so a service-VPN OMP rule is never flattened into an autonomous VRF.

## Neighbor sessions

The default BGP instance has independent neighbor descriptions, keepalive and hold timers in seconds and explicit eBGP hop counts. These settings can also appear on modeled IOS-family VRF peers. Under the common profile, timers on CLI targets require both values. SONiC and VyOS can preserve an individual timer without supplying an implicit value for the other one. The SONiC profile requires the generic default-VRF neighbor key and an enabled multihop flag paired with an explicit TTL.

This subset leaves zero keepalive, minimum hold-time, passwords, template inheritance, BFD interactions and dynamic neighbors outside the common session option mapping. Release-specific limits remain relevant. An eBGP hop count permits reaching a peer beyond the directly connected segment. It provides no authentication or TTL security guarantee.

Sources for these [offline vectors](../fixtures/typed/) include the following native references. The peer state and negotiated parameters require separate observation.

- [ios](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp4.html)
- [iosxe](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-int-features-0.html)
- [iosxr](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-bgp.html)
- [nxos](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-basic-bgp-101x.html)
- [eos](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)
- [vyos](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
- [iosxe_sdwan](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)
- [sonic](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang)
