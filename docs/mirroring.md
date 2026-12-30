# SPAN and ERSPAN projection

This module models selected configuration forms for IOS, IOS XE, IOS XR, NX-OS, EOS and VyOS. It does not claim that a session can be programmed on every model or release. Hardware session counts, source and destination eligibility, ASIC resource limits, destination oversubscription, and observed traffic remain platform review items.

| Profile | Modeled forms | Important boundary |
| --- | --- | --- |
| IOS | Local SPAN with interface or VLAN sources and interface destination | The IOS 15.2(3)E reference is Catalyst 3750-X/3560-X. This scoped form bounds session IDs to 1–66. Port mirroring is documented as unsupported by IOSvL2. Source VLAN and interface types cannot be mixed in one session. |
| IOS XE (autonomous) | Local SPAN and ERSPAN source session with interface sources; SM-X local SPAN destination `replicate` or `dot1q` encapsulation | Generic local SPAN examples and ERSPAN remain separate from the SM-X module-specific form. Destination encapsulation is accepted only when the typed profile names `sm-x-16g4m2x` or `sm-x-40g8m2x`. The SM-X guide documents session IDs 1–66, up to 66 sessions per module, but only eight source sessions (local SPAN and RSPAN source combined), and intra-module local SPAN only. The model enforces the eight-source-session bound when that module context is explicit; operators must verify source and destination are on the same module. |
| IOS XR | Ethernet sources, named ERSPAN session with IPv4 or IPv6 GRE destination or local SPAN file buffer | The GRE destination requires a separate tunnel. Local buffer settings require a retention review. Hardware and release checks remain open. |
| NX-OS | Local interface/VLAN SPAN, supervisor destination, ERSPAN source with global origin | The NX-OS 10.7 Nexus 9000 session range is bounded to 1–48 in this subset. A monitor session is created shut by default. An explicit `shut` is preserved. ERSPAN source ID and destination are required, and an origin address must be present. Platform and release exceptions are extensive. |
| EOS | Named local sessions, optional source-side IPv4 ACL, CPU destination, and documented GRE mirror destination | CPU destination and GRE tunnel support are hardware-dependent. Named ACL definitions are handled by the existing ACL projection and are not included here. |
| VyOS | Ethernet per-interface ingress and egress mirror targets | Uses `mirror ingress` and `mirror egress` under an Ethernet interface as documented in rolling and 1.3 docs. Each source/direction pair has one target. Both directions on one source may share a target or use separate targets. This models local interface mirroring only, not ERSPAN. Verify interface/driver support and isolated monitor port on the installed release. |

Each Cisco or EOS session has at least one source and one destination. In the session list under `mirroring`, source rows carry an ordered, one-based sequence so the typed model can use a YANG list key without losing native order. The parser rejects incomplete or conflicting session definitions, repeated destination assignments, invalid source directions, and a physical interface assigned as both source and destination within the same session. Cisco local SPAN source interfaces and source VLANs cannot be mixed. Interface names and session IDs are validated conservatively. It does not enforce cross-session resource or interface conflicts because those rules vary by hardware.

VyOS uses a separate `port-mirror` list keyed by source interface and direction. It preserves each ingress and egress target independently, including the documented case where both directions share a target. It rejects duplicate direction rows, self-targets, malformed interface names, and configurations where a target is also a configured source. That last restriction is a conservative model conflict check.

For NX-OS, an omitted `shut` remains omitted. The NX-OS guide says new SPAN and ERSPAN sessions are created in the shut state by default. Rendering does not activate sessions. The IOS XE ERSPAN source sample likewise omits `no shutdown`. Rosetta leaves its administrative state unspecified.

An EOS source-side `ip access-group` is a reference to a separately modeled ACL. Definition existence and ACL syntax remain the responsibility of that parser. Arista's guide says filtered mirror sessions mirror packets matching permit statements and omit packets matching deny statements. ACL and source filter direction semantics can vary by hardware.

## Sources

