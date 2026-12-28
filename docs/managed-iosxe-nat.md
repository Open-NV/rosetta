# Managed IOS XE SD-WAN NAT candidates

The `iosxe_sdwan` extension preserves service-side NAT64 IPv4 pools,
overload mappings, `nat64 enable` on a service Ethernet interface and
the global NAT66 prefix, route and WAN interface settings. Rendering
requires the managed profile.

Cisco's [service-side NAT64 guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html)
specifies numeric Manager inputs from 1 through 32 and at most 31 pools.
Its CLI illustrations also use names such as `pool10` and `1-4`.
The model preserves each CLI name as one string. It never expands a
hyphenated identifier as a range or treats it as proof of a valid Manager
input. The [research examples](../fixtures/research/iosxe_sdwan.json) use
`1-34` as a synthetic spelling for VPN 34, plus `10` and `pool10`.
Confirm generated identifiers on the target release.

A mapping needs a locally declared IPv4 pool, an IPv6 list name, a
service VPN and explicit overload. An absent IPv6 ACL remains unresolved
when only the mapping is supplied. The named-pool example includes an
assumed ACL to test reference resolution. Compare the actual generated
list, service route, DNS64 and reply traffic in a controller lab.

The [qualified NAT commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html)
cover NAT66 prefix translation and VRF routes. This subset accepts distinct
equal-length IPv6 prefixes, a service VPN and a global physical Ethernet
outside role. The examples do not establish general NPTv6 conformance.

[Regression tests](../tests/opennv/test_managed_nat.py) check cross-profile
refusal, key uniqueness, address families, prefix lengths, references and
interface roles. Device checks flag Manager preview and forwarding review
even when every modeled dependency resolves.
