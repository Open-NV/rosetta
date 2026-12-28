# Cisco DHCPv4 server projection

This projection keeps the configured server model tied to one native profile. It covers dynamic IPv4 pools, router and DNS options, static excluded ranges on IOS and autonomous IOS XE, and IOS XR DAPS pools referenced by server profiles. It does not model DHCP relay, DHCP snooping, DHCPv6, static client bindings, option classes, or persistence of lease databases.

IOS and autonomous IOS XE use `ip dhcp pool` with a network, optional router and DNS lists, and an optional finite lease. IOS and autonomous IOS XE also support the documented DHCP option 150 IP address form. IOS XE guide syntax is shared with the IOS 15S guide for this subset. Pool networks must be canonical IPv4 prefixes without host bits. CLI network/mask or prefix inputs are normalized into that representation.

Managed IOS XE Catalyst SD-WAN pools are limited to controller-mode cEdge service VPNs. Their native pool can include `vrf <service-vpn>` and redundancy group 1 or 2. Cisco documents DHCP server high availability beginning in IOS XE Catalyst SD-WAN 17.18.2. That deployment needs a compatible pair, dual-router high availability, service VPN and VRRP setup, plus identical server pools on the active and standby edges. The projection represents the pool association only. It does not configure that broader HA system. Standalone pools have different HA behavior. [Cisco SD-WAN DHCP HA guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/security/security-configuration-guide/cisco-catalyst-sd-wan-dhcp-high-availability.html)

IOS XR separates DAPS address allocation from DHCPv4 server profiles. A DAPS pool declaration uses `pool vrf <vrf> ipv4 <name>` and its network. It must appear before `dhcp ipv4`. A server profile references the pool and supplies client options. A server profile without a DAPS pool reference does not form a complete address-serving configuration. The supported syntax is documented for ASR 9000 IOS XR 7.4 and NCS 540 IOS XR 24.1 through 24.4. Platform and release support must be checked before deployment. [Cisco IOS XR DHCP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/24xx/b-ip-addresses-cg-24xx-ncs540/implementing-dhcp-relay.html)

The typed model rejects duplicate pool names, duplicate option values, malformed addresses, noncanonical network prefixes, profiles that reference undeclared DAPS pools, cross-profile rendering, and cEdge VPN IDs outside service VPN ranges. Unmodeled server commands remain in the native source only when the caller preserves the source snapshot. They are not synthesized by this projection.

## Scope and review

Use `parse(profile, source)` and `translate(profile, model)` for the same profile. The `cisco-dhcp` subtree keeps pool names, routing contexts and server options together. Reusing a prefix in different service VPNs is valid. Overlap within a routing context is rejected. Router options must point to usable addresses on the client subnet, following [RFC 2132 section 3.5](https://www.rfc-editor.org/rfc/rfc2132#section-3.5).

`check_device` requires review of server binding and allocation. Verify that gateways, exclusions, reservations, and existing leases cannot conflict. On managed XE, check Manager delivery separately, including group 1 or 2 and peer configuration where HA applies. Review changes to the subtree before merge. Unsupported commands need an explicit native-source review.

## Sources

- [Cisco IOS Release 15S DHCP server guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dhcp/configuration/15-s/dhcp-15-s-book/config-dhcp-server.html)
- [Cisco IOS XE 17.x DHCP server guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_config-dhcp-server-xe.html)
- [Cisco Catalyst SD-WAN DHCP server high availability guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/security/security-configuration-guide/cisco-catalyst-sd-wan-dhcp-high-availability.html)
- [Cisco IOS XR NCS 540 DHCP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/24xx/b-ip-addresses-cg-24xx-ncs540/implementing-dhcp-relay.html)