- [Cisco IOS Catalyst 3750-X SPAN/RSPAN guide, IOS 15.2(3)E](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_3_e/consolidated_guide/b_1523e_consolidated_3750x_3560X_cg/configuring_span_and_rspan.html)
- [Cisco IOS XE 17 Catalyst 9000 SPAN guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/span.html)
- [Cisco IOS XE ERSPAN source command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=1312)
- [Cisco SM-X-16G4M2X / SM-X-40G8M2X EtherSwitch module guide: SPAN limits and syntax](https://www.cisco.com/c/en/us/td/docs/routers/access/interfaces/sm/software/configuration/guide/SMX16G4M2X-book.html)
- [Cisco NX-OS 10.7 switched port analyzer guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-switched-port-analyzer.html)
- [Cisco NX-OS 10.7 ERSPAN guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-erspan-10x.html)
- [Arista EOS 4.37 data transfer and port mirroring guide](https://www.arista.com/en/um-eos/eos-data-transfer)
- [Cisco Modeling Labs IOSvL2 capability notes](https://developer.cisco.com/docs/modeling-labs/2-9/iosvl2/)

Additional source-linked candidates cover VLAN source SPAN, multiple ordered sources, EOS Port-Channel source, EOS GRE egress source, and VyOS mirroring both directions to shared or split targets. These are documentation-based candidates, not device validation results.

### Autonomous IOS XE SM-X local SPAN destination encapsulation

The SM-X module guide applies to the Cisco ISR 4000 Series with SM-X-16G4M2X or SM-X-40G8M2X modules; it identifies IOS XE Gibraltar 16.12.1a as the module introduction/configuration baseline. It documents this local session form:

```text
monitor session 1 source interface gigabitethernet1/0/1 both
monitor session 1 destination interface gigabitethernet1/0/2 encapsulation replicate
```

For local SPAN, source and destination use the same session ID. Multiple `source interface` commands can add source ports to one session; these are still one source session for the module's limit. `encapsulation replicate` copies the source interface encapsulation at the destination. Cisco also documents `encapsulation dot1q`; when selected, the destination accepts source-interface incoming packets with IEEE 802.1Q encapsulation. With neither option, the documented default is native/untagged output. The module supports only intra-module local SPAN, not cross-module local SPAN. Session IDs are 1–66; a module supports 66 sessions overall, but only eight can be source sessions, including local SPAN and RSPAN source sessions. The parser enforces eight configured local source sessions only when the typed `platform` is explicitly `sm-x-16g4m2x` or `sm-x-40g8m2x`, and rejects ERSPAN under that module context because the SM-X guide documents local SPAN/RSPAN rather than ERSPAN. It cannot establish which physical module owns each port, so same-module source/destination placement still needs platform inventory review.

The [24 source and destination pairs](../fixtures/supplements/iosxe-smx-span.json) cover interface and VLAN sources with implicit, inbound, outbound or bidirectional mirroring. Every source appears with omitted encapsulation, explicit replication and explicit 802.1Q. Run one session at a time with the correct module profile. Check captured tags, source direction and traffic from an unrelated VLAN on physical ports.

Supply `mirror_platform="sm-x-16g4m2x"` or `mirror_platform="sm-x-40g8m2x"` to `parse` and `check_device` for one module. The option applies to all mirror sessions in the input. Split sources by module before evaluating a multi-module chassis. The model preserves the module for `translate`, which checks the rendered output under the same scope. Reapply the option when parsing a native file because the CLI lines carry no module identity.

```sh
rosetta parse iosxe span.cfg --mirror-platform sm-x-16g4m2x > span.json
rosetta translate iosxe span.json
rosetta check-device iosxe span.cfg --mirror-platform sm-x-16g4m2x --readback observed.cfg
```

The check can return a matching comparison and exit with a review required. Confirm that both interfaces belong to the same module and confirm actual tag handling on the wire.

The typed native example is autonomous IOS XE and carries its explicit module context as `{"profile":"iosxe","platform":"sm-x-16g4m2x"}` (or `sm-x-40g8m2x`). `encapsulation` is optional; if present, only the documented `replicate` and `dot1q` tokens are modeled. Classic IOS does not accept this modeled suffix, and the managed cEdge profile is not represented by this parser. The Cisco SD-WAN port-security guide separately qualifies selected switchport features on ISR/C8300 with SM-X modules, but does not qualify `monitor session` or this destination suffix for Manager templates. Treat native SM-X capability and managed cEdge support as distinct evidence.

- [VyOS rolling Ethernet interface and SPAN guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)
- [VyOS 1.3 Ethernet interface and SPAN guide](https://docs.vyos.io/en/1.3/configuration/interfaces/ethernet.html)


## IOS XR SPAN to file

[The Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) describes a circular buffer by default and a linear buffer that stops when full. Changing buffer options can clear stored data. The [XR candidates](../fixtures/research/iosxr.json) use explicit receive, transmit and bidirectional sources, single and multiple ports, and omitted or explicit buffer options. They contain no packet data, collection actions or file paths.

Rosetta limits file configurations to four file sessions and 100 total source ports. It applies the guide's multi-interface range of 1–1000 KB conservatively to individual sources too. It leaves an omitted size or buffer type unset. Check the specific line card, software release and direction. Transmit mirroring is release-dependent and covers transit packets. Software and hardware limits can be lower. Confirm access controls, capture authorization, resource limits and retention before testing. The [regressions](../tests/opennv/test_xr_management_and_mirror.py) reject unmodeled options, incompatible destination types and in-place buffer replacement through merge.

## Managed IOS XE monitoring

The [Manager CLI add-on guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html) requires qualified commands. The [release appendices](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html) reviewed here do not establish generic `monitor session` support for managed cEdge. The [Cyber Vision workflow](cybervision.md) is a specific managed exception. Manager generates monitoring sessions from selected sources. The [platform table](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide.pdf#page=11) lists different release floors for rugged routers. Check those separately from local packet capture. Autonomous Catalyst SPAN syntax remains outside the managed parser.

## XR GRE and EOS CPU sessions

The [NCS 540 IOS XR 25.x traffic mirroring guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/interfaces/25xx/b-interfaces-hardware-component-cg-25xx-ncs540/config-traffic-mirroring.html) describes the IPv4 GRE tunnel form. [Cisco 8000 ERSPAN over IPv6](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/erspan-overview/erspan-over-gre-ipv6-8k.html) documents a separate IPv6 form and Ethernet or bundle attachments. Rosetta preserves the explicit transport family. A different `gre ipv4 encap` tunnel with the same number leaves the ERSPAN destination unresolved. Validate release, MTU, reachability, permissions and actual mirrored frames on the target hardware.

On EOS, CPU destinations continue to use `eos-chassis/cpu-mirror-session`. Local and GRE sessions use the new `mirroring` subtree. Every destination requires an independent data exposure review before use. A parsed or rendered session gives no assurance about capture privacy or ASIC resources.
