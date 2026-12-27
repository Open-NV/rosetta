# Arista EOS

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/eos.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [cEOS-lab](https://www.arista.com/en/support/software-download) ARM on Apple Silicon.

Of 215 feature families, **148** have primary examples, **65** have strict offline cases and **33** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| V | 90 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 48 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 15 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 18 | Unresolved applicability or lab path. Do not assume support. |
| - | 44 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) | [Path](../schema/search.md#match-eos-hostname) | [Vector 3](../../fixtures/typed/eos.json#L1188) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | — | [Path](../schema/search.md#match-eos-domain-and-resolver) | [Vector 2](../../fixtures/typed/eos.json#L1227) · [Strict 1](../../fixtures/research/eos.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | [Path](../schema/search.md#match-eos-banners) | [Vector 2](../../fixtures/typed/eos.json#L1284) · [Strict 1](../../fixtures/research/eos.json#L339) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | — | [Strict 1](../../fixtures/research/eos.json#L325) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [local-readback 51](#source-51) | [Path](../schema/search.md#match-eos-ntp) | [Vector 3](../../fixtures/typed/eos.json#L1399) · [Strict 1](../../fixtures/research/eos.json#L178) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L626) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L633) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | [Path](../schema/search.md#match-eos-local-users-and-rbac) | [Strict 1](../../fixtures/research/eos.json#L640) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | — | [Path](../schema/search.md#match-eos-aaa-method-lists) | [Strict 1](../../fixtures/research/eos.json#L647) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | — | [Path](../schema/search.md#match-eos-radius) | [Strict 1](../../fixtures/research/eos.json#L654) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | — | [Path](../schema/search.md#match-eos-tacacs) | [Strict 1](../../fixtures/research/eos.json#L661) | Legacy hosts, named groups, deadtime and command authorization |
| SSH | V | — | [Path](../schema/search.md#match-eos-ssh) | [Inspect 2](../../fixtures/research/eos.json#L668) | Version, source filtering, idle timeout, host key references and algorithms |
| TLS and trust | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1053) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1179) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | [Plan 2](../../fixtures/hardware/eos.json#L111) | Standby supervisor, SSO, NSF and switchover on redundant hardware |
| Boot and upgrade | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1193) | Image variables, install/boot modes, rollback, ISSU, warm restart |
| Configuration transactions | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L675) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1046) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | [documented 401](#source-401) | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | — | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | V | — | — | [Inspect 2](../../fixtures/research/eos.json#L682) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | V | — | — | [Inspect 2](../../fixtures/research/eos.json#L689) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L549) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L542) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L556) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | — | — | [Strict 1](../../fixtures/research/eos.json#L332) · [Inspect 1](../../fixtures/research/eos.json#L185) | Buffer, severity, facility, remote transport, VRF, timestamps and rate limit |
| SNMP | V | — | — | [Vector 2](../../fixtures/typed/eos.json#L1258) · [Strict 1](../../fixtures/research/eos.json#L353) | v2c/v3, views, groups, contexts, trap targets, informs and source |
| NetFlow and IPFIX | P | — | — | [Inspect 2](../../fixtures/research/eos.json#L1151) | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | — | [Path](../schema/search.md#match-eos-sflow) | [Inspect 1](../../fixtures/research/eos.json#L192) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L696) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | — | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L710) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1123) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | [Inspect 1](../../fixtures/research/eos.json#L1130) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | — | [Path](../schema/search.md#match-eos-ethernet-identity) | [Vector 3](../../fixtures/typed/eos.json#L1509) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | [local-mismatch 324](#source-324) | [Path](../schema/search.md#match-eos-administrative-state) | [Vector 2](../../fixtures/typed/eos.json#L1566) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | [Path](../schema/search.md#match-eos-frame-size) | [Vector 3](../../fixtures/typed/eos.json#L1452) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Path](../schema/search.md#match-eos-port-speed-and-duplex) | [Plan 1](../../fixtures/hardware/eos.json#L84) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-eos-optics-and-phy) | [Plan 1](../../fixtures/hardware/eos.json#L48) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L66) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-eos-breakout-and-lanes) | [Plan 1](../../fixtures/hardware/eos.json#L39) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | — | [Path](../schema/search.md#match-eos-poe) | [Plan 1](../../fixtures/hardware/eos.json#L30) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L156) | Stack member IDs, priorities, virtual chassis, VDC and module provisioning |
| Link detection | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1095) | Carrier delay, debounce, dampening, UDLD, errdisable and recovery |
| Loopback | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) · [local-readback 391](#source-391) · [local-readback 392](#source-392) · [local-readback 398](#source-398) | — | [Inspect 1](../../fixtures/research/eos.json#L717) | Numbered, host routes, secondary addresses, VRF, source use |
| Routed Ethernet | V | [local-readback 88](#source-88) · [local-readback 322](#source-322) | — | [Strict 1](../../fixtures/research/eos.json#L24) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 96](#source-96) | [Path](../schema/search.md#match-eos-802-1q-subinterfaces) | [Vector 3](../../fixtures/typed/eos.json#L1068) · [Strict 1](../../fixtures/research/eos.json#L206) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1102) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | — | [Path](../schema/search.md#match-eos-port-aggregation) | [Vector 1](../../fixtures/typed/eos.json#L2094) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | — | [Path](../schema/search.md#match-eos-lacp) | [Vector 2](../../fixtures/typed/eos.json#L2050) · [Strict 1](../../fixtures/research/eos.json#L31) | Active/passive, fast/slow, priority, max bundle, suspend and bypass |
| PAgP | - | — | — | — | Desirable, auto, non-silent and negotiated suspension |
| Serial and WAN | ? | — | — | — | Clocking, HDLC, PPP, multilink, Frame Relay and line coding |
| Cellular | - | — | — | — | LTE/5G, APN, SIM profile, signal and failover |
| Wi-Fi | - | — | — | — | SSID mapping, radios, channel, encryption references and client isolation |
| ATM PVCs | - | — | — | — | AAL5 encapsulation, VPI and VCI, shaping, OAM and interface state |
| Frame Relay | - | — | — | — | DLCI binding, LMI type, encapsulation, MFR bundles and counters |
| DSL controllers | - | — | — | — | SHDSL annex and line rate, VDSL training, bonding and dynamic rate changes |
| Vehicle power management | - | — | — | — | Ignition control, battery type, voltage thresholds and shutdown timers |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 406](#source-406) | [Path](../schema/search.md#match-eos-vlan-database) | [Vector 3](../../fixtures/typed/eos.json#L1746) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | [local-mismatch 403](#source-403) · [local-readback 407](#source-407) | [Path](../schema/search.md#match-eos-access-vlan) | [Vector 3](../../fixtures/typed/eos.json#L1765) · [Strict 1](../../fixtures/research/eos.json#L3) | Untagged PVID, voice, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 406](#source-406) · [local-readback 407](#source-407) | [Path](../schema/search.md#match-eos-trunk-vlans) | [Vector 9](../../fixtures/typed/eos.json#L1863) · [Strict 1](../../fixtures/research/eos.json#L10) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) | — | [Strict 2](../../fixtures/research/eos.json#L17) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | - | — | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | — | — | [Inspect 2](../../fixtures/research/eos.json#L724) | Isolated, community, promiscuous, associations and trunk mapping |
| Bridging and FDB | V | [local-mismatch 405](#source-405) · [local-readback 407](#source-407) | — | [Strict 2](../../fixtures/research/eos.json#L1263) · [Inspect 2](../../fixtures/research/eos.json#L731) | Bridge groups, STP domains, aging, static MAC and unknown unicast |
| STP | V | — | [Path](../schema/search.md#match-eos-stp) | [Inspect 1](../../fixtures/research/eos.json#L164) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | V | — | [Path](../schema/search.md#match-eos-stp-edge-protection) | [Inspect 1](../../fixtures/research/eos.json#L738) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Storm control | P | — | — | [Inspect 2](../../fixtures/research/eos.json#L703) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | P | [caveat 400](#source-400) | — | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | — | [Path](../schema/search.md#match-eos-lldp) | [Vector 5](../../fixtures/typed/eos.json#L1310) · [Strict 2](../../fixtures/research/eos.json#L171) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | V | — | [Path](../schema/search.md#match-eos-multichassis-aggregation) | [Inspect 1](../../fixtures/research/eos.json#L38) | vPC domain, peer link, keepalive, MLAG, ICCP, consistency checks |
| Fabric extenders | ? | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L157) | Sticky/static secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L752) | Authenticator, bypass, multi-auth, guest VLAN, CoA and fallback ACL |
| DHCP snooping | P | [local-mismatch 403](#source-403) · [local-readback 406](#source-406) | — | [Strict 2](../../fixtures/research/eos.json#L759) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | [local-rejection 404](#source-404) | — | [Strict 2](../../fixtures/research/eos.json#L1235) · [Inspect 1](../../fixtures/research/eos.json#L766) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1109) | RA guard, DHCPv6 guard, ND inspection, source guard and device tracking |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | V | [documented 60](#source-60) · [local-rejection 67](#source-67) · [local-readback 88](#source-88) · [local-readback 222](#source-222) · [local-readback 313](#source-313) | — | [Vector 2](../../fixtures/typed/eos.json#L1016) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | [documented 61](#source-61) | — | [Vector 2](../../fixtures/typed/eos.json#L1042) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) · [local-mismatch 221](#source-221) · [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 322](#source-322) · [local-readback 392](#source-392) · [local-readback 398](#source-398) | [Path](../schema/search.md#match-eos-ipv4-addressing) | [Vector 3](../../fixtures/typed/eos.json#L1604) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 322](#source-322) | [Path](../schema/search.md#match-eos-ipv6-addressing) | [Vector 2](../../fixtures/typed/eos.json#L1667) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | — | — | [Strict 6](../../fixtures/research/eos.json#L773) | Static ARP/ND, proxy ARP, timeouts, RA interval, flags and prefix lifetimes |
| VRF and route leaking | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) | [Path](../schema/search.md#match-eos-vrf-and-route-leaking) | [Vector 2](../../fixtures/typed/eos.json#L1709) · [Strict 1](../../fixtures/research/eos.json#L73) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | P | — | — | [Inspect 2](../../fixtures/research/eos.json#L780) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) | [Path](../schema/search.md#match-eos-dhcp-relay) | [Vector 1](../../fixtures/typed/eos.json#L2492) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | P | [local-readback 402](#source-402) | [Path](../schema/search.md#match-eos-dhcpv6) | [Strict 2](../../fixtures/research/eos.json#L1249) · [Inspect 1](../../fixtures/research/eos.json#L787) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | ? | — | — | [Inspect 1](../../fixtures/research/eos.json#L1039) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | ? | — | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | [documented 101](#source-101) · [local-mismatch 221](#source-221) · [local-readback 222](#source-222) · [local-readback 313](#source-313) | [Path](../schema/search.md#match-eos-fhrp-vrrp) | [Vector 2](../../fixtures/typed/eos.json#L1134) · [Strict 2](../../fixtures/research/eos.json#L360) · [Inspect 1](../../fixtures/research/eos.json#L115) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | — | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | V | — | [Path](../schema/search.md#match-eos-anycast-gateway) | [Inspect 1](../../fixtures/research/eos.json#L1088) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | [local-incomplete 393](#source-393) · [local-rejection 399](#source-399) | — | [Strict 1](../../fixtures/research/eos.json#L794) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | — | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | — | — | Port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L801) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1116) | Redirects, unreachables, rate limits, fragmentation and PMTUD |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [documented 64](#source-64) · [local-readback 88](#source-88) | [Path](../schema/search.md#match-eos-static-routes) | [Vector 6](../../fixtures/typed/eos.json#L2116) · [Strict 1](../../fixtures/research/eos.json#L108) | v4/v6, default, recursive, discard, distance, tag, name, track and VRF |
| Policy-based routing | P | — | [Path](../schema/search.md#match-eos-policy-based-routing) | [Inspect 2](../../fixtures/research/eos.json#L808) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | — | [Strict 2](../../fixtures/research/eos.json#L815) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | [local-readback 391](#source-391) · [local-readback 398](#source-398) | [Path](../schema/search.md#match-eos-bfd) | [Strict 1](../../fixtures/research/eos.json#L822) | Single/multihop, echo, timers, demand mode, profiles and protocol binding |
| RIP and RIPng | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L829) | Versions, default origination, authentication, passive, offset and timers |
| EIGRP | ? | — | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication |
| OSPFv2 | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) | [Path](../schema/search.md#match-eos-ospfv2) | [Vector 4](../../fixtures/typed/eos.json#L618) · [Strict 1](../../fixtures/research/eos.json#L101) · [Inspect 1](../../fixtures/research/eos.json#L143) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | — | — | [Vector 5](../../fixtures/typed/eos.json#L513) · [Strict 2](../../fixtures/research/eos.json#L836) | AF IPv4/IPv6, instances, per-link enablement and IPsec authentication |
| OSPF areas | V | — | [Path](../schema/search.md#match-eos-ospf-areas) | [Strict 2](../../fixtures/research/eos.json#L843) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | [Strict 1](../../fixtures/research/eos.json#L136) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [local-readback 392](#source-392) · [local-readback 398](#source-398) | [Path](../schema/search.md#match-eos-is-is) | [Strict 1](../../fixtures/research/eos.json#L850) · [Inspect 3](../../fixtures/research/eos.json#L934) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L857) | LFA, remote LFA, TI-LFA, repair paths and link/node protection |
| Redistribution | V | — | [Path](../schema/search.md#match-eos-redistribution) | [Inspect 1](../../fixtures/research/eos.json#L864) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [local-rejection 220](#source-220) · [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 363](#source-363) · [local-control-plane 364](#source-364) | [Path](../schema/search.md#match-eos-prefix-sets) | [Vector 7](../../fixtures/typed/eos.json#L849) · [Strict 4](../../fixtures/research/eos.json#L220) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | [local-rejection 315](#source-315) · [local-readback 318](#source-318) | [Path](../schema/search.md#match-eos-community-sets) | [Strict 1](../../fixtures/research/eos.json#L871) | Standard, expanded, extended, large, regex, exact and additive |
| AS path lists | V | [local-mismatch 316](#source-316) · [local-readback 318](#source-318) | [Path](../schema/search.md#match-eos-as-path-lists) | [Strict 1](../../fixtures/research/eos.json#L878) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [local-readback 222](#source-222) · [local-readback 313](#source-313) · [local-readback 318](#source-318) · [local-readback 363](#source-363) · [local-control-plane 364](#source-364) | — | [Vector 7](../../fixtures/typed/eos.json#L693) · [Strict 3](../../fixtures/research/eos.json#L248) · [Inspect 2](../../fixtures/research/eos.json#L59) | Sequence, match groups, set actions, continue, call, permit and deny |
| Routing Policy Language | ? | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | [local-rejection 52](#source-52) · [local-readback 88](#source-88) | [Path](../schema/search.md#match-eos-instance-and-as) | [Strict 1](../../fixtures/research/eos.json#L374) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [local-readback 88](#source-88) · [local-control-plane 219](#source-219) · [local-control-plane 364](#source-364) | [Path](../schema/search.md#match-eos-neighbors) | [Vector 3](../../fixtures/typed/eos.json#L2212) · [Strict 2](../../fixtures/research/eos.json#L45) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | [Path](../schema/search.md#match-eos-templates) | [Strict 1](../../fixtures/research/eos.json#L381) · [Inspect 1](../../fixtures/research/eos.json#L122) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [local-readback 88](#source-88) · [local-control-plane 219](#source-219) · [local-control-plane 364](#source-364) | — | [Strict 1](../../fixtures/research/eos.json#L388) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | [Vector 3](../../fixtures/typed/eos.json#L2310) · [Inspect 1](../../fixtures/research/eos.json#L395) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | [Path](../schema/search.md#match-eos-timers-and-restart) | [Vector 1](../../fixtures/typed/eos.json#L2284) · [Strict 1](../../fixtures/research/eos.json#L402) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [local-readback 363](#source-363) · [local-control-plane 364](#source-364) | — | [Vector 1](../../fixtures/typed/eos.json#L2437) · [Strict 1](../../fixtures/research/eos.json#L409) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | [Path](../schema/search.md#match-eos-prefix-limits) | [Strict 3](../../fixtures/research/eos.json#L416) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | [local-readback 88](#source-88) · [local-control-plane 219](#source-219) · [local-control-plane 364](#source-364) | — | [Vector 3](../../fixtures/typed/eos.json#L2391) · [Strict 1](../../fixtures/research/eos.json#L423) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | — | [Strict 2](../../fixtures/research/eos.json#L430) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | [Path](../schema/search.md#match-eos-route-reflection) | [Strict 2](../../fixtures/research/eos.json#L437) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1025) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1137) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | — | — | [Inspect 3](../../fixtures/research/eos.json#L885) | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L892) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L444) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L451) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | — | [Path](../schema/search.md#match-eos-pim) | [Inspect 1](../../fixtures/research/eos.json#L458) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | [Path](../schema/search.md#match-eos-msdp-and-anycast-rp) | [Inspect 1](../../fixtures/research/eos.json#L465) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1165) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L472) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L479) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | P | — | [Path](../schema/search.md#match-eos-rsvp-te) | [Inspect 1](../../fixtures/research/eos.json#L486) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | P | — | [Path](../schema/search.md#match-eos-l2vpn) | [Inspect 1](../../fixtures/research/eos.json#L493) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1144) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L500) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L507) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L899) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | V | — | — | [Inspect 1](../../fixtures/research/eos.json#L1032) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L75) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | — | — | [Strict 1](../../fixtures/research/eos.json#L535) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | - | — | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | V | — | [Path](../schema/search.md#match-eos-vxlan) | [Inspect 2](../../fixtures/research/eos.json#L80) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists |
| EVPN | V | — | [Path](../schema/search.md#match-eos-evpn) | [Inspect 2](../../fixtures/research/eos.json#L129) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB and suppression |
| EVPN multihoming | P | — | [Path](../schema/search.md#match-eos-evpn-multihoming) | [Inspect 1](../../fixtures/research/eos.json#L521) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1172) | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | ? | — | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | — | [Strict 2](../../fixtures/research/eos.json#L276) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [local-readback 224](#source-224) · [local-readback 313](#source-313) | — | [Vector 4](../../fixtures/typed/eos.json#L3) · [Strict 3](../../fixtures/research/eos.json#L66) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [local-readback 224](#source-224) · [local-readback 313](#source-313) | — | [Vector 4](../../fixtures/typed/eos.json#L200) · [Strict 3](../../fixtures/research/eos.json#L150) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L563) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [local-rejection 223](#source-223) · [local-rejection 225](#source-225) · [local-rejection 314](#source-314) · [local-rejection 319](#source-319) · [local-readback 322](#source-322) · [local-rejection 323](#source-323) | [Path](../schema/search.md#match-eos-acl-bindings) | [Vector 4](../../fixtures/typed/eos.json#L148) · [Inspect 1](../../fixtures/research/eos.json#L570) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L577) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | ? | — | — | — | Zones, pairs, state, inspect, default actions, groups, logs and session timeouts |
| Threat and content policy | - | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | — | [Path](../schema/search.md#match-eos-macsec-policy) | [Vector 6](../../fixtures/typed/eos.json#L397) · [Inspect 2](../../fixtures/research/eos.json#L87) | MKA, pre-shared key references, EAP, cipher suite, SCI, confidentiality and replay |
| MACsec forwarding | H | — | — | [Plan 3](../../fixtures/hardware/eos.json#L57) | Key rollover, peer fallback, encrypted packet counters, replay drops and line rate |
| IPsec and IKE | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L906) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD and rekey |
| Remote access | - | — | — | — | PPP, L2TP, SSL, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | ? | — | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| PPPoE and subscribers | ? | — | — | — | Server/client, discovery, session limits, virtual template, RADIUS and accounting |
| BNG and service policies | ? | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | — | [Path](../schema/search.md#match-eos-classification) | [Inspect 1](../../fixtures/research/eos.json#L584) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | [Inspect 2](../../fixtures/research/eos.json#L199) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | [Path](../schema/search.md#match-eos-policing) | [Inspect 1](../../fixtures/research/eos.json#L598) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | — | [Path](../schema/search.md#match-eos-shaping-and-scheduling) | [Inspect 1](../../fixtures/research/eos.json#L605) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | [Path](../schema/search.md#match-eos-buffers-and-wred) | [Inspect 1](../../fixtures/research/eos.json#L612) · [Plan 1](../../fixtures/hardware/eos.json#L138) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | — | [Path](../schema/search.md#match-eos-lossless-ethernet) | [Inspect 1](../../fixtures/research/eos.json#L619) · [Plan 1](../../fixtures/hardware/eos.json#L12) | PFC, watchdog, pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | — | — | [Plan 2](../../fixtures/hardware/eos.json#L21) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| Application optimization | - | — | — | — | AppQoE service nodes, TCP optimization, data redundancy elimination and clustering |
| Service insertion | - | — | — | — | Service chains, service transport pairs, control-plane learning and health checks |
| Endpoint tracking | - | — | — | — | Endpoint IP, DNS or API target, SLA parameters, Boolean lists and state changes |
| Underlay transport limits | - | — | — | — | Per-tunnel controller limits, port hopping, low-bandwidth and last resort circuit behavior |
| Device identity and location | - | — | — | — | Organization, site, system IP, overlay identity, geography and controller group assignment |

## Platform

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NX-OS feature activation | - | — | — | — | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
| IOS XR hierarchy | - | — | — | — | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | V | — | — | — | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L147) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | — | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | — | — | [Inspect 1](../../fixtures/research/eos.json#L1186) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | - | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent |

## Image and platform evidence

### Source 51

**local-readback** · [cEOSarm-lab 4.35.8M](../../fixtures/captures/eos/provenance.json)

Filtered same-session hostname, Loopback101 including description and /32, and NTP server. Explicit no shutdown was absent from readback.

### Source 52

**local-rejection** · [cEOSarm-lab 4.35.8M](../../fixtures/captures/eos/bgp-unavailable.txt)

This guest rejected router bgp 64512 in global configuration mode. Additional prerequisites and other modes remain unverified.

### Source 60

**documented** · [EOS IPv4](https://www.arista.com/en/um-eos/eos-ipv4)

Default VRF only. The delete-routes option and per-VRF forms need separate handling. Disabled state may be absent on readback.

### Source 61

**documented** · [EOS IPv6](https://www.arista.com/en/um-eos/eos-ipv6)

Default VRF only. Disabling the command can remove the line from the running configuration.

### Source 64

**documented** · [EOS IPv4 static routing](https://www.arista.com/en/um-eos/eos-ipv4)

A null interface discards traffic. Installation and BGP advertisement need independent checks.

### Source 67

**local-rejection** · [cEOSarm-lab 4.35.8M with isolated veth pairs](../../fixtures/captures/eos/routing/initial-rejection.txt)

Ethernet1 detected. ip routing unavailable on seven attempts. Ira and Etba startup failures. No BGP command reached in this trial.

### Source 88

**local-readback** · [cEOSarm-lab 4.35.8M with isolated veth pairs and TUN](../../fixtures/captures/eos/routing/running-readback.cfg)

Running-config confirmed a routed Ethernet port, loopback, Null0 route, BGP AS and router ID, remote AS, IPv4 activation and network statement. No remote speaker or forwarding test.

### Source 96

**documented** · [EOS Ethernet Ports](https://www.arista.com/en/um-eos/eos-ethernet-ports)

The routed subinterface form uses encapsulation dot1q vlan. VLAN translation on a physical interface is a distinct case.

### Source 101

**documented** · [EOS VRRP and VARP](https://www.arista.com/en/um-eos/eos-vrrp-and-varp)

IPv6 uses version 3. The ipv4 version selector controls IPv4 only. Check virtual address scope and group peers separately.

### Source 219

**local-control-plane** · [cEOSarm-lab 4.35.8M with isolated IPv4 peer](../../fixtures/captures/eos/peer/readback.json)

Default VRF IPv4 eBGP OPEN and KEEPALIVE, UPDATE in each direction, best path selection and peer withdrawal with the local route still selected. No data forwarding or convergence timing.

### Source 220

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 1](../../fixtures/captures/eos/campaign/trial-1.json)

A global inline IPv6 sequence was rejected. The subsequent list-mode test passed in trial 3.

### Source 221

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 1](../../fixtures/captures/eos/campaign/trial-1.json)

Overlapping SVI networks were present in this trial. Two addresses and the virtual address were absent from the selected readback. Distinct subnets returned all three in trial 2.

### Source 222

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 3](../../fixtures/captures/eos/campaign/trial-3.json)

Eight accepted fragments and scoped readbacks. Includes IPv6 prefix-list mode, per-VRF routing and passive OSPF. No route leaking, adjacency, DHCP exchange or VRRP failover tested.

### Source 223

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 3](../../fixtures/captures/eos/campaign/trial-3.json)

The inbound IPv4 ip access-group command was rejected on Vlan110. The following IPv6 binding was skipped. Filter enforcement remains untested.

### Source 224

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 4](../../fixtures/captures/eos/campaign/trial-4.json)

One prefix permit rule returned inside each named ACL. The subsequent SVI attachment failed.

### Source 225

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 4](../../fixtures/captures/eos/campaign/trial-4.json)

The alternative ipv4 access-group spelling was also rejected on Vlan110. No operational filter test.

### Source 313

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

Nine cases matched selected running lines. ACL definitions were checked separately. No forwarding, policy enforcement or route leaking tested.

### Source 314

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The guest independently rejected inbound IPv4 and IPv6 ACL bindings on Vlan110. This does not establish a general EOS limitation.

### Source 315

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The named standard form was rejected. Subsequent community route-map steps were skipped.

### Source 316

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The AS-path route-map reference matched, but the list definition did not match the exact expected line. No route advertisement was attempted.

### Source 318

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 6](../../fixtures/captures/eos/campaign/trial-6.json)

A named community without the legacy standard word and an AS-path list with explicit any origin matched their expected lines and unattached route maps. No live peer or filter behavior tested.

### Source 319

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 6](../../fixtures/captures/eos/campaign/trial-6.json)

IPv4 and IPv6 SVI ACL bindings were independently rejected again. Both ACL definitions matched.

### Source 322

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

Ethernet2 returned no switchport and both addresses. Independent inbound IPv4 and IPv6 ACL bindings matched on this routed interface. No traffic enforcement test.

### Source 323

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

Each of the same IPv4 and IPv6 bindings returned unavailable_command three times on Vlan110.

### Source 324

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

The CLI accepted no shutdown on Ethernet2 but omitted it from filtered readback. No operational state check.

### Source 363

**local-readback** · [cEOSarm-lab 4.35.8M BGP policy](../../fixtures/captures/eos/policy/verified-lines.txt)

Exact submitted policy lines matched in running configuration. Saved as a sorted projection without hierarchy.

### Source 364

**local-control-plane** · [cEOSarm-lab 4.35.8M isolated policy peer](../../fixtures/captures/eos/policy/readback.json)

Two independent IPv4 prefix sets. One permitted and one excluded route each way. Both local routes selected before and after peer withdrawal. No traffic or convergence timing.

### Source 391

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Loopback30 retained its BFD timers and multiplier. No activation, peer or failure test.

### Source 392

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Eight matching interface and process statements including passive Loopback31 and the IPv4 unicast family. No adjacency or route check.

### Source 393

**local-incomplete** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Unexpected CLI prompt at the profile command. Only ACL lines were observed. Overload was never sent. No evidence of rejection or operation.

### Source 398

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 2](../../fixtures/captures/eos/routing-features/trial-2.json)

A fresh guest repeated the timer and passive interface readbacks. No peer, failure or adjacency claim.

### Source 399

**local-rejection** · [cEOSarm-lab 4.35.8M routing features trial 2](../../fixtures/captures/eos/routing-features/trial-2.json)

The profile command was unavailable at the global prompt. The ACL appeared in the readback. The overload child was skipped.

### Source 400

**caveat** · [Arista 7050S interoperability trial](https://www.arista.com/assets/data/pdf/JointPapers/Aruba_AristaInteroperability.pdf#page=6)

Forwarding CDP between Cisco endpoints was tested. Configuring an EOS CDP agent, hold time or timers remains unresolved.

### Source 401

**documented** · [EOS initial switch access](https://www.arista.com/en/um-eos/eos-initial-switch-access)

ZTP depends on startup file state and DHCP-provided provisioning information. Reproduce in a disposable first-boot environment before relying on provisioning.

### Source 402

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

All five interface lines matched including the relay server and explicit source. No packet test.

### Source 403

**local-mismatch** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

All three global snooping commands and the access VLAN appeared. Explicit switchport mode access did not match. No binding test.

### Source 404

**local-rejection** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

The DAI VLAN and client IP source guard commands independently returned unavailable. The DAI case did not reach port trust or rate controls.

### Source 405

**local-mismatch** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

The static command was accepted. The exact interface spelling and explicit mode did not match the selected lines. No frame forwarding claim.

### Source 406

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 2](../../fixtures/captures/eos/switching-features/trial-2.json)

Nine selected lines matched for VLAN 221 with Option 82 and an explicit trunk. No DHCP exchange or binding test.

### Source 407

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 2](../../fixtures/captures/eos/switching-features/trial-2.json)

Both static MAC entries matched with compact interface names. The selected scope contains explicit trunk mode on Ethernet3 and the access VLAN on Ethernet4. Effective port state is unverified.
