# BGP prefix limits and route reflection

[Move route-reflector clients through OpenConfig](openconfig-bgp-reflection.md) and check a translated two-client configuration against saved BGP updates.

Six [IOS XR inputs](../fixtures/research/iosxr.json) combine prefix limits
with inbound and outbound route policies. Look for the IDs beginning with
`iosxr-bgp-rr-` and `iosxr-bgp-ebgp-`. They include two address families
on one peer and one family per client. An explicit limit belongs to the
neighbor family. Confirm that the warning or restart action, import
prefix lengths and export filter all apply to that family. Use the
[NCS 5500 BGP guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/710x/b-bgp-cg-ncs5500-710x/implementing-bgp.html)
and the release-matched command reference before a lab commit.

The [IOS XR routing policy guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/routing/710x/configuration/guide/b-routing-cg-710x-ncs560.pdf#page=197)
shows the global IPv4 BGP redistribution attachment. Rosetta keeps the XR
OSPF process name and route policy distinct from the numeric process and
route map used in [autonomous XE](iosxe-routing.md). The [export tests](../tests/opennv/test_ospf_bgp_export.py)
check missing references, malformed bindings, cross-profile translation
and the review flag for unfiltered export. Inspect permitted prefix lengths
and loop prevention even when both references resolve.

See [large-community policy and export controls](bgp-large-communities.md) for native lists, XR matching and release-specific neighbor settings.

The typed model retains a neighbor's native command scope. A `peer-controls` container can occur on the global neighbor, on an address-family peer, on a VRF-specific neighbor or under a neighbor's own address family. It includes a platform profile. The renderer checks this profile before emitting native commands. Missing options remain unspecified. Use explicit autonomous and controller-managed XE profiles.

| Target | Supported examples | Important constraints |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book.pdf#page=168) and [autonomous XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) | Numbered limit, warning percentage, logging or restart, XE discard-extra from 17.13.1a, iBGP reflector client | Declare remote AS globally for the default instance and within the VRF address family for scoped neighbors. |
| [Managed XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-F61DDD66-91DE-4EA1-82A7-6C1F9DC86596) | Address-family limit with optional threshold and restart, plus explicit `send-community both` in default and service VPN contexts | The qualified command mode is `config-router-af`. Rosetta rejects global placement and the omitted `warning-only` option. Verify Manager and release support, neighbor placement, service VPN bindings and generated CLI. |
| [NX-OS Nexus 9000 10.2](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/configuration/Unicast-routing/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-release-102x/m-n9k-configuring-advanced-bgp-102x.html) | Neighbor address-family controls with a separate [10.6(3) discard reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_m_cmds.pdf#page=140) | Restrict this profile to 1–300,000 prefixes. Verify hardware scale separately. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) | Neighbor address-family maximum-prefix with optional warning percentage, warning-only, discard-extra-paths or restart minutes. Neighbor restart time is in seconds | Supply remote AS. A commit is preserved only through the explicit IOS XR session wrapper. |
| [EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) | Global maximum-routes, warning-only, count or percentage warning-limit, reflector client and directional route maps | Zero selects no limit. A warning-only peer can stay up while excess routes are dropped. Verify behavior on the exact release. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) | Per-neighbor IPv4 and IPv6 unicast maximum-prefix, maximum-prefix-out and reflector client | Limit range 1–4,294,967,295. No warning threshold or restart timer mapping. |
| [SONiC](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) | Explicitly active default VRF BGP_NEIGHBOR_AF rows, threshold, boolean warning, restart and rrclient | Keep the address family in the composite key. Do not infer the daemon's behavior from a stored boolean. |

[Compare the overflow actions, scopes and lab evidence](bgp-prefix-limits.md). Cisco inline restart values use minutes. The separate IOS XR neighbor command and the [SONiC YANG leaf](sonic-prefix-limits.md) use seconds. A threshold or inline action needs a limit. Enabling both warning-only and restart is rejected. Reflector clients need a configured iBGP peer in this subset. An incomplete session, unknown control or duplicate option fails strict parsing.

[Regression cases](../tests/opennv/test_bgp_controls.py) include both address families, negative cases and the [live Arista policy bindings](../fixtures/captures/eos/policy/). Test the limits separately on the intended release. With isolated peers, vary the advertised count immediately below, at and above each threshold. Record which routes are counted, log messages, session status, enforcement, actual restart time and the outcome after withdrawal. For reflection, test client and non-client advertisements, originator and cluster loop prevention, and policy direction independently.

## Nexus unicast community export

The [Nexus 9000 10.6(3) command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_s_cmds.html) lists the bare, `standard` and `both` forms of `send-community` and documents `send-community extended` separately. Rosetta retains the exact choice under the neighbor’s IPv4 or IPv6 unicast family. The explicit `both` form requests standard and extended attributes together. The bare form stays distinct from an explicit keyword in a comparison.

The [original bare example and four variations](../fixtures/research/nxos.json) now round-trip. The [regression tests](../tests/opennv/test_nxos_neighbor_community.py) pair community export with an inbound limit, change one family independently and reject repeated selectors. Large community export, inherited policy, negation, command pairs and EVPN are outside this projection. The [BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) covers configuration and verification. Check the effective policy, session refresh behavior and the attributes received at the remote peer on the exact target. These examples have no local Nexus guest evidence.
