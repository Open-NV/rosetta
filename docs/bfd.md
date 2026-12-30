# BFD configuration

`routing/bfd/setting` retains native scope and units. A timer changes the requested
interval. It does not establish a peer, activate a routing protocol or show a live
session. A protocol binding supplies no implicit timer values.

| Profile | Native scope | Limits in this model |
|---|---|---|
| IOS | Interface timers with `min_rx`, explicit Ethernet echo state and single-hop IPv4 static neighbors | 50–999 ms, multiplier 3–50 |
| NX-OS | Interface timers with `min_rx` | 50–999 ms, multiplier 1–50. The default 50/50/3 settings can inherit global values on recent releases. |
| EOS | Interface timers with `min-rx`, IPv4 static Ethernet peers and per-route `track bfd` | 50–60000 ms, multiplier 3–50 |
| Autonomous IOS XE | OSPFv2 `bfd all-interfaces`, Ethernet timers and echo state, single-hop IPv4 static neighbors | One matching OSPF process in the default VRF. Interface profile range 50–999 ms and multiplier 3–50 |
| IOS XR | Bundle IETF mode, per-family destinations, intervals, multipliers and fast detection | Explicit mode and address families. Use `parse_xr_session` for an example ending in `commit`. |
| VyOS | Named profiles, peer sessions and static IPv4 or IPv6 route clients | 10–60000 ms, multiplier 2–255. Peer options include source, VRF, profile, echo, passive, shutdown and multihop. |

