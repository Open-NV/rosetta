# Multicast profiles

Each CLI candidate carries its source platform. A multicast instance is keyed by VRF and address family. The unqualified routing table uses the reserved name `default`. Each interface owns its listener settings and its group entries, keyed by membership kind and group address. Source-specific entries preserve all listed sources. The parser rejects unicast group addresses, multicast RP addresses, duplicate sources, conflicting RP scopes and an explicit IGMP or MLD version too old for a requested source list.

## Which ports should receive IGMP messages?

On a Catalyst switch, mark the port that leads to the multicast router on each
VLAN. Enable immediate leave only where each receiver port has one listener.
A second listener behind the same port could lose traffic when the first leaves.

```text
ip igmp snooping
ip igmp snooping vlan 125 mrouter interface GigabitEthernet1/0/2
ip igmp snooping vlan 125 immediate-leave
ip igmp snooping vlan 126 mrouter interface GigabitEthernet1/0/2
no ip igmp snooping vlan 126 immediate-leave
```

Rosetta keeps the router ports and leave behavior under each `snooping-vlan`.
The `no` form sets `configured` to false for that static router port. Dynamic
discovery can still learn it. Check reports, leaves, queries and nonmember
traffic on the actual VLANs. See the [IOS switch guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_1_e/configuration/guide/scg3750x/swigmp.html),
[IOS XE router port reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html) and [IOS XE immediate leave example](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/configuration_guide/ip_mcast_rtng/b_26x_ip_mcast_rtng_9300_cg.pdf#page=116).

The [C-NIM module guide](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html) discusses IPv4 snooping and
refers to a Catalyst switch guide. The [ten C-NIM test cases](../fixtures/supplements/iosxe-sdwan-cnim-igmp.json)
use standalone IOS XE syntax for comparison. Rosetta keeps these out of the
managed CLI until a supported Manager workflow, generated preview and actual
module results are available.

## Coverage and sources

| Profile | Modeled subset | Items to verify on target |
| --- | --- | --- |
| Classic IOS | [IPv4 PIM](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960xr/software/15_2_6_e/configuration_guide/b_1526e_consolidated_2960xr_cg/m_1522e_mc_config_basic_ip_multicast_routing_cg.html), IGMP, SSM, explicit routing, static RP and MSDP. [MVPN](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipmulti_mvpn/configuration/15-mt/imc-mvpn-15-mt-book/imc_cfg_mc_vpn.pdf) adds distributed routing, the VRF default MDT and the BGP IPv4 MDT selector. | Confirm the release, VRF membership, group ACL and neighbor activation. Selecting the BGP family alone establishes no neighbor. |
| Autonomous IOS XE | [Global and VRF PIM](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_basic_cfg-0.html), IGMP, MSDP and selected [Catalyst 9300 VLAN querier settings](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html). | Querier state, version, address, response, expiry and topology change settings have distinct leaves. Check VLAN presence, source uniqueness and querier election. |
| Managed IOS XE | [Qualified DNS SSM mapping](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E09089F4-4E9C-4AE3-AAF7-A4823D98D3FA__GUID-B8145A74-9697-4458-BAC1-CED2817A5A67), plus [service VPN multicast, replicator and MSDP interworking](sdwan-multicast.md). | Check Manager preview, release, service VPN placement, topology, SSM mapping enablement and deployment on an onboarded cEdge. |
| NX-OS | [PIM, IGMP](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/multicast-ctwg/cisco-n9000-series-nx-os-multicast-routing-configuration-guide-release-10-7-x/g_configuring-pim-and-pim6.html), MSDP, VLAN snooping and ordered [MVPN feature selection](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/label-switching/cisco-nexus-9000-series-nx-os-label-switching-configuration-guide-release-105x/m-configuring-mvpns.pdf#page=7). | A feature command says nothing about the line card, MPLS license, distribution tree or forwarding. |
| IOS XR | [IPv4 PIM and VRF trees](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/multicast/25xx/configuration/guide/b-mcast-cg-25xx-ncs540/implementing-multicast.html), static and candidate RPs, group ACLs, IGMP, MLD, MSDP and [L2VPN snooping profiles](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/multicast/25xx/configuration/guide/b-multicast-cg-cisco8k-r25xx/m-implementing-layer-2-multicast.html). | Verify PIM scope, MDT range, source loopback, bridge-domain binding and address family for the exact chassis. IPv6 PIM router configuration remains outside this profile. |
| EOS | [PIM](https://www.arista.com/en/um-eos/eos-protocol-independent-multicast), [IGMP and snooping](https://www.arista.com/en/um-eos/eos-igmp-and-igmp-snooping) and [MSDP](https://www.arista.com/en/um-eos/eos-multicast-source-discovery-protocol-msdp). | See the [multicast run](../fixtures/captures/eos/multicast/) and [compatibility runs](../fixtures/captures/eos/compat/). Verify peer election, receiver state and ASIC replication. |
| VyOS | [PIM and IGMP](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html), [PIM6 and MLD](https://docs.vyos.io/en/latest/configuration/protocols/pim6.html), interface controls, IGMP proxy, bridge snooping and static multicast routes. | See the [rolling image commit failure and retry](../fixtures/captures/vyos/multicast/). Verify the renderer, kernel state, RPF, joins and receiver traffic. |
| SONiC | The independent [FRR management profile](sonic-frr.md) covers selected CONFIG_DB PIM and IGMP tables. | Check database, daemon output and SAI/ASIC state separately. |

## Using the checks

`parse` and `translate` preserve the modeled fields within a profile. A second parse checks for lost fields. `check_device` also checks local VRF, interface, ACL, feature and snooping references. Partial examples may lack those dependencies. The CLI extensions use complete-subtree comparison on merge. A change to an existing multicast subtree requires review of the complete desired configuration.

IGMP response times on VyOS use deciseconds. MLD response times use milliseconds. The [pinned PIM6 template](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/frr/pim6d.frr.j2#L30-L38) converts the response and last-member intervals. The response conversion failed on the lab image. Offline checks flag both the observed failure risk and the separate, unverified last-member conversion.

Use the [qualification matrix](../inventory/qualification.md) for evidence levels. A selected configuration readback leaves packet delivery, convergence, resource use, persistence, upgrade behavior and failover open.
