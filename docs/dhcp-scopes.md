# DHCPv4 scope projection

`dhcp-scopes` models a small, profile-specific subset of EOS and VyOS DHCPv4 server configuration. It retains configured address pools, subnet options, EOS lease/global defaults, VyOS range exclusions, shared-network authority, and VyOS static mappings. It does not model DHCPv6, relay behavior, client classes, vendor-specific options, DDNS, VRF service placement, or operational lease state.

## EOS

The projection accepts `dhcp server` global DNS/domain/lease settings and subnet scopes with a single address range, optional name, gateway, DNS servers, and lease. The cited EOS 4.37 manual documents interface attachment on routed, VLAN, LAG, and subinterfaces, non-overlapping subnets, and at most two DNS servers per subnet. This model does not configure or verify interface attachment. The EOS CLI manual also documents reservations and TFTP/vendor options. They remain out of this subset.

## VyOS

The projection accepts `service dhcp-server shared-network-name`, IPv4 subnet, range start/stop, exclusion, lease, selected subnet options, and MAC plus IPv4 static mappings. Repeated DNS and domain-search options are preserved in order. Current rolling docs say each subnet must exist on an interface and that `subnet-id` is required and unique. Older fragments without an ID can be parsed for review. `check_device` flags missing IDs separately. The stored rolling candidates include that required ID. Pool addresses and reservations are checked against the configured IPv4 subnet.

Both projections reject duplicate scalar settings, incomplete pool bounds, malformed addresses, conflicting profile data, and unmodeled descendants under a consumed DHCP server tree. `render()` returns native text with a terminal newline. The validator performs no server activation or lease test.

## Sources

- [Arista EOS 4.37 DHCP overview](https://www.arista.com/en/um-eos/eos-dhcp-overview)
- [VyOS rolling DHCP server](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html)
- [VyOS 1.6 DHCP server](https://docs.vyos.io/en/1.6/configuration/service/dhcp-server.html)

Example candidates use documentation prefixes and synthetic MAC addresses. Before using any scope, check address ownership, interface presence, server authority, pool exclusions, and release-specific syntax.

## VyOS interface dependency

The [rolling guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html)
requires each served subnet to exist on an interface. The closed-world
reference check looks for the exact IPv4 subnet on an enabled or implicitly
enabled interface outside a VRF. It skips loopback and dummy interfaces.
A server address inside an offered range requires an explicit exclusion.
A reservation assigned to the server's own address is also flagged.
A clean reference check leaves service startup, reachability and multiple
interfaces on one subnet for lab review.
