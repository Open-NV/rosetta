# First-hop redundancy

The [feature inventory](../inventory/README.md) distinguishes protocol applicability, virtual test plans and local observations. The 27 initial first-hop examples are offline tests derived from platform guides. Each has a source and release assumptions in [the research register](../inventory/coverage.md). No election, gratuitous ARP, neighbor advertisement, forwarding or failover was observed for these cases.

| Profile | Selected operations | Scope |
|---|---|---|
| Classic IOS and autonomous XE | Standby groups and versions, VRRP IPv4, GLBP load balancing, weighting, timers and interface tracking | [IOS HSRPv2](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/configuration/15-mt/fhp-15-mt-book/fhp-hsrp-v2.html) and [IOS XE HSRPv2](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_fhp-hsrp-v2.html). XE also has separate VRRP address-family forms. |
| Controller-managed XE | Selected IPv4 standby groups, VRRP interface address families with a primary virtual address, selected IPv6 additional addresses, priority, preempt delay and advertisement timer | The [qualified command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrrp.html) makes a VRRP-only statement, but the [HSRP chapter](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-hsrp-commands.html) explicitly introduces standby commands in 17.7.1a. Treat platform, release and Manager qualification separately. GLBP is unresolved. Verify [interface options](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) and Manager preview before deployment. |
| Nexus NX-OS | Explicit activation of HSRP, VRRPv3 or [Nexus 7000 GLBP](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/unicast/config/cisco_nexus7000_unicast_routing_config_guide_8x/configuring_glbp.html), SVIs, profile-specific tracking and timers | GLBP uses group submode under the interface. The 8.x guide specifies group IDs 0–1024. Check release, VDC, SVI activation, L2 VLAN state, vPC and track-object prerequisites. [Nexus examples](../fixtures/research/nxos.json) |
| IOS XR | Separate router hierarchies, selected interface and group forms, IPv6 link-local autoconfiguration, priority, preempt delay and tracked interfaces | Use the session reader for a single final commit. Strict rendering emits only the candidate. The [ASR 9000 guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-hsrp.html) excludes GLBP on that hardware. |
| EOS | Shared VRID, IPv4 version selection, explicit IPv4 or IPv6 virtual addresses and named tracking | [The IPv4 version command](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) only selects the IPv4 version. IPv6 runs version 3. Supply tracked objects separately. |
| VyOS | Named VRRP groups, address/prefix, unicast peer, source, tracking and preemption | [VyOS 1.5](https://docs.vyos.io/en/1.5/configuration/highavailability/) and the pinned rolling path catalog. Verify keepalived behavior separately. |
| Community SONiC | CONFIG_DB VRRP and VRRP6 groups on VLAN, Ethernet or PortChannel interfaces | [Upstream adaptation design](https://github.com/sonic-net/SONiC/blob/master/doc/vrrp/VRRP_Adaptation_HLD.md). Confirm the image implements this design before use. |

## Interpretation

Rosetta uses interface groups keyed by protocol, group number and family. Configuration on another profile needs explicit review. Autonomous IOS VRRP advertisement values in seconds stay distinct from address-family values in milliseconds. The same group number may appear under independent IPv4 and IPv6 contexts. Named VyOS groups retain their interface, VRID and prefixes. XR router-level groups retain protocol, interface, family and number. Object references can refer to separately supplied definitions. A parsed fragment cannot establish that these dependencies are present.

The strict subset requires explicit virtual addresses, or XR IPv6 link-local autoconfiguration. High HSRP numbers require an explicit version 2 where appropriate. Unsupported authentication, implicit defaults, tracking variants and timer encodings remain outside the profile. Real limits vary across platforms, releases and hardware.

## Lab work outstanding

Test each group against a compatible peer with identical virtual IPs and a separate client. Record roles, MAC ownership, reachability and packet loss during uplink failure, preemption delay, restoration and restart. Check both address families independently. For GLBP, exercise multiple clients and compare actual forwarder selection before and after weight changes. A single-guest CLI readback cannot establish these properties.

## SONiC adaptation design

The keyed list `routing/sonic-vrrp` keeps the interface, family and VRID distinct.
The mandatory `vrid` must match the composite key. Address order and masks survive round trips. The design describes bare addresses and lowercase flags, while its examples include prefixes and title-case flags. Both forms have regression cases.
The [initial database test](../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-vrrp-ipv4-configdb.json) used one bare IPv4 address. It verifies only the projected fields in Redis.

The profile accepts priority 1–254. Test address ownership, virtual MAC programming and peer failover separately. VRRP6 omits the version selector. For version 3, the profile limits whole-second advertisements to 40 seconds to fit the [12-bit centisecond field](https://www.rfc-editor.org/rfc/rfc9568.html#section-5.2.7). The database design defaults to version 3 when omitted. Track rows and vendor CLI dialects remain outside this adapter.
