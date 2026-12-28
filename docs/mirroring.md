# SPAN and ERSPAN projection

This module models selected configuration forms for IOS, IOS XE, IOS XR, NX-OS, EOS and VyOS. It does not claim that a session can be programmed on every model or release. Hardware session counts, source and destination eligibility, ASIC resource limits, destination oversubscription, and observed traffic remain platform review items.

| Profile | Modeled forms | Important boundary |
| --- | --- | --- |
| IOS | Local SPAN with interface or VLAN sources and interface destination | The IOS 15.2(3)E reference is Catalyst 3750-X/3560-X. This scoped form bounds session IDs to 1–66. Port mirroring is documented as unsupported by IOSvL2. Source VLAN and interface types cannot be mixed in one session. |
| IOS XE | Local SPAN and ERSPAN source session with interface sources | The local example is Catalyst 9000 and bounds session IDs to 1–66. ERSPAN's destination and origin addresses are IPv4. The subset does not model activation commands such as `no shutdown`. |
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
- [Cisco NX-OS 10.7 switched port analyzer guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-switched-port-analyzer.html)
- [Cisco NX-OS 10.7 ERSPAN guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-erspan-10x.html)
- [Arista EOS 4.37 data transfer and port mirroring guide](https://www.arista.com/en/um-eos/eos-data-transfer)
- [Cisco Modeling Labs IOSvL2 capability notes](https://developer.cisco.com/docs/modeling-labs/2-9/iosvl2/)

Additional source-linked candidates cover VLAN source SPAN, multiple ordered sources, EOS Port-Channel source, EOS GRE egress source, and VyOS mirroring both directions to shared or split targets. These are documentation-based candidates, not device validation results.

- [VyOS rolling Ethernet interface and SPAN guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)
- [VyOS 1.3 Ethernet interface and SPAN guide](https://docs.vyos.io/en/1.3/configuration/interfaces/ethernet.html)


## IOS XR SPAN to file

[The Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/span-to-file-overview/span-to-file-8k.html) describes a circular buffer by default and a linear buffer that stops when full. Changing buffer options can clear stored data. The [XR candidates](../fixtures/research/iosxr.json) use explicit receive, transmit and bidirectional sources, single and multiple ports, and omitted or explicit buffer options. They contain no packet data, collection actions or file paths.

Rosetta limits file configurations to four file sessions and 100 total source ports. It applies the guide's multi-interface range of 1–1000 KB conservatively to individual sources too. It leaves an omitted size or buffer type unset. Check the specific line card, software release and direction. Transmit mirroring is release-dependent and covers transit packets. Software and hardware limits can be lower. Confirm access controls, capture authorization, resource limits and retention before testing. The [regressions](../tests/opennv/test_xr_management_and_mirror.py) reject unmodeled options, incompatible destination types and in-place buffer replacement through merge.

## Managed IOS XE monitoring

The [Manager CLI add-on guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html) requires qualified commands. The [release appendices](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html) reviewed here do not establish generic `monitor session` support for managed cEdge. Keep [Cyber Vision monitoring](cybervision.md) and local packet capture separate. Autonomous Catalyst SPAN syntax remains outside the managed parser.

## XR GRE and EOS CPU sessions

The [NCS 540 IOS XR 25.x traffic mirroring guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/interfaces/25xx/b-interfaces-hardware-component-cg-25xx-ncs540/config-traffic-mirroring.html) describes the IPv4 GRE tunnel form. [Cisco 8000 ERSPAN over IPv6](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/traffic-mirroring/b-traffic-mirroring-configuration-guide-cisco8k/erspan-overview/erspan-over-gre-ipv6-8k.html) documents a separate IPv6 form and Ethernet or bundle attachments. Rosetta preserves the explicit transport family. A different `gre ipv4 encap` tunnel with the same number leaves the ERSPAN destination unresolved. Validate release, MTU, reachability, permissions and actual mirrored frames on the target hardware.

On EOS, CPU destinations continue to use `eos-chassis/cpu-mirror-session`. Local and GRE sessions use the new `mirroring` subtree. Every destination requires an independent data exposure review before use. A parsed or rendered session gives no assurance about capture privacy or ASIC resources.
