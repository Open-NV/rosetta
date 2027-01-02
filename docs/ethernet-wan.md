# Ethernet handoffs and extranet routing

Rosetta targets Ethernet for both LAN and WAN connections. A carrier handoff may be untagged, tagged, stacked or aggregated. Ethernet can carry an IP service, VPN, tunnel or a controller-managed transport. Keep the physical handoff separate from the overlay, service VRF and policy. For aggregation, use the supported static or LACP forms. Management consoles are separate from data links.

The typed parser rejects recognized non-Ethernet data interfaces and unmodeled negotiation or encapsulation commands. The raw inspector can preserve an unfamiliar configuration for review. Imported IANA definitions, original NTC files and pinned vendor extracts retain the source vocabulary. A term in those files says nothing about platform support. [Scope regression tests](../tests/opennv/test_ethernet_wan.py) check the active inventory and fixture collections.

[Comparing Ethernet MTUs](ethernet-mtu.md) explains why Cisco IOS XR and Arista EOS can show different numbers for the same packet size. It also shows which SONiC settings can disagree even when the switch accepts them.

The [Arista Ethernet tests](eos-ethernet-limits.md) compare the configured and effective IP MTU, including packet delivery and rollback. They also cover link delays and minimum upstream counts.

## Handoff cases

The [matrix](../inventory/matrix.csv) lists each example under **Ethernet WAN** with its evidence and lab requirements. A successful typed roundtrip means the modeled settings survive parsing and rendering. Check service readiness separately.

| Profile | Examples and constraints |
| --- | --- |
| [IOS](../fixtures/research/ios.json) | Routed VLAN 110 and an independent RIPv2 partner handoff. Match the carrier VLAN and parent MTU. |
| [Autonomous IOS XE](../fixtures/research/iosxe.json) | Routed outer 101 / inner 2001 tag pair. The separate service instance, rewrite and policer example is available for inspection. Validate EFP and policing support on the target hardware. |
| [Managed IOS XE](../fixtures/research/iosxe_sdwan.json) | Ethernet tunnel interface, IPsec and transport color. Configure the actual VPN 0 underlay separately. Confirm the Manager preview, controller reachability and tunnel state. |
| [NX-OS](../fixtures/research/nxos.json) | Routed /31 and a tagged /31. Check port mode, SKU and subinterface limits. |
| [IOS XR](../fixtures/research/iosxr.json) | Routed dual stack /31 and /127. The [Ethernet pseudowire example](xr-ethernet-services.md) passes typed replay. Traffic testing needs a compatible peer and MPLS core. |
| [EOS](../fixtures/captures/eos/wan/) | cEOS retained a routed /31, a second dual-stack link on VLAN 410, partner VRF routing and a scoped RIP instance. |
| [SONiC](../fixtures/captures/sonic/campaigns/sonic-wan-6/) | Six CONFIG_DB comparisons covered routed and tagged addresses, admin state and partner VRFs. A long-name subinterface takes its tag from the suffix. Address rows remain separate from base attributes. |
| [VyOS](../fixtures/research/vyos.json) | [Eleven committed commands](../fixtures/captures/vyos/wan/) matched on Ethernet and VLAN 410, including independent IPv4 RIP and RIPng timers. Use the actual interface names and confirm that the parent allows the additional tag overhead. |

