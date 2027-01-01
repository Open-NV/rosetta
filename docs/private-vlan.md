# Typed Private VLAN subset

The projection keeps a primary VLAN, its isolated or community secondary VLANs, and Ethernet host or promiscuous port bindings together. It rejects incomplete domains, duplicate VLAN membership, unassociated ports, unsupported port roles, and cross-profile syntax. Cisco IOS and autonomous IOS XE require an explicit transparent VTP mode in this subset; NX-OS requires the private-VLAN feature. The target must also have all referenced VLANs and Ethernet interfaces declared.

For Cisco IOS and IOS XE, the projection covers primary/secondary VLAN association, host ports, and non-trunk promiscuous ports. It does not model private-VLAN trunks, SVI mappings, Layer 3 behavior, VTP server/client modes, or feature combinations. Cisco’s IOS XE 17.18 VLAN guide lists C9350 and C9610 as the platforms introducing private VLAN support there; verify the exact SKU and release before use.

NX-OS uses its documented `feature private-vlan` activation and private-VLAN host/promiscuous interface forms. The excerpted scope does not include SVIs, private-VLAN trunks, forwarding prerequisites outside the feature, or routing behavior.

EOS uses an ordinary primary VLAN. Each secondary declares its type and primary. A host port uses ordinary access membership. The supported trunks list one primary and its secondaries. A secondary trunk includes the explicit private VLAN option. Rosetta accepts only isolated secondaries on that trunk. A promiscuous trunk translates the listed secondaries to the primary in the egress direction. Additional unrelated VLANs and partial translations require separate modeling. The Cisco primary and association commands are rejected on EOS. Validate forwarding IDs, TCAM availability and bidirectional tag behavior on hardware.

## References

- [Cisco Catalyst 3750-X IOS 15.0(2)SE Private VLAN guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swpvlan.html)
- [Cisco IOS XE 17 VLAN Configuration Guide, Configure Private VLAN](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-private-vlan.html)
- [Cisco Nexus 9000 NX-OS 10.6(x) Layer 2 Switching Guide, Private VLANs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-106x/m-configuring-private-vlans.html)
- [Arista EOS 4.37.1F VLANs](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans)

On [IOS XR](xr-etree.md), bridge split horizon and EVPN E-Tree can isolate customer ports. Rosetta keeps these rules in their native service context. It cannot translate them directly into a private VLAN domain.

## cEOSarm 4.35.8M readback

[Trial 1](../fixtures/captures/eos/pvlan/trial-1.json) matched six cases. The [combined configuration](../fixtures/captures/eos/pvlan/combined-readback.cfg) joins the 18 allowed lines in case order. Individual secondary and trunk fragments depend on the rest of the domain. The device returned the private VLAN option first on Ethernet2. Both this order and the input order must preserve the same model. Missing trunk mode or a conflicting secondary still fails. On physical switches, check access isolation, community communication, permitted upstream traffic and egress tags independently.

## cEOSarm 4.35.8M traffic

We [sent marked Ethernet broadcasts](../lab/eos/README.md#private-vlan-traffic) in both directions along two paths. Ethernet2 and Ethernet3 started on the primary VLAN 310. We moved both to the isolated secondary VLAN 320 while Ethernet4 stayed on 310. We then removed the test settings. The [completed trial](../fixtures/captures/eos/pvlan/forwarding-2.json) recorded the following deliveries.

| Path, both directions combined | Before isolation | During isolation | After removal |
| --- | ---: | ---: | ---: |
| Ethernet2 ↔ Ethernet3 | 16 of 16 | 0 of 16 | 16 of 16 |
| Ethernet2 ↔ Ethernet4 | 16 of 16 | 16 of 16 | 16 of 16 |

The virtual switch blocked broadcasts between the isolated ports and kept the tested path to the primary VLAN open. The probe checked each VLAN and interface separately and confirmed the lab settings were gone after removal. This leaves unicast, traffic within a community, trunk translation and physical hardware to test.

The [first attempt](../fixtures/captures/eos/pvlan/forwarding-0.json) failed to deliver traffic before isolation, so it could not establish what the setting did. After allowing time for switching to settle, the [next attempt](../fixtures/captures/eos/pvlan/forwarding-1.json) measured isolation but stopped during cleanup. The completed run fixed the interface prompt check and verified recovery.
