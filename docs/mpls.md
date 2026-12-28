# MPLS and LDP projection

`opennv_rosetta.mpls` models a narrow set of persistent forwarding and LDP configuration. The projection keeps device level protocol controls separate from interface attachments. `interface_lines(profile, name, data)` returns CLI that belongs beneath the existing interface stanza; the caller retains ownership of that stanza.

Supported command families are:

- IOS and autonomous IOS XE: explicit `ip cef` when present, global `mpls ip`, LDP label protocol and router ID, plus interface `mpls ip`.
- EOS: global `mpls ip`, `mpls ldp`, and targeted neighbor declarations scoped beneath LDP.
- IOS XR: LDP router ID, targeted hello acceptance, LDP interface enablement, and IPv4 discovery transport address under an interface address family.
- NX-OS: the documented MPLS feature-set/static enable commands and LDP feature/router ID form. Availability depends on Nexus family and release; the model does not claim that the feature set is supported on every Nexus platform.
- VyOS: MPLS interface, TTL parameters, LDP router ID/transport address/interfaces, and IPv4 targeted neighbor controls.

The model does not represent operational adjacency state, label databases, L3VPN or pseudowire service configuration, RSVP-TE, IS-IS, segment routing, or platform capability. It rejects data from another profile and does not infer an LDP session from a configured peer. Router ID changes may reset sessions or disrupt forwarding; review the platform’s impact guidance before applying them.

## Managed IOS XE carrier attachment

The [Catalyst SD-WAN carrier supporting carrier guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/csc.html)
describes an eligible controller-mode edge performing the CSC-CE role from
IOS XE 17.6.1a with compatible control components. The
[managed fixture](../fixtures/research/iosxe_sdwan.json)
`iosxe-sdwan-csc-mpls-forwarding` covers BGP VPNv4 and VPNv6 per-VRF label
allocation, separate dynamic and static label ranges and a global-VRF
Ethernet interface with `mpls bgp forwarding`.

Reserved labels, overlapping ranges and autonomous LDP controls are rejected.
This is a configuration fragment. Before enabling the role, validate the
platform and license, stage BGP with the provider, review route targets and
confirm the Manager preview. Check advertised and installed labels, both
traffic directions, path MTU, link failure and rollback in the target lab.
The label and Manager review flags remain after an offline round trip.

## Sources

- Cisco IOS XE LDP commands, forwarding and router ID: [MPLS LDP overview](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/mpls/mpls/m_mp-ldp-overview.html).
- Arista targeted LDP and command context: [EOS MPLS commands](https://www.arista.com/en/um-eos/eos-mpls-commands).
- Cisco Nexus 9000 10.7 static MPLS and feature prerequisites: [Static MPLS configuration and limitations](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/label-switching/cisco-n9000-series-nx-os-label-switching-configuration-guide-release-10-7-x/static-mpls-configuration-and-limitations/static-mpls-configurations.html).
- Cisco IOS XR LDP configuration: [Implementing MPLS LDP, Cisco 8000 25.x](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/mpls/25xx/configuration/guide/b-mpls-cg-cisco8000-25xx/implementing-mpls-ldp.html).
- VyOS MPLS and LDP support and limitations: [MPLS](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html).

The fixtures use documentation-only values. Validate release, hardware forwarding support, interface capability, underlay reachability, and peer-side policy in the target environment.

## Operational boundaries

- The [EOS trials](../fixtures/captures/eos/link/) verified a targeted neighbor first, then explicit LDP activation. The EOS `ldp-enabled` field records the presence of the configuration context. Only `ldp-admin-enabled` records an explicit administrative command.
- [VyOS](../fixtures/captures/vyos/links/) committed the MPLS transit interface and TTL controls, LDP router ID, discovery transport and both LDP interfaces.
- [SONiC](../fixtures/captures/sonic/campaigns/sonic-research-21/sonic-mpls-interface-enable.json) retained the Ethernet interface MPLS field. Rosetta keeps this [INTERFACE property](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang) separate from PORT settings and LDP. A stored enable flag cannot establish an installed label.
- IOS XR also supports a distinct OSPF [traffic engineering router identifier](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/mpls/configuration/guide/b-mpls-cg-asr9000-26xx/implementing-mpls-te.html). The model stores that separately from OSPF's own router ID and the LDP router ID.

Before using these candidates, check source interface availability, IGP reachability, peer discovery and session status, label bindings, forwarding entries, encapsulation MTU, TTL behavior and convergence under link loss. The stored guest observations do not qualify an MPLS data plane.

[Autonomous XE 17.18.5 trial 8](../fixtures/captures/iosxe/c8000v-trial-8/result.json)
rejected the explicit LDP router ID after the loopback configuration. It
stopped before the interface MPLS command. The result applies to that
guest state and command sequence. The rejection alone cannot establish
whether a license, prerequisite, platform difference or syntax caused it.

[Trial 9](../fixtures/captures/iosxe/c8000v-trial-9/result.json) moved
the Ethernet commands ahead of LDP and recorded the result for each probe.
The device rejected `mpls ip` on GigabitEthernet1 and the LDP router ID
under global configuration. Both were absent from the selected running
configuration. Keep both findings scoped to this autonomous virtual image.
