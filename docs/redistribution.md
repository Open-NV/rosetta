# Redistribution over Ethernet

An explicit redistribution command selects routes for a destination routing process.
Rosetta records that selection separately from an interface's protocol participation
and an originated default. Keep each routing context and address family separate.
Names in these cases identify synthetic policies. Review the complete ordered
policy and both directions of an exchange before allowing export.

| Destination | Source and policy in this subset | Scope and evidence |
|---|---|---|
| IOS and autonomous IOS XE OSPFv2 | Static or connected, with route map and explicit subnet inclusion | [IOS reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html) and [XE 17 guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=2757). Emit the route map before `subnets`. [Community configurations](https://community.cisco.com/t5/routing-and-sd-wan/ospf-static-redistribution/td-p/1775010) also place `subnets` first. Treat that input order as a compatibility assumption. |
| Autonomous IOS XE OSPFv2 only | Static or connected with explicit `subnets` and no route map | The [IOS XE 17 guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-iprouting.html) describes the effect of removing individual redistribution options. Review the [isolated settings](iosxe-handoff.md) before considering any route exchange. |
| NX-OS RIP and RIPng | Static and directly connected routes with separate mandatory maps | [Nexus IPv4 and IPv6 RIP commands](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/7-x/command_references/configuration_commands/b_Using_N9K_Config_Commands/b_N9K_Bookmap_chapter_010110.html). Use `direct` under the selected unicast address family. Verify RIP feature enablement on the specific switch. |
| NX-OS OSPFv2 | Static or direct, with route map | [Nexus redistribution](https://www.cisco.com/c/en/us/support/docs/switches/nexus-9000-series-switches/220615-configure-route-redistribution-on-nexus.html). Verify OSPF feature enablement, process and route availability. |
| IOS XR OSPFv2 | Static or connected, with route policy | [ASR 9000 routing example](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l3vpn/configuration/guide/b-l3vpn-cg-asr9000-24xx.pdf#page=54). A standalone process fragment requires a separate check of VRF and policy scope. |
| EOS IS-IS | Static or connected, with route map | [Arista IS-IS](https://www.arista.com/en/um-eos/eos-is-is). Process-level command with NET and explicit IPv4 unicast family. Check export level and metric. |
| VyOS OSPFv2 | Static or connected, with optional route map | [VyOS OSPF](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html). Default process only. Unfiltered exports raise a separate review issue. |
| SONiC BGP | Selected CONFIG_DB sources, families, metric and maps | [SONiC model and limitations](sonic-redistribution.md). A stored database entry leaves protocol activation unverified. |

The OSPFv2 and IS-IS models use a profile-bound `igp-redistribution` container
with an ordered `source-protocol` list. Repeated or conflicting definitions for
one source are rejected. Changing a configured export group requires explicit
review. A managed cEdge uses separately qualified commands and Manager workflows.

In the autonomous XE model, an explicitly unfiltered source has
`iosxe-unfiltered: true` and `subnets: true`. Both the route export
and the absence of filtering trigger review. Deleting the route-map leaf
alone leaves an invalid model. A policy and this marker cannot coexist.
The current subset rejects VRF-specific exports and omitted `subnets`.

For partner tests, inject an approved prefix and a disallowed prefix from the
same source. Confirm which routes reach the neighbor, their metrics and tags,
and that neither can return through another protocol. Withdraw the approved
route, measure convergence, then restart the shared process in an isolated lab
and verify policy persistence. The offline tests check configuration and
references. They leave these traffic and convergence checks open.
