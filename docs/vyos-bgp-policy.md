# VyOS BGP neighbor policy bindings

The typed `vyos-bgp-policy` extension keeps per-neighbor IPv4 and IPv6 unicast policy bindings distinct. Each binding records its address family, policy kind (`prefix-list` or `route-map`), direction (`import` or `export`), and policy name. It also models neighbor TTL security hops and the neighbor graceful-restart enable flag. Duplicate bindings for the same family, kind, and direction are rejected.

Prefix-list and route-map definitions remain in the existing shared policy projections. VyOS defines IPv4 lists with `set policy prefix-list` and IPv6 lists with `set policy prefix-list6`; the direct BGP attachment command remains `prefix-list import|export <name>` under either AFI. Closed-world reference checks resolve each binding to the correct address-family definition, and also check route-map prefix-list matches. The BGP source documents the family-specific neighbor command forms, route filtering, TTL security and graceful restart controls. The parser follows the rolling command tree, so check commands and commit behavior on the exact target release before applying. [VyOS BGP documentation](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)

The [test candidate](../lab/vyos/bgppolicy/candidate.set) uses one isolated
dual-stack Ethernet interface with two documentation peers. Each peer imports
through an address-family-specific list and exports through a route map with
its own matching list. The IPv4 neighbor also has TTL security and the IPv6
neighbor has graceful restart enabled. Run the lab with
`lab/vyos/run.sh bgppolicy`. It checks commit and exact scoped readback.
No external neighbor is connected. Reachability, actual policy behavior and
restart negotiation require a peer trial. A successful offline round trip
retains the policy review issue for these checks.

The [pinned run](../fixtures/captures/vyos/bgppolicy/provenance.json) on
VyOS 2026.12.24-0014-rolling matched all 26 statements. The
[readback](../fixtures/captures/vyos/bgppolicy/running-readback.set) retains
the original value quoting in candidate order.
