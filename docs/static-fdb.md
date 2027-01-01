# Static FDB entries

[Move a static MAC through OpenConfig](openconfig-fdb.md) between IOS, standalone IOS XE, NX-OS and EOS. The example follows actual frames through the translated configuration.

See [MAC address learning](mac-learning.md) for dynamic source addresses, VLAN overrides and traffic tests.

The unicast part of the typed `static-fdb` subset models an explicit static unicast destination MAC, one existing VLAN, and either one existing Layer 2 access or trunk interface or an explicit drop action for IOS, IOS XE, NX-OS, and EOS. It uses Cisco dotted hexadecimal MAC notation and stores the canonical lowercase form.

A candidate must define the VLAN. A forwarding entry also needs a modeled interface. A complete port declaration needs `switchport`, explicit mode and matching access or allowed trunk membership. A drop entry has no forwarding interface and rejects multicast, broadcast, and zero MAC addresses. The subset also rejects routed interfaces, addresses/VRFs, port-channel members, duplicate `(VLAN, MAC)` entries, and other destinations. To target an EtherChannel, model and name the port-channel interface itself with its explicit Layer 2 membership.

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

## Static unicast across access and trunk ports

The [cEOSarm 4.35.8M recording](../fixtures/captures/eos/fdb/context/trial-1/observations.json)
uses a single private switch. Ethernet2 is the untagged source. Ethernet3
is in VLAN 100. Ethernet4 allows 100 and 999 with native VLAN 999.
Ethernet5 is isolated in VLAN 101. Each of two samples per stage compares
the selected running configuration and static MAC table, then sends four
frames to the test MAC and four to a separate unknown destination.

| Stage | Static table for 0200.0000.0010 | Target on Ethernet3 | Target on Ethernet4 |
|---|---|---:|---:|
| Starting state | Absent | 4 untagged | 4 tagged |
| Pin to access | Ethernet3 | 4 untagged | 0 |
| Remove access entry | Absent | 4 untagged | 4 tagged |
| Pin to trunk | Ethernet4 | 0 | 4 tagged |
| Remove trunk entry | Absent | 4 untagged | 4 tagged |

Both samples matched the table above. Tagged copies carried VLAN 100.
The unknown destination reached both VLAN 100 receivers in every sample.
Neither destination reached Ethernet5. The probe reconstructs a tag
stripped by Linux using [packet socket auxiliary data](https://man7.org/linux/man-pages/man7/packet.7.html)
before comparing the bytes and sequence. No duplicates or unexpected copies
were recorded. The [provenance](../fixtures/captures/eos/fdb/context/trial-1/provenance.json)
identifies the image and exact scripts. Interface defaults remain omitted
from the selected CLI text. The packet result applies to these virtual ports
only. Physical forwarding, scale and persistence require separate checks.

The [EOS input set](../fixtures/research/eos.json) retains the original
command spelling on Ethernet3 and the alternative on Ethernet4. The
[IOS](../fixtures/research/ios.json), [autonomous IOS XE](../fixtures/research/iosxe.json)
and [NX-OS](../fixtures/research/nxos.json) companion pairs add access or
trunk context around their own original command. These six Cisco examples
passed offline checks. No Cisco switch was exercised by this EOS trial.
See [Arista's static MAC reference](https://www.arista.com/en/um-eos/eos-data-transfer)
for the configuration, removal and display commands.

## Static multicast

A group entry keeps a sorted, unique set of interface names in the
`multicast-interface` leaf-list. Each port must have matching membership in
the declared VLAN. A group cannot use the unicast interface field or a drop
action. The low bit of the first octet distinguishes a group. Broadcast,
the 01:80:c2:00:00:00 through 0f link-local block and 01:00:5e:00:00:xx are
excluded. Expansion stops at 4,096 outputs, a software safety bound.
Verify the actual replication limit, snooping policy, available resources
and topology. The device review gate always flags group replication.

The [Catalyst 9300 IOS XE 17.18 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/configuration_guide/sys_mgmt/b_1718_sys_mgmt_9300_cg/administering_the_device.html#id_1828) describes multiple
interfaces for multicast. For IOS, compare the 2960 command reference below
and the [Catalyst 3550 example](https://community.cisco.com/t5/other-network-architecture-subjects/3550-switch-multicast/m-p/304394/highlight/true) with two physical ports.
The [physical and aggregate example](https://community.cisco.com/t5/switching/multicast-mac-address-table-empty/td-p/2200524) comes from a troubleshooting
discussion. It motivates a regression fixture and does not establish
hardware support. IOS accepts a hyphenated keyword for group input in
this projection. Output uses the current spaced command. Confirm syntax on
the exact release. Nexus unicast input also accepts abbreviated dotted
hexadecimal groups such as `1.1.1` in the Nexus guide. Each group is
left-padded to four digits. NX-OS multicast stays outside this projection.

The [isolated EOS observations](../lab/eos/fdb/README.md) explain why
multiple lines for the same group can combine. For instance, `Et3` and
`Po21` on separate lines form a single destination set. Overlapping entries
are rejected. Reapplying a smaller output set may leave the old ports
active. Check the existing table and plan a complete replacement with a
rollback and traffic checks. An empty aggregate can establish the saved
port selection only. A port-channel with an explicit allowed list and trunk
mode can omit `switchport` on EOS group readback. That omission still
requires a port-state review.

The tested cEOS image did not establish persistent forwarding for the two
IP-mapped group addresses. As a conservative limit, this EOS projection
excludes the entire IPv4-mapped 01:00:5e:00:00:00/25 and IPv6-mapped
33:33:00:00:00:00/16 ranges. The tests cover two addresses only. They do
not establish what every address or EOS release will do.

## Vendor references

- Cisco Catalyst 2960 IOS 15.0(2)SE command reference documents the static unicast entry, VLAN range, and physical or port-channel destinations: [mac address-table static](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html).
- Cisco Catalyst 9300 IOS XE 17.12 system management guide documents static MAC entries and their VLAN/interface mapping: [MAC Address Table](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=28), with command reference at [page 55](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/configuration_guide/sys_mgmt/b_1712_sys_mgmt_9300_cg.pdf#page=55).
- Cisco IOS XE documentation describes static unicast drop entries and notes that the command is release dependent: [Catalyst 9000 Configure MAC](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/cdp-lldp-mac-udld/cdp-lldp-mac-udld-configuration-guide/c-configure-mac.html).
- Cisco Nexus 9000 NX-OS 10.7 layer-2 guide documents static interface destinations and notes that static entries override dynamic entries: [Configuring Layer 2 Switching](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-layer-2-switching.html).
- Arista EOS 4.37 documents static entries using VLAN plus Ethernet or port-channel destinations: [Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer).
- Arista EOS 4.37 also documents unicast drop entries without a port and their packet discard behavior: [Data Transfer](https://www.arista.com/en/um-eos/eos-data-transfer).

EOS supports a static unicast drop entry without a port. The vendor guide says packets matching its MAC and VLAN are dropped. The [EOS trial](../fixtures/captures/eos/mac-aging/trial-1.json) read back `mac address-table static 0200.0000.0240 vlan 240 drop` alongside VLAN 240. This was a configuration readback check and sent no traffic. The projection records configured intent and does not verify data-plane discard.

Vendor documentation also describes static unicast drop entries on IOS XE. Support is release and platform dependent, so confirm the target command reference before applying the form. The model currently renders the same `drop` form across its four profiles; an accepted parse or render is not a platform capability check. IOS XR, managed IOS XE SD-WAN, SONiC, and VyOS are excluded. The inventory examples for those profiles describe different behavior or do not provide a grounded equivalent static CLI entry.
