# EOS MVPN and EVPN DCI projection

This offline projection covers two EOS configuration fragments documented in Arista's EOS 4.37 manuals. It validates native syntax and emits a typed representation. It does not configure a device or prove forwarding.

## RSVP-TE P2MP MVPN

The modeled tree is one `dynamic` RSVP tree and one P2MP tunnel profile referencing that tree. BGP coverage includes a peer's remote AS, `Loopback0` update source, extended-community send, activation under `mvpn-ipv4` and `vpn-ipv4`, plus the default RSVP P2MP encapsulation. One VRF carries its RD, one or more import/export VPN-IPv4 route targets, IPv4 `network` statements, and the matching MVPN tunnel-profile binding.

Arista documents the BGP/RSVP split, MVPN address family, default encapsulation, VRF profile attachment, RSVP P2MP enablement, and profile/tree binding in [Configuring RSVP-TE P2MP Tunnels](https://www.arista.com/en/um-eos/eos-configuring-rsvp-te-p2mp-tunnels). Explicit trees, hops, CSPF constraints, static tunnels, PMSI, multicast routing and multiple MVPN VRFs need separate evaluation. All configured BGP peer records must be complete for this supported form. Real peer reachability, RSVP signaling, underlay/MPLS interfaces, receiver joins, and remote PE provisioning are external prerequisites.

## Layer 3 EVPN DCI multi-domain VRF

Coverage includes one BGP ASN, local and remote EVPN domain identifiers, positive neighbor activation and a remote-domain neighbor binding, and one or more VRFs with local and remote RDs. Each VRF must include the two VRF-level `domain all` route targets and both import/export route targets for the IPv4 local and remote domains.

Arista documents this hierarchy and the route-target scopes in [Configuring EVPN, “DCI Gateway with a Layer 3 EVPN Overlay and Multi-Domain VRF”](https://www.arista.com/en/um-eos/eos-configuring-evpn#dci-gateway-with-a-layer-3-evpn-overlay-and-multi-domain-vrf). This subset does not model IPv6 route targets, D-path loop prevention, aggregate paths, peer-group definitions, transport/underlay, Type-5 route behavior, local/remote IRB, or hardware/release eligibility. Peer groups and routing connectivity remain referenced/external prerequisites. Device-level review must confirm release support, platform, feature licensing, and the intended local/remote domain attachment.

## Limits and safeguards

Use one of the two BGP fragments at a time. The interconnect model owns the
selected BGP stanza, so merging it with an ordinary BGP or FlowSpec process
requires separate work. The reference checker reports absent tenant VRFs,
missing MVPN update-source interfaces and external DCI peer definitions.
The device check keeps underlay, replication and domain isolation open.

An explicit RSVP P2MP marker, default MVPN encapsulation or EVPN domain
identifier selects this parser. Unknown BGP commands in a selected stanza
fail validation. The parser checks RD and route-target field widths and the
reference from the MVPN VRF to the tunnel profile. Separators such as `!`
are omitted when rendering.

The [isolated DCI plan](../lab/eos/campaign/interconnect-v1.json) creates
an empty [BGP peer group](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)
and a VRF. It configures no peer address, activation or transport. The
[research examples](../fixtures/research/eos.json) keep external definitions
visible as dependencies. Confirm the exact EOS release, hardware, route
policy and actual traffic in both directions before deployment.

## Isolated cEOSarm-lab 4.35.8M observations

[Trial 1](../fixtures/captures/eos/interconnect/trial-1.json) retained the
VRF but the console did not show the expected BGP prompt. The runner stopped
there. [Trial 2](../fixtures/captures/eos/interconnect/trial-2.json) enabled
global routing first. The console accepted all commands and 13 of 18
expected lines matched their complete parent paths. Both domain IDs, RDs
and VRF-wide targets matched. The IPv4 address-family header and its four
local and remote import/export targets did not match. The capture retains
only matching paths. It cannot distinguish omitted lines from different
syntax or nesting. A partial readback must never replace the complete
desired state.

The [runner](../lab/eos/campaign/run.py) derives a third plan from the
second, changing the IPv4 local target from `64512:1000` to `64512:2000`
in both directions. This distinguishes it from the VRF-wide target. The
remote target stays `64513:1000`. The expected hierarchy is unchanged.

[Trial 3](../fixtures/captures/eos/interconnect/trial-3.json) also matched
13 of 18 lines. Within the selected BGP VRF the [diagnostic counts](../fixtures/captures/eos/interconnect/trial-3.counts.txt)
show two `route-target` lines directly in the VRF and zero under IPv4 or
other address families. A distinct local target did not restore the four
expected lines. Investigate the release and operating mode before relying
on local versus remote import or export. None of these trials exercises
route exchange, tenant isolation or forwarding.
