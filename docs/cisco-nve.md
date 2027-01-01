# Cisco NVE and EVPN fabric projection

The typed projection covers a deliberately small native subset for autonomous IOS XE and NX-OS. It preserves the platform-specific syntax for NVE source interfaces and ingress replication, NX-OS VLAN to VNI bindings and anycast gateway SVIs, IOS XE numbered EVPN Ethernet segments, and NX-OS ESI port-channel bindings.

NX-OS NVE requires `feature nv overlay`. VLAN to VNI mappings require `feature vn-segment-vlan-based`. NVE source reachability and the BGP EVPN address family are configured separately. The projection does not infer or generate those BGP sessions. Cisco documents NVE and ingress replication in the [NX-OS 10.6 VXLAN guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/configuring-esi-tx.html) and the [IOS XE EVPN VXLAN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/evpn-vxlan-layer-2.html).

The NX-OS anycast gateway subset uses a global anycast MAC, VLAN `vn-segment` mapping, and the SVI command `fabric forwarding mode anycast-gateway`. Gateway IP addressing and VRF membership stay in the shared interface model. Verify the Nexus platform and release support before use. The command shape appears in Cisco's [NX-OS VXLAN configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-105x/m_configuring_vxlan_bgp_evpn.html).

On autonomous IOS XE, place the type 3 system MAC and explicit redundancy mode inside the port-channel Ethernet segment. The [IOS XE CE multihoming guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-ce-evpn-multihoming.html) describes single-active and all-active modes. Verify support on the actual SKU and release. The [ASR 1000 VXLAN profile](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/vxlan.html) uses a minimum member VNI of 4096. This limit applies only to the selected IOS XE profile.

## Compare two Nexus switches on the same Ethernet segment

[Leaf A](../examples/nxos-esi-leaf-a.cfg) and [Leaf B](../examples/nxos-esi-leaf-b.cfg) each have two routed links to the core and two Layer 2 port channels. They carry VLANs 110 and 120. They use different local port-channel numbers.

```sh
.venv/bin/rosetta check-pair nxos examples/nxos-esi-leaf-a.cfg examples/nxos-esi-leaf-b.cfg
```

The examples pass the offline comparison. The two review items in the report cover forwarding, platform support and failover. We have no NX-OS device readback for this example. Both [Nexus 9300v Lite boot attempts](../lab/nxos/README.md#trial-outcomes) ended before reaching the CLI.

### Why port-channel10 matches port-channel20

A switch uses an Ethernet Segment Identifier (ESI) to identify a shared connection. With a Type 3 ESI, both the system MAC and the local number must agree. These switches inherit the same global MAC, `0200.0000.aa01`.

| Switch | Interface | Configured ESI command | Effective local number |
|---|---|---|---:|
| Leaf A | port-channel10 | `esi system-mac` | 10, inherited from the port |
| Leaf B | port-channel20 | `esi system-mac 10` | 10, explicitly configured |

Removing `10` on Leaf B changes its local number to 20. Rosetta reports `nxos-esi-identifier-mismatch`. The second pair, port-channel30 and port-channel40, share the same manually assigned Type 0 identifier.

Rosetta preserves the distinction between inherited and explicit values when rendering a configuration. The [Cisco Nexus 9000 NX-OS 10.7(x) guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.pdf#page=44) describes these five forms.

| Native command under `ethernet-segment` | Source of the identifier |
|---|---|
| `esi 0001.0203.0405.0607.0809` | Explicit ten-byte Type 0 value starting with 00 |
| `esi system-mac` | Global MAC and port-channel number |
| `esi system-mac 10` | Global MAC and explicit local number |
| `esi system-mac 0200.0000.bb01` | Local MAC and port-channel number |
| `esi system-mac 0200.0000.bb01 10` | Local MAC and explicit local number |

Only forms that inherit the MAC require a global `system-mac`. Missing and explicit zero discriminators have different meanings. Cisco's option table gives the range 0 through 16,777,215. We use that range and the three-byte field in [RFC 7432 section 5](https://www.rfc-editor.org/rfc/rfc7432.html#section-5). An all-zero Type 0 identifier is reserved for a single-homed attachment. Rosetta rejects it for this multihoming profile.

### What the check covers

The paired example uses the physical IP (PIP) design described in [Cisco's multihoming procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.pdf#page=42). Each peer needs its own IPv4 fast-reroute source, enabled routed Ethernet links with core tracking, enabled Layer 2 port channels and active LACP members. The check compares effective ESIs, service VLANs, supplied VLAN-to-VNI mappings, native VLANs, MTUs, designated forwarder election, per-EVI auto-discovery advertisement and the delay before restoring a segment. It rejects conflicting vPC configuration and duplicate local identifiers. Compare two fragments containing the same set of shared segments. Unrelated segments on only one switch will cause a mismatch.

The examples use modulo election and a one-second election timer. Rosetta preserves omitted defaults, explicit `ead-evi route`, `ethernet-segment delay-restore time` from 30 to 1000 seconds, and the per-leaf `frr anycast source-ip`. This protects Layer 2 host paths. It provides no evidence about OSPF or IS-IS fast reroute.

### What still needs a lab

These fragments assume the underlay, BGP EVPN, VXLAN tunnel interfaces, VLAN-to-VNI mappings and required hardware resources are already in place. Confirm model, release, licenses and TCAM allocation before testing. Check that the fast-reroute source is unique throughout the fabric. The pair check can compare only the two supplied leaves.

On supported switches, save the running configuration and check `show nve ethernet-segment summary` on both leaves. Verify the expected forwarding role and host traffic per VLAN. Test loss and restoration of one core link, all core links and a local member separately. Measure loss, duplicates, convergence and recovery. [Share a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the model, release and observed result.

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
