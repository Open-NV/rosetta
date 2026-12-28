# RIP and RIPng configuration

The typed RIP projection keeps each process' protocol family, native grammar, and VRF scope. It translates only within the source platform profile. Its first supported controls are process version, network selection, auto-summary, passive interfaces, interface enablement/version, and a small set of platform-specific controls documented below. Authentication and key material are intentionally outside this model.

## Platform boundaries

| Profile | Supported scope | Source |
| --- | --- | --- |
| IOS | Classic IPv4 RIP and [RIPng interface and process forms](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/configuration/15-sy/irr-15-sy-book/ip6-rip.pdf#page=9) | [IOS 15S RIP configuration](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/configuration/15-s/irr-15-s-book/irr-cfg-info-prot.pdf#page=20) |
| IOS XE | Classic IPv4 RIP and RIPng. IPv6 forwarding and interface addressing are prerequisites for RIPng | [IOS XE 17 RIPng guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_ip6-rip-xe.html) |
| IOS XE Catalyst SD-WAN | Selected cEdge IPv4 RIP commands. Service VPNs are 1–511 and 513–65530 for scoped RIP. Verify release qualification and template ownership. | [Qualified RIP command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html) |
| NX-OS | Named RIP instance and IPv4/IPv6 unicast AF. RIP is disabled by default. RIPv1 is not supported. RIPng support starts on Nexus 9300/9500 in 10.2(3)F. | [NX-OS 10.7 RIP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html), [platform release table](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-103x/m-supported-platforms-unicast-routing.pdf#page=6) |
| IOS XR | RIP v2 only, with per-interface send/receive versions. XR candidate syntax does not include `commit`. | [IOS XR 8000 RIP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/configuration-guide/routing-config-cisco8000/implementing-rip/configure-rip.html) |
| EOS | Global and named VRF IPv4 RIP processes, prefix selection, process shutdown state, timers and explicit enablement. Check image/platform support. | [EOS RIP user manual](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip) |
| VyOS | RIP network/interface paths and timer settings. Prefixes are checked strictly. The renderer does not normalize host bits. | [VyOS RIP manual](https://docs.vyos.io/en/1.6/configuration/protocols/rip.html) |

RIP is a distance-vector routing protocol with a 15-hop limit. A syntactically valid configuration still requires an intentional routing domain, interface addressing, compatible neighbors, route filtering, and policy review before deployment. For IOS XR, a RIP process can be configured before interface addressing, but routing does not occur until an IP address is configured.

The [Ethernet WAN trial](../fixtures/captures/eos/wan/) confirmed RIP on a /31 in the PARTNER VRF. The tagged subinterface also has an IPv6 /127. No RIP route exchange was attempted.

The [separate global RIPv2 exchange](../fixtures/captures/eos/rip/) confirmed selection of a partner /24 via Ethernet1, receipt of a local /32 at the peer and removal of the learned route after a metric-16 withdrawal.

EOS disables RIP by default. The [services run](../fixtures/captures/eos/services/) confirmed `no shutdown`, network and timers. The same guest rejected `passive-interface default` in RIP mode. Rosetta preserves this negative example and rejects that form for EOS. The [compatibility run](../fixtures/captures/eos/compat/) confirmed that a host address with /24 is stored as its network prefix.

The [VyOS lab](../fixtures/captures/vyos/multicast/) confirmed IPv4 RIP network, both version settings and two timers in the committed configuration. No routing exchange was attempted.

## Model and parser behavior

`Projection(profile).consume(statement)` handles protocol-owned statements after native inspection. Interface headers stay in the main parser. This projection consumes only supported RIP children. `data()` returns `None` when no RIP statements were found. The device subtree is profile-bound and uses `rip-process`, `rip-network`, `rip-passive-interface`, and `rip-interface` lists. Rendering validates the profile again, preserves IPv4/IPv6 and VRF boundaries, emits a final newline, and rejects unsupported controls rather than silently dropping them.

EOS process state uses the optional `enabled` leaf, and the `update-interval`, `expiration-time`, and `deletion-time` leaves must be supplied together. Values outside the documented range and malformed or partial timer commands are rejected.

RIPv1/RIPv2 version controls apply only to IPv4 RIP. RIPng is an IPv6 process and has no `version 2` knob. IOS/XE network statements use classful IPv4 network addresses. EOS/VyOS network prefixes must be canonical prefixes. NX-OS process configuration requires a named instance and AF. XR interface send/receive values stay nested under the RIP process interface.

## IOS and standalone IOS XE RIPv2 interface prefix filters

Classic IOS and standalone IOS XE RIPv2 can attach a named IPv4 prefix list to one interface's incoming or outgoing updates from `router rip` mode:

```text
router rip
 distribute-list prefix LAB-IN in GigabitEthernet0/0/0
 distribute-list prefix LAB-OUT out GigabitEthernet0/0/1
```

The typed representation stores these as `distribute-list-in` and `distribute-list-out` on the corresponding `rip-interface`. The prefix-list definition is a separate object; `check_references` reports an unresolved reference unless the candidate also contains that IPv4 prefix list. Each interface can carry at most one name per direction. This support is restricted to classic IOS/standalone IOS XE IPv4 RIP and does not claim support in IOS XE SD-WAN, IOS XR, NX-OS, EOS, or VyOS.

Cisco documents the `distribute-list prefix` syntax and interface argument in the [IOS IP Routing Protocol-Independent Command Reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html). The [IOS XE 17.x routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=168) documents routing update filtering in router configuration mode. Confirm the exact feature set and command behavior on the target release.

## Community SONiC

RIP support remains unresolved for the selected distribution. No RIP process mapping appeared in the [reviewed FRR configuration handlers](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py) or [indexed SONiC YANG snapshot](../inventory/schema/sonic.json). Those are different source revisions. The index has unresolved imports. Verify actual daemon packaging, enablement, configuration ownership, persistence and route exchange on the selected build before adding a CONFIG_DB mapping.
