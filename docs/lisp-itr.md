# IOS and IOS XE LISP ingress tunnel router subset

This projection covers a small global `router lisp` subset on IOS and autonomous IOS XE. For each IPv4 or IPv6 EID address family, it records explicit `ipv4 itr` or `ipv6 itr` enablement and up to two `itr map-resolver` locator addresses. The existing IOS research case configures an IPv4 map resolver without an explicit ITR command. That state stays separate from the IOS XE case, which includes both the ITR command and its resolver.

The EID address family and map-resolver locator address family are independent. For example, an IPv4 EID query can use an IPv6 resolver RLOC. Resolver addresses must be literal canonical IPv4 or IPv6 addresses. Hostnames, zone-scoped IPv6 addresses, duplicate resolvers, and more than two resolvers are rejected.

The projection accepts only direct children of global `router lisp`. It does not model EID tables or inherited per-table role overrides. It rejects ETR, map-server, map-resolver service, proxy ITR/ETR, ALT/VRF, registration, keys, and other LISP controls. IOS and IOS XE are kept as distinct profiles.

A configured ITR role and resolver address do not establish that the resolver is reachable, the mapping system is available, a locator underlay exists, or LISP encapsulation works. Mapping records and other fabric prerequisites remain separate work.

## Cisco references

- [Cisco IOS IP Routing LISP Command Reference, IPv4 router commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html)
- [Cisco IOS IP Routing LISP Command Reference, IPv6 router commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html)
- [Cisco IOS XE 17.x IP Routing Configuration Guide, Configuring LISP](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html)