On VyOS, multihop and IPv6 peers require explicit source addresses.
Link-local IPv6 peers also require a source interface. The
[VyOS commit validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/protocols_bfd.py#L36-L47)
enforces these constraints. Our [first IGP trial](../fixtures/captures/vyos/igp/)
failed at commit despite every path being valid. This implementation declines multihop with direct echo settings.
Use `check_references` to find missing profiles, source interfaces and VRFs.
A standalone fragment can refer to objects defined in other files. Verify
inherited settings on the chosen release before applying them.

SONiC static-route BFD flags remain part of [next-hop tracking](sonic-routes.md).
Managed IOS XE overlay BFD has different timers and ownership. The rows above
carry no claim about overlay sessions, BGP activation, authentication, negotiated
timers, failure detection, scale or hardware offload.

## References

Supported sources include the [Arista EOS BFD manual](https://www.arista.com/en/um-eos/eos-bidirectional-forwarding-detection), [Cisco IOS XE 17.x IP Routing Configuration Guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf), [Cisco IOS XR NCS 560 BFD guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/routing/70x/b-routing-cg-70x-ncs560/implementing_bfd.pdf), and [VyOS rolling BFD documentation](https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html). Cisco NX-OS examples are documented in the [Nexus 9000 interfaces guide, release 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_bidirectional_forwarding_detection_93x.html). Classic IOS is grounded in the [IOS protocol-independent command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html).

After adding the IPv6 source address, [trial two](../fixtures/captures/vyos/igp/#second-trial)
confirmed storage of the named timers and IPv4 and IPv6 peer settings.
The isolated node had no BFD peer. The tests also change one stored receive
timer to ensure drift is detected.

## IOS and autonomous XE Ethernet

[Classic IOS](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html)
and [IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irb-bi-fwd-det-0-1.html)
describe echo mode and the need to disable redirects before enabling it.
The stored `*-bfd-echo-*` variants distinguish an explicit `bfd echo`,
an explicit `no bfd echo` and an omitted command. The renderer places
`no ip redirects` ahead of BFD settings. Explicit echo requires that
prerequisite. On XE the profile also rejects explicit echo with interface
uRPF. For an omitted command, check the effective default, redirects and
reverse-path validation on the target. Validate timer granularity and
actual minimum intervals on the model and release in use. The boundaries in
the examples exercise Rosetta's numeric checks and can exceed hardware limits.

The [single-hop static neighbor command](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/command/iri-cr-book/iri-cr-a1.html)
is a global line associated with the named Ethernet interface. The model
keeps its `static-neighbor` addresses with the port timers and emits
each global line after the interface blocks. The `*-bfd-static-*` fixtures
show one and two peers with static routes. A timer, a peer binding and a
route are independent settings. Rosetta preserves peer or echo settings
on a declared port when an interval line is missing. It flags these fragments
for review and supplies no implicit timer. The [XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irb-bi-fwd-det-0-1.html)
requires an interface interval to initiate monitoring. Verify activation and
client registration on both ends. A missing static route remains a possible
dependency, as in the original IOS hardware fragment. The supported scope
excludes VRF, group, passive, unassociated and multihop peer syntax.

Before enabling a client, confirm the connected subnet, peer address,
route association and software or hardware timer budget. In an isolated
two-router test, compare `show bfd neighbors details` and the routing table,
interrupt only the test link, verify the protected route is withdrawn and
check its return after recovery. Repeat with another next hop as a control.
The [IOSv limits](https://developer.cisco.com/docs/modeling-labs/2-4/iosv/)
do not support a classic IOS BFD qualification on that image.

### What the Catalyst 8000V returned

A single isolated 17.18.5 guest accepted all ten lines selected from the
[Ethernet probe](../lab/c8000v/bfd.cfg), including two existing interface
headers. The [three snapshots](../fixtures/captures/iosxe/c8000v-bfd/trial-1/projection.txt)
record exact matches for each allowed command in its original context.
The baseline contained the headers alone among the selected lines.
Both later reads contained both IPv4 addresses and both redirect controls.

| Port | Configured transmit / receive in ms, multiplier | Echo input | Both subsequent reads |
|---|---|---|---|
| GigabitEthernet1 | 300 / 300, 3 | `no bfd echo` | Timers and explicit disable present |
| GigabitEthernet2 | 500 / 500, 5 | `bfd echo` | Timers present, explicit enable absent |

The [replay](../tests/opennv/test_c8000v_bfd_capture.py) compares each
selected snapshot with the candidate. The only model difference was the
omitted positive echo setting. Omission could reflect default suppression.
Rosetta leaves the state unspecified. These readings cannot establish
effective echo behavior, session detection, interface activation, negotiated
timers, persistence, managed XE behavior or offload. The separate OSPF
process binding results remain in the [evidence register](../inventory/virtual-evidence.psv).

### Matching a static route to its Ethernet peer

The [classic IOS examples](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bfd/configuration/15-mt/irb-15-mt-book.pdf#page=41)
and [autonomous XE syntax](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irb-bi-fwd-det-0-1.html)
allow a route to name both the interface and the next hop. On multiaccess
Ethernet, keep both operands. The example below is one path of
`iosxe-ethernet-exit-bfd-dual`.

```text
interface GigabitEthernet1
 ip address 192.0.2.1 255.255.255.252
 no ip redirects
 bfd interval 300 min_rx 300 multiplier 3
 no bfd echo
!
ip route static bfd GigabitEthernet1 192.0.2.2
ip route 203.0.113.0 255.255.255.0 GigabitEthernet 1 192.0.2.2
```

Rosetta preserves the canonical port as `routing/static-route/exit-interface`.
The route key remains prefix and next hop. A second entry with the same
key and a different port is rejected. A missing port is an unresolved
reference. A declared Layer 2 port, channel member or VRF assignment
conflicts with this global form. The [tests](../tests/opennv/test_ios_ethernet_routes.py)
remove a path and move a next hop to a different interface while leaving
both peer bindings unchanged. Each difference must remain visible.

| Example suffix in [IOS](../fixtures/research/ios.json) and [XE](../fixtures/research/iosxe.json) | Isolated test |
|---|---|
| `ethernet-exit-same-lan` | Resolve both neighbors on one port. Interrupt only one peer and measure traffic on the remaining path. |
| `ethernet-exit-floating` | Compare the preferred and backup distances before and after local link loss. |
| `ethernet-exit-tracked-default` | Check the tracking object and default route after local link loss and then after remote peer loss with the link still up. |
| `ethernet-exit-bfd-dual` | Check client registration, equal-cost forwarding, independent session loss and restoration on each port. |

These are documentation-derived scenarios. The second pair of examples
with only a next-hop address (`*-bfd-static-single` and `*-bfd-static-pair`)
requires separate confirmation of route resolution and BFD registration.
No exit port is inferred from the neighbor address. When the candidate
includes explicitly bound routes, a BFD peer without a matching port
and address receives an additional review flag. A matching pair alone
cannot establish a live session.

## Static route failover on Catalyst 8000V

[Trial 1](../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/provenance.json)
ran autonomous IOS XE 17.18.5 on two disconnected Ethernet segments. All
14 [input commands](../lab/c8000v/bfd-static.cfg) were accepted. The
[projection](../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/projection.txt)
records the baseline and two matching reads of the selected lines.
Both interfaces initially showed shutdown. After activation, neither
shutdown nor no shutdown appeared. Rosetta compares the other 12 lines
and measures each path independently.

The static BFD client at 192.0.2.1 guards the only route for 198.18.5.0/24
and the preferred route for 198.51.100.0/24. The latter has a second
next hop at 192.0.2.3 with distance 200. Both stations remain on the same
Ethernet segment and respond to ARP and echo throughout. Each round sends
four probes from the LAN, including one to each directly connected station.
The peer stops sending BFD traffic during the interruption. Echo mode is
disabled. The [saved counters](../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/observations.json)
count matching requests and replies with the expected hop decrement.

| Window | Rounds | Each connected control | Protected only | Floating via primary | Floating via backup |
|---|---:|---:|---:|---:|---:|
| Before negotiation | 12 | 12 | 0 | 0 | 12 |
| Negotiate | 20 | 20 | 15 | 15 | 5 |
| Active | 16 | 16 | 16 | 16 | 0 |
| Interrupt | 24 | 24 | 6 | 6 | 18 |
| Withdrawn | 16 | 16 | 0 | 0 | 16 |
| Restart | 20 | 20 | 19 | 19 | 1 |
| Recovered | 16 | 16 | 16 | 16 | 0 |

The router sent Down controls with the detection-time-expired diagnostic
during the interruption. No protected-only request reached either station
in the withdrawn window. Both direct controls returned on every round.
This is evidence of the forwarding change and observed BFD states. The
trial has no routing-table snapshot, persistence check, hardware timing
measurement or managed cEdge coverage. Do not derive a convergence SLA
from the transition counts under emulation.

[IOS XE BFD guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irb-bi-fwd-det-0-1.html)
and the [BFD state machine](https://www.rfc-editor.org/rfc/rfc5880.html)
and [single-hop transport](https://www.rfc-editor.org/rfc/rfc5881.html)
describe the configuration and protocol used here. See the
[replay test](../tests/opennv/test_static_bfd_recording.py) for the exact
checks and deliberately corrupted counts.

## IOS XR BFD on Ethernet bundles

The [NCS 540 26.x example](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=9) configures both address families on the main bundle. The [two synthetic endpoints](../fixtures/research/iosxr.json) have IDs `iosxr-bfd-dual-stack-bundle-peer-1` and `iosxr-bfd-dual-stack-bundle-peer-2`. Each points at the other end's IPv4 and IPv6 addresses. The bundle numbers are local.

The model stores the explicit IETF mode, then keeps the destination, fast detection, multiplier and interval for each family separate. It requires the main bundle, explicit IETF mode and matching family activation for these additional controls. A standalone fast detection setting can still occur on a physical port.

| Field | Offline check | Device qualification |
|---|---|---|
| Destination | Unicast literal of the matching IP family | Confirm that the neighbor owns it. Check static addressing when using IPv6 link-local addresses. |
| Minimum interval | 4 through 30000 milliseconds | Check platform floor, traffic rate, member count, release and offload mode |
| Multiplier | 3 through 50 | Verify the negotiated intervals and observed detection time |

The [timer procedure](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=18) distinguishes the IPv4 command minimum of 2 from the supported minimum of 3. The IPv6 profile applies the same conservative bounds as an assumption. [IPv6 offload restrictions](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/26xx/b-routing-cg-26xx-ncs540/bfd-over-bundle.pdf#page=43) can further restrict intervals and session count. The [regressions](../tests/opennv/test_xr_bundle_bfd.py) exercise representation and validation. They leave actual member loss, BFD session establishment and traffic recovery open.

## EOS static neighbors and route tracking

An [Arista community example](https://arista.my.site.com/AristaCommunity/s/topic/0TO2I000000DaZjWAK/bfd)
places `bfd static neighbor` on the Ethernet interface. A
[separate worked example](https://solidbe.nl/blog/techtalk/dynamisch-routeren-zonder-dynamische-protocollen-ospf-of-bgp/)
sets `track bfd` on each static route. The cEOSarm 4.35.8M
[command help](../fixtures/captures/eos/bfd/options/trial-1/observations.json)
offers `track` after an IPv4 gateway and `bfd` after `track`.

Rosetta records interface neighbors in `routing/bfd/setting/static-neighbor`
and the route's explicit request in `routing/static-route/track-bfd`.
An omitted request stays absent. One gateway can serve several prefixes
with different tracking choices. Device review flags a route that matches
a declared static BFD neighbor but omits tracking. Some routes may be
intentionally unprotected. Check each prefix before making a change.

The IPv4 route keeps `prefix` and `next-hop` as its key. An explicit
`distance` is an integer from 1 to 255. The [EOS IPv4 reference](https://www.arista.com/en/um-eos/eos-ipv4)
gives an implicit value of 1 for an omitted distance. Rosetta preserves
the omission and reports a change if readback inserts or removes an
explicit value. The model keeps numeric IOS tracking objects, EOS BFD
activation and SONiC route attributes separate. This EOS subset covers
the default VRF with IPv4 next-hop addresses. It does not infer tracking
from a matching next hop, infer explicit peer configuration from a route,
or convert distance into metric.

### What changed on the wire

The [initial trial](../fixtures/captures/eos/bfd/static/trial-1/observations.json)
retained both interface settings and the three static routes. The bundled
interpreter rejected the packet worker's dataclass option. No peer trial
ran until that incompatibility was removed.

The [second trial](../fixtures/captures/eos/bfd/static/trial-2/observations.json)
is a negative control. With only `bfd static neighbor 192.0.2.1` on
Ethernet2, the neighbor went Down, Up, Down and Up again. In the stable
down period the guest sent 18 Down packets reporting expiry. Both
directly connected targets replied in all 16 rounds. All 16 probes for
each remote destination still used the primary next-hop MAC, including
the prefix with a floating alternative. The route display parser marked
both next hops as unclassified. The packet counts establish which next
hop forwarded traffic.

### Explicit per-route tracking

The [third trial](../fixtures/captures/eos/bfd/static/trial-3/observations.json)
added `track bfd` to the two primary routes. The alternate stayed
untracked. Both gateways were on Ethernet2 and the sender used Ethernet3.

```text
interface Ethernet2
 no switchport
 ip address 192.0.2.2/29
 bfd interval 500 min-rx 500 multiplier 5
 bfd static neighbor 192.0.2.1
!
interface Ethernet3
 no switchport
 ip address 203.0.113.1/24
!
ip routing
ip route 198.18.5.0/24 192.0.2.1 track bfd
ip route 198.51.100.0/24 192.0.2.1 track bfd
ip route 198.51.100.0/24 192.0.2.3 200
```

| Stable period | Peer | 198.18.5.0/24 | 198.51.100.0/24 | Each connected control |
| --- | --- | --- | --- | --- |
| Before negotiation | Down | Absent, 0 egress | Backup, 12/12 returns | 12/12 |
| Active | Up | Primary, 16/16 returns | Primary, 16/16 returns | 16/16 |
| After expiry | Down | Absent, 0 egress | Backup, 16/16 returns | 16/16 |
| After recovery | Up | Primary, 16/16 returns | Primary, 16/16 returns | 16/16 |

Two samples per stable period confirmed both connected prefixes and
the selected routes. The parser joins wrapped static route lines in this
trial. Packet identity, next-hop MAC, TTL change and the return path are
checked separately. Negotiation, interruption and restart have distinct
transition windows. The first five floating probes in the 24-round
interruption window continued over the primary and the remaining 19
used the backup. These counts give no subsecond convergence guarantee.

The [request and readback examples](../fixtures/research/eos.json) retain
two explicit `no shutdown` commands only in the submitted configuration.
The [replay tests](../tests/opennv/test_eos_bfd_replay.py) require the
full comparison to report that difference. Omitting just those two
commands makes the selected models equivalent. The operational evidence
does not establish default behavior on other releases, interface
persistence after reboot or failover after physical link loss.

### Automatic session and explicit distance

The [fourth trial](../fixtures/captures/eos/bfd/static/trial-4/observations.json)
removed only the explicit interface neighbor. The timer command and
both route tracking requests remained. BFD reached Up, expired and
recovered. No manual neighbor appeared in any read. The steady results
matched the table above.

The [fifth trial](../fixtures/captures/eos/bfd/static/trial-5/observations.json)
restored the interface neighbor and set both primary distances to 25.
The route table and packet checks passed. The configuration projection
did not recognize two route lines in each read. The incomplete record
cannot recover their text.

The [sixth trial](../fixtures/captures/eos/bfd/static/trial-6/observations.json)
used identical commands with a filter accepting both argument orders.
The switch accepted the first form and returned the second for both
primary prefixes.

```text
ip route 198.51.100.0/24 192.0.2.1 25 track bfd
ip route 198.51.100.0/24 192.0.2.1 track bfd 25
```

Rosetta renders the second spelling. The two lines above describe one
route and belong in separate inputs. The [model tests](../tests/opennv/test_eos_bfd_static.py)
compare both orders across distances 1 through 255. Only 25 was
measured as an explicit tracked primary distance in these trials.
Two stable route-table samples per window confirmed distance 25
when Up and the distance 200 backup when Down. Forwarding again matched
the table. All these experiments used a shared gateway segment on one
virtual switch. Two independent uplinks, ECMP, VRFs, multihop BFD,
hardware offload and physical failure remain separate qualification work.

## VyOS route clients and floating paths

A route can activate BFD without a separate peer stanza. A named profile
alone supplies timers. The [eight-command input](../lab/vyos/bfd_static/candidate.set)
ties two primary next hops to one profile and gives just one destination
a floating alternative. The [Ethernet experiment](../lab/vyos/bfd_static/README.md)
verified loss and recovery on a signed VyOS rolling guest.

For an IPv4 or IPv6 address path, `routing/static-route` keeps the prefix
and next hop as keys. A tenant route also keys on its destination VRF in
`vrf-static-route`. The lookup VRF lives in `vyos-options/next-hop-vrf`.
This distinction matters when the route belongs to GREEN and the gateway
is resolved in the default table. An exit port on an IP path remains
separate from a `vyos-interface-route`, keyed by table, prefix and port.

| Native suffix | Model value | Operator check |
|---|---|---|
| `bfd` | Empty presence container at `vyos-options/bfd` | Session and effective timers |
| `bfd profile WAN` | `bfd/profile-name` | Named profile and its scope |
| `bfd multi-hop source-address ADDRESS` | `bfd/multi-hop-source` | Local source, matching address family and peer path |
| `distance N` | Per-path `distance` | Preferred path and fallback. A next-hop distance of 255 disables forwarding |
| `disable` | Explicit `disabled` flag | Keep sibling settings for later activation |
| `blackhole` or `reject` with `tag N` | Distinct discard action and 32-bit tag | Silent drop or ICMP response and any redistribution policy |

Each option has its own complete `set` line. Rendering never invents
a parent command, default timer or default distance. The generic IP path
without options remains portable. Explicit VyOS path settings require a
VyOS target. A keyed merge can change the backup distance without
touching the primary. Replacing existing BFD settings requires a separate
review. Omission does not remove a configured leaf.

The [rolling guide](https://docs.vyos.io/en/rolling/configuration/protocols/static.html)
documents the path types, distance semantics, BFD and tags. See also the
[VRF guide](https://docs.vyos.io/en/rolling/configuration/vrf/), the pinned
[IPv4](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/static/static-route.xml.i)
and [IPv6](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/static/static-route6.xml.i)
definitions, and the [commit checks](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/protocols_static.py#L70-L138).
For each table and prefix the model rejects simultaneous active blackhole
and reject paths. An active discard also conflicts with an active IP or
interface path at the same distance. The comparison uses 1 for an omitted
distance. Explicitly disabled paths are excluded.

The [dual-stack input](../lab/vyos/staticpaths/candidate.set) and
[scoped readback](../fixtures/captures/vyos/staticpaths/running-readback.set)
cover 31 statements. This verifies that the guest retained an IPv6
multihop source, a default-table lookup from GREEN, interface paths,
disabled settings, and tagged discards. Verify the actual ingress and
return paths, neighbor resolution, and isolation between tenants before
using those settings. IPv6 BFD negotiation and forwarding were outside
that run. DHCP-derived next hops and arbitrary numbered policy tables
are outside this static path model.
