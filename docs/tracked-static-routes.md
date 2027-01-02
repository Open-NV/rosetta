# Tracked autonomous IOS static routes

For EOS static BFD tracking and administrative distance, see the [Ethernet BFD trials](bfd.md#eos-static-neighbors-and-route-tracking).

On IOS and standalone IOS XE, Rosetta keeps the administrative distance and
tracking ID on each IPv4 static route that uses them.

```text
ip route 203.0.113.0 255.255.255.0 192.0.2.2 1 track 101
ip route 203.0.113.0 255.255.255.0 198.51.100.2 250
```

Each route is a separate row keyed by prefix and next hop. This preserves
parallel next hops to one prefix and their different distances. The tracked
form is limited to IPv4 next-hop routes. Permanent routes, IPv6 tracking
and paths distinguished only by distance remain outside this subset.

The `track` value must resolve to an IOS or IOS XE `active-probes/track`
object or a `system/interface-track` entry when checking references. An
interface tracker can follow the Ethernet line protocol or IP routing state.
The same ID cannot refer to both kinds of object. A source-interface
on an IP SLA operation must also resolve to a modeled interface. An IP SLA
operation without an explicit schedule is retained as configured. Rosetta
does not infer that it is actively probing or that the tracked route will be
installed or withdrawn.

## Source and limits

Cisco's IOS XE 17.x [IP Routing Configuration Guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-iprouting.html)
documents the static-route command with optional administrative distance and
`track number`, and says that a route is installed only while the tracked
object is up. The [IOS XE 17.x Enhanced Object Tracking guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-eot-xe.html)
documents tracking IP SLA reachability and interface state. Check the syntax and
runtime behavior on the target release.

The candidate in `tests/opennv/test_tracked_static_routes.py` checks parsing,
translation and reparsing of two Ethernet next hops: a primary route with
distance 1 and IP SLA track 101, and a backup at distance 250. It also checks
unresolved track references and wrong-profile rendering. Offline success does
not establish probe scheduling, route preference, failure detection timing,
forwarding, or restoration behavior on hardware.

Cisco's [track ip sla command reference](https://www.cisco.com/c/en/us/td/docs/ios/ipsla/command/reference/sla_book/sla_05.html)
specifies object numbers 1 through 1000. The object number and the SLA
operation number are independent. The [IOS routing command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/command/iri-cr-book/iri-cr-a1.html)
specifies 1 through 500 for the numeric `ip route` track argument. Rosetta
uses this narrower documented range on the route. An object numbered 501
through 1000 can be declared independently. Verify any larger route limits
on a specific platform and release before broadening this profile.

Multiple next hops may share a destination. The list
key combines destination and next hop, so two entries differing only by
distance or tracking ID for the same next hop are rejected.

## Keep the Ethernet handoff with the gateway

```text
ip route 0.0.0.0 0.0.0.0 GigabitEthernet0/1.17 192.0.2.2 name PRIMARY track 101 tag 101
ip route 0.0.0.0 0.0.0.0 GigabitEthernet0/2.22 198.51.100.2 200 name BACKUP tag 102
```

The first path depends on tracking object 101. The backup has distance 200.
Tags 101 and 102 identify the two routes for redistribution policy. The tracking
ID and route tag are independent even when their numbers match.

In the native model, `exit-interface`, `route-name` and `tag` belong to one
gateway. IOS and autonomous IOS XE accept a physical Ethernet interface,
a routed Port-channel, a tagged unit of either, or a VLAN interface alongside
the gateway in this profile. Include the interface in the lookup table.
For a VRF route with `global`, supply the interface in the default table.
The [OpenConfig conversion](static-routes.md#keep-a-gateway-on-the-right-ethernet-port)
supports fewer settings and rejects options it cannot preserve.

The [offline tests](../tests/opennv/test_ios_wan_paths.py) follow the
[Cisco command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/command/iri-cr-book/iri-cr-a1.html)
and the [IOS XE tag range](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-ip.yang#L1939-L1959).
Check platform support, withdrawal and redistribution on the target release.

## VRF and service VPN examples

The [VRF tests](../tests/opennv/test_vrf_numeric_tracking.py) combine a
destination prefix in the global table with a separate route to the same
prefix in a VRF. Each VRF route key includes its VRF name, prefix and next
hop. An interface tracker may follow line protocol or IP routing. Check that
the tracked handoff and next-hop resolution refer to the intended customer.

| Platform | Input fragment | Meaning |
|---|---|---|
| IOS or autonomous IOS XE | `ip route vrf EXTRANET202 203.0.113.0 255.255.255.0 192.0.2.2 5 track 500` | Install with distance 5 while object 500 is up. |
| IOS or autonomous IOS XE | `ip route vrf EXTRANET202 203.0.113.0 255.255.255.0 198.51.100.2 210` | Floating alternate next hop on separate Ethernet. |
| Managed IOS XE | `ip route vrf 101 203.0.113.0 255.255.255.0 192.0.2.2 track 10` | Reference numeric tracking object 10 in service VPN 101. |
| Managed IOS XE | `ip route vrf 101 203.0.113.0 255.255.255.0 192.0.2.2 10 track name CHECK` | Reference the named [endpoint tracker](managed-tracker-variants.md) CHECK, with distance 10. |

The [qualified SD-WAN IP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)
documents the numeric route option and its 1–500 range. That form has
no explicit distance in this profile. The typed model keeps the numeric
`track` leaf separate from the `tracker` name. VPN 0, VPN 512 and
noncanonical service VPN numbers are rejected for both bindings.
Check the exact cEdge platform and release, Manager template support and
the controller's configuration preview. Confirm both running configurations
on the device and inspect the route and tracking state before, during and
after an isolated failure. No controller deployment was performed.

## Share a WAN gateway across VRFs

In this [IOS XE example](../fixtures/research/iosxe.json), traffic enters the BLUE routing table. The router finds the gateway for each route in the global table. The second route has a higher administrative distance and serves as a backup.

```text
track 101 interface GigabitEthernet0/1 line-protocol
!
ip route vrf BLUE 0.0.0.0 0.0.0.0 198.51.100.2 global 1 track 101
ip route vrf BLUE 0.0.0.0 0.0.0.0 203.0.113.2 global 250
```

The [Cisco command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/command/iri-cr-book/iri-cr-a1.html) places `global` before distance and tracking. On IOS and standalone IOS XE, Rosetta records it as `global: true` on the VRF route. Removing the keyword changes the lookup table and fails comparison. The tracked interface should be in the table used to reach the gateway. Check the actual primary and backup paths during a controlled outage.

The [tests](../tests/opennv/test_vrf_numeric_tracking.py) cover global lookup alone, with distance, with tracking and with both. The current OpenConfig exporter rejects these routes to avoid discarding the lookup table. Managed XE requires separate qualification.

## Check the probe's routing context

For IOS and autonomous IOS XE, [VRF-aware ICMP echo](ios-sla-vrf.md)
can use an explicit local IPv4 address, a source interface or the VRF's
selected source. The ten additional [IOS](../fixtures/research/ios.json)
and [IOS XE](../fixtures/research/iosxe.json) inputs include the different
sources and a primary and backup route in the same extranet VRF. These
examples are unscheduled.

Rosetta flags a probe using an interface in a different routing context.
It also flags a route whose next-hop lookup table differs from the one
used by the corresponding IP SLA operation. Check intentional
cross-VRF tracking and missing declarations before using those inputs.
An unrelated interface or a matching text readback cannot establish
that the intended path failed over.

For an explicit IPv4 probe source, the device check looks for that address
in the selected VRF or global table. An address configured only on the
other partner's link cannot satisfy that check. Missing ownership prompts
review because a fragment might omit the local interface. A numeric
interface tracker outside the next hop's routing table also prompts review.
Cross-VRF dependencies can be intentional, so these checks preserve the
configuration while identifying what needs confirmation.

See [the paired Ethernet examples](../fixtures/devices/wan-tracking/README.md)
and the [500-route offline test](scale.md#overlapping-ethernet-handoffs).

## Catalyst 8000V readback

Autonomous 17.18.5 [accepted all 13 inputs](../fixtures/captures/iosxe/c8000v-track/trial-1.json)
and each matched once in its expected running configuration scope. The
[exact candidate](../lab/c8000v/track.cfg) omits the primary distance.
The earlier explicit-distance example above remains an offline variation.
The links use different /30s. Operation 101 targets the primary next hop,
track 101 follows that operation, and the backup has distance 250.

The [per-command evidence](../fixtures/captures/iosxe/c8000v-track/readback.txt)
covers configuration only. The probe had no schedule and the isolated
guest had no peer. This cannot establish route installation or failover.
With an approved topology, compare the routing and forwarding tables and
the actual packet path before loss, during failure and after recovery.
Check the backup path independently. Repeat in every intended routing
context and confirm probe traffic stays on the intended primary path.
