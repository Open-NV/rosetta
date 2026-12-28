# Ethernet handoffs and extranet routing

Rosetta targets Ethernet for both LAN and WAN connections. A carrier handoff may be untagged, tagged, stacked or aggregated. Ethernet can carry an IP service, VPN, tunnel or a controller-managed transport. Keep the physical handoff separate from the overlay, service VRF and policy. For aggregation, use the supported static or LACP forms. Management consoles are separate from data links.

The typed parser rejects recognized non-Ethernet data interfaces and unmodeled negotiation or encapsulation commands. The raw inspector can preserve an unfamiliar configuration for review. Imported IANA definitions, original NTC files and pinned vendor extracts retain the source vocabulary. A term in those files says nothing about platform support. [Scope regression tests](../tests/opennv/test_ethernet_wan.py) check the active inventory and fixture collections.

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

For broadband Ethernet access, the IOS and autonomous XE cases use DHCP initiation of an IP subscriber session. XR uses a dual-stack IPoE template. These examples assume a matching subscriber policy, AAA and reachable DHCP services. See the [IOS XE subscriber guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_isg-acess-ip-sess-0.html) and [XR subscriber examples](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/bng/configuration/guide/b-bng-cg-asr9000-26xx.pdf#page=570).

## Partner route exchange

The [RIP model](rip.md) retains the process, interface, VRF, address family, passive settings and supported filter bindings. The paired synthetic extranet cases use documentation addresses. Each side names the shared Ethernet network and a separate connected local network. Both use version 2, disable automatic summarization, set interfaces passive by default and activate updates on the partner link.

| Case | Partner link | Exact inbound prefix | Exact outbound prefix |
| --- | --- | --- | --- |
| `ios-rip-ethernet-extranet` | 192.0.2.1/30 | 203.0.113.0/24 | 198.51.100.0/24 |
| `iosxe-rip-ethernet-extranet` | 192.0.2.2/30 | 198.51.100.0/24 | 203.0.113.0/24 |

The local /24s must already exist on other connected interfaces. Tests check both directions, missing prefix lists, passive exceptions and drift. Treat the examples as offline fragments. Before connecting companies, agree on the exact exchange policy, isolate the routing domain, configure authentication and ingress controls, and verify both accepted and denied routes. Passive settings alone do not provide inbound filtering. Exercise withdrawal, recovery and monitoring at both ends.

On [autonomous C8000V 17.18.5](../fixtures/captures/iosxe/c8000v-trial-7/), the guest retained the exact inbound and outbound prefix lists and their bindings on GigabitEthernet1. The [readback](../fixtures/captures/iosxe/c8000v-trial-7/running-readback.cfg) also confirms the connected /24, passive default, partner exception and explicit RIPv2 settings. Both Ethernet ports were isolated. Administrative state and actual accepted or rejected routes remain open.

The [isolated EOS RIPv2 test](../fixtures/captures/eos/rip/) verified learning, advertisement and withdrawal on an untagged Ethernet link in the default VRF. It used a synthetic peer and different addresses from these Cisco examples.

## Checking an extranet agreement

The [agreement](../fixtures/devices/extranet/agreement.json) records each side’s platform, physical port, handoff address and permitted exports. Write these from the partner agreement independently of both configurations. The [IOS](../fixtures/devices/extranet/ios.cfg) and [autonomous XE](../fixtures/devices/extranet/iosxe.cfg) cases add the local connected networks to the fragments above. The XE input matches the [isolated C8000V candidate](../lab/c8000v/rip.cfg).

Run the offline comparison from the repository root.

```sh
rosetta check-extranet fixtures/devices/extranet/agreement.json \
  fixtures/devices/extranet/ios.cfg fixtures/devices/extranet/iosxe.cfg
```

The command accepts two isolated, default-VRF IPv4 fragments on an untagged or single-tagged Ethernet handoff in the classic IOS and autonomous IOS XE profiles. It also accepts an untagged or single-tagged Ethernet handoff between one Cisco profile and VyOS. Each Cisco side needs one explicitly enabled /30 or /31 handoff and one enabled Ethernet interface per declared connected export. VyOS uses one IPv4 address per routed port. A tagged handoff needs an addressless physical parent and a matching `ethN.VID` VIF. Absence of `disable` means the configured default. Operational state remains untested. The paired sides must use the same transit subnet with distinct valid addresses. The checker requires disjoint declared export and transit networks, explicit RIPv2 send and receive version 2 on the handoff, and policy that permits exactly the agreed routes.

For Cisco, classic `router rip` network selectors must cover the declared exports and transit network, `no auto-summary` is required, and `passive-interface default` must have exactly one handoff exception. For VyOS, network entries must exactly match all configured connected IPv4 networks and the transit network. Non-handoff interfaces must be passive; the handoff must have explicit per-interface filter bindings. Each VyOS prefix list must contain the exact agreed permits followed by a final `0.0.0.0/0 le 32` deny. The explicit deny is required by this comparison, even though prefix-list default behavior is also deny. Update, timeout, and garbage-collection timers, when configured in the candidate profile, must remain in the documented 5–2147483647 second range. These checks do not validate timer convergence behavior or device state.

The checked-in [autonomous XE and VyOS pair](examples/extranet-vyos/) is a synthetic example for the following offline check.

```sh
rosetta check-extranet docs/examples/extranet-vyos/agreement.json \
  docs/examples/extranet-vyos/iosxe.cfg docs/examples/extranet-vyos/vyos.set
```

VyOS's [RIP guide](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html) documents interface selection, passive interfaces, interface prefix-list filters, and timer bounds. Its [prefix-list guide](https://docs.vyos.io/en/rolling/configuration/policy/prefix-list.html) documents rule actions and prefix-length matching. The [Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) documents the interface `disable` setting; this checker treats its absence as the configured default and reports no claim about operational state. The VyOS profile is limited to direct untagged `ethN` interfaces and does not infer admin state from the host, guest, or interface carrier.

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

Each side needs separate named inbound and outbound prefix lists. Only exact permits are accepted. Each inbound set must equal the other company’s agreed exports. Each outbound set must equal its own agreed exports. A simultaneous change to both routers still fails if it differs from the agreement. The [regressions](../tests/opennv/test_extranet.py) include shared major networks, a /31, extra permits, denied routes, overlapping allocations and missing references.

Exit code 0 means the selected configuration and agreement checks passed. Code 1 reports issue codes and code 2 indicates invocation or input errors. The report omits addresses, configuration and file paths. More complex policies, authentication, tag translation, stacked tags, redistribution, unrelated configuration and implicit interface defaults require separate review. A successful comparison provides no evidence of authentication, live exchange, suppression of unwanted routes, session recovery or packet forwarding. Verify those separately with the partner in an isolated lab.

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
commands, and channel-group membership. It rejects macros, overlapping blocks,
nested contexts and address assignment. To bound offline expansion the parser
limits a selection to 512 ports per range command and 65,536 generated
statements across the input. These are parser safeguards. Check actual
port numbering, membership limits, speed and peer compatibility on the device.
