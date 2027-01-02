# LISP ingress tunnel router settings

For Catalyst 6500 configurations with `encapsulation vxlan`, see [IOS campus border and control-plane checks](ios-campus.md).
For ASR 9000 routers, see [IOS XR LISP mapping and filtering](xr-lisp.md).

## IOS and autonomous IOS XE

This projection covers a small global `router lisp` subset on IOS and autonomous IOS XE. For each IPv4 or IPv6 EID address family, it records explicit `ipv4 itr` or `ipv6 itr` enablement and up to two `itr map-resolver` locator addresses. The existing IOS research case configures an IPv4 map resolver without an explicit ITR command. That state stays separate from the IOS XE case, which includes both the ITR command and its resolver.

The EID address family and map-resolver locator address family are independent. For example, an IPv4 EID query can use an IPv6 resolver RLOC. Resolver addresses must be literal canonical IPv4 or IPv6 addresses. Hostnames, zone-scoped IPv6 addresses, duplicate resolvers, and more than two resolvers are rejected.

The projection accepts only direct children of global `router lisp`. It does not model EID tables or inherited per-table role overrides. It rejects ETR, map-server, map-resolver service, proxy ITR/ETR, ALT/VRF, registration, keys, and other LISP controls. IOS and IOS XE are kept as distinct profiles.

A configured ITR role and resolver address do not establish that the resolver is reachable, the mapping system is available, a locator underlay exists, or LISP encapsulation works. Mapping records and other fabric prerequisites remain separate work.

## Nexus 7000 NX-OS

The [Nexus 7000 configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/lisp/configuration/guide/b_NX-OS_LISP_Configuration_Guide/b_NX-OS_LISP_Configuration_Guide_chapter_01.html) describes the global commands below. The hardware plan targets NX-OS 8.2(1) or later with a supported F3 or M3 Ethernet module. Cisco excludes F2 modules and lists specific M1 modules and an EPLD prerequisite. Verify the exact release and module combination before use. This source gives no basis for claiming 9300v Lite support.

~~~text
feature lisp
ip lisp itr
ip lisp itr map-resolver 192.0.2.53
ipv6 lisp itr
ipv6 lisp itr map-resolver 192.0.2.53
~~~

The [hardware examples](../fixtures/hardware/nxos.json) also isolate each EID family. Both use an IPv4 resolver locator. This projection bounds each family to two distinct IPv4 resolver addresses. That is an offline modeling limit. It makes no assertion about hardware capacity or other locator address families.

Feature activation, the ITR role and each resolver setting are independent. A missing feature activation creates an unresolved reference. The parser never supplies it automatically. All these fragments require manual review. Confirm the underlay, resolver reachability, cache entries and data traffic for both EID families. VRF overrides, ETR service, map registration, credentials and policy group behavior remain outside the Nexus model. Command-line syntax from IOS and autonomous XE is rejected on this profile.

## Cisco references

- [Cisco IOS IP Routing LISP Command Reference, IPv4 router commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv4-config-cmds.html)
- [Cisco IOS IP Routing LISP Command Reference, IPv6 router commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_lisp/command/ip-lisp-cr-book/lisp-rtr-ipv6-config-cmds.html)
- [Cisco IOS XE 17.x IP Routing Configuration Guide, Configuring LISP](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irl-cfg-lisp.html)
