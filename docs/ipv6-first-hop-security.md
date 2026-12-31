# IPv6 first-hop security subset

This typed subset represents Cisco IPv6 Router Advertisement Guard policy
objects and interface attachments on IOS, IOS XE, and NX-OS. It also
represents EOS per-interface IPv6 address locking. The model preserves policy
role, policy reference, target Ethernet interface, and the explicit IPv6
address-locking family.

The IOS, IOS XE and NX-OS policy form accepts one `device-role host` or `device-role router` child
under each named `ipv6 nd raguard policy`, plus one named
`ipv6 nd raguard attach-policy` per Ethernet interface. It rejects incomplete
policy objects, unsupported roles, duplicate settings, and attachment
references to undeclared policy objects. Interface existence is a closed-world
check available through `check_references`. Test packet handling on the intended switch hardware.

NX-OS also accepts the [documented monitor and switch roles](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/92x/security/configuration/guide/b-cisco-nexus-9000-nx-os-security-configuration-guide-92x.pdf#page=392). The vendor describes distinct handling of router solicitation, advertisement and redirect messages for each role.

EOS is limited to the documented interface form `address locking` followed by
`address-family ipv6`. EOS address locking has DHCP and Layer 3 reachability
prerequisites and is platform/release dependent. The model does not represent
those prerequisites, VLAN-scoped locking, DHCP operation, address deny lists,
or runtime address authorization. Review those prerequisites separately.

VyOS `service router-advert ... default-lifetime 0` changes the router
lifetime advertised to hosts. It does not filter received advertisements or
validate source addresses, so it is intentionally not represented as a
first-hop security control here. IOS XE SISF device tracking is retained only
for the exact named-policy stub `device-tracking policy NAME`, without policy
attributes or attachment. That form records a declaration and does not enable
tracking on an interface. DHCPv6 Guard, ND inspection, source guard, prefix
guard, and configured SISF policy attributes are outside this subset because
they have distinct policies, attachment scopes, and dependencies that should
not be collapsed into RA Guard.

## SONiC host ports

[Community SONiC](../lab/sonic/first_hop/README.md) can use static ingress rules to match router advertisements and common DHCPv6 port pairs. The virtual switch installed these examples. We still need to test packets on hardware. [AsterNOS RA Guard](sonic-asternos-raguard.md) is a separate distribution feature.

## IOS XR filters on bridged Ethernet ports

A router advertisement tells IPv6 hosts how to reach a router. On a host-facing port an unexpected advertisement can change where a host sends traffic. On supported Cisco 8000 systems, an ingress IPv6 access list can discard these messages before they cross the bridge.

```text
ipv6 access-list EDGE
 30 deny icmpv6 any any router-advertisement
 90 permit ipv6 any any
!
interface HundredGigE0/0/0/23 l2transport
 ipv6 access-group EDGE ingress
!
```

The order matters. The first rule denies advertisements and the second allows other IPv6 packets. Putting the broad permit first would let the advertisements through. This example assumes an untrusted host port. Using it on the path from an intended router can disrupt host connectivity.

The [Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html) documents this technique on physical and bundle main interfaces, beginning on selected systems in 24.2.11. Verify the exact release and hardware. Rosetta recognizes both the compact header above and a separate `l2transport` line in the interface section. A rule applied only on exit does not protect the incoming path. The guide introduces egress support on specified processors in 26.4.1.

### What to check

- Rosetta checks the incoming IPv6 list actually named by each Layer 2 port. It flags missing definitions, an earlier unconditional permit that covers a later advertisement deny, limited matches and the absence of a general IPv6 permit. A limited match can be intentional. A permit for one address does not establish that the sender is trustworthy.
- An enabled [ACL permit counter profile](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/access-list-commands.pdf#page=30) conflicts with Layer 2 IP ACLs on these systems. An explicit removal does not establish that a required card or chassis restart has occurred. Check the active profile before evaluating the filters.
- Test the allowed router, a host sending an unexpected advertisement, neighbor discovery and ordinary IPv6 traffic on a disconnected bridge. Check both directions and each bundle member. Confirm that any Ethernet filter allows the intended test frames to reach the IP rules. Compare counters and repeat after rollback.

The [hardware cases](../fixtures/hardware/iosxr.json) and [expected results](../fixtures/hardware-baseline/iosxr.json) include missing references, conflicts and ineffective rules as regression tests. They come from documentation and have no device confirmation. Rosetta does not simulate every packet or classify the port as trusted. This scope covers advertisement filtering. It leaves dedicated XR policy roles, DHCPv6 Guard and dynamic source bindings open.

## References

- [Cisco IOS IPv6 command reference: RA Guard](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_07.html) documents policy definition and interface attachment.
- [Cisco IOS XE 17.17 Catalyst 9500 IPv6 RA Guard configuration](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/ip/b_1717_ip_9500_cg.pdf#page=31) documents policy role and attachment procedure for that Catalyst release.
- [Cisco IOS XE 17.17 Catalyst 9300 IPv6 first-hop security guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-17/configuration_guide/sec/b_1717_sec_9300_cg/configuring_ipv6_first_hop_security.html) describes RA Guard and the separate SISF/device-tracking feature family.
- [Cisco IOS XE 17.14 Catalyst 9300 SISF device tracking guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/sec/b_1714_sec_9300_cg/configuring_sisf_based_device_tracking.html) documents named device-tracking policy configuration and separate attachment to an interface or VLAN.
- [Cisco Nexus 9000 NX-OS 10.7 IPv6 first-hop security guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ipv6-first-hop-security.html) documents RA Guard policy, interface attachment, and the host/router/monitor/switch roles. Model support still depends on the specific Nexus platform and release.
- [Arista EOS 4.37 IP Address Locking](https://www.arista.com/en/um-eos/eos-ip-address-locking) documents interface `address locking` and IPv6 address-family syntax, with DHCP/Layer 3 requirements.

Passing parsing and rendering tests proves only that the native fragment maps
to this model and back. It does not verify hardware support, policy
effectiveness, DHCP prerequisites, or packet filtering.
