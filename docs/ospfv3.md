# OSPFv3 for IPv6

The typed model separates process declarations from interface participation. Process and link rows record the source profile. A process may refer to interfaces in a different fragment. A complete deployment still has to check that all dependencies exist. Rosetta preserves address-family boundaries, costs and numeric area IDs. For example, `0.0.0.45` and decimal `45` denote the same area. Router IDs are IPv4 literals, even on an IPv6 link.

| Profile | Configuration represented | Remaining checks |
|---|---|---|
| [IOS](https://www.cisco.com/en/US/docs/ios-xml/ios/ipv6/configuration/15-0sy/ip6-ospf.html) | Classic `ipv6 router ospf` process and `ipv6 ospf` interface area | Image support, IPv6 enablement and adjacency |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) | Classic syntax or the distinct `router ospfv3` and explicit IPv6 interface form | Check release and address family. Do not mix dialects for a process |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/ospf-ospfv3-protocol-ref/configure-ospfv3-ipsec-authentication.html) | Process, router ID and explicit IPv6 interface participation in service VPN examples | Manager preview and attachment, OMP import and export, key provisioning |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) | Feature gate, process, IPv6 unicast family, stub areas, range, static redistribution reference, interface attachment and cost | Verify external route map and [ESP key-chain references](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x.pdf#page=3734) separately. Inline keys are outside the model |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=193) | Process containing areas, member interfaces and optional link cost | Candidate transaction, VRF, state and failover |
| [EOS](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) | Classic process, named passive interface, stub, range, link area and cost | Verify routed interface state and release-specific defaults |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) | Default process, interface area and cost, area ranges and suppression | Check target image spelling and effective FRR configuration |
| SONiC | [Standalone FRR files](frr-split.md) model router ID, area, network type, cost, timers and passive links. [The packaged pair](../lab/sonic/split/interior/) reached Full and recovered its IPv6 routes | Confirm supported startup, CONFIG_DB integration and persistence on the target distribution |

The rolling VyOS guide includes `interface <name> ipv6 cost`. The pinned [OSPFv3 interface definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/ospfv3/protocol-common-config.xml.i#L125) includes [the shared cost leaf](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/ospf/interface-common.xml.i) directly under the interface. This profile uses `set protocols ospfv3 interface eth0 cost 30`. The tests compare both paths to avoid silently accepting an unrecognized token.

Use the [independent native vectors](../fixtures/typed/) and [negative and combined cases](../tests/opennv/test_ospfv3.py) for offline regression. The tests do not establish adjacency, route selection, route redistribution safety, authentication, convergence or persistence. Verify those properties with isolated peers.

The [VyOS live trial](../fixtures/captures/vyos/ospfv3/provenance.json) on 2026.12.24-0014-rolling confirmed the direct interface path. The [five statements](../fixtures/captures/vyos/ospfv3/candidate.set) committed and matched the [running configuration](../fixtures/captures/vyos/ospfv3/running-readback.set) after accounting for scalar quoting. The alternative path was checked offline only.

## Interface commands to verify by release

The following examples describe source dialects for further qualification.
Check the model table above and the target image before using them. A command
reference alone gives no device acceptance, policy delivery or forwarding credit.

| Target | Distinction to retain in the configuration |
|---|---|
| [Managed IOS XE example](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=92) | The service-side example scopes the hello, dead and retransmit intervals to process 1 and the IPv6 family. The [broadcast example](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=186) also sets network type and priority. Capture the Manager preview and attached device separately. A generic OSPF GUI field alone cannot establish OSPFv3 support. |
| Nexus 9000 | The [10.3(x) configuration procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-n9k-configuring-ospfv3-93x.html) prints `point-point`. The [10.4(x) command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x/m_o_cmds.html) uses `point-to-point`. Verify the exact command and readback on the intended train before accepting aliases. The differing text alone does not establish a release change. |
| [EOS](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) | The interface retransmit form includes `ipv6` after `ospfv3`. The Nexus example uses the retransmit keyword directly after `ospfv3`. |
| [VyOS rolling](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html#ospfv3-ipv6) | The protocol owns the interface settings. Keep hello and dead intervals, network type, priority and passive behavior associated with the selected interface. Check the pinned version's command tree before generating settings. |
