# DHCP initiated ISG IPoE subscriber interfaces

The typed `interfaces/interface/config/ip-subscriber` subset recognizes one Cisco ISG configuration: a numbered physical Ethernet VLAN subinterface with exactly one outer 802.1Q tag, configured as an L2-connected IP subscriber with the DHCP initiator. Native VLAN tagging and QinQ are outside this subset. The native form is:

```text
interface GigabitEthernet1/0/0.401
 encapsulation dot1Q 401
 ip address 192.0.2.1 255.255.255.0
 ip subscriber l2-connected
  initiator dhcp
```

The profile is bound to classic IOS or autonomous IOS XE. The candidate keeps the access type and initiator explicit and requires a numeric subinterface unit and one VLAN tag. SVI, tunnel, aggregate, untagged physical and switched interface forms are rejected. It does not model routed subscribers, class-aware DHCP, RADIUS proxy, MAC/IP initiators, ARP behavior, subscriber service policies, DHCP pools or relay targets.

Cisco documents `ip subscriber l2-connected` as the interface mode for a Layer 2-connected subscriber and `initiator dhcp` as the trigger for creating the IP session on DHCP Discover. The guides state that an ISG acting as a DHCP server or relay needs this DHCP initiator. The subset is syntax and model coverage only; an ISG-capable image, reachable DHCP service, matching subscriber authorization policy and session behavior still need release-specific operational verification.

References:

- [Cisco IOS 15.2S ISG guide: IP subscriber sessions](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/isg/configuration/15-s/isg-15-s-book/isg-acess-ip-sess.html)
- [Cisco IOS XE 17.x Application Services Guide: IP subscriber sessions](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_isg-acess-ip-sess-0.html)
