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

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Hostname | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L1899) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1938) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L136) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1995) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | C | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2162) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | ? | — | — | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | C | — | — | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | C | — | — | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | C | — | — | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | C | — | — | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | C | — | — | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | C | — | — | Legacy hosts, named groups, deadtime and command authorization |
| SSH | C | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L2110) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L339) | Version, source filtering, idle timeout, host key references and algorithms |
| TLS and trust | C | — | — | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | C | — | — | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | Standby supervisor, SSO, NSF and switchover on redundant hardware |
| Boot and upgrade | C | — | — | Image variables, install/boot modes, rollback, ISSU, warm restart |
| Configuration transactions | C | — | — | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | ? | — | — | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | C | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | C | — | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| NETCONF | C | — | — | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | C | — | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | C | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | C | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | C | — | — | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Syslog | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2123) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L73) | Buffer, severity, facility, remote transport, VRF, timestamps and rate limit |
| SNMP | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1969) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L346) | v2c/v3, views, groups, contexts, trap targets, informs and source |
| NetFlow and IPFIX | C | — | — | Records, exporters, caches, sampling, templates and direction |
| sFlow | ? | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | ? | — | — | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | C | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | C | — | — | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Ethernet identity | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2249) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2306) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2192) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L48) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | — | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | ? | — | — | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | ? | — | — | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | ? | — | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | ? | — | — | Stack member IDs, priorities, virtual chassis, VDC and module provisioning |
| Link detection | ? | — | — | Carrier delay, debounce, dampening, UDLD, errdisable and recovery |
| Loopback | C | — | — | Numbered, host routes, secondary addresses, VRF, source use |
| Routed Ethernet | C | — | — | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | C | [caveat 92](#source-92) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L1833) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | ? | — | — | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | C | — | — | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | C | — | — | Active/passive, fast/slow, priority, max bundle, suspend and bypass |
| PAgP | ? | — | — | Desirable, auto, non-silent and negotiated suspension |
| Serial and WAN | H | — | — | Clocking, HDLC, PPP, multilink, Frame Relay and line coding |
| Cellular | H | — | — | LTE/5G, APN, SIM profile, signal and failover |
| Wi-Fi | H | — | — | SSID mapping, radios, channel, encryption references and client isolation |

## Switching

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| VLAN database | C | — | — | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | C | — | — | Untagged PVID, voice, auxiliary, access fallback and default VLAN |
| Trunk VLANs | C | — | — | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | C | — | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L157) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | ? | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | ? | — | — | Isolated, community, promiscuous, associations and trunk mapping |
| Bridging and FDB | C | — | — | Bridge groups, STP domains, aging, static MAC and unknown unicast |
| STP | C | — | — | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | ? | — | — | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Storm control | ? | — | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | C | — | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | C | — | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L2021) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | ? | — | — | vPC domain, peer link, keepalive, MLAG, ICCP, consistency checks |
| Fabric extenders | - | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing |
| TRILL and FabricPath | - | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | - | — | — | FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | ? | — | — | Sticky/static secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | C | — | — | Authenticator, bypass, multi-auth, guest VLAN, CoA and fallback ACL |
| DHCP snooping | ? | — | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | — | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | ? | — | — | RA guard, DHCPv6 guard, ND inspection, source guard and device tracking |

## IP

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Global IPv4 routing | ? | — | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | — | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2344) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2407) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | C | — | — | Static ARP/ND, proxy ARP, timeouts, RA interval, flags and prefix lifetimes |
| VRF and route leaking | C | — | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L2449) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | C | — | — | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | C | — | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L115) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | C | — | — | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | C | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | C | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | C | — | — | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | ? | — | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | C | — | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L122) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | — | Port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | C | — | — | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | C | — | — | Redirects, unreachables, rate limits, fragmentation and PMTUD |

