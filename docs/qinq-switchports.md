# QinQ Ethernet switchports

The typed interface model supports `switchport mode dot1q-tunnel` on classic
IOS, IOS XE, NX-OS, and EOS Ethernet ports. Classic IOS 15.2(2)E and IOS XE
16.12 document the tunnel-port command and customer access VLAN in Cisco's
[IOS 15.2(2)E Catalyst guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_2_e/configuration/guide/b_1522e_consolidated_3750x_3560X_cg/b_1522e_consolidated_3750x_3560X_cg_chapter_010001.html)
and [IOS XE 16.12 tunneling guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/layer2/configuration/xe-16-12/layer2-tunneling-config-book/layer2-config-16-12-book_chapter_00.html).
Check interface and release support on the target hardware.

## NX-OS selective VLAN mapping

NX-OS `switchport vlan mapping` supports a single customer VLAN or a customer
range per entry, mapped to one provider VLAN. Multiple non-overlapping customer
ranges can map to different provider VLANs on a Layer 2 trunk. The typed form
uses keyed `customer-vlan` entries with optional `customer-end` and renders
`switchport vlan mapping <customer[-end]> dot1q-tunnel <service-vlan>`.
Cisco's [Nexus 9000 NX-OS 10.7 Q-in-Q guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_q-in-q_vlan_tunnels_9x.html)
documents the command and requires the interface to be a Layer 2 trunk. It also
requires translated provider VLANs to exist and be allowed on the trunk.

The offline validator rejects reversed, degenerate, and overlapping customer
ranges, routed Layer 3 settings, and access VLANs combined with selective trunk
mappings. If a trunk allowed list is explicit, it must include every mapped
provider VLAN. An explicit native VLAN cannot overlap a customer range or a
mapped provider VLAN. VLAN existence and hardware capability remain device
checks.

## EOS and live cEOS evidence

EOS uses the same tunnel-mode and access-VLAN commands. The existing EOS
research case omits an explicit `switchport`. The parser preserves an explicit
`switchport` when present. EOS documents dot1q tunnel mode, priority tagging,
and the TPID command in [EOS 4.37 VLANs](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans). TPID configuration is irrelevant while dot1q
tunneling is enabled. Priority-tag transmit is an egress priority-tagging
setting for access or native VLAN traffic. In this typed QinQ subset, it is
currently modeled on tunnel-mode ports. Arista documents that dot1q tunnel mode is unavailable
on Petra platforms and that TPID configuration is limited to 7280E and 7500E.

Frozen captures from the isolated cEOS-lab 4.35.8M guest show the tunnel
customer port and provider trunk commands accepted and read back. In that exact
guest, optional `switchport dot1q priority tag transmit` and
`switchport dot1q ethertype 0x9100` were rejected as unavailable. This does not
establish behavior on EOS hardware or another release. The [carrier capture](../fixtures/captures/eos/carrier/trial-1.json), [successful QinQ configuration and frame capture](../fixtures/captures/eos/qinq/trial-1.json), and [capture checks](../tests/opennv/test_eos_carrier_lab.py) preserve the exact scope. The frame check sent three synthetic packets for each tag case across isolated veth endpoints and observed all expected push/pop behavior, with no unexpected frames.

## Typed subset boundaries

Tunnel ports and selective mappings are restricted to physical Ethernet or
port-channel interfaces. They cannot combine with routed L3 configuration or
trunk attributes on a tunnel-mode port. A tunnel-mode mapping uses at most one
provider VLAN, and an explicit access VLAN must match it. The current EOS
priority-tag leaf is scoped to tunnel-mode ports. An EOS TPID requires an L2
Ethernet switchport.

See the separate [IOS service instance model](ios-ethernet-services.md) for EVCs.
This switchport model excludes provider-side L2 protocol tunneling,
NX-OS all-VLAN mapping, arbitrary translation operations, and
traffic forwarding beyond the captured isolated cEOS frame check.
