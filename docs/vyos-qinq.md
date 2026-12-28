# VyOS Ethernet QinQ VIF hierarchy

This profile models the Ethernet `vif-s` S-tag and its `vif-c` C-tag children as a nested interface service. Multiple S-tags can share one physical Ethernet parent, and each S-tag can have multiple C-tag children. The physical parent keeps its own ordinary interface configuration, including untagged addresses.

```text
set interfaces ethernet eth1 address 192.0.2.1/31
set interfaces ethernet eth1 vif-s 301 description LAB-QINQ
set interfaces ethernet eth1 vif-s 301 protocol 802.1ad
set interfaces ethernet eth1 vif-s 301 vif-c 110 description CUSTOMER
set interfaces ethernet eth1 vif-s 301 vif-c 110 address 198.51.100.1/31
set interfaces ethernet eth1 vif-s 301 vif-c 110 address 2001:db8:110::1/127
set interfaces ethernet eth1 vif-s 301 vif-c 110 address dhcp
set interfaces ethernet eth1 vif-s 302 vif-c 120 address 2001:db8:120::1/127
```

The typed form records the S-tag in a list keyed by VLAN ID and the C-tags in a child list keyed by VLAN ID. Outer and inner configuration preserve descriptions, addresses, MTU, administrative disable, VRF, and the explicit outer protocol. Addresses accept IPv4 or IPv6 interface prefixes, `dhcp`, or `dhcpv6`; IPv4 `/31` and IPv6 `/127` remain valid. The renderer preserves each tagged address and does not fold the physical parent's untagged addresses into a VIF.

Validation rejects VLAN IDs outside 1–4094, duplicate list keys, invalid addresses or MTUs, protocol settings at C-tag scope, and configurations that collide with an existing routed VIF on the same parent. VRF names are checked as candidate references. `check_device` reports a QinQ tag, MTU, and VRF forwarding review issue because the candidate does not establish hardware support, the provider/customer tag agreement, or live forwarding behavior.

The checked-in VyOS command-path resource was extracted from `vyos/vyos-1x` revision `879ddc3b32f6bc39e50c897b29afe77f919a80dd`. It records `vif-s` children including `protocol`, `vif-c`, `address`, `description`, `disable`, `mtu`, and `vrf`, and C-tag children with the interface configuration fields modeled here. The local ISO provenance identifies the minisign-verified VyOS rolling `2026.12.24-0014` image. The lab evidence below records the tested tag pair and traffic scope.

The [VyOS rolling Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) documents `address <address | dhcp | dhcpv6>` on the `vif-s` plus `vif-c` path, along with C-tag description, disable, MTU, and VRF settings. The checked-in VyOS path resource also includes an address leaf directly under `vif-s`. The typed model retains that outer address scope. The guide identifies `vif-s` as the service tag (0x88a8) and `vif-c` as the customer tag (0x8100). Check the target hardware, Ethernet driver, upstream port, VLAN EtherTypes, VRF, and MTU budget before deployment.

[The isolated live trial](../lab/vyos/qinq/README.md) used static IPv4
and IPv6 on S-tag 301, C-tag 110. Correctly tagged traffic succeeded both
before and after the two wrong-tag controls. The four client address-mode
fixtures are offline examples. They still need DHCP server and lease checks.
