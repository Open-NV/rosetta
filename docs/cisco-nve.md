# Cisco NVE and EVPN fabric projection

The typed projection covers a deliberately small native subset for autonomous IOS XE and NX-OS. It preserves the platform-specific syntax for NVE source interfaces and ingress replication, NX-OS VLAN to VNI bindings and anycast gateway SVIs, IOS XE numbered EVPN Ethernet segments, and NX-OS ESI port-channel bindings.

NX-OS NVE requires `feature nv overlay`. VLAN to VNI mappings require `feature vn-segment-vlan-based`. NVE source reachability and the BGP EVPN address family are configured separately. The projection does not infer or generate those BGP sessions. Cisco documents NVE and ingress replication in the [NX-OS 10.6 VXLAN guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/configuring-esi-tx.html) and the [IOS XE EVPN VXLAN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/evpn-vxlan-layer-2.html).

The NX-OS anycast gateway subset uses a global anycast MAC, VLAN `vn-segment` mapping, and the SVI command `fabric forwarding mode anycast-gateway`. Gateway IP addressing and VRF membership stay in the shared interface model. Verify the Nexus platform and release support before use. The command shape appears in Cisco's [NX-OS VXLAN configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-105x/m_configuring_vxlan_bgp_evpn.html).

On autonomous IOS XE, place the type 3 system MAC and explicit redundancy mode inside the port-channel Ethernet segment. The [IOS XE CE multihoming guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-ce-evpn-multihoming.html) describes single-active and all-active modes. Verify support on the actual SKU and release. The [ASR 1000 VXLAN profile](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/vxlan.html) uses a minimum member VNI of 4096. This limit applies only to the selected IOS XE profile.

NX-OS ESI port-channel bindings.

NX-OS NVE requires `feature nv overlay`. VLAN to VNI mappings require `feature vn-segment-vlan-based`. NVE source reachability and the BGP EVPN address family are configured separately. The projection does not infer or generate those BGP sessions. Cisco documents NVE and ingress replication in the [NX-OS 10.6 VXLAN guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/configuring-esi-tx.html) and the [IOS XE EVPN VXLAN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/evpn-vxlan-layer-2.html).

The NX-OS anycast gateway subset uses a global anycast MAC, VLAN `vn-segment` mapping, and the SVI command `fabric forwarding mode anycast-gateway`. Gateway IP addressing and VRF membership stay in the shared interface model. Verify the Nexus platform and release support before use. The command shape appears in Cisco's [NX-OS VXLAN configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-105x/m_configuring_vxlan_bgp_evpn.html).

IOS XE ESI examples are limited to type-3 system-MAC identifiers and all-active redundancy, with an interface binding. Cisco's IOS XE 16.12 [EVPN multihoming guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/xe-16-12/mp-l2-vpns-xe-16-12-book/evpn-multihoming.pdf) documents the interface association and all-active mode. Current Catalyst switch guides document additional ESI contexts and redundancy variants; those are not generalized here.

NX-OS ESI port-channel support uses global `evpn multihoming` plus `system-mac`, followed by the interface `ethernet-segment` and `esi system-mac` command. Cisco's [NX-OS 10.6 ESI multihoming guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/configuring-esi-tx.html) requires a Layer 2 port-channel, BGP EVPN, and a configured global system MAC. The projection covers the inherited system MAC form and uses an explicit local discriminator. Confirm overlay, port-channel, feature, ASIC, and release prerequisites on the target.

The CLI renderer adds a single shared interface or VLAN header. It preserves the nested Ethernet-segment command scope. Reachability, designated forwarder selection, link convergence and hardware programming require separate observation.

## NX-OS EVPN Multi-Site border gateway

The bounded Multi-Site projection accepts one complete BGW NVE with global `evpn multisite border-gateway <site-id>`, an NVE source loopback, BGP host reachability, a distinct border-gateway loopback, and at least one VNI member. The site ID is 1 through 281474976710655 and must match across all BGWs in the same site. Cisco's 10.7 guide gives a conflicting larger number in one section; this implementation uses the 48-bit maximum also stated in the guide's vPC procedure. Cisco requires the source and border-gateway loopbacks to have valid /32 addresses advertised through the transport network; this model cannot verify reachability, advertisement, site consistency, or operational Multi-Site prerequisites. The command is preserved only when explicitly configured.

The existing `nxos-evpn-multisite-bgw` research fragment is intentionally incomplete and must remain untyped. The following fragment exercises the NVE subcommands.

```text
feature nv overlay
evpn multisite border-gateway 100
interface loopback1
 ip address 192.0.2.1/32
interface loopback10
 ip address 192.0.2.10/32
interface nve1
 source-interface loopback1
 host-reachability protocol bgp
 multisite border-gateway interface loopback10
 member vni 50120
  ingress-replication protocol bgp
  multisite ingress-replication
```

These examples test syntax only. Confirm the target Nexus platform and release, VXLAN/EVPN feature support, BGP EVPN and transport routing, loopback uniqueness and reachability, site-ID agreement, DCI topology, MTU, and any vPC/anycast BGW requirements before deployment. Cisco documents the command location, one-NVE limit, site-ID range, distinct loopback requirement, and /32 transport advertisement in the [NX-OS 10.7 Multi-Site guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_multisite_93x.html).

The [10.7 Multi-Site procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_multisite_93x.html) enters the VNI submode for intra-site BGP replication and optional inter-site replication. The parser keeps the earlier compact form for input compatibility. The NX-OS renderer emits a nested member block and retains the inter-site setting separately per VNI. The site ID is a string in RFC 7951 JSON because its YANG type is uint64.
