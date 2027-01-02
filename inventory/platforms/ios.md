# Classic IOS 15.x router and switch

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/ios.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/) and [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/) separately.

Of 212 feature families, **158** have primary examples, **139** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 12 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 76 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 42 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 22 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| X | 6 | Documented limitation of the selected virtual image. This says nothing about all physical SKUs. |
| ? | 19 | Unresolved applicability or lab path. Do not assume support. |
| - | 35 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | — | — | [Vector 3](../../fixtures/typed/ios.json#L1483) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | — | — | [Vector 2](../../fixtures/typed/ios.json#L1522) · [Strict 5](../../fixtures/research/ios.json#L332) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | — | [Vector 2](../../fixtures/typed/ios.json#L1579) · [Strict 1](../../fixtures/research/ios.json#L339) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | — | [Strict 1](../../fixtures/research/ios.json#L346) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [documented 2](#source-2) | — | [Vector 5](../../fixtures/typed/ios.json#L1759) · [Strict 1](../../fixtures/research/ios.json#L122) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | — | [Plan 1](../../fixtures/hardware/ios.json#L129) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | P | — | — | [Strict 1](../../fixtures/research/ios.json#L899) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | — | [Vector 3](../../fixtures/typed/ios.json#L3993) · [Strict 2](../../fixtures/research/ios.json#L906) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | — | [Strict 1](../../fixtures/research/ios.json#L913) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | [documented 2](#source-2) · [documented 953](#source-953) | — | [Strict 24](../../fixtures/research/ios.json#L920) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | [documented 2](#source-2) | — | [Strict 5](../../fixtures/research/ios.json#L1907) · [Inspect 1](../../fixtures/research/ios.json#L143) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | [documented 2](#source-2) | — | [Strict 3](../../fixtures/research/ios.json#L927) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | [documented 2](#source-2) | — | [Vector 1](../../fixtures/typed/ios.json#L1707) · [Strict 1](../../fixtures/research/ios.json#L353) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | — | — | [Strict 1](../../fixtures/research/ios.json#L934) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | — | [Strict 2](../../fixtures/research/ios.json#L1123) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | [Plan 1](../../fixtures/hardware/ios.json#L138) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | — | — | [Strict 2](../../fixtures/research/ios.json#L1130) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | P | — | — | [Strict 5](../../fixtures/research/ios.json#L192) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | [documented 2](#source-2) | — | [Strict 4](../../fixtures/research/ios.json#L941) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | — | — | [Vector 2](../../fixtures/typed/ios.json#L5169) · [Strict 1](../../fixtures/research/ios.json#L1186) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | — | [Vector 1](../../fixtures/typed/ios.json#L4152) · [Plan 10](../../fixtures/hardware/ios.json#L210) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | P | [caveat 411](#source-411) | — | [Vector 2](../../fixtures/typed/ios.json#L3058) · [Strict 3](../../fixtures/research/ios.json#L1326) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | ? | — | — | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | ? | — | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | - | — | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | ? | — | — | — | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | [documented 2](#source-2) | — | [Vector 3](../../fixtures/typed/ios.json#L1720) · [Strict 6](../../fixtures/research/ios.json#L129) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | [documented 2](#source-2) | — | [Vector 2](../../fixtures/typed/ios.json#L1553) · [Strict 15](../../fixtures/research/ios.json#L136) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | [documented 3](#source-3) | — | [Strict 5](../../fixtures/research/ios.json#L164) | Records, exporters, caches, sampling, templates and direction |
| sFlow | H | [caveat 427](#source-427) | — | [Strict 2](../../fixtures/research/ios.json#L1389) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | X | [excluded 11](#source-11) | — | [Strict 1](../../fixtures/research/ios.json#L1536) · [Plan 1](../../fixtures/hardware/ios.json#L75) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | [caveat 1086](#source-1086) | — | [Inspect 5](../../fixtures/research/ios.json#L1137) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | [documented 3](#source-3) | — | [Strict 10](../../fixtures/research/ios.json#L206) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | [Strict 2](../../fixtures/research/ios.json#L1144) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | [Plan 2](../../fixtures/hardware/ios.json#L111) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | — | — | [Vector 3](../../fixtures/typed/ios.json#L1916) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | — | — | [Vector 2](../../fixtures/typed/ios.json#L1973) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | — | [Vector 3](../../fixtures/typed/ios.json#L1859) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [documented 1633](#source-1633) | — | [Plan 5](../../fixtures/hardware/ios.json#L30) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | [caveat 62](#source-62) | — | [Plan 1](../../fixtures/hardware/ios.json#L147) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | [documented 1631](#source-1631) · [documented 1824](#source-1824) | — | [Plan 9](../../fixtures/hardware/ios.json#L102) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | [documented 1125](#source-1125) · [documented 1126](#source-1126) | — | [Plan 7](../../fixtures/hardware/ios.json#L444) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | — | — | [Plan 4](../../fixtures/hardware/ios.json#L21) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | — | [Strict 13](../../fixtures/research/ios.json#L3146) · [Plan 3](../../fixtures/hardware/ios.json#L3) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | — | — | [Strict 16](../../fixtures/research/ios.json#L3664) · [Plan 1](../../fixtures/hardware/ios.json#L48) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | — | — | [Strict 1](../../fixtures/research/ios.json#L885) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | V | [documented 434](#source-434) | — | [Strict 1](../../fixtures/research/ios.json#L1417) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | T | [vendor-pass 10](#source-10) | — | [Strict 1](../../fixtures/research/ios.json#L507) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | T | [vendor-pass 7](#source-7) · [documented 89](#source-89) | — | [Vector 4](../../fixtures/typed/ios.json#L1137) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | — | — | [Strict 3](../../fixtures/research/ios.json#L1151) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | T | [vendor-pass 10](#source-10) · [documented 957](#source-957) | — | [Vector 1](../../fixtures/typed/ios.json#L2609) · [Strict 1](../../fixtures/research/ios.json#L493) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | [documented 957](#source-957) | — | [Vector 2](../../fixtures/typed/ios.json#L2565) · [Strict 10](../../fixtures/research/ios.json#L486) · [Inspect 1](../../fixtures/research/ios.json#L59) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | — | — | [Vector 3](../../fixtures/typed/ios.json#L2261) · [Strict 1](../../fixtures/research/ios.json#L416) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | [excluded 9](#source-9) · [documented 1410](#source-1410) | — | [Vector 3](../../fixtures/typed/ios.json#L2280) · [Strict 8](../../fixtures/research/ios.json#L52) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [excluded 9](#source-9) | — | [Vector 9](../../fixtures/typed/ios.json#L2378) · [Strict 1](../../fixtures/research/ios.json#L423) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | T | [vendor-pass 10](#source-10) | — | [Strict 2](../../fixtures/research/ios.json#L45) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | V | — | — | [Strict 7](../../fixtures/research/ios.json#L430) | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | X | [excluded 11](#source-11) · [documented 1645](#source-1645) | — | [Strict 6](../../fixtures/research/ios.json#L437) · [Plan 1](../../fixtures/hardware/ios.json#L84) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | P | [documented 1648](#source-1648) | — | [Vector 4](../../fixtures/typed/ios.json#L3624) · [Strict 19](../../fixtures/research/ios.json#L1312) · [Inspect 1](../../fixtures/research/ios.json#L948) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | T | [excluded 9](#source-9) · [vendor-pass 10](#source-10) | — | [Strict 3](../../fixtures/research/ios.json#L444) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | V | [documented 1280](#source-1280) · [documented 1860](#source-1860) · [documented 1866](#source-1866) · [documented 1868](#source-1868) | — | [Vector 1](../../fixtures/typed/ios.json#L2631) · [Strict 37](../../fixtures/research/ios.json#L451) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | H | — | — | [Plan 14](../../fixtures/hardware/ios.json#L885) | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | — | — | [Strict 1](../../fixtures/research/ios.json#L458) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | T | [vendor-pass 7](#source-7) · [documented 1878](#source-1878) | — | [Strict 16](../../fixtures/research/ios.json#L864) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | — | — | [Vector 6](../../fixtures/typed/ios.json#L1605) · [Strict 10](../../fixtures/research/ios.json#L367) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | H | [caveat 428](#source-428) | — | [Strict 5](../../fixtures/research/ios.json#L1403) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | H | [documented 1123](#source-1123) | — | [Plan 16](../../fixtures/hardware/ios.json#L507) | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | T | [vendor-pass 10](#source-10) | — | [Strict 8](../../fixtures/research/ios.json#L465) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | [documented 953](#source-953) · [documented 1409](#source-1409) | — | [Vector 3](../../fixtures/typed/ios.json#L3735) · [Strict 27](../../fixtures/research/ios.json#L150) · [Inspect 1](../../fixtures/research/ios.json#L157) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | T | [vendor-pass 10](#source-10) | — | [Strict 3](../../fixtures/research/ios.json#L472) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | V | — | — | [Strict 23](../../fixtures/research/ios.json#L479) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Strict 1](../../fixtures/research/ios.json#L759) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | V | [documented 56](#source-56) | — | [Vector 2](../../fixtures/typed/ios.json#L1085) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | [documented 57](#source-57) | — | [Vector 2](../../fixtures/typed/ios.json#L1111) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | — | — | [Vector 3](../../fixtures/typed/ios.json#L2011) · [Strict 2](../../fixtures/research/ios.json#L2313) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [documented 3](#source-3) | — | [Vector 2](../../fixtures/typed/ios.json#L2074) · [Strict 1](../../fixtures/research/ios.json#L101) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | — | — | [Strict 6](../../fixtures/research/ios.json#L1081) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | — | — | — | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [documented 4](#source-4) | — | [Vector 5](../../fixtures/typed/ios.json#L2116) · [Strict 1](../../fixtures/research/ios.json#L829) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | T | [vendor-pass 7](#source-7) | — | [Vector 1](../../fixtures/typed/ios.json#L3358) · [Strict 5](../../fixtures/research/ios.json#L66) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | — | — | [Vector 1](../../fixtures/typed/ios.json#L3026) · [Strict 1](../../fixtures/research/ios.json#L115) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | — | — | [Vector 12](../../fixtures/typed/ios.json#L5563) · [Strict 17](../../fixtures/research/ios.json#L962) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | V | — | — | [Strict 1](../../fixtures/research/ios.json#L969) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | T | [vendor-pass 7](#source-7) | — | [Vector 4](../../fixtures/typed/ios.json#L1225) · [Strict 3](../../fixtures/research/ios.json#L381) | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | P | [caveat 6](#source-6) | — | [Vector 2](../../fixtures/typed/ios.json#L1429) · [Strict 3](../../fixtures/research/ios.json#L395) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | P | [caveat 6](#source-6) | — | [Vector 3](../../fixtures/typed/ios.json#L1345) · [Strict 1](../../fixtures/research/ios.json#L409) | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | ? | — | — | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | T | [vendor-pass 7](#source-7) | — | [Strict 10](../../fixtures/research/ios.json#L717) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | [caveat 792](#source-792) | — | [Strict 11](../../fixtures/research/ios.json#L976) | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | [caveat 1405](#source-1405) | — | — | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | — | — | [Vector 17](../../fixtures/typed/ios.json#L4746) · [Strict 18](../../fixtures/research/ios.json#L766) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [vendor-pass 7](#source-7) | — | [Vector 14](../../fixtures/typed/ios.json#L3464) · [Strict 3](../../fixtures/research/ios.json#L983) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | — | — | [Vector 9](../../fixtures/typed/ios.json#L2210) · [Strict 20](../../fixtures/research/ios.json#L3) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | V | — | — | [Vector 2](../../fixtures/typed/ios.json#L3568) · [Strict 1](../../fixtures/research/ios.json#L514) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | — | [Strict 7](../../fixtures/research/ios.json#L563) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | X | [excluded 8](#source-8) | — | [Strict 10](../../fixtures/research/ios.json#L584) · [Plan 1](../../fixtures/hardware/ios.json#L93) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | [documented 4](#source-4) · [documented 1892](#source-1892) | — | [Vector 4](../../fixtures/typed/ios.json#L3879) · [Strict 13](../../fixtures/research/ios.json#L521) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | V | [documented 4](#source-4) | — | [Strict 7](../../fixtures/research/ios.json#L528) | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | T | [vendor-pass 7](#source-7) | — | [Vector 7](../../fixtures/typed/ios.json#L565) · [Strict 2](../../fixtures/research/ios.json#L38) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | — | — | [Vector 5](../../fixtures/typed/ios.json#L460) · [Strict 7](../../fixtures/research/ios.json#L549) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | — | — | [Strict 4](../../fixtures/research/ios.json#L535) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | [Strict 2](../../fixtures/research/ios.json#L94) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [documented 4](#source-4) · [excluded 11](#source-11) · [documented 1789](#source-1789) | — | [Strict 10](../../fixtures/research/ios.json#L570) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | [caveat 412](#source-412) | — | [Vector 10](../../fixtures/typed/ios.json#L3090) · [Strict 6](../../fixtures/research/ios.json#L1340) | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | [documented 988](#source-988) | — | [Vector 2](../../fixtures/typed/ios.json#L3308) · [Strict 3](../../fixtures/research/ios.json#L577) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | — | — | [Vector 7](../../fixtures/typed/ios.json#L918) · [Strict 7](../../fixtures/research/ios.json#L73) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | — | — | [Strict 1](../../fixtures/research/ios.json#L990) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | ? | — | — | — | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | — | — | [Strict 1](../../fixtures/research/ios.json#L997) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [documented 987](#source-987) · [documented 988](#source-988) | — | [Vector 9](../../fixtures/typed/ios.json#L704) · [Strict 13](../../fixtures/research/ios.json#L24) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | — | — | [Strict 1](../../fixtures/research/ios.json#L591) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [documented 4](#source-4) | — | [Vector 3](../../fixtures/typed/ios.json#L2746) · [Strict 1](../../fixtures/research/ios.json#L598) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | — | [Strict 1](../../fixtures/research/ios.json#L605) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | — | — | [Strict 2](../../fixtures/research/ios.json#L31) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | [Vector 5](../../fixtures/typed/ios.json#L2844) · [Strict 1](../../fixtures/research/ios.json#L619) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | — | [Vector 10](../../fixtures/typed/ios.json#L2818) · [Strict 3](../../fixtures/research/ios.json#L626) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | — | — | [Vector 4](../../fixtures/typed/ios.json#L2971) · [Strict 4](../../fixtures/research/ios.json#L633) · [Inspect 1](../../fixtures/research/ios.json#L87) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | — | [Strict 7](../../fixtures/research/ios.json#L640) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | — | — | [Vector 6](../../fixtures/typed/ios.json#L2925) · [Strict 2](../../fixtures/research/ios.json#L80) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | — | [Strict 3](../../fixtures/research/ios.json#L850) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | — | [Strict 8](../../fixtures/research/ios.json#L654) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | P | [caveat 787](#source-787) | — | [Strict 3](../../fixtures/research/ios.json#L1977) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | P | [caveat 788](#source-788) | — | [Strict 3](../../fixtures/research/ios.json#L1998) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | [documented 913](#source-913) | — | [Vector 3](../../fixtures/typed/ios.json#L4610) | Match components, address families, validation, actions and TCAM distribution |
| Link state | ? | — | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | [documented 4](#source-4) | — | [Strict 2](../../fixtures/research/ios.json#L661) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | [documented 1655](#source-1655) | — | [Strict 8](../../fixtures/research/ios.json#L668) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | [documented 4](#source-4) | — | [Vector 3](../../fixtures/typed/ios.json#L4047) · [Strict 1](../../fixtures/research/ios.json#L675) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | — | [Strict 1](../../fixtures/research/ios.json#L689) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | — | [Strict 1](../../fixtures/research/ios.json#L1018) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | V | [documented 5](#source-5) | — | [Strict 1](../../fixtures/research/ios.json#L703) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | — | — | [Strict 1](../../fixtures/research/ios.json#L710) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | V | [documented 5](#source-5) | — | [Strict 8](../../fixtures/research/ios.json#L1004) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | V | [documented 5](#source-5) | — | [Strict 3](../../fixtures/research/ios.json#L1011) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | X | [excluded 8](#source-8) | — | [Strict 2](../../fixtures/research/ios.json#L1053) · [Plan 1](../../fixtures/hardware/ios.json#L192) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | [documented 5](#source-5) | — | [Vector 2](../../fixtures/typed/ios.json#L3388) · [Strict 4](../../fixtures/research/ios.json#L857) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | ? | — | — | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | ? | — | — | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | — | — | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | — | [Plan 1](../../fixtures/hardware/ios.json#L156) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | [documented 5](#source-5) | — | [Strict 1](../../fixtures/research/ios.json#L696) · [Inspect 1](../../fixtures/research/ios.json#L724) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | P | — | — | [Strict 4](../../fixtures/research/ios.json#L1025) | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | H | [documented 1855](#source-1855) | — | [Strict 8](../../fixtures/research/ios.json#L4105) · [Plan 2](../../fixtures/hardware/ios.json#L1065) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | ? | — | — | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | ? | — | — | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | P | [caveat 6](#source-6) · [documented 1855](#source-1855) | — | [Vector 2](../../fixtures/typed/ios.json#L4114) · [Strict 8](../../fixtures/research/ios.json#L1158) | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | X | [excluded 8](#source-8) · [caveat 933](#source-933) | — | [Plan 1](../../fixtures/hardware/ios.json#L120) | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | — | [Strict 3](../../fixtures/research/ios.json#L10) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | — | — | [Vector 4](../../fixtures/typed/ios.json#L3) · [Strict 4](../../fixtures/research/ios.json#L17) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | — | — | [Vector 4](../../fixtures/typed/ios.json#L200) · [Strict 8](../../fixtures/research/ios.json#L108) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | — | [Vector 2](../../fixtures/typed/ios.json#L3823) · [Strict 1](../../fixtures/research/ios.json#L731) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | — | — | [Vector 4](../../fixtures/typed/ios.json#L148) · [Strict 1](../../fixtures/research/ios.json#L738) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | — | [Strict 1](../../fixtures/research/ios.json#L745) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | P | [caveat 6](#source-6) | — | [Strict 3](../../fixtures/research/ios.json#L1032) | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | X | [excluded 8](#source-8) | — | [Vector 2](../../fixtures/typed/ios.json#L4166) · [Plan 1](../../fixtures/hardware/ios.json#L201) | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | — | — | [Strict 1](../../fixtures/research/ios.json#L892) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | — | — | [Plan 2](../../fixtures/hardware/ios.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | V | [documented 3](#source-3) | — | [Strict 2](../../fixtures/research/ios.json#L752) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | P | — | — | [Vector 4](../../fixtures/typed/ios.json#L4204) · [Inspect 1](../../fixtures/research/ios.json#L1438) | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | — | — | [Plan 3](../../fixtures/hardware/ios.json#L165) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | P | — | — | [Vector 2](../../fixtures/typed/ios.json#L4550) · [Strict 1](../../fixtures/research/ios.json#L1431) | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | [caveat 6](#source-6) | — | [Strict 1](../../fixtures/research/ios.json#L773) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | [Strict 1](../../fixtures/research/ios.json#L780) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | — | [Strict 1](../../fixtures/research/ios.json#L787) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | — | — | [Strict 1](../../fixtures/research/ios.json#L794) · [Plan 1](../../fixtures/hardware/ios.json#L39) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | — | [Strict 3](../../fixtures/research/ios.json#L1711) · [Plan 1](../../fixtures/hardware/ios.json#L174) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | [documented 1824](#source-1824) | — | [Plan 4](../../fixtures/hardware/ios.json#L1011) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [caveat 808](#source-808) | — | [Plan 7](../../fixtures/hardware/ios.json#L12) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Mode and onboarding | - | — | — | — | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | - | — | — | — | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | - | — | — | — | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | - | — | — | — | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | - | — | — | — | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | - | — | — | — | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | - | — | — | — | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | - | — | — | — | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | - | — | — | — | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | - | — | — | — | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | - | — | — | — | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | - | — | — | — | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | - | — | — | — | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | - | — | — | — | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | - | — | — | — | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | - | — | — | — | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |
| Application optimization | - | — | — | — | Standalone AppNav-XE WAAS policies, managed WAAS interception, AppQoE service nodes, TCP optimization, data redundancy elimination and clustering |
| Endpoint tracking | - | — | — | — | Named endpoint-tracker IP, DNS or API target, SLA parameters, Boolean lists and state changes. Autonomous object tracking is under Active probes |
| Underlay transport limits | - | — | — | — | Per-tunnel controller limits, port hopping, low-bandwidth and last resort circuit behavior |
| Device identity and location | - | — | — | — | Organization, site, system IP, overlay identity, geography and controller group assignment |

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
| SONiC counter polling | - | — | — | — | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | [caveat 808](#source-808) | — | [Plan 1](../../fixtures/hardware/ios.json#L183) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | [Strict 1](../../fixtures/research/ios.json#L1193) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | P | — | — | [Vector 3](../../fixtures/typed/ios.json#L397) · [Strict 1](../../fixtures/research/ios.json#L1165) | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | H | [documented 1512](#source-1512) · [documented 1513](#source-1513) | — | [Plan 18](../../fixtures/hardware/ios.json#L651) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | ? | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 2

**documented** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

General service support. Verify method and transport details separately.

### Source 3

**documented** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

IPsec, Flexible NetFlow, IP SLA and IPv6. No hardware or scale claims.

### Source 4

**documented** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

RIP, IGMP, BGP and VRF-Lite are listed. Do not infer other families or leaking.

### Source 5

**documented** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

GRE, EoMPLS, MPLS VPN and traffic engineering. Check signaling and combinations.

### Source 6

**caveat** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

Cisco lists VRRP, GLBP, LISP, zone firewall and QoS as unqualified possibilities.

### Source 7

**vendor-pass** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

CML sample tests include a single OSPF area, a static NAT mapping and ping. HSRP is also on the may-work list.

### Source 8

**excluded** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

The application inspection limitation concerns AVC only.

### Source 9

**excluded** · [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/)

Routed image without L2 switching. Use the separate IOSvL2 image for switching.

### Source 10

**vendor-pass** · [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/)

CML L2 image test suite, including a routed port and port channel.

### Source 11

**excluded** · [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/)

SPAN, private VLAN and IS-IS limitations on the switch image. No inference about ERSPAN on physical devices.

### Source 56

**documented** · [Catalyst 3750 IOS 15.0(2)SE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=975)

Global routing switch on a supported image. Confirm feature set and TCAM template separately.

### Source 57

**documented** · [Catalyst 3750 IOS 15.0(2)SE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/configuration/guide/scg3750.pdf#page=1075)

Global IPv6 selection. Confirm image, resource template and hardware support.

### Source 62

**caveat** · [Catalyst 3750-X transceiver monitoring](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_4_e/command/reference/CR_3750X/cli2.html)

Read-only observation. Use show interfaces transceiver detail with a compatible DOM-capable module and record thresholds and alarms separately.

### Source 89

**documented** · [IOS 15.2S VLAN routing](https://www.cisco.com/en/US/docs/ios-xml/ios/lanswitch/configuration/15-2s/lsw-vlan-cfg-rtg.html)

An explicit tag selects VLAN traffic on a routed subinterface. Check native and bridge-group semantics on the actual platform.

### Source 411

**caveat** · [Classic IOS 15S candidate](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/15-s/cns-15-s-book/netconf-sshv2.html)

Legacy SSHv2 service documented in 15S. Check target feature set, VTY lines, ACL and AAA. IOSv image acceptance remains open.

### Source 412

**caveat** · [Classic IOS 15S candidate](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html)

Per-prefix OSPF LFA and MPLS-LDP remote LFA are release dependent. Check repair installation and failure timing on the target topology. IOSv support unverified.

### Source 427

**caveat** · [Catalyst 1000 15.2(7)Ex](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst1000/software/releases/15_2_7_e/configuration_guides/sys_mgmt/b_1527e_sys_mgmt_c1000_cg/m_sm_configuring_sflow.html)

Standalone sampling with a reachable collector. Verify ingress and egress behavior on switch ports.

### Source 428

**caveat** · [Catalyst 6500 VSS 15.5SY](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/virtual_switching_systems.html)

Check domain assignment and standby recovery with two compatible chassis.

### Source 434

**documented** · [Ethernet handoff guidance](https://www.cisco.com/en/US/docs/ios-xml/ios/lanswitch/configuration/15-2s/lsw-vlan-cfg-rtg.html)

Classic IOS Ethernet router subinterface with a single 802.1Q service VLAN and a routed IPv4 point-to-point handoff. Uses documentation-only addressing. Confirm interface naming, VLAN handoff, and IOS image support on the target router.

### Source 787

**caveat** · [Classic IOS 15.2S](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-a1.html)

The 15.2S documentation covers explicit cache connections. Verify the actual IOSv command set and validate route selection and cache loss with an external validator.

### Source 788

**caveat** · [Classic IOS 15.4(1)S](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-15-s-book_chapter_01000110.pdf#page=15)

The IOS 15S guide documents BMP collectors and peer monitoring. IOSv acceptance and collector interoperability remain unverified.

### Source 792

**caveat** · [Classic IOS 15.4(2)T stateful NAT64](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123)

The guide covers IPv6 to IPv4 stateful mapping. Do not share the same interface with NAT44. Verify IOSv support, return routing and DNS64 separately.

### Source 808

**caveat** · [Catalyst 3750-X IOS 15.0(2)SE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html)

Select one SDM preference. LAN Base excludes routing templates. Confirm stack, activation and allocation after reload.

### Source 913

**documented** · [IOS 15.5(S) FlowSpec reflector](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/flowspec-route-reflection.pdf)

Classic IOS 15S documentation limits this feature to route reflection. Qualify an eligible image with two isolated iBGP clients. Check AF negotiation, reflection and withdrawal. No packet actions or IOSv availability inferred.

### Source 933

**caveat** · [IOSv and IOS XE ASR 1000 scope](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/wan/command/wan-cr-book/wan-m1.html)

The IOSv exclusion is image-specific. The overlay command history starts with IOS XE 3.5S. Treat related syntax in the IOSv rejection fixture as a comparison with XE, without assuming support on classic IOS hardware.

### Source 953

**documented** · [Catalyst 2960 IOS 15.0(2)SE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/command/reference/cr2960/cli1.html)

Default RADIUS authentication and network authorization. Accounting lists can select named groups. Validate switch access and RADIUS availability on an isolated port.

### Source 957

**documented** · [Catalyst 2960 IOS 15.2(2)E Ethernet aggregation](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/configuration/guide/b_1522e_2960_2960c_2960s_2960sf_2960p_cg/m_1522e_layer2_etherchanl_2960_2960s_cg.html)

Member priority and rate, system priority and port-channel minimum. Confirm the switch model and the virtual image separately.

### Source 987

**documented** · [IOS BGP route-map command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp4.html)

Conservative scalar bound of 294967295 from the IOS reference. Check the release and destination protocol before using offsets.

### Source 988

**documented** · [IOS EIGRP redistribution controls](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_eigrp/command/ire-cr-book/ire-s1.html)

Five metric components with an unsigned delay. IOS CLI and XE native model have different loading and MTU minima.

### Source 1086

**caveat** · [IOS EPC documented procedure](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html)

Offline sequence with synthetic hosts, a bounded buffer, CEF point, association and removal. Check platform support and unused object names before any isolated lab work.

### Source 1123

**documented** · [Catalyst 6500 VSS with Supervisor 2T](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/instant_access.html)

Instant Access uses parent port-channel associations and static 10G fabric members. Check physical cabling, module and client compatibility, VLAN isolation and recovery.

### Source 1125

**documented** · [Catalyst 6500 and 6800 FourX adapters](https://www.cisco.com/c/dam/en/us/td/docs/solutions/CVD/Apr2014/CVD-CampusWiredLANDesignGuide-APR14.pdf#page=90)

The standalone or VSS port-group command selects 10G operation for a compatible 6900 line card. Verify adapter and bay mapping on hardware.

### Source 1126

**documented** · [Catalyst Supervisor 6T IOS 15.4SY](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_4_sy_swcg_6T/configuring_interfaces.pdf#page=15)

The reverse adapter combines SFP+ ports into a 40G interface on eligible C6800 cards. Group numbering, power limits and physical mappings are card specific.

### Source 1280

**documented** · [Catalyst 2960 IOS 15.0(1)SE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html)

Per-port BPDU guard has explicit enable and disable forms. Check role, PortFast and recovery independently. No IOSvL2 credit.

### Source 1405

**caveat** · [Combined IOS and IOS XE NAT command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html)

The paired-address pooling and bulk port command history identifies IOS XE releases. Classic IOS support remains unconfirmed.

### Source 1409

**documented** · [Catalyst 3750 IOS 15.0(2)SE Ethernet admission](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750/software/release/15-0_2_se/command/reference/cr3750.pdf#page=58)

Authentication failures, guest and critical VLANs, recovery and method selection. Verify release-specific retry limits, phone and RADIUS behavior on an isolated access switch.

### Source 1410

**documented** · [Catalyst 2960 IOS 15.0(2)EZ voice assignment](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_ez/command/reference/cr2960/cli3.html)

Numeric phone VLAN, dot1p, none and untagged plus reset. Verify phone discovery and traffic tagging independently from ordinary access VLAN switching.

### Source 1512

**documented** · [IR800 Guest OS configuration guide, scheduler](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html)

An earlier IR800 guide documents the VDS allocation as 10 to 90 percent of a shared CPU core in steps of 10. Confirm scheduler support on the actual bundle. IOSv cannot establish guest resources on an IR800.

### Source 1513

**documented** · [IR800 Guest OS configuration guide, client and services](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html)

Classic IOS uses GigabitEthernet2 on the IR809 and GigabitEthernet5 on the IR829 for Guest OS. Verify IPv6 guest registration, login method list and Host Device Management package on that hardware. Automatic recovery may reinstall the guest.

### Source 1631

**documented** · [Catalyst 6500 IOS 15.4SY](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup6T/15_3_sy_swcg_6T/configuring_interfaces.html)

Gigabit Ethernet send and receive each permit on, off and desired. A negotiated request alone cannot prove active pause behavior.

### Source 1633

**documented** · [Catalyst 2960 IOS 15.2(3)E](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/command/reference/cr_2960/cli3.pdf#page=74)

Restrict speed negotiation to one or more supported copper rates. Confirm the partner offers a common speed.

### Source 1645

**documented** · [Catalyst 2960 IOS 15.2(2)E protected ports](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_2_e/command/reference/cr_2960/cli3.pdf#page=91)

Local protection on switched physical ports or port channels. Check peer isolation separately from uplink reachability and routed or control traffic.

### Source 1648

**documented** · [Catalyst 2960-X IOS 15.2(7)E flooding](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_7_e/command_reference/b_1527_2960x_cr.pdf#page=129)

Unknown unicast and pure Layer 2 multicast flood blocks are independently configured. Check multicast carrying IP separately.

### Source 1655

**documented** · [Catalyst 3750-X IOS 15.2(1)E](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-2_1_e/configuration/guide/scg3750x/swigmp.html)

Per-VLAN static router ports and immediate leave. Check active receivers on each downstream port before enabling immediate leave.

### Source 1789

**documented** · [IOS IS-IS point-to-point Ethernet](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_isis/command/irs-cr-book.pdf#page=73)

The interface command selects point-to-point operation on a two-router Ethernet link. Verify matching settings and adjacency on the selected Cisco platform.

### Source 1824

**documented** · [Catalyst 6500 IOS 15.4SY fixed 10G fiber](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html)

Explicit send and receive on or off. Verify the module, partner behavior and buffer limits on physical ports. The whole link pauses. No per-class guarantee.

### Source 1855

**documented** · [Catalyst 6500 IOS SY campus fabric](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-5SY/config_guide/sup2T/15_4_sy_swcg_2T/Campus_Fabric.html)

Campus LISP border and control-plane roles only. Verify the supervisor, license, site registration and forwarding on hardware. IPv6 Layer 3 mobility is excluded.

### Source 1860

**documented** · [IOS LAN Switching command reference](https://www.cisco.com/c/en/us/td/docs/ios/lanswitch/command/reference/lsw_book/lsw_s2.html)

Global guard and filtering commands for operational PortFast ports. A direct interface setting can override the default. Verify the qualifying port state on the specific switch.

### Source 1866

**documented** · [Catalyst 2960 IOS 15.0(1)SE unqualified PortFast](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_1_se/command/reference/cr_2960/cli3.html)

The global PortFast command omits the role keyword. Do not assume SXI syntax on this family.

### Source 1868

**documented** · [IOS configuration fundamentals errdisable recovery](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fundamentals/command/Cisco_IOS_Configuration_Fundamentals_Command_Reference/D_through_E.html)

Guard cause and shared retry interval with numeric reset. Check the hardware role and repeated fault behavior on the intended IOS release.

### Source 1878

**documented** · [IOS 15.4(1)T Secure CDP](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/configuration/15-mt/cdp-15-mt-book/nm-cdp-secure-cdp.pdf#page=15)

Named outgoing field lists and port overrides require release-specific member checks. Do not rely on filtering the mandatory Address or Device ID fields.

### Source 1892

**documented** · [IOS Ethernet IP split horizon](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_rip/command/irr-cr-book/irr-cr-rip.html)

The IPv4 control is an interface command. Preserve explicit enable and disable without adding a RIP process. Verify scope and update behavior on the intended release.
