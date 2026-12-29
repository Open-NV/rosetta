# Classic IOS Instant Access

Cisco documents Instant Access on a [classic IOS VSS parent](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html). Each port channel (1–512) identifies one client (101–199). The parent can have up to 42 such port channels. Physical 10G fabric links join the matching group in static mode. This profile handles a parent declaration by itself or with individual member interfaces. The documented two-member VSS range expands to two explicit interface blocks. Rosetta accepts a space before the port-channel number and normalizes full interface names while preserving descriptions and shutdown state.

The [hardware cases](../fixtures/hardware/ios.json) include boundary values, two clients and links on both VSS switches. This fragment associates client 112 with port channel 118.

```
interface Port-channel118
 switchport
 switchport mode fex-fabric
 fex associate 112
interface TenGigabitEthernet1/2/5
 switchport
 switchport mode fex-fabric
 channel-group 118 mode on
```

The same procedure groups a pair of links under one static channel. The following member fragment needs the matching parent above. It replaces the individual member block in this example.

~~~text
interface range tengigabitethernet 1/2/5, 2/2/5
 switchport
 switchport mode fex-fabric
 channel-group 118 mode on
~~~

A parent with no member links can be represented during staging. Ordinary Ethernet ports and LACP groups stay independent. Rosetta rejects an ordinary member referencing an Instant Access port channel, an access or routed port in fabric mode, or a member with no matching parent.

Device checks retain the warning `ios-instant-access-vss-parent-hardware-and-client-port-review-required`. Verify the supervisor, line card, switch number and client cabling before testing. Check `show fex 112 detail`, host VLAN isolation, single-link failure and recovery, then restore the starting membership and confirm traffic. No IOS XE parent support follows from this classic IOS guide.
