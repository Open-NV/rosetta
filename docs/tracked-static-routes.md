# Tracked autonomous IOS static routes

Rosetta models a bounded autonomous IOS and IOS XE IPv4 static-route form with
an optional administrative distance and numeric object-tracking ID:

```text
ip route 203.0.113.0 255.255.255.0 192.0.2.2 1 track 101
ip route 203.0.113.0 255.255.255.0 198.51.100.2 250
```

Each route is a separate row keyed by prefix and next hop. This preserves
parallel next hops to one prefix and their different distances. The tracked
form is limited to IPv4 next-hop routes. Route interfaces, named routes,
permanent routes, tags, IPv6 tracking, object lists,
and same-prefix/same-next-hop rows distinguished only by distance remain
outside this subset.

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
operation number are independent. Rosetta checks the same object range in the
definition and the route. Multiple next hops may share a destination. The list
key combines destination and next hop, so two entries differing only by
distance or tracking ID for the same next hop are rejected.
