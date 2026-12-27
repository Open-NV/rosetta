# Controller-managed IOS XE cEdge

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxe_sdwan.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Catalyst 8000V SD-WAN](https://software.cisco.com/download/home/286327102/type) plus managed lab.

Of 203 feature families, **43** have primary examples, **34** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| P | 1 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| C | 121 | Controller-managed. Use an onboarded virtual cEdge and compatible Manager and control components. A standalone CLI cannot prove policy delivery. |
| H | 10 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 58 | Unresolved applicability or lab path. Do not assume support. |
| - | 13 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | C | — | [Path](../schema/search.md#match-143) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L1899) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | C | — | [Path](../schema/search.md#match-144) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1938) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L136) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | C | — | [Path](../schema/search.md#match-145) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1995) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | C | — | [Path](../schema/search.md#match-146) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | C | — | [Path](../schema/search.md#match-147) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2162) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | ? | — | [Path](../schema/search.md#match-148) | — | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | C | — | — | — | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | C | — | [Path](../schema/search.md#match-149) | — | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | C | — | [Path](../schema/search.md#match-150) | — | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | C | — | [Path](../schema/search.md#match-151) | — | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | C | — | [Path](../schema/search.md#match-152) | — | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | C | — | [Path](../schema/search.md#match-153) | — | Legacy hosts, named groups, deadtime and command authorization |
| SSH | C | — | [Path](../schema/search.md#match-154) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L2110) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L339) | Version, source filtering, idle timeout, host key references and algorithms |
| TLS and trust | C | — | [Path](../schema/search.md#match-155) | — | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | C | — | [Path](../schema/search.md#match-156) | — | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | [Path](../schema/search.md#match-157) | — | Standby supervisor, SSO, NSF and switchover on redundant hardware |
| Boot and upgrade | C | — | [Path](../schema/search.md#match-158) | — | Image variables, install/boot modes, rollback, ISSU, warm restart |
| Configuration transactions | C | — | [Path](../schema/search.md#match-159) | — | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | ? | — | — | — | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | C | — | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | C | — | [Path](../schema/search.md#match-160) | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | C | — | — | — | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | C | — | [Path](../schema/search.md#match-161) | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | C | — | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | C | — | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | C | — | — | — | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | C | — | [Path](../schema/search.md#match-162) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2123) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L73) | Buffer, severity, facility, remote transport, VRF, timestamps and rate limit |
| SNMP | C | — | [Path](../schema/search.md#match-163) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1969) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L346) | v2c/v3, views, groups, contexts, trap targets, informs and source |
| NetFlow and IPFIX | C | — | [Path](../schema/search.md#match-164) | — | Records, exporters, caches, sampling, templates and direction |
| sFlow | ? | — | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | ? | — | [Path](../schema/search.md#match-165) | — | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | C | — | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | C | — | [Path](../schema/search.md#match-166) | — | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | — | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | [Path](../schema/search.md#match-167) | — | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | C | — | [Path](../schema/search.md#match-168) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2249) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | C | — | [Path](../schema/search.md#match-169) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2306) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | C | — | [Path](../schema/search.md#match-170) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2192) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Path](../schema/search.md#match-171) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L48) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-172) | — | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | ? | — | [Path](../schema/search.md#match-173) | — | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | ? | — | [Path](../schema/search.md#match-174) | — | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | ? | — | [Path](../schema/search.md#match-175) | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | ? | — | [Path](../schema/search.md#match-176) | — | Stack member IDs, priorities, virtual chassis, VDC and module provisioning |
| Link detection | ? | — | [Path](../schema/search.md#match-177) | — | Carrier delay, debounce, dampening, UDLD, errdisable and recovery |
| Loopback | C | — | [Path](../schema/search.md#match-178) | — | Numbered, host routes, secondary addresses, VRF, source use |
| Routed Ethernet | C | — | — | — | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | C | [caveat 92](#source-92) | [Path](../schema/search.md#match-179) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L1833) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | ? | — | [Path](../schema/search.md#match-180) | — | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | C | — | [Path](../schema/search.md#match-181) | — | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | C | — | [Path](../schema/search.md#match-182) | — | Active/passive, fast/slow, priority, max bundle, suspend and bypass |
| PAgP | ? | — | [Path](../schema/search.md#match-183) | — | Desirable, auto, non-silent and negotiated suspension |
| Serial and WAN | H | — | [Path](../schema/search.md#match-184) | — | Clocking, HDLC, PPP, multilink, Frame Relay and line coding |
| Cellular | H | — | [Path](../schema/search.md#match-185) | — | LTE/5G, APN, SIM profile, signal and failover |
| Wi-Fi | H | — | [Path](../schema/search.md#match-186) | — | SSID mapping, radios, channel, encryption references and client isolation |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | C | — | [Path](../schema/search.md#match-187) | — | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | C | — | [Path](../schema/search.md#match-188) | — | Untagged PVID, voice, auxiliary, access fallback and default VLAN |
| Trunk VLANs | C | — | [Path](../schema/search.md#match-189) | — | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | C | — | [Path](../schema/search.md#match-190) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L157) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | ? | — | [Path](../schema/search.md#match-191) | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | ? | — | [Path](../schema/search.md#match-192) | — | Isolated, community, promiscuous, associations and trunk mapping |
| Bridging and FDB | C | — | [Path](../schema/search.md#match-193) | — | Bridge groups, STP domains, aging, static MAC and unknown unicast |
| STP | C | — | [Path](../schema/search.md#match-194) | — | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | ? | — | [Path](../schema/search.md#match-195) | — | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Storm control | ? | — | [Path](../schema/search.md#match-196) | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | C | — | [Path](../schema/search.md#match-197) | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | C | — | [Path](../schema/search.md#match-198) | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L2021) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | ? | — | — | — | vPC domain, peer link, keepalive, MLAG, ICCP, consistency checks |
| Fabric extenders | - | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | - | — | — | — | FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | ? | — | [Path](../schema/search.md#match-199) | — | Sticky/static secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | C | — | [Path](../schema/search.md#match-200) | — | Authenticator, bypass, multi-auth, guest VLAN, CoA and fallback ACL |
| DHCP snooping | ? | — | [Path](../schema/search.md#match-201) | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | — | [Path](../schema/search.md#match-202) | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | ? | — | — | — | RA guard, DHCPv6 guard, ND inspection, source guard and device tracking |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | ? | — | [Path](../schema/search.md#match-203) | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | — | [Path](../schema/search.md#match-204) | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | C | — | [Path](../schema/search.md#match-205) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2344) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | C | — | [Path](../schema/search.md#match-206) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2407) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | C | — | [Path](../schema/search.md#match-207) | — | Static ARP/ND, proxy ARP, timeouts, RA interval, flags and prefix lifetimes |
| VRF and route leaking | C | — | [Path](../schema/search.md#match-208) | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L2449) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | C | — | [Path](../schema/search.md#match-209) | — | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | C | — | [Path](../schema/search.md#match-210) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L115) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | C | — | [Path](../schema/search.md#match-211) | — | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | C | — | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | C | — | [Path](../schema/search.md#match-212) | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | C | — | [Path](../schema/search.md#match-213) | — | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | — | [Path](../schema/search.md#match-214) | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | ? | — | — | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | C | — | [Path](../schema/search.md#match-215) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L122) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | — | [Path](../schema/search.md#match-216) | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | [Path](../schema/search.md#match-217) | — | Port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | C | — | [Path](../schema/search.md#match-218) | — | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | C | — | [Path](../schema/search.md#match-219) | — | Redirects, unreachables, rate limits, fragmentation and PMTUD |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | C | [documented 65](#source-65) | [Path](../schema/search.md#match-220) | [Vector 9](../../fixtures/typed/iosxe_sdwan.json#L2550) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L101) | v4/v6, default, recursive, discard, distance, tag, name, track and VRF |
| Policy-based routing | C | — | [Path](../schema/search.md#match-221) | — | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | C | — | — | — | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | C | — | [Path](../schema/search.md#match-222) | — | Single/multihop, echo, timers, demand mode, profiles and protocol binding |
| RIP and RIPng | ? | — | [Path](../schema/search.md#match-223) | — | Versions, default origination, authentication, passive, offset and timers |
| EIGRP | C | — | [Path](../schema/search.md#match-224) | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication |
| OSPFv2 | C | — | [Path](../schema/search.md#match-225) | [Vector 6](../../fixtures/typed/iosxe_sdwan.json#L1305) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L94) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | C | — | [Path](../schema/search.md#match-226) | — | AF IPv4/IPv6, instances, per-link enablement and IPsec authentication |
| OSPF areas | C | — | [Path](../schema/search.md#match-227) | — | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | C | — | — | — | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | ? | — | [Path](../schema/search.md#match-228) | — | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | ? | — | [Path](../schema/search.md#match-229) | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection |
| Redistribution | C | — | [Path](../schema/search.md#match-230) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L171) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | C | — | [Path](../schema/search.md#match-231) | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L1666) · [Strict 6](../../fixtures/research/iosxe_sdwan.json#L52) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | C | — | [Path](../schema/search.md#match-232) | — | Standard, expanded, extended, large, regex, exact and additive |
| AS path lists | C | — | [Path](../schema/search.md#match-233) | — | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | C | — | [Path](../schema/search.md#match-234) | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L1510) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L241) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L262) | Sequence, match groups, set actions, continue, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | C | — | [Path](../schema/search.md#match-235) | — | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | C | — | [Path](../schema/search.md#match-236) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2697) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L45) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | C | — | [Path](../schema/search.md#match-237) | — | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | C | — | [Path](../schema/search.md#match-238) | — | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | C | — | — | — | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | C | — | [Path](../schema/search.md#match-239) | — | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L59) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L206) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | C | — | [Path](../schema/search.md#match-240) | — | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | C | — | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2769) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L164) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | C | — | [Path](../schema/search.md#match-241) | — | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | C | — | [Path](../schema/search.md#match-242) | — | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | ? | — | [Path](../schema/search.md#match-243) | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | ? | — | — | — | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | ? | — | [Path](../schema/search.md#match-244) | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | ? | — | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | C | — | [Path](../schema/search.md#match-245) | — | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | C | — | [Path](../schema/search.md#match-246) | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | C | — | [Path](../schema/search.md#match-247) | — | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | ? | — | [Path](../schema/search.md#match-248) | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | ? | — | [Path](../schema/search.md#match-249) | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | ? | — | [Path](../schema/search.md#match-250) | — | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | ? | — | [Path](../schema/search.md#match-251) | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | ? | — | [Path](../schema/search.md#match-252) | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | ? | — | [Path](../schema/search.md#match-253) | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | ? | — | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | ? | — | [Path](../schema/search.md#match-254) | — | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | ? | — | [Path](../schema/search.md#match-255) | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | ? | — | — | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | — | [Path](../schema/search.md#match-256) | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | ? | — | [Path](../schema/search.md#match-257) | — | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | C | — | [Path](../schema/search.md#match-258) | — | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | ? | — | [Path](../schema/search.md#match-259) | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | ? | — | [Path](../schema/search.md#match-260) | — | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists |
| EVPN | ? | — | [Path](../schema/search.md#match-261) | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB and suppression |
| EVPN multihoming | ? | — | [Path](../schema/search.md#match-262) | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | C | — | [Path](../schema/search.md#match-263) | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | ? | — | [Path](../schema/search.md#match-264) | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | C | — | [Path](../schema/search.md#match-265) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | C | — | [Path](../schema/search.md#match-266) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L3) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | C | — | [Path](../schema/search.md#match-267) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L200) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | ? | — | [Path](../schema/search.md#match-268) | — | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | C | — | [Path](../schema/search.md#match-269) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L148) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | C | — | [Path](../schema/search.md#match-270) | — | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | C | — | [Path](../schema/search.md#match-271) | — | Zones, pairs, state, inspect, default actions, groups, logs and session timeouts |
| Threat and content policy | C | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | C | [caveat 53](#source-53) | [Path](../schema/search.md#match-272) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L57) | MKA, pre-shared key references, EAP, cipher suite, SCI, confidentiality and replay |
| MACsec forwarding | H | [caveat 53](#source-53) | — | [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L66) | Key rollover, peer fallback, encrypted packet counters, replay drops and line rate |
| IPsec and IKE | C | — | [Path](../schema/search.md#match-273) | — | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD and rekey |
| Remote access | C | — | — | — | PPP, L2TP, SSL, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | C | — | [Path](../schema/search.md#match-274) | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| PPPoE and subscribers | C | — | [Path](../schema/search.md#match-275) | — | Server/client, discovery, session limits, virtual template, RADIUS and accounting |
| BNG and service policies | ? | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | C | — | [Path](../schema/search.md#match-276) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L129) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | C | — | — | — | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | C | — | [Path](../schema/search.md#match-277) | — | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | C | — | [Path](../schema/search.md#match-278) | — | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | [Path](../schema/search.md#match-279) | — | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | ? | — | — | — | PFC, watchdog, pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | ? | — | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Mode and onboarding | C | — | [Path](../schema/search.md#match-280) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L397) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L3) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L3) | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | C | — | — | — | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | C | — | — | [Vector 29](../../fixtures/typed/iosxe_sdwan.json#L423) · [Strict 4](../../fixtures/research/iosxe_sdwan.json#L10) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L192) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L12) | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | C | — | — | — | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | C | — | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L24) | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | C | — | [Path](../schema/search.md#match-281) | [Vector 14](../../fixtures/typed/iosxe_sdwan.json#L1061) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L38) | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | C | — | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L1045) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L21) | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | C | — | — | — | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | C | — | — | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L30) | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | C | — | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L1422) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L39) | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | C | — | — | — | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | C | — | — | — | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | C | — | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L80) | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | C | — | — | — | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | C | — | — | — | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | C | — | — | — | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |

## Platform

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NX-OS feature activation | - | — | — | — | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
| IOS XR hierarchy | - | — | — | — | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | - | — | — | — | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | — | — | — | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | C | — | — | — | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Image and platform evidence

### Source 53

**caveat** · [Manager template and edge port](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Selected MKA commands qualified for templates from 17.12.1a. No assertion of virtual forwarding. Verify port capability and both endpoints in physical isolation.

### Source 65

**documented** · [IOS XE Catalyst SD-WAN command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

Qualified IPv4 routes can specify Null0. Check Manager validation, supported releases and actual deployment separately.

### Source 92

**caveat** · [Catalyst SD-WAN qualified PPP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ppp-commands.html)

The qualified PPP example includes tagged encapsulation. Availability depends on the cEdge interface and configuration workflow. Check Manager rendering.
