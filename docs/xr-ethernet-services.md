# IOS XR Ethernet services

A routed VLAN subinterface and a Layer 2 attachment can use similar VLAN IDs.
Rosetta keeps the `l2transport` qualifier and the Ethernet flow point (EFP)
match in `interfaces/interface/config/xr-efp`. The subinterface number
identifies the attachment. An explicit tag determines the wire match.

The [NCS 6000 XR 7.0 guide, printed pages 116–117](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=128)
uses `dot1q vlan 10`, `dot1q vlan 10 vlan 20` and `dot1q vlan 10 vlan any`
on an explicit Layer 2 subinterface. These are distinct match types. The
`ncs6k-dot1q-vlan` marker preserves the syntax. An explicit inner ID selects
one customer VLAN, while `ncs6k-inner-any` selects a wildcard. The model
rejects overlapping outer/inner matches and does not combine this spelling
with tag rewrites. The `iosxr-ncs6k-l2-ac-*` examples cover GigabitEthernet,
TenGigE and Bundle-Ether. Verify VLAN admission, service binding and actual
frame classification on a target NCS 6000 before deployment. Device checks
flag this attachment for platform and release review. The generic IOS XR
profile cannot discover a target chassis. Do not apply this spelling to an
ASR 9000, XRv or another family without independent confirmation.

The same guide also [illustrates routed VLANs on printed page 120](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=132)
with `dot1q vlan` and an IPv4 address. That form uses the separate routed
`dot1q/xr-legacy` marker. `parse_xr_session` retains the trailing plain
`commit` outside the configuration tree. The
[ASR 9000 command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/vlan-subinterface-commands.pdf#page=2)
limits its compatibility spelling to Layer 3. Do not transplant the NCS
attachment syntax to that platform.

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

When EFP definitions accompany service bindings in a candidate, the offline
checks require each binding to resolve to a modeled EFP. A standalone
service fragment can reference an external EFP. The closed-world
`check_references()` reports the missing local definitions. The model rejects
multiple bindings on one attachment, duplicate pseudowire endpoints, and
conflicting matches across EFPs on the same parent. Distinct inner tags can
share an outer tag. Ranges with rewrite, wildcard matches, ambiguous single
and double tagging, raw physical-port xconnects and interworking remain
outside this subset. Recheck parent port capabilities,
overlaps with external configuration and hardware scale. The
[tests](../tests/opennv/test_xr_services.py) exercise modeled intent. A
matching configuration still requires live verification on the target line card.

The [ASR 9000 Ethernet guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-74x/b-interfaces-hardware-component-cg-asr9000-71x_chapter_0110.html) also shows subinterface index `.0`. The `iosxr-efp-zero-index` regression keeps index zero distinct from VLAN zero, which this subset rejects.

See [bridge member isolation and E-Tree](xr-etree.md) for local split horizon, inherited EVPN leaf roles and mixed root and leaf sites.

## Ethernet VPWS and VPLS over MPLS

The [NCS 5500 IOS XR 26.x point-to-point guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/configure-point-to-point-layer-2-services.html)
describes VLAN-based EoMPLS xconnects, MPLS/LDP pseudowire classes and
pseudowire redundancy. The
[multipoint guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/26xx/configuration/guide/b-l2vpn-cg-ncs5500-26xx/implementing-multipoint-layer-2-services.html)
describes bridge-domain access pseudowires, VFI core pseudowires, pseudowire
class assignment and administrative VFI shutdown. Rosetta preserves these
Ethernet service fragments under the existing IOS XR-bound `xr-services`
container.

| IOS XR hierarchy | Modeled intent |
| --- | --- |
| `xconnect group / p2p / interface / neighbor` | A named VPWS with one Ethernet subinterface, remote IPv4 peer, PW ID and optional explicit IPv4 selector |
| `p2p / neighbor / backup neighbor` | One standby remote peer and PW ID, scoped to its primary pseudowire |
| `bridge group / bridge-domain / interface` | Existing EFP binding, with optional attachment split-horizon membership |
| `bridge-domain / neighbor` | Direct access pseudowire, optional class, optional split-horizon membership and standby |
| `bridge-domain / vfi / neighbor` | One VFI with one or more independently identified core PWs and optional per-PW classes |
| `vfi / shutdown` | Explicit administrative disablement of this VFI |
| `l2vpn / pw-class / encapsulation mpls / protocol ldp` | Local MPLS class with optional explicit LDP protocol |

The same bridge group can contain multiple bridge domains. The same xconnect
group can contain multiple named P2P circuits. The model keeps VPWS bindings
and VPLS access and core PWs distinct and rejects repeated IPv4 peer/PW-ID
pairs across all modeled services, including their backup endpoints. Each
bridge domain has at most one VFI and VFI names are unique across the device.
These constraints are also described in Cisco's
[IOS XR VPLS documentation](https://www.cisco.com/c/en/us/td/docs/routers/crs/software/crs-r6-6/lxvpn/configuration/guide/b-lxvpn-cg-crs-66x.pdf#page=71).
PW IDs are positive 32-bit integers. Peer addresses must be usable unicast
IPv4 addresses. The renderer preserves the existing legacy VPWS and bridge
attachment shapes.

A VFI core PW is automatically a member of split-horizon group 1. The
explicit `split-horizon group` command assigns an eligible AC or direct
access PW to group 2. Forwarding within either group is restricted, including
known unicast and BUM traffic. The
[Cisco 8000 split-horizon guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html)
documents this scope. Consequently, the historical
`iosxr-l2vpn-vfi-split-horizon` candidate with an explicit command under
a VFI neighbor is rejected. A documented configuration places the explicit
command under an AC or direct bridge-domain neighbor, leaving VFI membership
implicit.

Use `check_references()` on a complete candidate to detect unresolved local
EFP and pseudowire-class names. The normal model validation permits standalone
service fragments and externally provided classes. Check remote PE reachability,
matching PW parameters at both ends, label transport, encapsulation, Ethernet
frame classification, MTU, and hardware/release support. For a standby PW,
verify the failover and return-to-primary behavior. For VPLS, verify the remote
mesh, MAC learning and withdrawal, and forwarding within and between
split-horizon groups. A VFI shutdown requires maintenance impact review.

The [VPWS and VPLS regression tests](../tests/opennv/test_xr_l2vpn_services.py)
exercise source-based syntax, profile binding, local references, uniqueness,
and scoped command placement. Dynamic autodiscovery, static MPLS labels,
multisegment PW switching, interworking, standalone physical-port ACs and
other PW-class settings are outside this subset.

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