For broadband Ethernet access, the IOS and autonomous XE cases use DHCP initiation of an IP subscriber session. XR uses a dual-stack IPoE template. The [VyOS IPoE example](vyos-ipoe.md) binds a local MAC identity to a shared Ethernet port and keeps its fixed address outside the dynamic range. These examples assume a matching subscriber policy, AAA and reachable DHCP services. See the [IOS XE subscriber guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_isg-acess-ip-sess-0.html) and [XR subscriber examples](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/bng/configuration/guide/b-bng-cg-asr9000-26xx.pdf#page=570).

## Partner route exchange

[Check whether a learned route goes back to the same partner](rip.md#will-a-router-send-a-learned-route-back-to-its-partner). A missing route, an unreachable route and a usable route have different consequences for loop prevention.

On cEOSarm-lab 4.35.8M, [two global RIPv2 filter trials](../lab/eos/rip/README.md#reversing-the-global-permits)
selected opposite routes in both directions and withdrew them correctly. The same
build did not enforce the expected Ethernet1 overrides. Do not approve a partner
handoff from route-map readback alone.

The [RIP model](rip.md) retains the process, interface, VRF, address family, passive settings and supported filter bindings. The paired synthetic extranet cases use documentation addresses. Each side names the shared Ethernet network and a separate connected local network. Both use version 2, disable automatic summarization, set interfaces passive by default and activate updates on the partner link.

| Case | Partner link | Exact inbound prefix | Exact outbound prefix |
| --- | --- | --- | --- |
| `ios-rip-ethernet-extranet` | 192.0.2.1/30 | 203.0.113.0/24 | 198.51.100.0/24 |
| `iosxe-rip-ethernet-extranet` | 192.0.2.2/30 | 198.51.100.0/24 | 203.0.113.0/24 |

The local /24s must already exist on other connected interfaces. Tests check both directions, missing prefix lists, passive exceptions and drift. Treat the examples as offline fragments. Before connecting companies, agree on the exact exchange policy, isolate the routing domain, configure authentication and ingress controls, and verify both accepted and denied routes. Passive settings alone do not provide inbound filtering. Exercise withdrawal, recovery and monitoring at both ends.

On [autonomous C8000V 17.18.5](../fixtures/captures/iosxe/c8000v-trial-7/), the guest retained the exact inbound and outbound prefix lists and their bindings on GigabitEthernet1. The [readback](../fixtures/captures/iosxe/c8000v-trial-7/running-readback.cfg) also confirms the connected /24, passive default, partner exception and explicit RIPv2 settings. Both Ethernet ports were isolated. Administrative state and actual accepted or rejected routes remain open.

The [isolated EOS RIPv2 test](../fixtures/captures/eos/rip/) verified learning, advertisement and withdrawal on an untagged Ethernet link in the default VRF. It used a synthetic peer and different addresses from these Cisco examples. In the [subsequent policy trials](../lab/eos/rip/README.md#observed-filter-behavior-on-ceosarm-lab-4358m) the guest retained Ethernet1 filters but learned or advertised an unapproved route in each interface-scoped setup. Keep these variants out of a partner deployment until the discrepancy is resolved on the target release.

## Checking an extranet agreement

The [agreement](../fixtures/devices/extranet/agreement.json) records each side’s platform, physical port, handoff address and permitted exports. Write these from the partner agreement independently of both configurations. The [IOS](../fixtures/devices/extranet/ios.cfg) and [autonomous XE](../fixtures/devices/extranet/iosxe.cfg) cases add the local connected networks to the fragments above. The XE input adds an explicit inbound guard to the [original isolated C8000V candidate](../lab/c8000v/rip.cfg). The historical candidate and its capture are unchanged. Both fail the current guard requirement.

Run the offline comparison from the repository root.

```sh
rosetta check-extranet fixtures/devices/extranet/agreement.json \
  fixtures/devices/extranet/ios.cfg fixtures/devices/extranet/iosxe.cfg
```

The command compares two isolated IPv4 configurations on an untagged or single-tagged Ethernet handoff. Both sides use the default routing table unless the agreement names a local EOS VRF. The [peer matrix](../tests/opennv/test_extranet_peer_matrix.py) exercises all 49 ordered combinations of IOS, autonomous IOS XE, IOS XR, NX-OS, EOS, VyOS and SONiC with a separate FRR file on both untagged and VLAN 217 links. Each combination covers /30 and /31 addressing, including a duplicate endpoint and an off-link address. These are offline checks. Each Cisco side needs one explicitly enabled /30 or /31 handoff and one enabled Ethernet interface per declared connected export. VyOS uses one IPv4 address per routed port. A tagged handoff needs an addressless physical parent and a matching `ethN.VID` VIF. Absence of `disable` means the configured default. Operational state remains untested. The paired sides must use the same transit subnet with distinct valid addresses. The checker requires disjoint declared export and transit networks, RIPv2 transmission and reception on the handoff (explicit on profiles supporting version selection), and policy that permits exactly the agreed routes.

For IOS and autonomous XE, classic `router rip` network selectors must cover the declared exports and transit network, `no auto-summary` is required, and `passive-interface default` must have exactly one handoff exception. For VyOS, network entries must exactly match all configured connected IPv4 networks and the transit network. Non-handoff interfaces must be passive; the handoff must have explicit per-interface filter bindings. Each VyOS handoff prefix list must contain the exact agreed permits followed by a final `0.0.0.0/0 le 32` deny. The explicit deny is required by this comparison, even though prefix-list default behavior is also deny. VyOS must set all three timers explicitly within the documented range of 5 to 2147483647 seconds.

### NX-OS partner policies

The [Nexus example](examples/extranet-nxos/) uses a named IPv4 unicast instance with `feature rip`, routed Ethernet ports and explicit `no shutdown`. The active handoff needs separate inbound and outbound prefix lists containing exactly the two partners’ agreed permit sets. Each local export must be connected on a passive RIP port with an explicit deny-all inbound list. The comparison rejects route maps, additional processes and extra policy. The general device check still requires filter review.

```sh
rosetta check-extranet docs/examples/extranet-nxos/agreement.json \
  docs/examples/extranet-nxos/left.cfg docs/examples/extranet-nxos/right.cfg
```

[NX-OS 10.7 RIP](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html) excludes RIPv1. Check the exact release and platform. For example, Cisco lists support on N9324C-SE1U starting with 10.6(2)F. There is no version command in this example. The offline check assumes the default 30-second update and 180-second timeout. No Nexus guest has exchanged routes with this configuration.

The [tagged Nexus agreement](examples/extranet-nxos/agreement-tagged.json)
uses local units 911 and 912. Both select VLAN 217. In this
[NX-OS 10.7(x) physical subinterface profile](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html),
units range from 1 through 4094 and tags from 2 through 4093. Require
`no switchport` and `no shutdown` on the addressless parent. Keep the IP
address and active RIP policy on the enabled subinterface. Verify RIP on the
specific subinterface, release and SKU before using this combination.

```sh
rosetta check-extranet docs/examples/extranet-nxos/agreement-tagged.json \
  docs/examples/extranet-nxos/left-tagged.cfg docs/examples/extranet-nxos/right-tagged.cfg
```

### EOS host advertisements

The [IOS and EOS cases](examples/extranet-eos/) exchange a connected IOS LAN
and a single EOS loopback host route. The EOS side has only one external
Ethernet link. Every EOS export must be a connected, enabled /32 loopback.
The profile excludes additional LANs because the cEOS trial rejected RIP
`passive-interface default`. The [Arista guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip)
documents the default multicast RIPv2 behavior. Set IP routing, the process
state, both network selectors and all three timers explicitly. As for VyOS,
the checker compares update and expiry values across peers. Deletion is local.

Require two separate global route maps, each with one permit clause matching
a distinct prefix list that admits exactly the partner agreement. An undefined
map, a broader prefix range or an interface override fails the check. Global-only
policy matched a [separate live experiment](../lab/eos/rip/README.md#observed-filter-behavior-on-ceosarm-lab-4358m).
Interface-specific filters returned unexpected routes in that experiment.
The checker accepts only process-wide filters in this EOS profile. Run these examples offline. Confirm the actual VLAN, effective filters,
learning, advertisement, default deny and withdrawal in a peer lab.

```sh
rosetta check-extranet docs/examples/extranet-eos/agreement.json \
  docs/examples/extranet-eos/ios.cfg docs/examples/extranet-eos/eos.cfg
rosetta check-extranet docs/examples/extranet-eos/agreement-tagged.json \
  docs/examples/extranet-eos/ios-tagged.cfg docs/examples/extranet-eos/eos-tagged.cfg
```

### Named routing tables on EOS

Set `"vrf": "PARTNER"` on the EOS side of the [agreement](examples/extranet-eos/agreement-tagged-vrf.json) to keep that partner's routes in their own table. The name is local. The other company can use its default table or a different EOS VRF. On the EOS side, the VRF declaration, IPv4 routing, handoff, loopback exports and RIP process must agree. The physical parent of a tagged link stays unnumbered and outside the VRF.

```sh
rosetta check-extranet docs/examples/extranet-eos/agreement-tagged-vrf.json \
  docs/examples/extranet-eos/ios-tagged.cfg docs/examples/extranet-eos/eos-tagged-vrf.cfg
rosetta check-device eos docs/examples/extranet-eos/eos-tagged-vrf.cfg
```

The first command checks the agreement and passes. The second flags the need to verify routing and filter behavior. In [the tagged cEOS tests](../fixtures/captures/eos/rip-tagged/), the first named-table runs stopped before route exchange. With the lab permissions corrected, the switch learned and withdrew a permitted route in PARTNER. That test used two participating links and process-wide filters. Check the loopback exports in this agreement separately. Verify each port’s forwarding state, connected prefixes, default table and accepted and excluded routes with a peer.

Use [the EOS routing table check](eos-vrf.md) to compare the intended port assignments with saved membership and connected routes. A working ping can conceal a port that stayed in the default table.

### SONiC with a separate FRR file

Use this check when the SONiC ports are in [CONFIG_DB](examples/extranet-sonic/config_db.json) and a separate [FRR file](examples/extranet-sonic/frr.conf) controls RIPv2. These examples compare the SONiC side with IOS. Review the [untagged agreement](examples/extranet-sonic/agreement.json) and [VLAN 217 agreement](examples/extranet-sonic/agreement-tagged.json) first.

```sh
partner=docs/examples/extranet-sonic
rosetta check-extranet "$partner/agreement.json" \
  fixtures/devices/extranet/ios.cfg "$partner/config_db.json" \
  --right-frr "$partner/frr.conf"

rosetta check-extranet "$partner/agreement-tagged.json" \
  fixtures/devices/extranet/tagged/ios.cfg "$partner/config_db-tagged.json" \
  --right-frr "$partner/frr-tagged.conf"
```

If the [routing mode](frr-rip.md#identify-who-creates-the-routing-file) is present, this separate-file check accepts `split` and `split-unified`. It flags `separated` and `unified` because the switch generates those files from CONFIG_DB. If the mode is missing, the check compares only the supplied settings. [Check the active services and settings separately](frr-rip.md#check-rip-after-a-restart).

Use `--left-frr` for SONiC on the left. Supply both options when both sides are SONiC. Each FRR file must describe the same ports as its CONFIG_DB file. The checker rejects additional protocols, VRFs, unlisted selectors and more-specific routes outside the exact partner agreement. Use [the FRR converter](frr-rip.md) to work with a separate dual-stack file.

- On the handoff, configure version 2, explicit timers, and different inbound and outbound prefix lists. Permit exactly the agreed prefixes. An explicit final deny-all is optional.
- Enable the Ethernet ports explicitly. For a tagged handoff, use an addressless parent and a numbered `VLAN_SUB_INTERFACE` whose suffix matches the VLAN. Use the subinterface name in the FRR file.
- Make each local LAN passive and apply a separate deny-all import list. [A passive interface can still learn routes](../lab/sonic/rip/guard/README.md).

The examples follow the interface behavior measured in FRR 10.7.1 in SONiC VS. [FRR’s RIP guide](https://docs.frrouting.org/en/latest/ripd.html) describes passive interfaces as the default. Check that the partner port actually sends updates in your build. The offline comparison cannot verify running processes, default behavior, which file owns routing configuration, or persistence. We started both RIP processes directly in the virtual lab. The two-file examples and tagged links still need testing through a switch’s normal startup procedure.

### Keep a connected network private

The [EOS and SONiC example](examples/extranet-eos-sonic/agreement.json) has two connected networks on each side. Each company agrees to advertise just one. The optional `local_only` list names the other connected networks. Rosetta checks both import and export filters against the smaller `export` list. An exact match to the wrong network, a broader permit or a missing local network fails the check.

```sh
pair=docs/examples/extranet-eos-sonic
rosetta check-extranet "$pair/agreement.json" "$pair/eos.cfg" "$pair/config_db.json" \
  --right-frr "$pair/frr.conf"
```

An EOS entry in `local_only` must be a connected loopback host route. Keep it in the RIP network list so the outbound policy is responsible for excluding it. A SONiC entry must be a connected IPv4 subnet on a local Ethernet port. Two subnets can share that passive port. The handoff still requires one address. All prefixes must be distinct and non-overlapping across both sides and the handoff.

Compare the [two-guest trial](../lab/extranet/README.md) with the offline result. A ping can succeed in spite of mismatched timers or a missing receive filter.

### Peer timers

The checker compares both directions. Each receiving router needs a route timeout of at least three of its partner's periodic update intervals. A five-second timeout can expire before a neighbor sends its next 30-second update. Rosetta flags the receiving side and reports any unequal update or timeout values for review. Two identical but unsafe configurations also fail. This is an offline agreement check. It cannot establish convergence, timer jitter or tolerance to packet loss.

This profile accepts Cisco fragments only with default timers. It uses 30 seconds for updates and 180 seconds for invalidation per the [IOS reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_rip/command/reference/irr_book/irr_rip.html), [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-3/configuration_guide/rtng/b_173_rtng_9300_cg/configuring_rip.html) and [IOS XR reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.pdf#page=15). The three-interval minimum and matching policy follow Cisco's guidance. VyOS garbage collection starts after invalidation and is checked separately for range. Confirm the effective values on the actual devices. The [isolated VyOS lab](../lab/vyos/rip_guard/) used a 10-second update interval against a synthetic peer. Both paired Cisco and VyOS examples use 30 seconds.

### Passive LANs and handoff examples

On IOS, autonomous XE, SONiC with separate FRR and VyOS, every local routed port outside the handoff requires an inbound prefix list containing exactly one rule, `deny 0.0.0.0/0 le 32`. The name is local and can be shared by several ports. The examples use `RIP-LOCAL-BLOCK`. A tagged handoff's addressless parent is exempt. This check supplements passive mode because passive RIP can still process incoming updates. See [Cisco inbound filters](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html), [VyOS RIP](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) and [FRR passive mode](https://docs.frrouting.org/en/latest/ripd.html). The [six-port VyOS trial](../lab/vyos/rip_guard/) checked the guard on two passive LANs and preserved the partner exchange. The additional IOS and XE bindings have offline coverage. Verify route suppression from each local network separately.

The checked-in [autonomous XE and VyOS pair](examples/extranet-vyos/) is a synthetic example for the following offline check.

```sh
rosetta check-extranet docs/examples/extranet-vyos/agreement.json \
  docs/examples/extranet-vyos/iosxe.cfg docs/examples/extranet-vyos/vyos.set
```

VyOS's [RIP guide](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) documents interface selection, passive interfaces, interface prefix-list filters, and timer bounds. Its [prefix-list guide](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) documents rule actions and prefix-length matching. The [Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) documents the interface `disable` setting; this checker treats its absence as the configured default and reports no claim about operational state. The VyOS handoff uses a direct `ethN` interface or a matching `ethN.VID` VLAN subinterface. The checker cannot infer admin state from the host, guest or interface carrier.

For the [single-tag agreement](../fixtures/devices/extranet/tagged/agreement.json), both partners specify VLAN 217. The [IOS endpoint](../fixtures/devices/extranet/tagged/ios.cfg) uses subinterface 17 and the [XE endpoint](../fixtures/devices/extranet/tagged/iosxe.cfg) uses 909. Those numbers are local. The two explicit `encapsulation dot1Q` commands determine the wire tag. Both must match the agreement, even if both routers change together.

```sh
rosetta check-extranet fixtures/devices/extranet/tagged/agreement.json \
  fixtures/devices/extranet/tagged/ios.cfg fixtures/devices/extranet/tagged/iosxe.cfg
```

For a tagged service, set `interface` to the full subinterface name and `vlan` to an integer from 1 to 4094 at each end. Cisco accepts local units 1–65535 in this comparison. The Cisco parent must be explicitly enabled and have no address or other service in the fragment. Bind the address, RIP versions, filters and passive exception to the subinterface. For an untagged service omit `vlan` on both sides and use the physical port. The [IOS guide](https://www.cisco.com/en/US/docs/ios-xml/ios/lanswitch/configuration/15-0sy/lsw-conf-rout-vlan.html) and [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-conf-rout-vlan.html) describe the encapsulation. Check port capabilities and reserved values for the chosen product. These paired tagged examples have offline coverage only.

In the [tagged XE and VyOS example](examples/extranet-vyos-tagged/), Cisco uses local unit 909 with VLAN 217 on the wire. VyOS must use `eth0.217` and the matching `vif 217` address path. The [live VyOS filter test](../lab/vyos/rip/README.md) used an untagged synthetic peer.

```sh
rosetta check-extranet docs/examples/extranet-vyos-tagged/agreement.json \
  docs/examples/extranet-vyos-tagged/iosxe.cfg docs/examples/extranet-vyos-tagged/vyos.set
```

Each side needs separate inbound and outbound prefix lists or, on XR, named prefix sets and policies. Only exact permits are accepted. Each inbound set must equal the other company’s agreed exports. Each outbound set must equal its own agreed exports. A simultaneous change to both routers still fails if it differs from the agreement. The [regressions](../tests/opennv/test_extranet.py) include shared major networks, a /31, extra permits, denied routes, overlapping allocations and missing references.

Exit code 0 means the selected configuration and agreement checks passed. Code 1 reports issue codes and code 2 indicates invocation or input errors. The report omits addresses, configuration and file paths. More complex policies, authentication, tag translation, stacked tags, redistribution, unrelated configuration and implicit interface defaults require separate review. A successful comparison provides no evidence of authentication, live exchange, suppression of unwanted routes, session recovery or packet forwarding. Verify those separately with the partner in an isolated lab.

### IOS XR partner policies

The [IOS and XR examples](examples/extranet-xr/) use separate import and export policies on the XR handoff. On VLAN 217, the IOS unit is 17 and the XR unit is 200. Run both comparisons from the repository root.

```sh
rosetta check-extranet docs/examples/extranet-xr/agreement.json \
  fixtures/devices/extranet/ios.cfg docs/examples/extranet-xr/iosxr.cfg
rosetta check-extranet docs/examples/extranet-xr/agreement-tagged.json \
  fixtures/devices/extranet/tagged/ios.cfg docs/examples/extranet-xr/iosxr-tagged.cfg
```

XR enables RIP by attaching interfaces to the process. Both directions on the handoff must explicitly use version 2. Each policy must pass exactly the agreed prefixes from a named set and drop everything else. The checker rejects prefix length ranges, extra actions, unrelated policies and process-wide filters. Each local export port must be passive and bind an unconditional drop policy in both directions. The unnumbered parent of a tagged handoff stays outside RIP.

The [XR command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html) explains why a passive interface still needs import controls. The [paired tests](../tests/opennv/test_extranet_xr.py) evaluate those controls against the stated agreement. The standalone device checker still reports policy review requirements. These candidate fragments exclude `commit`. Live route selection, withdrawal and isolation remain unverified on XR.

## Physical validation

For each target release and line card, verify link negotiation, optics, FEC, MTU at the actual encapsulation depth and tagged ingress/egress with traffic. Test bundle member failure, per-service isolation, policer and queue behavior under load. Where MACsec is required, verify hardware cipher support, MKA sessions, encrypted counters, rekey, replay policy and fail-closed behavior with a compatible peer. The [hardware catalog](../inventory/hardware.md) records assumptions and required checks. The [VyOS software MACsec test](../lab/vyos/macsec/) covers a separate software implementation.

### Tagged VyOS trial

The [VLAN 217 trial](../lab/vyos/rip_tagged/) verified the VyOS handoff with a synthetic peer, including RIPv2 learning, filtering, export and withdrawal. The Cisco end of the separate agreement remains an offline example.

## Catalyst Ethernet ranges

For classic IOS and autonomous IOS XE, a range applies the selected commands to
each physical port. Rosetta retains the original spelling in `inspect` and
expands a supported range during typed parsing. Rendering writes individual
interface blocks. This makes a missing member or a change to just one member
visible in `check_device`.

```text
interface range TenGigabitEthernet1/1/1 - 2 , TenGigabitEthernet2/1/1 - 2
 channel-group 24 mode active
interface Port-channel24
 switchport mode trunk
 switchport trunk native vlan 110
 switchport trunk allowed vlan 110,120-122
```

The [Catalyst 2960 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_4_e/command/reference/cr_2960.pdf#page=155)
and [Catalyst 9300 interface guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/int_hw/b_1710_int_and_hw_9300_cg/configuring_interface_characteristics.html)
describe range selection and spacing. Use the full port type for each of up
to five selections and leave spaces around separators. The compact forms in
`ios-lacp-port-channel` and `iosxe-etherchannel-lacp` are retained as
negative tests. Do not use those spellings as deployment examples.

The parser supports descriptions, shutdown state, selected switchport and VLAN
commands, channel-group membership and selected [LACP member controls](lacp.md).
IOS and autonomous XE ranges can carry `lacp rate` and port priority.
EOS members use `lacp timer` and port priority. Aggregate minimums belong
on the port-channel. The parser rejects macros, overlapping blocks,
nested contexts and address assignment. To bound offline expansion the parser
limits a selection to 512 ports per range command and 65,536 generated
statements across the input. These are parser safeguards. Check actual
port numbering, membership limits, speed and peer compatibility on the device.
