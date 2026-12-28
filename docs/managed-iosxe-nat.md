# Managed IOS XE SD-WAN NAT candidates

The `iosxe_sdwan` extension preserves service-side NAT64 IPv4 pools,
overload mappings, `nat64 enable` on a service Ethernet interface and
the global NAT66 prefix, route and WAN interface settings. Rendering
requires the managed profile.

Cisco's [service-side NAT64 guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html)
specifies numeric Manager inputs from 1 through 32 and at most 31 pools.
The qualified CLI illustrations use `pool10` and `1-4`. This subset accepts
numeric pool IDs from 1 through 32, `pool` followed by one of those IDs, and
the synthetic qualified spelling `pool-id-service-vpn`, such as `1-34`.
Rosetta treats this spelling as a single identifier. To avoid ambiguous
Manager input, each number can be declared once across all accepted spellings
and mapped within a single service VPN.
Its suffix must be a valid service VPN and must match the mapping's VPN.
Ranges after the `pool` prefix, out-of-bounds IDs and leading zeros are
rejected. Cisco's guide does not fully define the meaning or generation of
hyphenated CLI names, so treat this as a conservative Rosetta convention and
confirm the generated identifier in the Manager preview for the target
release.

A mapping needs a locally declared IPv4 pool, an IPv6 list name, a
service VPN and explicit overload. An absent IPv6 ACL remains unresolved
when only the mapping is supplied. Each enabled service port also requires
a mapping for its own VPN in closed-world checks. Declaring an implicit VPN
cannot stand in for that mapping. The named-pool example includes an
assumed ACL to test reference resolution. Compare the actual generated
list, service route, DNS64 and reply traffic in a controller lab.

The [qualified NAT commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html)
cover NAT66 prefix translation and VRF routes. This subset accepts distinct
equal-length IPv6 prefixes, a service VPN and a global physical Ethernet
outside role. The examples do not establish general NPTv6 conformance.

[Regression tests](../tests/opennv/test_managed_nat.py) check cross-profile
refusal, key uniqueness, address families, prefix lengths, references and
interface roles. They also check pool ID bounds, qualified VPN suffixes and
the 31-pool limit. Device checks flag Manager preview and forwarding review
even when every modeled dependency resolves.
