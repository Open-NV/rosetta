# Static FDB entries

The typed `static-fdb` subset models an explicit static unicast destination MAC, one existing VLAN, and one existing Layer 2 access or trunk interface for IOS, IOS XE, NX-OS, and EOS. It uses Cisco dotted hexadecimal MAC notation and stores the canonical lowercase form.

A candidate must define the VLAN and interface. A complete port declaration needs `switchport`, explicit mode and matching access or allowed trunk membership. The subset rejects routed interfaces, addresses/VRFs, port-channel members, multicast/broadcast/zero MAC addresses, duplicate `(VLAN, MAC)` entries, drop actions, and other destinations. To target an EtherChannel, model and name the port-channel interface itself with its explicit Layer 2 membership.

This is a static forwarding mapping, so it can override a dynamically learned entry for the same VLAN/MAC. Apply only after checking the forwarding intent and existing topology. The offline model does not prove interface existence on a particular device, VLAN operational state, hardware resource support, or data-plane forwarding. NX-OS release documentation lists platform exclusions for static entries, and vPC peers need matching static entries. Check the SKU and peer state separately. MACsec configuration on the same interface is not semantically validated by this subset. Platform and hardware compatibility remains outside its scope.

For NX-OS the renderer distinguishes `interface ethernet 1/2` from
`port-channel 20` in the destination clause. A VLAN may have several
destinations with different MAC addresses. Reusing a MAC across VLANs
produces independent entries. Review changes to the complete table before
replacing it. Partial merges cannot move an existing destination.

## EOS readback projections

The [cEOSarm trial](../fixtures/captures/eos/switching-features/#trial-two)
captured static MAC statements with compact Ethernet identifiers. The
selected lines retain the VLAN membership but omit `switchport`. One
case also omits `switchport mode access`. For EOS Ethernet ports of this
form the parser preserves explicit access VLAN membership or trunk mode
and allowed list without inventing any missing attributes. It rejects
explicit routed state, an address, an incompatible VLAN or a channel
member. The full-device gate reports `eos-fdb-port-state-unverified`
until both layer and mode are explicit. Exact selected lines cannot
establish operational mode.

## Vendor references

- Cisco Catalyst 2960 IOS 15.0(2)SE command reference documents the static unicast entry, VLAN range, and physical or port-channel destinations: [mac address-table static](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html).
- Cisco Catalyst 9300 IOS XE 17.12 system management guide documents static MAC entries and their VLAN/interface mapping: [MAC Address Table](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=28), with command reference at [page 55](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=55).
- Cisco Nexus 9000 NX-OS 10.7 layer-2 guide documents static interface destinations and notes that static entries override dynamic entries: [Configuring Layer 2 Switching](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html).
- Arista EOS 4.37 documents static entries using VLAN plus Ethernet or port-channel destinations: [Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer).

The model deliberately limits MAC type to unicast and destination to an interface, even where vendor commands expose extra variants. IOS XR, managed IOS XE SD-WAN, SONiC, and VyOS are excluded. The inventory examples for those profiles describe different behavior or do not provide a grounded equivalent static CLI entry.
