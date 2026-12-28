# IOS XR Ethernet services

A routed VLAN subinterface and a Layer 2 attachment can use similar VLAN IDs.
Rosetta keeps the `l2transport` qualifier and the Ethernet flow point (EFP)
match in `interfaces/interface/config/xr-efp`. The subinterface number
identifies the attachment. An explicit tag determines the wire match.

The [ASR 9000 carrier Ethernet guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/carrier-ethernet-model.html)
describes VLAN matches and the Layer 2 subinterface syntax. The
[point-to-point service guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/m-implement-point-to-point-layer-2-services.html)
describes the xconnect, attachment and remote pseudowire.

| [Research case](../fixtures/research/iosxr.json) | Intent preserved | What to verify on a device |
| --- | --- | --- |
| `iosxr-access-vlan-bridge-port` | Untagged match and bridge membership | Native frame classification, MAC learning and isolation |
| `iosxr-trunk-vlan-bridge-efp` | Inclusive VLAN range in one domain | Boundary tags and traffic outside the range |
| `iosxr-qinq-efp-subinterface` | Specific outer and inner VLAN, symmetric two-tag pop | Both tags on egress and payload MTU |
| `iosxr-ethernet-wan-efp-pseudowire` | Single tag, symmetric pop, xconnect, remote IPv4 peer and PW ID | MPLS/LDP transport, remote peer agreement, encapsulation and payload forwarding |

The offline checks require each binding to identify a modeled EFP. They
reject multiple bindings on one attachment, duplicate pseudowire endpoints,
and conflicting matches across EFPs on the same parent. Distinct inner tags
can share an outer tag. Ranges with rewrite, wildcard matches, ambiguous
single and double tagging, raw physical-port xconnects, redundancy and
interworking remain outside this subset. Recheck parent port capabilities,
overlaps with external configuration and hardware scale. The
[tests](../tests/opennv/test_xr_services.py) exercise modeled intent. A
matching configuration still requires live verification on the target line card.

The [ASR 9000 Ethernet guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-74x/b-interfaces-hardware-component-cg-asr9000-71x_chapter_0110.html) also shows subinterface index `.0`. The `iosxr-efp-zero-index` regression keeps index zero distinct from VLAN zero, which this subset rejects.

## Bridge attachment security

The [ASR 9000 IOS XR 25.x multipoint services guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-25xx/implementing-multipoint-layer-2-services.html)
describes learned MAC limits and inspection controls on Ethernet attachment
circuits. Rosetta binds these settings to a bridge group, domain and
specific modeled flow point. It rejects attachment security on a pseudowire.
The [hardware cases](../fixtures/hardware/iosxr.json) include three MAC-limit
actions and inspection alone, source guard alone and both together.

| Setting | What the parser checks | What the lab must prove |
|---|---|---|
| MAC limit | Maximum from 1 through 512000, explicit action and notification when supplied | Effective capacity, action at the first excess source, trap or logging delivery and recovery |
| Dynamic ARP inspection | Logging and source MAC, destination MAC and IPv4 validation selectors | Dynamic and static binding sources, valid and invalid ARP decisions, counters |
| IP source guard | Per-attachment enablement and optional logging | Binding enforcement and continued service on unrelated ports |

These independent cases reuse synthetic identifiers. Do not concatenate
the examples as one candidate. A learned address limit alone does not
establish sticky MAC behavior. Traffic enforcement and notification
delivery require the selected line card, release and peer configuration.

## Multiple spanning trees

The projection retains the protocol identifier, region name, revision,
tree IDs, bridge priorities, VLAN ranges, participating main interfaces,
PortFast, BPDU Guard, root guard and topology-change guard. An explicit
VLAN can map to one nonzero tree in each protocol instance. The parser
rejects overlapping mappings and priorities outside the documented
4096-unit steps. It retains the spelling of `vlan-id` and `vlan-ids` from the
[Cisco 8000 IOS XR 7.8 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/78x/b-l2vpn-cg-cisco8000-78x/m-multiple-spanning-tree-protocol.html).
Test the accepted input and generated output on the target release.

The [MSTP command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/vpn/b-vpn-cr-cisco8000/m-mstp-8000.html)
notes that PortFast changes may need an interface restart. Rosetta never
inserts those commands. The [bridge protection guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/l2-bridging-loop-free-protection-w/l2-bridging-loop-free-protection.html)
distinguishes edge and transit roles. Validate the physical topology,
region digest, expected root per tree and recovery with an independent
management path. A BPDU Guard event can disable the parent and all its
subinterfaces. Check each [unresolved port reference](../inventory/unresolved-references.csv)
against the full device configuration.


## Routed double tags

[IOS XR 7.2 Layer 3 QinQ](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html) describes routed subinterfaces
on eligible NCS 5500 and NCS 560 hardware. Check the release, dual-tag
enablement, default VRF, MTU, QoS restrictions and platform limits. The guide
excludes MPLS for these subinterfaces. No XRv, XRd or carrier handoff was
exercised here.

The routed projection records the outer protocol in `dot1q/xr-outer-tag`,
the actual VLANs in `outer-id` and `inner-id`, and a final inclusive tag in
`xr-inner-end` for an explicit inner range under an 802.1Q outer tag.
The renderer preserves XR intent and refuses other target profiles. The
overlap check compares services on the same parent and outer protocol
without expanding VLAN ranges. A matching single-tag service needs separate
review because it could shadow an inner classifier.

The [IOS XR corpus](../fixtures/research/iosxr.json) includes
`iosxr-ethernet-wan-l3-qinq-mtu-dual-stack`, a bundle with an 802.1ad outer
tag, an inner range, and two adjacent services sharing an outer VLAN.
