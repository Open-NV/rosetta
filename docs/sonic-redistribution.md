# SONiC route redistribution projection

This projection models a bounded CONFIG_DB subset for route redistribution into BGP, plus the route-map rows needed by that policy. It accepts source protocols `static`, `connected`, `ospf`, and `ospf3`, address families `ipv4` and `ipv6`, an optional metric, and at most one route-map reference per redistribution row. The native model also describes other string-valued protocol names, but this projection restricts values to the documented SONiC routing-policy set.

A route-map statement has a sequence, `permit` or `deny`, and optional matches. It can reference a [prefix set](sonic-prefix-sets.md) with `match_prefix_set` or `match_ipv6_prefix_set` when the map is declared. [OpenConfig translation](openconfig-bgp-filters.md#how-sonic-applies-the-filters) uses the first spelling for both families. Protocol matches, redistribution settings and attribute changes stay outside that conversion. `ROUTE_MAP_SET` declarations supply the leafref target for redistribution. References are checked when relevant route-map tables are present in the candidate. A standalone row may still have dependencies outside this projection.

Rosetta uses the complete table set to choose one owner per map. A set declaration, a protocol match or a redistribution reference selects this projection. Other map names can use the shared routing-policy projection. Reusing one name across the two projections is rejected. Resolve external references, source route availability, prefix limits, address-family activation and route filtering before deployment. CONFIG_DB readback verifies stored fields only.

## Sources

- [Pinned SONiC ROUTE_REDISTRIBUTE YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-common.yang)
- [Pinned SONiC route-map YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang)
- [SONiC unified FRR management design](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_Design_Doc_Unified_FRR_Mgmt_Interface.md), which documents BGP address-family redistribution of static and connected routes and source-protocol route-map matching.
