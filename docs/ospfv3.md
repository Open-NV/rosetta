# OSPFv3 for IPv6

The typed model separates process declarations from interface participation. Process and link rows record the source profile. A process may refer to interfaces in a different fragment. A complete deployment still has to check that all dependencies exist. Rosetta preserves address-family boundaries, costs and numeric area IDs. For example, `0.0.0.45` and decimal `45` denote the same area. Router IDs are IPv4 literals, even on an IPv6 link.

| Profile | Configuration represented | Remaining checks |
|---|---|---|
| [IOS](https://www.cisco.com/en/US/docs/ios-xml/ios/ipv6/configuration/15-0sy/ip6-ospf.html) | Classic IPv6 OSPF and the documented OSPFv3 process form on supporting IOS trains | Image support, IPv6 enablement and adjacency |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.html) | Classic syntax or the distinct `router ospfv3` and explicit IPv6 interface form | Confirm address family and command precedence on the target train |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/ospf-ospfv3-protocol-ref/configure-ospfv3-ipsec-authentication.html) | Process, router ID, IPv6 interface area, broadcast, priority, hello, dead and retransmit timers in service VPN examples | Manager preview and attachment, OMP import and export, key provisioning |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html) | Feature gate, process, IPv6 unicast family, stub areas, range, static redistribution reference, interface attachment and cost | Verify external route map and [ESP key-chain references](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x.pdf#page=3734) separately. Inline keys are outside the model |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/25xx/configuration/guide/b-routing-cg-cisco8000-25xx.pdf#page=193) | Process, area and link settings with independent overrides | Candidate transaction, VRF, state and failover |
| [EOS](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-3) | Classic process, named passive interface, stub, range, link area and cost | Verify routed interface state and release-specific defaults |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/ospf.html) | Default process, areas, ranges, link controls, BFD, instance ID, MTU and passive interfaces | Check target image spelling and effective FRR configuration |
| SONiC | [Standalone FRR files](frr-split.md) model router ID, area, network type, cost, timers and passive links. [The packaged pair](../lab/sonic/split/interior/) reached Full and recovered its IPv6 routes | Confirm supported startup, CONFIG_DB integration and persistence on the target distribution |

