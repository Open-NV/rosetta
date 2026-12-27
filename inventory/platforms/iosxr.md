# IOS XR

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxr.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [IOS XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed XRd.

Of 203 feature families, **47** have primary examples, **25** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 2 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 85 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 46 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 16 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 23 | Unresolved applicability or lab path. Do not assume support. |
| - | 31 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Hostname | V | — | [Vector 3](../../fixtures/typed/iosxr.json#L1099) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1138) · [Strict 1](../../fixtures/research/iosxr.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1195) · [Strict 1](../../fixtures/research/iosxr.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | [Candidate 1](../../fixtures/research/iosxr.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | — | [Vector 5](../../fixtures/typed/iosxr.json#L1247) · [Candidate 1](../../fixtures/research/iosxr.json#L122) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | — | — | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | — | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | — | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | — | — | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | — | — | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | — | — | Legacy hosts, named groups, deadtime and command authorization |
| SSH | V | — | [Vector 1](../../fixtures/typed/iosxr.json#L1234) · [Candidate 1](../../fixtures/research/iosxr.json#L339) | Version, source filtering, idle timeout, host key references and algorithms |
| TLS and trust | P | — | — | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | — | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | Standby supervisor, SSO, NSF and switchover on redundant hardware |
| Boot and upgrade | P | — | — | Image variables, install/boot modes, rollback, ISSU, warm restart |
| Configuration transactions | V | — | [Candidate 1](../../fixtures/research/iosxr.json#L66) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | P | — | — | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| NETCONF | V | — | — | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | P | — | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | — | [Inspect 4](../../fixtures/research/iosxr.json#L73) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Syslog | V | — | [Candidate 2](../../fixtures/research/iosxr.json#L129) | Buffer, severity, facility, remote transport, VRF, timestamps and rate limit |
| SNMP | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1169) · [Candidate 1](../../fixtures/research/iosxr.json#L346) · [Inspect 1](../../fixtures/research/iosxr.json#L136) | v2c/v3, views, groups, contexts, trap targets, informs and source |
| NetFlow and IPFIX | P | — | — | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | — | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | — | — | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Ethernet identity | V | — | [Vector 3](../../fixtures/typed/iosxr.json#L1404) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1461) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | [Vector 3](../../fixtures/typed/iosxr.json#L1347) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L48) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L21) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | — | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L12) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | ? | — | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | — | Stack member IDs, priorities, virtual chassis, VDC and module provisioning |
| Link detection | P | — | [Plan 1](../../fixtures/hardware/iosxr.json#L39) | Carrier delay, debounce, dampening, UDLD, errdisable and recovery |
| Loopback | V | — | [Candidate 1](../../fixtures/research/iosxr.json#L206) | Numbered, host routes, secondary addresses, VRF, source use |
| Routed Ethernet | V | — | — | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 94](#source-94) · [caveat 95](#source-95) | [Vector 3](../../fixtures/typed/iosxr.json#L1033) · [Candidate 1](../../fixtures/research/iosxr.json#L10) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | — | — | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | — | [Candidate 2](../../fixtures/research/iosxr.json#L52) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | — | — | Active/passive, fast/slow, priority, max bundle, suspend and bypass |
| PAgP | ? | — | — | Desirable, auto, non-silent and negotiated suspension |
| Serial and WAN | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L75) | Clocking, HDLC, PPP, multilink, Frame Relay and line coding |
| Cellular | - | — | — | LTE/5G, APN, SIM profile, signal and failover |
| Wi-Fi | - | — | — | SSID mapping, radios, channel, encryption references and client isolation |

## Switching

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| VLAN database | P | — | — | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | ? | — | — | Untagged PVID, voice, auxiliary, access fallback and default VLAN |
| Trunk VLANs | P | — | — | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | P | — | — | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | ? | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | ? | — | — | Isolated, community, promiscuous, associations and trunk mapping |
| Bridging and FDB | V | — | — | Bridge groups, STP domains, aging, static MAC and unknown unicast |
| STP | ? | — | — | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | ? | — | — | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Storm control | P | — | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | V | — | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | — | [Vector 1](../../fixtures/typed/iosxr.json#L1221) · [Candidate 1](../../fixtures/research/iosxr.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | P | — | — | vPC domain, peer link, keepalive, MLAG, ICCP, consistency checks |
| Fabric extenders | ? | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing |
| TRILL and FabricPath | - | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | ? | — | — | Sticky/static secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | ? | — | — | Authenticator, bypass, multi-auth, guest VLAN, CoA and fallback ACL |
| DHCP snooping | P | — | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | — | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | ? | — | — | RA guard, DHCPv6 guard, ND inspection, source guard and device tracking |

## IP

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Global IPv4 routing | ? | — | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | — | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | — | [Vector 3](../../fixtures/typed/iosxr.json#L1499) · [Candidate 1](../../fixtures/research/iosxr.json#L3) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1562) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | — | — | Static ARP/ND, proxy ARP, timeouts, RA interval, flags and prefix lifetimes |
| VRF and route leaking | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1604) · [Inspect 2](../../fixtures/research/iosxr.json#L59) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | P | — | — | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | — | — | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | P | — | — | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | ? | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | V | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | — | — | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | V | — | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | — | — | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L93) | Port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | — | — | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | — | — | Redirects, unreachables, rate limits, fragmentation and PMTUD |

## Routing

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Static routes | V | — | [Vector 6](../../fixtures/typed/iosxr.json#L1641) | v4/v6, default, recursive, discard, distance, tag, name, track and VRF |
| Policy-based routing | P | — | — | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | — | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | — | [Inspect 1](../../fixtures/research/iosxr.json#L143) | Single/multihop, echo, timers, demand mode, profiles and protocol binding |
| RIP and RIPng | V | — | — | Versions, default origination, authentication, passive, offset and timers |
| EIGRP | P | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication |
| OSPFv2 | V | — | [Vector 5](../../fixtures/typed/iosxr.json#L670) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | — | — | AF IPv4/IPv6, instances, per-link enablement and IPsec authentication |
| OSPF areas | V | — | [Candidate 1](../../fixtures/research/iosxr.json#L38) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | — | [Inspect 1](../../fixtures/research/iosxr.json#L150) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | — | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection |
| Redistribution | V | — | — | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | — | [Vector 7](../../fixtures/typed/iosxr.json#L880) · [Strict 5](../../fixtures/research/iosxr.json#L17) · [Candidate 1](../../fixtures/research/iosxr.json#L164) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | — | — | Standard, expanded, extended, large, regex, exact and additive |
| AS path lists | V | — | — | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | - | — | — | Sequence, match groups, set actions, continue, call, permit and deny |
| Routing Policy Language | V | — | [Vector 6](../../fixtures/typed/iosxr.json#L783) · [Strict 4](../../fixtures/research/iosxr.json#L24) · [Candidate 2](../../fixtures/research/iosxr.json#L157) · [Inspect 1](../../fixtures/research/iosxr.json#L262) | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Instance and AS | V | — | — | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | — | [Vector 3](../../fixtures/typed/iosxr.json#L1737) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | — | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | — | — | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | — | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | — | [Inspect 1](../../fixtures/research/iosxr.json#L31) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | [Inspect 1](../../fixtures/research/iosxr.json#L178) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | — | [Vector 2](../../fixtures/typed/iosxr.json#L1809) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | — | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | — | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | V | — | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | — | — | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | — | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| IGMP and MLD | V | — | — | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | — | — | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| MPLS forwarding | V | — | — | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | — | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | V | — | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | T | [vendor-pass 21](#source-21) | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | V | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | T | [vendor-pass 21](#source-21) | — | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | V | — | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | V | — | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | V | — | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L84) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| GRE and IP tunnels | V | — | — | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | - | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | P | — | — | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists |
| EVPN | V | — | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB and suppression |
| EVPN multihoming | V | — | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | ? | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings |

## Security

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | [Strict 2](../../fixtures/research/iosxr.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | — | [Vector 4](../../fixtures/typed/iosxr.json#L3) · [Strict 3](../../fixtures/research/iosxr.json#L283) · [Candidate 1](../../fixtures/research/iosxr.json#L45) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | — | [Vector 4](../../fixtures/typed/iosxr.json#L200) · [Strict 2](../../fixtures/research/iosxr.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | — | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | — | [Vector 4](../../fixtures/typed/iosxr.json#L148) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | — | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | ? | — | — | Zones, pairs, state, inspect, default actions, groups, logs and session timeouts |
| Threat and content policy | - | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | — | [Vector 14](../../fixtures/typed/iosxr.json#L397) · [Candidate 3](../../fixtures/research/iosxr.json#L101) | MKA, pre-shared key references, EAP, cipher suite, SCI, confidentiality and replay |
| MACsec forwarding | H | — | [Plan 2](../../fixtures/hardware/iosxr.json#L57) | Key rollover, peer fallback, encrypted packet counters, replay drops and line rate |
| IPsec and IKE | P | — | — | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD and rekey |
| Remote access | P | — | — | PPP, L2TP, SSL, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | ? | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| PPPoE and subscribers | P | — | — | Server/client, discovery, session limits, virtual template, RADIUS and accounting |
| BNG and service policies | P | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Classification | P | — | [Inspect 1](../../fixtures/research/iosxr.json#L199) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | — | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | — | — | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | — | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | — | [Plan 1](../../fixtures/hardware/iosxr.json#L30) | PFC, watchdog, pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Mode and onboarding | - | — | — | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | - | — | — | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | - | — | — | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | - | — | — | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | - | — | — | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | - | — | — | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | - | — | — | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | - | — | — | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | - | — | — | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | - | — | — | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | - | — | — | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | - | — | — | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | - | — | — | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | - | — | — | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | - | — | — | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | - | — | — | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |

## Platform

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| NX-OS feature activation | - | — | — | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
| IOS XR hierarchy | V | — | — | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | - | — | — | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |

## Scale

| Feature | Plan | Image or platform evidence | Examples | Variations to investigate |
|---|---|---|---|---|
| Device resource behavior | H | — | — | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Image and platform evidence

### Source 21

**vendor-pass** · [CML 2.9 XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/)

CML sample MPLS VPN cases. No claim of physical forwarding rates.

### Source 94

**documented** · [NCS 6000 XR 7.0](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=100)

Retain the documented dot1q vlan form. Do not generalize this form to all XR releases and families.

### Source 95

**caveat** · [ASR 9000 interface command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/vlan-subinterface-commands.pdf#page=2)

Cisco notes that encapsulation dot1q replaced dot1q vlan on this product line. Preserve the original spelling as an explicit choice.
