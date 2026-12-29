# Nexus 7000 NX-OS OTV

This model covers a bounded Ethernet OTV profile for Cisco Nexus 7000 / 7700
NX-OS: site VLAN and identifier, overlay IDs, Ethernet or port-channel join
interfaces, ASM control groups, SSM data-group prefixes, extended VLANs, and
administrative state. It does not claim that a particular chassis, line card,
license, or NX-OS release supports OTV.

```text
feature otv
otv site-vlan 100
otv site-identifier 0x1234
interface overlay 1
 otv join-interface ethernet 2/1
 otv control-group 239.1.1.1
 otv data-group 232.1.1.0/28
 otv extend-vlan 220
 no shutdown
```

The [Nexus 7000 8.x guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/otv/config/cisco_nexus7000_otv_config_guide_8x/configuring_basic_otv_features.html) documents replacement, add and remove forms. The projection accepts edits only after an explicit starting list in the same overlay. It renders the resulting membership as a compact set. An isolated delta, repeated add, unknown removal or removal of the last VLAN fails closed. The original sequence stays available in the research corpus.

VLAN IDs must be within 1–3967 or 4048–4093. Exclude the site VLAN and reserve each extended VLAN for one overlay. Each modeled overlay requires a site identifier from 1 through 0xffffffff, a join port and an ASM control group. The data group subset accepts up to eight nonoverlapping SSM prefixes in 232.0.0.0/8 per overlay.

Confirm the platform, VDC, license and release, activate OTV, and verify the local site VLAN has a live port. The dependency report checks for a matching port and VLAN definitions. It cannot prove that the join is routed, IP-addressed, configured for IGMPv3 and connected to a multicast-capable transport. Confirm both sites, MTU, forwarding and failover separately. This model requires manual review even when all named objects resolve.
