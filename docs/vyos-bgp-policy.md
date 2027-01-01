# VyOS BGP neighbor policy bindings

## When a session is up but no routes arrive

A prefix limit sets a ceiling on the number of routes. It does not tell the
router which routes to accept. A connection can stay up while a missing
filter prevents the router from using any of the advertised networks.

[VyOS documents an explicit eBGP policy requirement](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
for both directions. Rosetta keeps this command in its native model.

```text
set protocols bgp parameters ebgp-requires-policy
```

With that setting, an external peer needs an import filter to receive routes
and an export filter to send them. Check IPv4 and IPv6 separately. The
[FRR guide](https://docs.frrouting.org/en/stable-10.7/bgp.html#clicmd-bgp-ebgp-requires-policy)
describes the `(Policy)` indicator and explains when a session reset is
necessary. Schedule any reset with the network operator.

- `check-device` warns about a prefix limit without an import filter. With
  the setting present, it reports missing filters by family and direction
  on directly configured external peers. Check inherited policies separately.
- `check-bgp-filters` evaluates direct external unicast peers with supported
  route maps. With the requirement enabled, it can also check configurations
  that use only [direct prefix lists](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)
  for filtering. It checks [numbered rules in order](https://docs.frrouting.org/en/stable-10.7/filter.html)
  and distinguishes a deny rule from no matching rule. Mixed direct lists and
  route maps require separate review. A missing direction under the explicit requirement produces
  `deny` with reason `ebgp-requires-policy`. A route that fails to match a
  rule in a configured map is a separate result. The check requires a
  configured peer and family. It cannot predict when the peer will disconnect.
- An omitted requirement leaves the release default unknown. Rosetta does
  not assume a missing policy rejects routes in that case. OpenConfig export
  stops if the native requirement would be lost.

### Try a saved configuration

[The VyOS policy trial](../lab/vyos/bgp_limits/README.md#check-imports-independently-of-the-prefix-limit)
saved the commands for each case. Check the example with only an IPv4 import
filter against the routes we originally wanted both peers to exchange.

```sh
.venv/bin/rosetta check-bgp-filters vyos fixtures/captures/vyos/bgp-limits/policy/import4.set --routes examples/bgp-limits-routes.json
```

Expect four differences and exit status 1. Both permitted IPv6 imports and
one export per family lack the required filters. The lab confirmed the
import decisions for the two first advertisements. The export expectations in the route file are offline
checks for locally originated networks.

## Per-neighbor settings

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
