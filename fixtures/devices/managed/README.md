# Managed IOS XE Ethernet edge

[partner-tags.cfg](partner-tags.cfg) applies IPv4 and IPv6 access lists to the same Ethernet port. Use the [Controller and edge comparison](../../../docs/controller-policy.md#check-tags-against-a-branch-router) to verify both families against the supplied tag definitions. This example is synthetic.

[regional-sig.cfg](regional-sig.cfg) is a synthetic Ethernet branch with a secure internet gateway route and two active and backup tunnel pairs. Use the [policy and branch check](../../../docs/managed-sig.md#check-a-branch-against-its-policy) to compare site and VPN selection. Provider tunnels and Manager activation remain external.

[service-vpn.cfg](service-vpn.cfg) is a synthetic integration fixture.
Service VPN 62 combines directional IPv4 route targets, an eBGP neighbor,
PIM, IGMPv3 and an SD-WAN multicast replicator. Service VPN 34 uses IPv6
and a NAT66 mapping. Both use the same edge with an Ethernet transport,
IPsec encapsulation and OMP intent.

See the scoped Cisco sources and assumptions for [service route targets](../../../docs/iosxe-sdwan-l3vpn.md),
[multicast](../../../docs/sdwan-multicast.md), [NAT](../../../docs/managed-iosxe-nat.md)
and [transport](../../../docs/managed-xe.md). Their combination on one cEdge is
an assumption. No Manager template was attached and no peer, packet,
replicator, address translation or route exchange was observed. Check
release compatibility, generated ACLs, topology, return paths and the
effective Manager configuration before considering deployment.

[Automated tests](../../../tests/opennv/test_managed_services.py) require clean
local references, an equivalent formatting-only readback and detection of
each seeded setting change. The review warnings must remain visible even
with matching readback. All addresses and identities are illustrative.
