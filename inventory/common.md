# Everyday network changes

Start with the settings below. Keep existing support for other features. Revisit specialties when someone can supply a sanitized deployment example or contribute a test.

## Current priorities

1. Keep [SNMP link traps and link logging](../docs/interface-logging.md) independent on each port. Distinguish an explicit override, a reset and an omitted setting.
2. Check Ethernet ports, VLANs, trunks and gateways together with IP addressing and routes.
3. Check BGP peers, address families, route filters and redistribution. Include RIP for partner links.
4. Match VXLAN tunnel endpoints to the intended VLAN and VNI. Check EVPN separately.
5. Verify [NAT direction, ports and overload](../docs/nat44.md) together with access lists. Check [partner subnet mappings](../docs/nat44.md#translate-a-whole-partner-subnet) in both directions.

## What is covered

The [working list](common.psv) has **57 topics**. We count a topic once per operating system. **407** combinations have at least one example that Rosetta can read and write. **4** need a native example and **9** need confirmation that the feature applies.

Virtual labs returned at least one saved setting for **188** combinations and recorded software packet forwarding for **66**. A test can cover a separate routing process even when the operating system has no native example. This evidence covers the specific test. It does not prove every variation, packet forwarding, alert delivery or production readiness.

| Area | OS and topic pairs with examples | Pairs read back | Topics |
|---|---:|---:|---|
| Interfaces and alerts | 88/88 | 39 | Ethernet identity, Administrative state, Frame size, Port speed and duplex, Routed Ethernet, Ethernet WAN, 802.1Q subinterfaces, Port aggregation, LACP, SNMP, Syslog |
| VLANs and switching | 48/48 | 17 | VLAN database, Access VLAN, Trunk VLANs, SVI and IRB, STP, STP edge protection |
| IP and gateways | 61/63 | 28 | IPv4 addressing, IPv6 addressing, Loopback, VRF and route leaking, Static routes, DHCP relay, FHRP HSRP, FHRP VRRP |
| BGP and policy | 72/74 | 36 | Instance and AS, Neighbors, Templates, Address families, Policy attachment, Prefix sets, Community sets, Route maps, Routing Policy Language, Redistribution |
| Routing protocols | 49/55 | 26 | OSPFv2, OSPF areas, OSPFv3, EIGRP, IS-IS, BFD, RIP and RIPng |
| Data center fabric | 13/16 | 6 | VXLAN, EVPN |
| NAT and access lists | 40/40 | 20 | NAT44, Standard IPv4 ACLs, Extended IPv4 ACLs, IPv6 ACLs, ACL bindings |
| Device basics | 32/32 | 16 | Hostname, Domain and resolver, NTP, SSH |
| Managed SD-WAN | 4/4 | 0 | Controller connections, Transport VPN, Service VPNs, OMP |

## Saved fragments

Of the **27** [fragments](untyped-review.csv) that cannot be converted alone, **21** should still be rejected, **6** contain placeholders and **0** await review. These counts describe the saved inputs only. New combinations and live behavior still need testing.

See the [BGP routing tables](../docs/nxos-bgp-vrf.md), [NAT rules](../docs/nat44.md), [managed service tunnels](../docs/managed-bootstrap.md#service-tunnels-and-controller-commands) and [SONiC VLAN mappings](../docs/sonic-vxlan.md) for examples and test limits.

## Open questions

| OS | Topic | Next check |
|---|---|---|
| [sonic](platforms/sonic.md) | RIP and RIPng | [Files persisted, services absent](../lab/sonic/split/startup/README.md). Verify a supported startup path on the target build. Check the services, then test exchange, filters, withdrawal and traffic. |
| [sonic](platforms/sonic.md) | EIGRP | [Files persisted, services absent](../lab/sonic/split/startup/README.md). Verify a supported SONiC configuration path and service startup, then test EIGRP exchange and withdrawal. |
| [sonic](platforms/sonic.md) | OSPFv3 | [Files persisted, services absent](../lab/sonic/split/startup/README.md). Verify native startup on the target image, then compare IPv6 neighbors, route installation and withdrawal after a restart. |
| [sonic](platforms/sonic.md) | IS-IS | [Files persisted, services absent](../lab/sonic/split/startup/README.md). Verify a supported startup path, adjacency and both address families, including route withdrawal and restoration. |
| [ios](platforms/ios.md) | EVPN | Require explicit address-family support and a release-specific Ethernet VPN service attachment. [Reference](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-6500-series-switches/113563-vpls-6500-config.html) |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | IS-IS | Find an enrolled-edge template for a local process. Check Ethernet adjacency, route installation, redistribution and withdrawal independently. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=30) |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | VXLAN | Verify local endpoint and VNI ownership, then compare packet encapsulation and decapsulation at the two endpoints. [Reference](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/cedge/1721/Cisco-IOS-XE-vxlan.yang) |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | EVPN | Check route exchange and a local bridge attachment together. Confirm learned MAC movement and route withdrawal. [Reference](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/cedge/1721/Cisco-IOS-XE-l2vpn.yang) |
| [eos](platforms/eos.md) | FHRP HSRP | [Tested syntax rejected](../docs/common-platform-limits.md#eos). Require an EOS HSRP implementation and observe protocol messages, active and standby transitions and virtual MAC movement. |
| [eos](platforms/eos.md) | EIGRP | [Tested syntax rejected](../docs/common-platform-limits.md#eos). Need a current EOS command reference or explicit release support statement. |
| [eos](platforms/eos.md) | Routing Policy Language | [Tested syntax rejected](../docs/common-platform-limits.md#eos). Identify any native RPL syntax and compare parameter passing, nested policy disposition and fall-through independently of route maps. |
| [sonic](platforms/sonic.md) | FHRP HSRP | [Tested syntax rejected](../docs/common-platform-limits.md#sonic). Verify HSRP daemon packaging, ConfigDB/YANG ownership, and failover behavior before adding HSRP cases. |
| [sonic](platforms/sonic.md) | Routing Policy Language | [Tested syntax rejected](../docs/common-platform-limits.md#sonic). Define the intended policy language and verify its SONiC owner and round trip without importing XR-only RPL syntax. |

## How to test a change

Run these from a [development checkout](../docs/project-guide.md#try-it-offline). The first check combines multiple features on each of the eight systems. The second replays stored configurations for the working list. Both run without Docker.

~~~sh
python -m pytest -q tests/opennv/test_common_*.py
python -m tools.replay_snippets --common --jobs 3
~~~

For fast iteration add a platform, for example `--platform iosxe`. Use a lab for unanswered behavior, then save a sanitized result for future replays. Check uncommon settings against a representative production sample before expanding scope.

[Link notifications](../docs/interface-logging.md) · [Full inventory](README.md) · [Detailed limits](qualification.md) · [Contribute examples](../README.md#help-test-rosetta-on-real-networks)
