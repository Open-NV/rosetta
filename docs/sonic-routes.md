# SONiC static routes

Rosetta accepts the bare prefix and `VRF|prefix` keys in the [pinned STATIC_ROUTE model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang). A bare key and an explicit `default` key cannot describe the same destination. Use `mgmt` or a `Vrf`-prefixed name for other routing tables.

| CONFIG_DB | Candidate | Scope |
|---|---|---|
| `nexthop` | `next-hop` | One unique address per path, in the same IP family as the prefix |
| `ifname` | `outgoing-interface` | One interface per path when supplied |
| `distance`, `tag` | `sonic-options` leaves | Unsigned 8-bit distance and 32-bit tag, per path |
| `nexthop-vrf` | `sonic-options/next-hop-vrf` | Per-path routing table lookup |
| `blackhole` | `sonic-options/blackhole` | Per path, requires the zero address and no egress or lookup VRF in this profile |
| `bfd`, `advertise` | `sonic-options` flags | One value per destination, replicated across its paths and checked for agreement |

The bare prefix model supports BFD with a peer address and an egress interface. The pinned explicit VRF list omits BFD. Booleans in CONFIG_DB are lower-case strings. Rosetta preserves an explicit false value separately from omission. It retains next-hop order and keeps the other fields attached to that address during keyed edits. It rejects incomplete columns, empty slots, repeated next-hop addresses and extra fields. The pinned model permits additional representations that this profile does not translate.

For example, the dual-stack [research cases](../fixtures/research/sonic.json) include two equal-cost paths, unequal preferences, a tagged uplink, and a VRF lookup. The [regression tests](../tests/opennv/test_sonic_routes.py) cover positional identity and invalid combinations. A Redis readback only confirms database contents. Review every lookup against the routing table, interface ownership and forwarding entries, then check actual path distribution, withdrawal, BFD loss and discard counters in isolation. Keep route advertisement disabled unless a reviewed export policy permits it.