The rolling VyOS guide includes `interface <name> ipv6 cost`. The pinned [OSPFv3 interface definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/ospfv3/protocol-common-config.xml.i#L125) includes [the shared cost leaf](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/ospf/interface-common.xml.i) directly under the interface. This profile uses `set protocols ospfv3 interface eth0 cost 30`. The tests compare both paths to avoid silently accepting an unrecognized token.

Use the [independent native vectors](../fixtures/typed/) and [negative and combined cases](../tests/opennv/test_ospfv3.py) for offline regression. The tests do not establish adjacency, route selection, route redistribution safety, authentication, convergence or persistence. Verify those properties with isolated peers.

The [VyOS live trial](../fixtures/captures/vyos/ospfv3/provenance.json) on 2026.12.24-0014-rolling confirmed the direct interface path. The [five statements](../fixtures/captures/vyos/ospfv3/candidate.set) committed and matched the [running configuration](../fixtures/captures/vyos/ospfv3/running-readback.set) after accounting for scalar quoting. The alternative path was checked offline only.

## How link settings are preserved

Rosetta stores explicit cost, priority, network type, hello interval, dead interval, retransmission interval and transmission delay. The timer fields use seconds. Priority zero is a configured value. Omitting a value leaves inheritance and defaults to the OS. A declaration in one input fragment may refer to a process or BFD profile defined in another. Run `check_references` against the assembled device.

- On [IOS and autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html), `ipv6 ospf` fields stay on the interface. The `ospfv3-options` list keeps unqualified and process-specific controls separate, including process overrides on a classic attachment. A change to the process ID or attachment dialect requires explicit replacement. Merging it would risk moving old settings to a new process.
- The [IOS XE 17.15.1 native model](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/17151/Cisco-IOS-XE-ospfv3.yang) also models IPv6-specific overrides under the process ID. The corresponding XE CLI form is a [schema-based assumption](../fixtures/research/iosxe.json). The native model allows a dead interval up to 65535. The older command reference prints 65335 for the process form. Rosetta uses that lower limit on the IOS process form. Check the device before using boundary values.
- Managed XE requires both the process number and `ipv6` on each command. The managed profile limits network type to the documented broadcast case and omits cost and transmission delay. The [managed examples](../fixtures/research/iosxe_sdwan.json) are service-side fragments. Sharing syntax with XE does not establish Manager support.
- [IOS XR](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/ospfv3-commands.html) preserves each setting at its own process, area or interface level. Where both timers resolve, the dead interval must exceed the hello interval. The [XR tests](../tests/opennv/test_ospfv3_controls.py) also check inherited conflicts introduced by a merge.
- VyOS allows a passive flag, an instance ID from 0 through 255, a BFD switch or profile reference and an OSPF MTU. Its [pinned interval definitions](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/ospf/intervals.xml.i) allow retransmission starting at one second. Verify the actual Ethernet MTU and peer settings independently. Ignoring the MTU check can conceal a traffic loss problem.

### Review an override

```text
interface GigabitEthernet0/1
 ipv6 ospf 45 area 0
 ipv6 ospf retransmit-interval 9
 ospfv3 45 retransmit-interval 6
```

The [Cisco reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipv6/command/ipv6-cr-book/ipv6-m1.html) gives precedence to the process-specific setting. Rosetta retains both values for review. The [scope regressions](../tests/opennv/test_ospfv3_scope.py) check the relationship between those settings and the process declaration.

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

## What the isolated guests returned

### Arista cEOSarm-lab 4.35.8M

The [first two checks](../fixtures/captures/eos/ospfv3/) stopped at an unexpected process prompt for the router ID step. After the runner learned that prompt, [trial 3](../fixtures/captures/eos/ospfv3/trial-3.json) matched the process and ID. Four interface checks still lacked the requested lines. CLI acceptance by itself would have missed the difference.

[Trial 4](../fixtures/captures/eos/ospfv3/trial-4.json) matched all eight separate checks with the [revised commands](../lab/eos/campaign/ospfv3-v2.json). On this image use `ipv6 ospf` for cost, priority, network type, hello, dead and transmit delay. Retransmission used `ospfv3 ipv6 retransmit-interval`. The model preserves the input spelling, with the six alternatives under `eos-ipv6-ospf`. It rejects an attempt to set the same field using both spellings.

The [regression test](../tests/opennv/test_ospfv3_readbacks.py) assembles those snapshots offline. Each snapshot came from its own check. They provide no single simultaneous readback, adjacency or packet evidence.

### VyOS 2026.12.24-0014-rolling

A [second candidate](../fixtures/captures/vyos/v3links/candidate.set) exercises a broadcast Ethernet link and a passive loopback. All 16 statements committed and matched the [readback](../fixtures/captures/vyos/v3links/running-readback.set). The [FRR projection](../fixtures/captures/vyos/v3links/provenance.json) separately recorded nine eth0 controls, passive lo and the router ID. This checks explicit priority zero, two-second retransmission, instance 7 and a configured OSPF MTU of 1400. The projection did not verify area membership in FRR. The trial had no external neighbor and did not exercise route recovery, forwarding or reboot.

## Offline permutation checks

The [link control tests](../tests/opennv/test_ospfv3_controls.py) generate 127 nonempty subsets of seven controls for each of IOS, autonomous XE, NX-OS, XR, EOS and VyOS. The managed XE profile has five controls and 31 nonempty subsets. All 793 combinations check explicit fields, omitted settings, reversed input order, CRLF and typed round trips. The EOS checks also exercise the alternate spelling where applicable. This count measures combinations in the supported subset. It gives no additional device evidence.

## Autonomous IOS XE 17.18.5

A [fixed dual-process candidate](../lab/c8000v/ospfv3.cfg) puts the classic interface on GigabitEthernet1 and the process-scoped interface on GigabitEthernet2. The [first trial](../fixtures/captures/iosxe/c8000v-ospfv3/trial-1.json) completed all 31 console steps. The post-configuration check returned an incomplete target block. This result does not identify a particular missing command or establish whether the image rewrote or omitted any setting. See the [lab procedure](../lab/c8000v/README.md#ospfv3-link-controls) for the evidence requirements.

The [second trial](../fixtures/captures/iosxe/c8000v-ospfv3/trial-2.json) on the same disk and candidate matched all 27 lines on its first complete query. [Scoped readback](../fixtures/captures/iosxe/c8000v-ospfv3/readback.txt) confirms both process IDs, their respective interfaces, addresses, area 0, explicit priority zero, network types, timers, delays and costs. Native ordering and IPv6 letter case differed from the input. The earlier incomplete result remains unexplained. This trial measured configuration only.

## Nexus OSPFv3 transport protection

The [Nexus 9000 10.6 procedure](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html)
enables `feature ospfv3` and `feature imp` and attaches an IPv6 OSPFv3
instance to the routed Ethernet interface. Cisco documents support for
key-chain references from 10.4(1)F. The [10.7 Lite feature table](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)
excludes IPsec on both virtual models. Keep that limitation scoped to
the selected images. This Ethernet use protects the local OSPFv3 exchange.
Site-to-site IKE, remote access VPNs and general traffic protection
remain unqualified.

The [NX-OS examples](../fixtures/research/nxos.json) include a short
reference fragment and three routed Ethernet configurations. In the
backbone example the relevant lines are

```text
feature ospfv3
feature imp
interface ethernet 3/2
 no switchport
 ipv6 address 2001:db8:1::1/64
 ipv6 router ospfv3 1 area 0.0.0.0
 ospfv3 encryption ipsec spi 444 esp key-chain LAB-ENC-1 authentication key-chain LAB-AUTH-1
!
router ospfv3 1
 router-id 192.0.2.1
```

Rosetta retains the two feature activations, interface assignment,
area, process, SPI and both chain names. A fragment can parse while
[dependency checks](../tests/opennv/test_nxos_ospfv3_esp.py) identify
missing gates, attachment or process. Even with those dependencies
present, device review flags the external key chains and platform.
Verify matching SPI and algorithms, key availability and lifetime,
license and release, and protected adjacency with an authorized peer.
The examples contain no key material. A configuration round trip
cannot verify adjacency, packet protection or key rotation.
