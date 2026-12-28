# Tagged VyOS and IOS XE Ethernet partner example

This synthetic agreement uses VLAN 217 on both Ethernet handoffs. The VyOS interface is canonically named `eth0.217`. The Cisco subinterface uses local unit `GigabitEthernet1.909` with `encapsulation dot1Q 217`. The Cisco unit number and wire VLAN ID are separate values. The VyOS VIF number is the wire VLAN ID and must match the agreement.

The fragments use documentation-only addresses and RIPv2 with prefix-list filters. The VyOS physical parent has no IP address, and its tagged VIF carries the handoff address. The parent and VIF must both remain enabled. The example has one local exported subnet per side.

The [VyOS Ethernet and VIF configuration guide](https://docs.vyos.io/en/1.5/configuration/interfaces/ethernet.html) documents `set interfaces ethernet <interface> vif <vlan-id>` and says Ethernet VIFs accept 802.1Q-tagged packets. [Cisco IOS XE 17.x LAN and WAN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan.pdf#page=58) shows a physical Ethernet subinterface, `encapsulation dot1Q <vlan-id>`, and an IP address.

The agreement checker validates this narrow synthetic pair. It does not establish VLAN transport, link state, or end-to-end reachability.