## Routing

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Static routes | C | [documented 65](#source-65) | [Vector 9](../../fixtures/typed/iosxe_sdwan.json#L2550) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L101) | v4/v6, default, recursive, discard, distance, tag, name, track and VRF |
| Policy-based routing | C | — | — | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | C | — | — | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | C | — | — | Single/multihop, echo, timers, demand mode, profiles and protocol binding |
| RIP and RIPng | ? | — | — | Versions, default origination, authentication, passive, offset and timers |
| EIGRP | C | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication |
| OSPFv2 | C | — | [Vector 6](../../fixtures/typed/iosxe_sdwan.json#L1305) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L94) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | C | — | — | AF IPv4/IPv6, instances, per-link enablement and IPsec authentication |
| OSPF areas | C | — | — | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | C | — | — | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | ? | — | — | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | ? | — | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection |
| Redistribution | C | — | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L171) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | C | — | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L1666) · [Strict 6](../../fixtures/research/iosxe_sdwan.json#L52) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | C | — | — | Standard, expanded, extended, large, regex, exact and additive |
| AS path lists | C | — | — | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | C | — | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L1510) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L241) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L262) | Sequence, match groups, set actions, continue, call, permit and deny |
| Routing Policy Language | - | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Instance and AS | C | — | — | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2697) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L45) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | C | — | — | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | C | — | — | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | C | — | — | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | C | — | — | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | C | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L59) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L206) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | C | — | — | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | C | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L2769) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L164) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | C | — | — | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | C | — | — | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | ? | — | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | ? | — | — | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | ? | — | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | ? | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| IGMP and MLD | C | — | — | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | C | — | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | C | — | — | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | ? | — | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | ? | — | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| MPLS forwarding | ? | — | — | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | ? | — | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | ? | — | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | ? | — | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | ? | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | ? | — | — | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | ? | — | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | ? | — | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | — | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | ? | — | — | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| GRE and IP tunnels | C | — | — | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | ? | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | ? | — | — | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists |
| EVPN | ? | — | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB and suppression |
| EVPN multihoming | ? | — | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | C | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | ? | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings |

## Security

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Standard IPv4 ACLs | C | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | C | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L3) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | C | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L200) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | ? | — | — | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | C | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L148) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | C | — | — | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | C | — | — | Zones, pairs, state, inspect, default actions, groups, logs and session timeouts |
| Threat and content policy | C | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | C | [caveat 53](#source-53) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L57) | MKA, pre-shared key references, EAP, cipher suite, SCI, confidentiality and replay |
| MACsec forwarding | H | [caveat 53](#source-53) | [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L66) | Key rollover, peer fallback, encrypted packet counters, replay drops and line rate |
| IPsec and IKE | C | — | — | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD and rekey |
| Remote access | C | — | — | PPP, L2TP, SSL, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | C | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| PPPoE and subscribers | C | — | — | Server/client, discovery, session limits, virtual template, RADIUS and accounting |
| BNG and service policies | ? | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Classification | C | — | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L129) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | C | — | — | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | C | — | — | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | C | — | — | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | — | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | ? | — | — | PFC, watchdog, pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | ? | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Mode and onboarding | C | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L397) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L3) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L3) | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | C | — | — | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | C | — | [Vector 29](../../fixtures/typed/iosxe_sdwan.json#L423) · [Strict 4](../../fixtures/research/iosxe_sdwan.json#L10) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L192) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L12) | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | C | — | — | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | C | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L24) | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | C | — | [Vector 14](../../fixtures/typed/iosxe_sdwan.json#L1061) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L38) | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | C | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L1045) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L21) | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | C | — | — | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | C | — | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L30) | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | C | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L1422) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L39) | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | C | — | — | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | C | — | — | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | C | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L80) | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | C | — | — | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | C | — | — | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | C | — | — | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |

## Platform

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| NX-OS feature activation | - | — | — | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
| IOS XR hierarchy | - | — | — | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | - | — | — | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |

## Scale

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Device resource behavior | H | — | — | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | C | — | — | Boot order, concurrent management, failover, restart, rollback and route convergence |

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
