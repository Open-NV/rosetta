# OSPFv2 areas, timers and startup behavior

The [offline tests](../tests/opennv/test_ospf_convergence.py) exercise router, area and Ethernet interface settings. CLI acceptance, adjacency, Type 3/7 LSA exchange, path selection and convergence time all require independent evidence.

[OSPF path limits](ospf-paths.md) explains how to preserve per-VRF values and check the installed next hops on two Ethernet links.

## Interpretation by platform

| Profile | Stored interpretation and source |
|---|---|
| IOS and autonomous IOS XE | [IOS NSSA syntax](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/configuration/15-e/iro-15-e-book/iro-ospfv2-nssa-cfg.html) and the [XE area guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-cfg-0.html) cover a stub or NSSA, optional summary suppression and explicit ABR default cost. Only an NSSA can carry the no-redistribution flag. The [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/ospf-a1.html) gives the 24-bit cost range. Each nonbackbone area has a single type. The decimal and dotted forms identify the same area. |
| Managed IOS XE | The [qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) support a startup maximum metric duration of 5 through 86,400 seconds. Area range examples use the worked examples' ordinary IPv4 subnet masks. The range key includes area and canonical network. Omission, explicit advertisement, suppression and a cost are distinct. No controller transaction has been observed. |
| NX-OS | The [Nexus 9000 10.7(x) guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) describes per-interface hello and dead intervals, the process passive default, interface overrides and route-map filters for Type 3 LSAs. A timer does not imply an attachment. Missing route maps appear in the reference report. |
| IOS XR | The [Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=189) gives the 50/200/5000 millisecond example. The 1 through 600,000 millisecond bounds use the [NCS 5000 command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/routing/b-ncs5000-routing-cli-reference/b-ncs5000-routing-cli-reference_chapter_010.pdf#page=164). Verify those bounds on the actual release. A hold time above the maximum wait is rejected by Rosetta. |
| VyOS | The [rolling guide](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) describes cost, hello and dead intervals under the OSPF interface. Keep separate entries per interface and check that they resolve to configured links. The supported settings use values 1 through 65,535. Timer values are in seconds. |

Two earlier [Nexus examples](../fixtures/research/nxos.json) used a prefix-list directly as an area filter and a router-level exception to the passive default. The documented forms use a route map and an interface-level override. The old spellings are now negative tests for this release profile.

## Checks before deployment

1. Compare link settings with the remote endpoint. A dead interval no greater than the hello interval triggers review on NX-OS and VyOS. Missing values remain unspecified. Confirm actual effective timers on each neighbor.
2. Compare area types on every router. Verify route-map definitions and direction, summary component reachability, ABR behavior and both allowed and suppressed advertisements. A change from a stub to an NSSA needs coordinated testing.
3. For managed XE, inspect the Manager preview, approved service VPN, device readback and the duration of maximum-metric advertisement after restart.
4. Rehearse link loss, restoration and rollback on an isolated topology. Measure adjacency state, routes, CPU and packet loss before and after. Each example is synthetic and contains no measured recovery time.

## Autonomous IOS XE equal-cost routes

A process-level `maximum-paths` sets a route count. Rosetta keeps it on the matching OSPFv2 process as `iosxe-maximum-paths` so a second process or VRF cannot inherit it accidentally. The [Catalyst 9200 IOS XE 17.18 guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-18/configuration_guide/rtng/b_1718_rtng_9200_cg/protocol_independent_features.html) documents a command range of 1 through 16. The [offline examples](../fixtures/research/iosxe.json) apply this range to OSPF and include the single-path and upper bounds. Other devices and releases may have different limits. A hardware limit, routing table width and number of flows observed on a link are three separate measurements.

`check-device` flags the platform limit for review. Verify actual OSPF routes, FIB entries, link utilization and behavior after member loss. The [managed SD-WAN algorithms](sdwan-transport.md#flow-keys-and-transport-etherchannels) use separate configuration.
