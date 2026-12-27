# Autonomous IOS XE 17.x

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxe.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/) for routing. Check Catalyst hardware for switching.

Of 203 feature families, **63** have primary examples, **41** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 8 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 77 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 64 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 20 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 7 | Unresolved applicability or lab path. Do not assume support. |
| - | 27 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | — | [Path](../schema/search.md#match-2) | [Vector 3](../../fixtures/typed/iosxe.json#L1199) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | — | [Path](../schema/search.md#match-3) | [Vector 2](../../fixtures/typed/iosxe.json#L1238) · [Strict 1](../../fixtures/research/iosxe.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | [Path](../schema/search.md#match-4) | [Vector 2](../../fixtures/typed/iosxe.json#L1295) · [Strict 1](../../fixtures/research/iosxe.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | [Path](../schema/search.md#match-5) | [Strict 1](../../fixtures/research/iosxe.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | — | [Path](../schema/search.md#match-6) | [Vector 5](../../fixtures/typed/iosxe.json#L1462) · [Strict 1](../../fixtures/research/iosxe.json#L143) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | [Path](../schema/search.md#match-7) | [Plan 1](../../fixtures/hardware/iosxe.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | — | — | — | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | [Path](../schema/search.md#match-8) | — | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | [Path](../schema/search.md#match-9) | — | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | — | [Path](../schema/search.md#match-10) | — | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | — | [Path](../schema/search.md#match-11) | [Inspect 1](../../fixtures/research/iosxe.json#L101) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | — | [Path](../schema/search.md#match-12) | — | Legacy hosts, named groups, deadtime and command authorization |
| SSH | V | — | [Path](../schema/search.md#match-13) | [Vector 1](../../fixtures/typed/iosxe.json#L1410) · [Strict 1](../../fixtures/research/iosxe.json#L339) | Version, source filtering, idle timeout, host key references and algorithms |
| TLS and trust | P | — | [Path](../schema/search.md#match-14) | — | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | [Path](../schema/search.md#match-15) | — | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | [Path](../schema/search.md#match-16) | [Plan 1](../../fixtures/hardware/iosxe.json#L75) | Standby supervisor, SSO, NSF and switchover on redundant hardware |
| Boot and upgrade | P | — | [Path](../schema/search.md#match-17) | — | Image variables, install/boot modes, rollback, ISSU, warm restart |
| Configuration transactions | V | — | [Path](../schema/search.md#match-18) | — | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | — | — | — | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | — | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | [Path](../schema/search.md#match-19) | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | T | [vendor-pass 12](#source-12) | — | [Strict 1](../../fixtures/research/iosxe.json#L367) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-20) | [Strict 1](../../fixtures/research/iosxe.json#L374) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | — | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | P | — | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | — | — | — | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | — | [Path](../schema/search.md#match-21) | [Vector 3](../../fixtures/typed/iosxe.json#L1423) · [Strict 2](../../fixtures/research/iosxe.json#L157) | Buffer, severity, facility, remote transport, VRF, timestamps and rate limit |
| SNMP | V | — | [Path](../schema/search.md#match-22) | [Vector 2](../../fixtures/typed/iosxe.json#L1269) · [Strict 1](../../fixtures/research/iosxe.json#L346) · [Inspect 1](../../fixtures/research/iosxe.json#L150) | v2c/v3, views, groups, contexts, trap targets, informs and source |
| NetFlow and IPFIX | P | — | [Path](../schema/search.md#match-23) | [Inspect 4](../../fixtures/research/iosxe.json#L73) | Records, exporters, caches, sampling, templates and direction |
| sFlow | ? | — | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | [Path](../schema/search.md#match-24) | — | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | V | — | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | — | [Path](../schema/search.md#match-25) | — | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | — | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | [Path](../schema/search.md#match-26) | [Plan 1](../../fixtures/hardware/iosxe.json#L84) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | — | [Path](../schema/search.md#match-27) | [Vector 3](../../fixtures/typed/iosxe.json#L1619) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | — | [Path](../schema/search.md#match-28) | [Vector 2](../../fixtures/typed/iosxe.json#L1676) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | [Path](../schema/search.md#match-29) | [Vector 3](../../fixtures/typed/iosxe.json#L1562) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Path](../schema/search.md#match-30) | [Plan 1](../../fixtures/hardware/iosxe.json#L21) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | [caveat 63](#source-63) | [Path](../schema/search.md#match-31) | — | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | [Path](../schema/search.md#match-32) | [Plan 1](../../fixtures/hardware/iosxe.json#L93) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-33) | [Plan 1](../../fixtures/hardware/iosxe.json#L30) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | — | [Path](../schema/search.md#match-34) | [Plan 1](../../fixtures/hardware/iosxe.json#L12) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | [Path](../schema/search.md#match-35) | [Plan 1](../../fixtures/hardware/iosxe.json#L39) | Stack member IDs, priorities, virtual chassis, VDC and module provisioning |
| Link detection | P | — | [Path](../schema/search.md#match-36) | — | Carrier delay, debounce, dampening, UDLD, errdisable and recovery |
| Loopback | V | — | [Path](../schema/search.md#match-37) | — | Numbered, host routes, secondary addresses, VRF, source use |
| Routed Ethernet | V | — | — | — | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | T | [vendor-pass 12](#source-12) · [caveat 13](#source-13) · [documented 90](#source-90) | [Path](../schema/search.md#match-38) | [Vector 4](../../fixtures/typed/iosxe.json#L1089) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | [documented 91](#source-91) | [Path](../schema/search.md#match-39) | [Vector 1](../../fixtures/typed/iosxe.json#L1177) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | P | — | [Path](../schema/search.md#match-40) | [Vector 1](../../fixtures/typed/iosxe.json#L2376) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | P | — | [Path](../schema/search.md#match-41) | [Vector 2](../../fixtures/typed/iosxe.json#L2332) · [Inspect 1](../../fixtures/research/iosxe.json#L59) | Active/passive, fast/slow, priority, max bundle, suspend and bypass |
| PAgP | P | — | [Path](../schema/search.md#match-42) | — | Desirable, auto, non-silent and negotiated suspension |
| Serial and WAN | H | — | [Path](../schema/search.md#match-43) | [Plan 1](../../fixtures/hardware/iosxe.json#L120) | Clocking, HDLC, PPP, multilink, Frame Relay and line coding |
| Cellular | H | — | [Path](../schema/search.md#match-44) | — | LTE/5G, APN, SIM profile, signal and failover |
| Wi-Fi | H | — | [Path](../schema/search.md#match-45) | — | SSID mapping, radios, channel, encryption references and client isolation |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | P | — | [Path](../schema/search.md#match-46) | [Vector 3](../../fixtures/typed/iosxe.json#L2028) · [Strict 1](../../fixtures/research/iosxe.json#L52) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | P | — | [Path](../schema/search.md#match-47) | [Vector 3](../../fixtures/typed/iosxe.json#L2047) | Untagged PVID, voice, auxiliary, access fallback and default VLAN |
| Trunk VLANs | P | — | [Path](../schema/search.md#match-48) | [Vector 9](../../fixtures/typed/iosxe.json#L2145) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | P | — | [Path](../schema/search.md#match-49) | [Strict 1](../../fixtures/research/iosxe.json#L164) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | P | — | [Path](../schema/search.md#match-50) | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | — | [Path](../schema/search.md#match-51) | — | Isolated, community, promiscuous, associations and trunk mapping |
| Bridging and FDB | P | — | [Path](../schema/search.md#match-52) | — | Bridge groups, STP domains, aging, static MAC and unknown unicast |
| STP | P | — | [Path](../schema/search.md#match-53) | — | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | P | — | [Path](../schema/search.md#match-54) | [Vector 1](../../fixtures/typed/iosxe.json#L2398) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Storm control | P | — | [Path](../schema/search.md#match-55) | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-56) | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | — | [Path](../schema/search.md#match-57) | [Vector 5](../../fixtures/typed/iosxe.json#L1321) · [Strict 1](../../fixtures/research/iosxe.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | P | — | [Path](../schema/search.md#match-58) | — | vPC domain, peer link, keepalive, MLAG, ICCP, consistency checks |
| Fabric extenders | ? | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | — | [Path](../schema/search.md#match-59) | — | Sticky/static secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | — | [Path](../schema/search.md#match-60) | [Inspect 3](../../fixtures/research/iosxe.json#L108) | Authenticator, bypass, multi-auth, guest VLAN, CoA and fallback ACL |
| DHCP snooping | P | — | [Path](../schema/search.md#match-61) | [Inspect 1](../../fixtures/research/iosxe.json#L136) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | — | [Path](../schema/search.md#match-62) | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | — | RA guard, DHCPv6 guard, ND inspection, source guard and device tracking |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | V | [documented 58](#source-58) | [Path](../schema/search.md#match-63) | [Vector 2](../../fixtures/typed/iosxe.json#L1037) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | [documented 59](#source-59) | [Path](../schema/search.md#match-64) | [Vector 2](../../fixtures/typed/iosxe.json#L1063) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | — | [Path](../schema/search.md#match-65) | [Vector 3](../../fixtures/typed/iosxe.json#L1714) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | — | [Path](../schema/search.md#match-66) | [Vector 2](../../fixtures/typed/iosxe.json#L1777) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | — | [Path](../schema/search.md#match-67) | — | Static ARP/ND, proxy ARP, timeouts, RA interval, flags and prefix lifetimes |
| VRF and route leaking | V | — | [Path](../schema/search.md#match-68) | [Vector 8](../../fixtures/typed/iosxe.json#L1819) · [Strict 2](../../fixtures/research/iosxe.json#L3) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-69) | — | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | — | [Path](../schema/search.md#match-70) | [Inspect 1](../../fixtures/research/iosxe.json#L129) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | — | [Path](../schema/search.md#match-71) | — | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | V | — | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-72) | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | — | [Path](../schema/search.md#match-73) | — | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | P | — | [Path](../schema/search.md#match-74) | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | P | — | [Path](../schema/search.md#match-75) | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-76) | [Inspect 1](../../fixtures/research/iosxe.json#L38) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | — | [Path](../schema/search.md#match-77) | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | H | — | [Path](../schema/search.md#match-78) | — | Port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | — | [Path](../schema/search.md#match-79) | — | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [vendor-pass 12](#source-12) · [caveat 13](#source-13) | [Path](../schema/search.md#match-80) | — | Redirects, unreachables, rate limits, fragmentation and PMTUD |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | — | [Path](../schema/search.md#match-81) | [Vector 9](../../fixtures/typed/iosxe.json#L1977) · [Strict 1](../../fixtures/research/iosxe.json#L178) | v4/v6, default, recursive, discard, distance, tag, name, track and VRF |
| Policy-based routing | V | — | [Path](../schema/search.md#match-82) | [Inspect 1](../../fixtures/research/iosxe.json#L45) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | — | — | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | — | [Path](../schema/search.md#match-83) | — | Single/multihop, echo, timers, demand mode, profiles and protocol binding |
| RIP and RIPng | V | — | [Path](../schema/search.md#match-84) | — | Versions, default origination, authentication, passive, offset and timers |
| EIGRP | V | — | [Path](../schema/search.md#match-85) | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication |
| OSPFv2 | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-86) | [Vector 7](../../fixtures/typed/iosxe.json#L575) · [Strict 1](../../fixtures/research/iosxe.json#L17) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | — | [Path](../schema/search.md#match-87) | — | AF IPv4/IPv6, instances, per-link enablement and IPsec authentication |
| OSPF areas | V | — | [Path](../schema/search.md#match-88) | — | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | [Strict 1](../../fixtures/research/iosxe.json#L185) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | — | [Path](../schema/search.md#match-89) | — | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | — | [Path](../schema/search.md#match-90) | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection |
| Redistribution | V | — | [Path](../schema/search.md#match-91) | — | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | — | [Path](../schema/search.md#match-92) | [Vector 7](../../fixtures/typed/iosxe.json#L870) · [Strict 4](../../fixtures/research/iosxe.json#L213) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | — | [Path](../schema/search.md#match-93) | — | Standard, expanded, extended, large, regex, exact and additive |
| AS path lists | V | — | [Path](../schema/search.md#match-94) | — | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | — | [Path](../schema/search.md#match-95) | [Vector 7](../../fixtures/typed/iosxe.json#L714) · [Strict 4](../../fixtures/research/iosxe.json#L192) · [Inspect 1](../../fixtures/research/iosxe.json#L262) | Sequence, match groups, set actions, continue, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | — | [Path](../schema/search.md#match-96) | — | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | — | [Path](../schema/search.md#match-97) | [Vector 3](../../fixtures/typed/iosxe.json#L2513) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | [Path](../schema/search.md#match-98) | — | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | — | [Path](../schema/search.md#match-99) | [Inspect 1](../../fixtures/research/iosxe.json#L24) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | — | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | [Path](../schema/search.md#match-100) | — | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | — | — | [Vector 1](../../fixtures/typed/iosxe.json#L2631) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | [Path](../schema/search.md#match-101) | — | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | — | — | [Vector 3](../../fixtures/typed/iosxe.json#L2585) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | [Path](../schema/search.md#match-102) | — | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | [Path](../schema/search.md#match-103) | — | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | P | — | [Path](../schema/search.md#match-104) | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | — | [Path](../schema/search.md#match-105) | — | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | — | [Path](../schema/search.md#match-106) | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | — | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | — | [Path](../schema/search.md#match-107) | — | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | [Path](../schema/search.md#match-108) | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | — | [Path](../schema/search.md#match-109) | — | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | [Path](../schema/search.md#match-110) | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | [Path](../schema/search.md#match-111) | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | — | [Path](../schema/search.md#match-112) | — | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | — | [Path](../schema/search.md#match-113) | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | P | — | [Path](../schema/search.md#match-114) | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | P | — | [Path](../schema/search.md#match-115) | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | P | — | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | — | [Path](../schema/search.md#match-116) | — | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | P | — | [Path](../schema/search.md#match-117) | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | P | — | [Path](../schema/search.md#match-118) | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | P | — | [Path](../schema/search.md#match-119) | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | [Path](../schema/search.md#match-120) | [Plan 1](../../fixtures/hardware/iosxe.json#L111) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | — | [Path](../schema/search.md#match-121) | — | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | V | — | [Path](../schema/search.md#match-122) | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | P | — | [Path](../schema/search.md#match-123) | — | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists |
| EVPN | P | — | [Path](../schema/search.md#match-124) | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB and suppression |
| EVPN multihoming | P | — | [Path](../schema/search.md#match-125) | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | P | — | [Path](../schema/search.md#match-126) | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | P | — | [Path](../schema/search.md#match-127) | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | [Path](../schema/search.md#match-128) | [Strict 2](../../fixtures/research/iosxe.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | — | [Path](../schema/search.md#match-129) | [Vector 4](../../fixtures/typed/iosxe.json#L3) · [Strict 3](../../fixtures/research/iosxe.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | — | [Path](../schema/search.md#match-130) | [Vector 4](../../fixtures/typed/iosxe.json#L200) · [Strict 3](../../fixtures/research/iosxe.json#L171) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | [Path](../schema/search.md#match-131) | — | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | — | [Path](../schema/search.md#match-132) | [Vector 4](../../fixtures/typed/iosxe.json#L148) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | [Path](../schema/search.md#match-133) | — | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | V | — | [Path](../schema/search.md#match-134) | — | Zones, pairs, state, inspect, default actions, groups, logs and session timeouts |
| Threat and content policy | P | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | — | [Path](../schema/search.md#match-135) | [Vector 9](../../fixtures/typed/iosxe.json#L397) · [Strict 2](../../fixtures/research/iosxe.json#L199) · [Inspect 1](../../fixtures/research/iosxe.json#L66) | MKA, pre-shared key references, EAP, cipher suite, SCI, confidentiality and replay |
| MACsec forwarding | H | — | — | [Plan 2](../../fixtures/hardware/iosxe.json#L57) | Key rollover, peer fallback, encrypted packet counters, replay drops and line rate |
| IPsec and IKE | V | — | [Path](../schema/search.md#match-136) | — | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD and rekey |
| Remote access | P | — | — | — | PPP, L2TP, SSL, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | — | [Path](../schema/search.md#match-137) | [Plan 1](../../fixtures/hardware/iosxe.json#L102) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| PPPoE and subscribers | P | — | [Path](../schema/search.md#match-138) | — | Server/client, discovery, session limits, virtual template, RADIUS and accounting |
| BNG and service policies | P | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | — | [Path](../schema/search.md#match-139) | [Inspect 1](../../fixtures/research/iosxe.json#L31) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | — | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | [Path](../schema/search.md#match-140) | — | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | — | [Path](../schema/search.md#match-141) | — | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | [Path](../schema/search.md#match-142) | [Plan 2](../../fixtures/hardware/iosxe.json#L48) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | — | — | — | PFC, watchdog, pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | — | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| Failure and upgrade behavior | P | — | — | — | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Image and platform evidence

### Source 12

**vendor-pass** · [CML Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/)

Autonomous image. Tests use single-area OSPF, static NAT and ping.

### Source 13

**caveat** · [CML Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/)

CML warns about virtio subinterfaces and driver dependence for DF-bit probes.

### Source 58

**documented** · [Catalyst 9500 IOS XE 17.17.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/rtng/b_1717_rtng_9500_cg/configuring_ip_unicast_routing.html)

Global routing selection for a Catalyst switch. C8000V router defaults can differ.

### Source 59

**documented** · [Catalyst 9500 IOS XE 17.15.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-15/command_reference/b_1715_9500_cr/ip_addressing__services_commands.html)

Disabling can remove learned IPv6 routing entries. Never apply negative cases to a live device.

### Source 63

**caveat** · [Catalyst 9300 IOS XE 17.18.x transceiver monitoring](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=350)

Read-only observation. Use show interfaces transceiver detail with compatible optics. Check the installed module model and digital monitoring support.

### Source 90

**documented** · [IOS XE 17.x VLAN routing](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_lsw-conf-rout-vlan.html)

Single-tag and native subinterface forms. Validate parent interface mode and platform limits.

### Source 91

**documented** · [IOS XE 17.x QinQ](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan.pdf#page=58)

One explicit inner tag is modeled. Range selectors, EVC rewrite and wildcard matches need separate support.
