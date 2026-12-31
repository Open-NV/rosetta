# SONiC static routes

Rosetta accepts the bare prefix and `VRF|prefix` keys in the [pinned STATIC_ROUTE model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-route.yang). A bare key and an explicit `default` key cannot describe the same destination. Use `mgmt` or a `Vrf`-prefixed name for other routing tables.

| CONFIG_DB | Candidate | Scope |
|---|---|---|
| `nexthop` | `next-hop` | One unique address per path, in the same IP family as the prefix |
| `ifname` | `outgoing-interface` | One position per path when supplied |
| `distance`, `tag` | `sonic-options` leaves | Unsigned 8-bit distance and 32-bit tag, per path |
| `nexthop-vrf` | `sonic-options/next-hop-vrf` | Per-path routing table lookup |
| `blackhole` | `sonic-options/blackhole` | Per path, requires the zero address and no egress or lookup VRF in this profile |
| `bfd`, `advertise` | `sonic-options` flags | One value per destination, replicated across its paths and checked for agreement |

The bare prefix model supports BFD with a peer address and an egress interface. The pinned explicit VRF list omits BFD. Booleans in CONFIG_DB are lower-case strings. Rosetta preserves an explicit false value separately from omission. It retains next-hop order and keeps the other fields attached to that address during keyed edits. It rejects incomplete columns, repeated next-hop addresses and extra fields. The pinned model permits additional representations that this profile does not translate.

For example, the dual-stack [research cases](../fixtures/research/sonic.json) include two equal-cost paths, unequal preferences, a tagged uplink, and a VRF lookup. The [regression tests](../tests/opennv/test_sonic_routes.py) cover positional identity and invalid combinations. A Redis readback only confirms database contents. Review every lookup against the routing table, interface ownership and forwarding entries, then check actual path distribution, withdrawal, BFD loss and discard counters in isolation. Keep route advertisement disabled unless a reviewed export policy permits it.

## Empty positions and dependency checks

An ECMP path can leave its egress interface or lookup VRF blank while the next path supplies one. In `Ethernet32,` the second path has no named egress. In `,VrfGREEN` the first path uses the destination routing table. Removing either comma would shift or lose the association. Rosetta preserves the empty string in the corresponding row, checks the count of every supplied column, and requests release review. It still rejects a wholly empty field, missing addresses or numeric values, and BFD without an egress and peer on every path. The native `null` interface and abbreviated subinterface spellings are outside this profile.

The optional closed-world check examines each explicit egress, destination VRF and next-hop VRF. It also flags a mismatch between a declared interface VRF and the selected lookup table when both are explicit. An enabled management VRF defines `mgmt`. Supply `implicit_vrfs=("default",)` to `check_references` when the target provides the default table. Rosetta preserves the distinction between a bare route and a route keyed with `default|`. An interface definition establishes a name. Check address reachability, membership and state separately.

## Static routes after restart

On [SONiC VS build master.1318746-cbd805516](../lab/sonic/rip/startup/README.md#static-route-control), a saved static route reached CONFIG_DB before it appeared in the running configuration and routing tables. Two later checks confirmed the intended gateway after each change. Removing the route from the saved configuration cleared the prefix after the next restart. In [two packet trials](../lab/sonic/rip/startup/README.md#packet-delivery-and-switch-programming), software delivered all eight packets to each selected gateway, then none after withdrawal. With the combined RIP file present, the connection that feeds routes to SONiC was down and the switch databases lacked the prefix.

For static routes in `split-unified` mode, `rosetta check-device sonic` flags `sonic-integrated-frr-loader-and-fpm-review-required`. Check the [combined file and its loader](frr-rip.md#keep-the-switch-connected-to-frr), then confirm the forwarding manager connection and the route in APPL_DB and ASIC_DB on your own release. This warning also applies to named VRFs as a precaution. We tested the default routing table.

The [IOS XE to SONiC conversion](static-routes.md#keep-a-gateway-on-the-right-ethernet-port) generates the same port, address and route settings as the first restart.

## Saved SONiC VS trial

The [24-case plan](../lab/sonic/campaign-linked-24.json) combines 20 routes, a DHCP relay SVI and three port QoS examples with their local references. The [capture manifest](../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json) records the results on `master.1318746-cbd805516`. All 24 CONFIG_DB readbacks matched the submitted values and types. Six cases exercise empty slots with the order reversed in each pair. Other cases include VRF leaking, IPv6, BFD enabled or explicitly disabled, a VLAN interface, a tagged PortChannel and unequal distances. The earlier fragments remain available to exercise missing dependencies.

The tagged route in `sonic-linked-static-tagged-uplink` names a PortChannel with an explicit minimum but omits its member rows. The saved readback remains valid. Checking that fragment as a complete device now raises `sonic-portchannel-minimum-members`. The companion [research case](../fixtures/research/sonic.json) `sonic-lacp-tagged-route` supplies the physical ports and member rows for a separate four-case trial. Only the original fragment was part of the 24-case run.

The test compared database contents. It did not measure route installation, ECMP distribution, timers, relay delivery or physical queues. Keep the six empty-slot cases under release review and check the classifier's egress queues on the target ASIC.

Replay the saved readbacks and negative cases offline.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_routes.py tests/opennv/test_sonic_route_references.py tests/opennv/test_sonic_capture.py
```

For a fresh trial, follow the [lab preparation steps](../lab/sonic/README.md) with no other network OS running. Use an empty private campaign directory. Wait for the runner to remove its guest before exporting a separate copy for comparison.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-linked-24.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-linked-24.json "$(mktemp -d)/sonic-linked-replay"
```

## PortChannel member readbacks

The [four-case manifest](../fixtures/captures/sonic/campaigns/sonic-lacp-4/manifest.json) records an isolated CONFIG_DB write and read for each of four Ethernet configurations on the same VS build. All four retained every submitted value and type. See the [pinned table definitions](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-portchannel.yang) and the [input list](../lab/sonic/campaign-lacp-4.json).

| Case | Members | Required | Additional dependency |
| --- | ---: | ---: | --- |
| [One of two](../fixtures/captures/sonic/campaigns/sonic-lacp-4/sonic-lacp-one-of-two.json) | 2 | 1 | None |
| [Two of two](../fixtures/captures/sonic/campaigns/sonic-lacp-4/sonic-lacp-two-of-two.json) | 2 | 2 | None |
| [Two of three](../fixtures/captures/sonic/campaigns/sonic-lacp-4/sonic-lacp-two-of-three.json) | 3 | 2 | None |
| [Tagged route](../fixtures/captures/sonic/campaigns/sonic-lacp-4/sonic-lacp-tagged-route.json) | 2 | 1 | IPv4 route via PortChannel24.345 |

Each minimum counts only the declared members of its own PortChannel. Removing a required member must trigger a review even if the rest of the database remains unchanged. These readbacks do not establish service consumption, negotiation, route installation, physical link failure or packet delivery. Verify team state on the target, check the route and the next hop on the tagged subinterface, then withdraw and restore each member individually while measuring traffic in both directions.
