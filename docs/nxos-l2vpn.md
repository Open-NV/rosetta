# Nexus 7000 Ethernet VPWS and VPLS

The NX-OS projection covers a subset of the Cisco Nexus 7000 MPLS Layer 2
VPN configuration. It records one Ethernet access circuit and one MPLS
pseudowire in each VPWS xconnect. VPLS can bind a manually configured virtual
forwarding instance (VFI) to a VLAN or to a bridge domain of Ethernet flow
points (EFPs).

The [Nexus 7000 NX-OS 8.x AToM guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_atom.html)
describes VPWS port and VLAN modes, and the
[MPLS command reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/command/reference/mpls_cr/mpls_cmds_m.html)
documents xconnect membership. The
[EoMPLS guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_evc.html)
provides the inline pseudowire member example. The
[VPLS guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html)
documents the VFI, manually configured PWs, VLAN and bridge-domain membership.

## Platform and release scope

These configuration forms require a Nexus 7000 with the MPLS Services license
and supported software and line cards. Starting with NX-OS 8.2(1), Cisco
documents VPLS support on M3-series I/O modules with EFPs, service instances,
and bridge domains excluded. The guide specifies equivalent exclusions for
F4-series I/O modules starting with 8.4(1). FEX ports are excluded from
xconnect and VFI membership. Validate the actual chassis and interface type.

Cisco's
[Nexus 9000 NX-OS 10.6(x) label switching guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-106x/m-layer2-evpn-segment-routing-mpls.html)
documents Layer 2 EVPN over SR-MPLS with release-specific platform support.
The reviewed N9K configuration guide does not qualify the N7K VPWS/VPLS
command model. Rosetta has a general NX-OS target profile, so the typed
projection emits a Nexus 7000 platform and licensing review issue.

## Typed subset

| Native context | Preserved intent |
| --- | --- |
| `interface Ethernet2/1.100` | Existing numbered Ethernet subinterface with explicit wire VLAN tag |
| `l2vpn xconnect context NAME` | Independently named VPWS, one optional Ethernet attachment and one optional pseudowire member in a fragment |
| `internetworking ethernet` or `internetworking vlan` | Explicit Ethernet or VLAN PW behavior |
| `member Ethernet… [service-instance …]` | Ethernet port, tagged subinterface, or locally defined EFP |
| `interface pseudowire ID` | Manually defined MPLS PW, remote IPv4 address, VC ID, optional MTU, description and control word |
| `member pseudowire ID` | Named PW reference, or inline PW with explicit peer, VC ID and MPLS encapsulation under a VPWS context |
| `l2vpn vfi context NAME` | VFI with VPN ID and manually configured PW members, including direct IPv4 MPLS peer form |
| `vlan configuration ID / member vfi NAME` | VFI bound to an existing VLAN |
| `system bridge-domain …` and `bridge-domain ID` | Reserved bridge-domain IDs, VFI binding and explicit EFP member references |
| `interface Ethernet… / service instance ID ethernet` | Physical Ethernet EFP, service-instance ID, dot1q wire tag and optional administrative state |

The command reference for [VPN ID](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/command/reference/mpls_cr/mpls_cmds_v.html)
uses `vpn ID`, while the VPLS guide also shows the running configuration
form `vpn id ID`. The projection retains the spelling when supplied.
The documented EVC activation forms `feature evc`, `l2vpn feature evc`
and nested `l2vpn / feature evc` are preserved. The
[interface pseudowire reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/command/reference/mpls_cr/mpls_cmds_i.html)
specifies the local static PW ID range 1–8192. Remote VC IDs and VFI VPN IDs
are positive 32-bit integers. Named PW MTUs use the documented 576–9216 range.

The existing generic subinterface and VLAN models retain their wire VLAN
configuration. In the documented subinterface xconnect shorthand, an
explicit service-instance reference must match the configured dot1q wire tag
when the subinterface appears locally. The subinterface index can differ.
Physical-parent EFP service-instance IDs remain independent of their wire
tags, and resolve through explicit EFP definitions on that parent. The model
uses the AToM/EVC guide's restricted 2–967 tag range for these service
attachments. For EFP-based VPLS without a modeled rewrite, the wire tag must
match its bridge-domain ID.

The projection rejects duplicate local attachment bindings, conflicting
per-parent wire tags, reused PW IDs across services, and duplicate peer/VC-ID
pairs. A VFI must have its own VPN ID and core peers. Locally defined named
PWs belonging to one VFI must use the same MTU, including the documented
1500-byte default. VLAN switchports and EFP-based bridge-domain memberships
cannot overlap on the same modeled bridge domain. IPv4 peers in this subset
must be usable unicast addresses.

## Validation and dependencies

Standalone VPWS and VFI fragments can rely on definitions outside the
candidate. `check_references()` reports unresolved local Ethernet interfaces,
EFP service instances, PW members, VFIs, VLAN bindings, bridge-domain
reservations, and missing MPLS/L2VPN/EVC or LDP activation when relevant. It
also identifies an incomplete xconnect endpoint set or absent VFI access
binding. The existing MPLS model represents the feature-set and LDP
activation. Installation and licensing, the remote PE configuration, MPLS
transport reachability, and data-plane operation require separate device
checks.

The
[VPWS research fragment](../fixtures/research/nxos.json) and
[Nexus 7000 VPLS hardware candidate](../fixtures/hardware/nxos.json) both
round-trip through the projection. The
[offline regression tests](../tests/opennv/test_nxos_l2vpn.py) additionally
exercise complete VPWS and VPLS local binding configurations, scoped
references, endpoint uniqueness and profile isolation.

On supported hardware, review `show l2vpn atom vc`,
`show interface pseudowire`, `show l2vpn vfi`, and `show bridge-domain`.
Confirm label reachability and matching remote VC type, ID, control word and
MTU. In VPLS, exercise the full core PW mesh, MAC learning and withdrawal,
unknown unicast, broadcast, and multicast forwarding between access sites.

The modeled subset is limited to Ethernet services with manually configured
MPLS PW endpoints. Autodiscovery, static MPLS labels, redundant PW group
policy, EFP tag rewrites and transparent default matches, port profiles,
local-connect and multisegment/interworking services require separate
modeling. The source-based offline cases do not establish device acceptance
or forwarding behavior.
