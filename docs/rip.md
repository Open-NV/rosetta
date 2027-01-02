# RIP and RIPng configuration

The typed RIP projection keeps each process' protocol family, native grammar, and VRF scope. It translates only within the source platform profile. Its first supported controls are process version, network selection, auto-summary, passive interfaces, interface enablement/version, and a small set of platform-specific controls documented below. IOS and autonomous IOS XE can preserve authentication modes and key-chain names. Key material stays outside the model.

## Platform boundaries

| Profile | Supported scope | Source |
| --- | --- | --- |
| IOS | Classic IPv4 RIP and [RIPng interface and process forms](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/configuration/15-sy/irr-15-sy-book/ip6-rip.pdf#page=9) | [IOS 15S RIP configuration](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/configuration/15-s/irr-15-s-book/irr-cfg-info-prot.pdf#page=20) |
| IOS XE | Classic IPv4 RIP and RIPng. IPv6 forwarding and interface addressing are prerequisites for RIPng | [IOS XE 17 RIPng guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_ip6-rip-xe.html) |
| IOS XE Catalyst SD-WAN | Selected cEdge IPv4 RIP and RIPng commands. Managed RIPng uses the fixed instance name `sdwan` and supports explicitly scoped IPv6 service VPNs. IPv6 support is documented from 17.8.1a. Service VPN IDs are 1–511 and 513–65530. Verify release qualification and template ownership. | [Qualified RIP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| NX-OS | Named RIP instance, IPv4/IPv6 unicast AF and directional filters per family. RIP is disabled by default. RIPv1 is not supported. RIPng support starts on Nexus 9300/9500 in 10.2(3)F. | [NX-OS 10.7 RIP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html), [platform release table](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-supported-platforms-unicast-routing.pdf#page=6) |
| IOS XR | RIPv2 with per-interface send and receive versions, passive interfaces and directional route policies. XR candidate syntax does not include `commit`. | [IOS XR 8000 RIP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/implementing-rip/configure-rip.html) |
| EOS | Global and named VRF IPv4 RIP processes, prefix selection, shutdown state, timers and directional route maps. Check image/platform support. | [EOS RIP user manual](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| VyOS | RIP network/interface paths and timer settings. Prefixes are checked strictly. The renderer does not normalize host bits. | [VyOS RIP manual](https://docs.vyos.io/en/1.6/configuration/protocols/rip.html) |

RIP is a distance-vector routing protocol with a 15-hop limit. A syntactically valid configuration still requires an intentional routing domain, interface addressing, compatible neighbors, route filtering, and policy review before deployment. For IOS XR, a RIP process can be configured before interface addressing, but routing does not occur until an IP address is configured.

The [Ethernet WAN trial](../fixtures/captures/eos/wan/) confirmed RIP on a /31 in the PARTNER VRF. The tagged subinterface also has an IPv6 /127. No RIP route exchange was attempted.

The [separate global RIPv2 exchange](../fixtures/captures/eos/rip/) confirmed selection of a partner /24 via Ethernet1, receipt of a local /32 at the peer and removal of the learned route after a metric-16 withdrawal.

EOS disables RIP by default. The [services run](../fixtures/captures/eos/services/) confirmed `no shutdown`, network and timers. The same guest rejected `passive-interface default` in RIP mode. Rosetta preserves this negative example and rejects that form for EOS. The [compatibility run](../fixtures/captures/eos/compat/) confirmed that a host address with /24 is stored as its network prefix.

The [VyOS lab](../fixtures/captures/vyos/multicast/) confirmed IPv4 RIP network, both version settings and two timers in the committed configuration. No routing exchange was attempted.

## Will a router send a learned route back to its partner?

Say a partner advertises `192.0.2.0/24` over Ethernet. Three different responses are possible on the **same link**.

| Setting | What the partner should see |
|---|---|
| Split horizon | The learned prefix is left out of the update. |
| Split horizon with poison reverse | The prefix comes back with metric 16, meaning unreachable. |
| Split horizon disabled | The prefix can come back with a usable metric. Review the risk of a routing loop. |

A missing packet proves none of these outcomes. The [SONiC lab](../lab/sonic/rip/horizon/) refreshed the advertised routes while checking that they stayed installed. It counted updates only when they included **both** independent control networks for the address family. It tested route withdrawal separately. A metric of 16 during withdrawal alone would be ambiguous.

### Where to configure it

| Platform | Where the setting belongs |
|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/command/irr-cr-book/irr-cr-rip.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irr-cfg-info-prot-0.html) | IPv4 `ip split-horizon` or `no ip split-horizon` belongs on the Ethernet port. Rosetta never starts RIP from this command alone. For IPv6, [split horizon](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-s6.html) and [poison reverse](https://www.cisco.com/c/en/us/td/docs/ios/ipv6/command/reference/ipv6_book/ipv6_10.html) belong to a named RIPng process. |
| [NX-OS IPv4](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) and [RIPng](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-configuring-ripng.html) | `ip rip poison-reverse` and `ipv6 rip poison-reverse` belong to the matching family on the port. Each requires its own RIP attachment. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) | Under `router rip`, the interface can have `split-horizon disable` or `poison-reverse`. Rosetta preserves both if present and warns that the router ignores poison reverse when split horizon is off. |
| [VyOS](https://docs.vyos.io/en/1.5/configuration/protocols/rip.html) | Choose either `split-horizon disable` or `split-horizon poison-reverse` under `set protocols rip interface eth0`. Rosetta rejects conflicting choices. |
| [SONiC with separate FRR routing files](frr-rip.md#check-what-goes-back-to-the-same-neighbor) | IPv4 and IPv6 can have different modes on one interface. The FRR adapter and the SONiC CONFIG_DB adapter handle separate inputs. |

The [VyOS IPv4 experiment](../lab/vyos/rip_horizon/) returned all 37 settings. The first partner link returned its own prefix at metric 16. The second returned a usable route. The IPv6 examples follow the [RIPng interface model](https://github.com/vyos/vyos-1x/blob/rolling/interface-definitions/protocols_ripng.xml.in) and [validation code](https://github.com/vyos/vyos-1x/blob/rolling/src/conf_mode/protocols_ripng.py). Verify RIPng separately on VyOS.

**Check both families when rolling back.** In a [second FRR test](frr-rip.md#removing-poison-reverse-can-change-ipv6-behavior), removing poison reverse suppressed the IPv4 route but sent a usable IPv6 route back to the partner.

The Cisco examples are based on documentation. Rosetta rejects these forms for managed IOS XE because we have no confirmation that [SD-WAN Manager](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) accepts them. The example set does not assume that EOS exposes a comparable switch.

### Check an IOS XR handoff offline

```text
router rip
 interface GigabitEthernet0/0/0/0
  split-horizon disable
  poison-reverse
```

The two settings can appear together. The [device check](project-guide.md) flags the ignored option, so a successful parse cannot be taken as evidence that unreachable metrics will reach the partner. The same review should cover each partner's import and export lists.

## Model and parser behavior

`Projection(profile).consume(statement)` handles protocol-owned statements after native inspection. Interface headers stay in the main parser. This projection consumes only supported RIP children. `data()` returns `None` when no RIP statements were found. The device subtree is profile-bound and uses `rip-process`, `rip-network`, `rip-passive-interface`, and `rip-interface` lists. Rendering validates the profile again, preserves IPv4/IPv6 and VRF boundaries, emits a final newline, and rejects unsupported controls rather than silently dropping them.

EOS process state uses the optional `enabled` leaf, and the `update-interval`, `expiration-time`, and `deletion-time` leaves must be supplied together. Values outside the documented range and malformed or partial timer commands are rejected.

RIPv1/RIPv2 version controls apply only to IPv4 RIP. RIPng is an IPv6 process and has no `version 2` knob. IOS/XE network statements use classful IPv4 network addresses. EOS/VyOS network prefixes must be canonical prefixes. NX-OS process configuration requires a named instance and AF. XR interface send/receive values stay nested under the RIP process interface.

## Managed IOS XE RIPng

The managed IOS XE Catalyst SD-WAN profile has a separate, bounded RIPng
projection. Cisco's [qualified RIP reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html)
documents IPv6 address-family support from release 17.8.1a. The process name
must be `sdwan` on both the router and interface commands. Autonomous XE
and IOS can use a locally chosen name. The
[synthetic previews](../fixtures/manager/README.md) preserve the earlier
invalid `PARTNER` example on both sides of a managed configuration change.

The model keeps the shared process under `id=sdwan`, `syntax=ripng` and
`vrf=default`. Its optional `service-vpn` list records IPv6 address families
for VPN IDs 1–511 and 513–65530. Rosetta requires explicit VRF mode
enablement in the same input when those families are present. Otherwise the
`ripng-vrf-mode` leaf distinguishes enablement, disablement and omission.
Each VPN needs a separate definition. Interface membership is never inferred.

The [two-VPN preview](../fixtures/manager/ripng-vpn-scope.json) illustrates
how global and process commands depend on one another. A full candidate can
round-trip while the standalone process fails its independent stanza audit.
Rosetta blocks that preview comparison. Unmodeled children of the address
family are rejected.

An enabled Ethernet link can carry a `metric-offset` from 1 through 16
and a `summary-address` with a network-aligned IPv6 prefix. The CLI reader
normalizes valid expanded IPv6 spellings. The model uses canonical prefixes.
The [expected inputs](../fixtures/typed/iosxe_sdwan.json) include boundary
offsets, a summary and two disjoint service VPNs.

Verify the actual Manager and edge releases, template ownership, preview,
VPN membership, IPv6 addresses, forwarding and policy before activation.
Check learned, advertised, summarized and withdrawn routes with the intended
peer. No saved preview establishes successful delivery to an edge.

## Ethernet partner regression cases

The [XR](../fixtures/typed/iosxr.json) cases keep process-level import and export policy references separate from interface overrides. A passive local interface also carries independent inbound and outbound policy references. The [Nexus](../fixtures/typed/nxos.json) case distinguishes per-direction prefix lists on the untagged partner port from a passive LAN port with an inbound filter. These fragments assume separate policy definitions. A name such as BLOCK does not establish the action of the referenced policy. Qualify the exact SKU and release, verify the lists and check permitted and denied routes in both directions.

The [managed IOS XE](../fixtures/typed/iosxe_sdwan.json) cases isolate an IPv4 service VPN network and a global passive interface. Passive mode suppresses updates sent on a port. It does not establish an import filter. Check the Manager preview and the attached device before inferring interface ownership or effective policy. The platform guides above are the command references for these offline cases.

## IOS and standalone IOS XE RIPv2 interface prefix filters

Classic IOS and standalone IOS XE RIPv2 can attach a named IPv4 prefix list to one interface's incoming or outgoing updates from `router rip` mode:

```text
router rip
 distribute-list prefix LAB-IN in GigabitEthernet0/0/0
 distribute-list prefix LAB-OUT out GigabitEthernet0/0/1
```

The typed representation stores these as `distribute-list-in` and `distribute-list-out` on the corresponding `rip-interface`. The prefix-list definition is a separate object; `check_references` reports an unresolved reference unless the candidate also contains that IPv4 prefix list. Each interface can carry at most one name per direction. This support is restricted to classic IOS/standalone IOS XE IPv4 RIP and does not claim support in IOS XE SD-WAN, IOS XR, NX-OS, EOS, or VyOS.

Cisco documents the `distribute-list prefix` syntax and interface argument in the [IOS IP Routing Protocol-Independent Command Reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html). The [IOS XE 17.x routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=168) documents routing update filtering in router configuration mode. Confirm the exact feature set and command behavior on the target release.

## IOS and autonomous IOS XE partner policy

The [classic IOS cases](../fixtures/research/ios.json) and [standalone IOS XE cases](../fixtures/research/iosxe.json) separate the exact [Ethernet partner filters](ethernet-wan.md) from metric, timing, authentication and default export variants. Avoid combining the default-export example with an agreement that permits just one partner subnet. The [RIP command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html) describes these commands. Verify the exact target image.

| Control | What the offline checks retain | What still needs verification |
| --- | --- | --- |
| Authentication | Explicit mode and the name of an external key chain on each interface. Key material stays outside the model. | Review both peers, key lifetimes, authentication policy and link protection. An unresolved key chain always blocks the closed-world check. The [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irr-cfg-info-prot-0.pdf#page=23) illustrates existing settings. Their presence does not establish adequate protection. |
| Metric offsets | A standard IPv4 ACL name or number, direction and metric, independently at the process and interface. ACL 0 matches all. The profile accepts 0–16. | Check effective route selection, overlapping scopes and the unreachable metric. An offset alone cannot enforce prefix authorization. |
| Basic timers | Update, invalid, holddown and flush in seconds. Each value is bounded to 65535. Only holddown may be zero. Output delay is a separate value from 8 to 50 milliseconds. | Compare both peers and measure convergence. The device report flags invalid or holddown intervals below three updates and flush intervals no greater than invalid. |
| Default origination | Unconditional, passive-only and route-map forms. A missing route map blocks the reference check. | Check every export policy and withdraw the upstream route in a lab. Passive-only origination can advertise a default on passive links. The device report always flags default export for review. |

The isolated [C8000V RIP runner](../lab/c8000v/rip.cfg) adds a second connected network to the basic autonomous XE fixture. It omits the optional authentication, metric, default and timer variations above. The [recorded readback](../fixtures/captures/iosxe/c8000v-trial-7/) matched all 19 selected lines. The subsequent [partner trial](../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/)
used the same input with two isolated Ethernet links. The [test procedure](../lab/c8000v/README.md#live-partner-check)
and [saved counters](../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/observations.json)
cover route learning, poison, withdrawal and relearning. Only the accepted
prefix produced remote traffic. Egress counts and multicast observations
cannot establish a return route, hardware behavior or negative export filtering.

## SONiC distributions

The [D-Link DQS-5000-56ZS data sheet, page 3](https://www.dlink.com/en/-/media/product-pages/dqs/dqs-5000-56zs/dqs500056zsa1datasheetv102ww.pdf#page=3)
lists RIPv1, RIPv2 and RIPng under the SONiC OS image. It also lists BFD for
RIP and RIPng. Record the exact switch firmware, management interface and
saved configuration before using a vendor example as a native test.
The [D-Link CLI Reference Guide v1.00](https://ftp.dlink.ru/pub/Switch/DQS-5000-56ZS/Description/DQS-5000-56ZS%20A1%20SONiC%20OS%20Command%20Line%20Interface%20%28CLI%29%20Manual_v1.0.pdf#page=172)
includes protocol displays on pages 172 and 175. The isolated strings
for RIP and RIPng on those pages and the route legend on page 170 give
no configuration procedure. The [diagnostic examples](../fixtures/operations/sonic.json)
record the two queries. Page 62 identifies an example image build.
Confirm the build on the specific unit and capture the configuration
and route exchange before assigning credit. The reviewed PDF has SHA-256
`31c42b61e43273bf27730d948a89a75b05baf8ef096881a672c3ee7ebf05bd6f`.
The community VS checks below cover a separate build.

The [AsterNOS Routing & Gateway examples](sonic-asternos-rip.md) cover both
families on Ethernet using the vendor CLI. Its command references do not
establish the installed release, Enterprise switch support or persistence
through a community CONFIG_DB reload.

### Community SONiC

Use the [separate FRR converter](frr-rip.md) for RIPv2 and RIPng files. The [Ethernet partner check](ethernet-wan.md#sonic-with-a-separate-frr-file) reads RIPv2 policy from FRR and addresses from CONFIG_DB. [Four filter trials](../lab/sonic/rip/guard/README.md) verified the effect of explicit import rules on a passive interface.

Native CONFIG_DB support for RIP remains unresolved for the selected distribution. No RIP process mapping appeared in the [reviewed FRR configuration handlers](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) or [indexed SONiC YANG snapshot](../inventory/schema/sonic.json). Those are different source revisions. The index has unresolved imports. Verify actual daemon packaging, enablement, configuration ownership, persistence and route exchange on the selected build before adding a CONFIG_DB mapping.

[The SONiC VS dry run](../lab/sonic/rip/) found both FRR daemon executables in
`master.1318746-cbd805516`. Their packaged settings were off. The bundled
CLI recognized ten RIPv2 and RIPng examples and rejected four negative
controls. `local-syntax` in the inventory records only this observation.
In the [first two direct FRR trials](../lab/sonic/rip/partner/) the selected IPv4
and IPv6 prefixes changed as expected with the partner policy. Both learned
routes disappeared on withdrawal in each trial. [Five follow-up trials](../fixtures/captures/sonic/rip/partner/provenance.json)
varied the IPv4 and IPv6 policies independently and exercised passive mode
on either family or both. The passive families still learned permitted
routes. The peer did not see the corresponding test prefixes as reachable
during the observation windows. Those trials started the routing processes directly.

In the [packaged startup tests](../lab/sonic/rip/startup/README.md) the Ethernet addresses and routing files survived a container restart. RIP stayed stopped. [Compare saved and active settings](frr-rip.md#check-rip-after-a-restart) before testing exchange and forwarding on the target release.

## NX-OS per-family route filters

The [Nexus 9000 command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_i_cmds.html) defines `ip rip route-filter` and `ipv6 rip route-filter` on the interface. The [routing guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) covers instance activation and policy selection. Check the exact release, SKU and RIPng capability before relying on either form.

Each `route-filter-in` or `route-filter-out` contains one prefix-list or route-map name. Rosetta resolves the port and address family against an explicit `ip router rip` or `ipv6 router rip` attachment regardless of statement order. Missing or ambiguous attachments fail. Direct list references must resolve in the same address family. Review policy contents, case-insensitive name collisions and observed accepted and denied updates separately.

The [six synthetic examples](../fixtures/research/nxos.json) combine IPv4, IPv6 and dual-stack input with direct lists and route maps. These examples have offline checks. They have no live Nexus exchange evidence. A separate [paired Ethernet example](ethernet-wan.md#nx-os-partner-policies) checks exact permit sets and passive LAN receive guards for IPv4 on untagged and single-tagged NX-OS links. The [EOS partner profile](ethernet-wan.md#eos-host-advertisements) restricts exports to loopback hosts and requires exact global policies.

## IOS XR Ethernet partner filters

The [XR RIP reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) defines `route-policy NAME in` and `route-policy NAME out` at process and interface scope. Rosetta keeps the `route-policy-in` and `route-policy-out` names in the corresponding scope. The interface policy takes precedence over a VRF policy in the same direction. Check these bindings on the intended release. An XR passive interface can still accept updates. Set explicit ingress policy on local links and verify denied routes at a peer.

The [default process, override and passive examples](../fixtures/research/iosxr.json) use synthetic documentation prefixes. The [agreement checks](ethernet-wan.md#ios-xr-partner-policies) accept a narrower configuration for a specific handoff. General device checks still flag filter intent and passive reception for review, even when every name resolves. No XR guest or physical router has validated these examples.

## Tagged EOS links and named routing tables

The [default table](../fixtures/captures/eos/rip-tagged/trial-3.json) and [PARTNER](../fixtures/captures/eos/rip-tagged/trial-7/observations.json) each passed seven RIPv2 checks on cEOSarm-lab 4.35.8M. The router learned the permitted route on VLAN 410 and removed it on withdrawal. Sending the update or withdrawal on VLAN 17, the local subinterface number, had no effect. No test prefix appeared in the default table during the PARTNER run. The traffic checks used process-wide route maps. We added the interface filter afterward and checked only its configuration.

[Three earlier attempts](../fixtures/captures/eos/rip-tagged/) stopped before exchange. The lab now checks that both routing tables can initialize their IPv4 and IPv6 settings. `check-device` still flags `eos-rip-vrf-route-readiness-review-required` for explicitly enabled RIP in a named EOS VRF. Configuration alone cannot confirm that the intended ports are forwarding in that table.

The [agreement checker](ethernet-wan.md#named-routing-tables-on-eos) can verify the configured VRF name and membership offline. [Compare the saved routing tables](eos-vrf.md) before exchanging routes. In tests without RIP, probes succeeded both when the routes stayed in the wrong table and when the same commands moved them to the intended table.

## EOS Ethernet partner filters

The [Arista RIP guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) describes a global or per-interface `distribute-list` referencing a route map. Rosetta stores separate `distribute-route-map-in` and `distribute-route-map-out` names at each scope. It checks references to interfaces, route maps and their modeled prefix lists. The [examples](../fixtures/research/eos.json) use IPv4 prefix matches. Keep RIP disabled until policy dependencies are installed.

Rosetta also preserves inbound and outbound route maps on numbered Ethernet subinterfaces. The local number can differ from the wire VLAN. The [default VRF lab](../fixtures/captures/eos/rip-tagged/trial-3.json) confirmed inbound syntax on `Ethernet2.17` after all traffic tests. The outbound subinterface form follows the same interface grammar and has offline tests only. Rosetta retains the [interface-filter warning](#eos-filter-qualification-warning) for both.

Arista documents that a missing map permits all routes, that the most specific list applies in each direction and that RIP supports only IPv4 access-list or prefix-list match clauses here. A route map valid in another context may be inappropriate for RIP. General device checks therefore flag the bindings for review. The paired agreement checker excludes EOS.

## VyOS Ethernet partner filters

The [rolling command reference](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) documents IPv4 prefix lists in both directions at process and interface scope. Rosetta keeps the two scopes separate. A filter on eth0 is not a process-wide default. A missing list or interface produces a reference issue. [FRR](https://docs.frrouting.org/en/latest/ripd.html) supplies the routing engine. Check the installed release and test the combined policy where both scopes apply.

The [partner candidate](../lab/vyos/rip/candidate.set) uses exact prefixes with a final deny, explicit send and receive version 2, two passive interfaces and three independent timers. The IPv4 update, expiry and garbage-collection values use the documented 5–2147483647 second range. Rosetta preserves repeated identical filter assignments and rejects conflicting values. RIPng retains its separate existing timer subset. See the [guest exchange procedure](../lab/vyos/rip/) for route learning, export suppression and withdrawal.

The [passive interface trial](../lab/vyos/rip_guard/) first proved that both passive LANs accepted updates. With explicit import denies installed on both, neither route was present in twelve samples per port. The independent partner exchange still passed.

## Static routes into RIP on Ethernet

The [EOS](../fixtures/research/eos.json) and [VyOS](../fixtures/research/vyos.json)
cases whose IDs contain `rip-static-redistribution` keep the exact prefix,
static next hop and redistribution route map together. The /24 and /25 cases
use separate Ethernet interfaces. Each interface is disabled to make the
test independent of actual route installation. On a lab device, also check
the next hop, test an unmatched static prefix, observe the peer and withdraw
the selected route.

The [Arista command guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip)
and [VyOS rolling guide](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html)
describe several route sources. The [model tests](../tests/opennv/test_rip_static_redistribution.py)
cover IPv4 static redistribution with an explicit route map on these
profiles. RIPng, unfiltered imports and other route sources stay outside
this new subset. A named policy still requires export review. This setting
does not replace an outbound interface filter.

The [isolated cEOS results](../lab/eos/rip/README.md#static-redistribution-readbacks)
show why the RIP process needs its own check. Both readbacks contain a
process shutdown that the inputs omitted. Rosetta reports a model
difference and flags static export without explicit process enablement.
An explicit enablement still requires export review.

On [VyOS rolling](../lab/vyos/rip_static/README.md#what-the-guest-retained),
each of two commits retained ten of eleven input statements. Both version
leaves remained but the standalone RIP interface statement disappeared.
The model records that difference. Verify effective interface enablement,
export and withdrawal before using either configuration on a live link.

## Active static export across an Ethernet handoff

The `rip-policy-transition` inputs keep each intended state separately.
Compare them with the recorded observations before inferring that an export
policy works. A readback alone cannot show which routes a peer received.

On cEOSarm-lab 4.35.8M the [first trial](../fixtures/captures/eos/rip-export/trial-1/)
matched 17 scoped lines but stopped before the peer test. The checker expected
a literal `static` route type. In a [fresh run](../fixtures/captures/eos/rip-export/trial-2/static-redistribution-export.json)
both the full IPv4 routing table and the static-only view included all three
discard routes. The bounded report calls unrecognized protocol labels
`other`. The same three prefixes matched in both views.

The input has 18 commands. The 17-line selection excludes interface
`no shutdown` by design and does not establish whether the command was
printed. Rosetta reports a model difference if that subset is compared with
the full input. A connected Ethernet1 route and observed packet exchange
verify the active link independently.

| RIP state | Seconds | Responses received | Reachability |
| --- | ---: | ---: | --- |
| Explicit shutdown | 35 | 0 | No advertisements |
| Explicit no shutdown | 75 | 8 | Both permitted prefixes appeared with finite metrics |
| Both permitted statics removed | 35 | 4 | Both appeared with metric 16 and neither was reachable |

The excluded 198.18.5.0/24 remained installed and was never seen as reachable.
The [lab procedure](../lab/eos/rip/README.md#static-export-trial) uses a
redistribution map. These observations do not resolve the separate interface
filter discrepancy below. No forwarded packets, authentication, persistence
or convergence under load were tested.

### VyOS with two installed static routes

[VyOS rolling 2026.12.24-0014](../fixtures/captures/vyos/rip-export/trial-1/trial.json)
used a dedicated peer on eth0 and a second Ethernet segment on eth2 for
both static next hops. The guest verified both kernel routes via 192.0.2.14
before each policy window. It checked removal of the /25 before the last
observation. All three readbacks compare as equivalent models to the
intended states, with quoting differences.

| Committed state | Valid responses | Selected lines | Peer observation |
| --- | ---: | ---: | --- |
| [Permit /24](../fixtures/captures/vyos/rip-export/trial-1/case-24.set) | 13 | 19 | All 13 carried the /24 and none advertised the /25 as reachable |
| [Permit /25](../fixtures/captures/vyos/rip-export/trial-1/case-25.set) | 13 | 19 | All 13 carried the /25 and none advertised the /24 as reachable |
| [Withdraw /25](../fixtures/captures/vyos/rip-export/trial-1/withdrawal.set) | 16 | 18 | All 16 carried metric 16 for the /25 while the /24 remained suppressed |

These cases use an explicit network, send/receive version 2 and a different
topology from the earlier disabled-interface trial. They establish behavior
only in these states. The [observer](../lab/vyos/rip_export/) sends full-table
requests, so the counts include solicited responses and do not measure the
periodic update interval. The static route in the kernel and received
advertisements do not establish transit forwarding or a working extranet
with another vendor.

## EOS filter qualification warning

In [isolated cEOSarm-lab 4.35.8M trials](../lab/eos/rip/README.md#observed-filter-behavior-on-ceosarm-lab-4358m), global-only filters matched the intended exchange. Ethernet1-specific filters were present in the returned configuration. With competing maps, the observed prefixes followed global policy. With only interface maps, the guest accepted and advertised both test prefixes. Both interface filter setups were repeated on fresh guests. Rosetta reports `eos-rip-interface-filter-lab-mismatch` whenever it sees such an interface binding. Verify enforcement in both directions on the intended EOS release before using these controls on a partner link.
