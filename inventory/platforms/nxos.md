# Nexus NX-OS

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/nxos.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Nexus 9000v](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/), CML 9500v test subset.

Of 212 feature families, **161** have primary examples, **144** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 9 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 73 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 55 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 23 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| X | 2 | Documented limitation of the selected virtual image. This says nothing about all physical SKUs. |
| ? | 13 | Unresolved applicability or lab path. Do not assume support. |
| - | 37 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | — | [Path](../schema/search.md#match-nxos-hostname) | [Vector 3](../../fixtures/typed/nxos.json#L1441) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | [documented 1853](#source-1853) | — | [Vector 2](../../fixtures/typed/nxos.json#L1480) · [Strict 12](../../fixtures/research/nxos.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | — | [Vector 2](../../fixtures/typed/nxos.json#L1537) · [Strict 1](../../fixtures/research/nxos.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | [Path](../schema/search.md#match-nxos-clock) | [Strict 1](../../fixtures/research/nxos.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | — | — | [Vector 6](../../fixtures/typed/nxos.json#L1563) · [Strict 1](../../fixtures/research/nxos.json#L115) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | [Path](../schema/search.md#match-nxos-ptp-and-synce) | [Plan 2](../../fixtures/hardware/nxos.json#L75) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L696) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | — | [Vector 3](../../fixtures/typed/nxos.json#L3921) · [Strict 1](../../fixtures/research/nxos.json#L703) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L710) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L717) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L724) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | [documented 16](#source-16) | — | [Strict 5](../../fixtures/research/nxos.json#L731) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | — | [Path](../schema/search.md#match-nxos-ssh) | [Strict 4](../../fixtures/research/nxos.json#L738) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | — | [Path](../schema/search.md#match-nxos-tls-and-trust) | [Strict 2](../../fixtures/research/nxos.json#L1277) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L745) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | [Plan 4](../../fixtures/hardware/nxos.json#L111) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | — | — | [Strict 5](../../fixtures/research/nxos.json#L1284) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | — | — | [Inspect 2](../../fixtures/research/nxos.json#L1291) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | — | — | [Strict 4](../../fixtures/research/nxos.json#L752) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | — | — | [Vector 2](../../fixtures/typed/nxos.json#L5011) · [Strict 1](../../fixtures/research/nxos.json#L1438) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | [Path](../schema/search.md#match-nxos-licensing) | [Vector 2](../../fixtures/typed/nxos.json#L4131) · [Strict 4](../../fixtures/research/nxos.json#L1417) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | V | [documented 19](#source-19) | [Path](../schema/search.md#match-nxos-netconf) | [Strict 1](../../fixtures/research/nxos.json#L563) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | V | [documented 19](#source-19) | [Path](../schema/search.md#match-nxos-restconf) | [Strict 1](../../fixtures/research/nxos.json#L1746) · [Inspect 1](../../fixtures/research/nxos.json#L570) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | [documented 19](#source-19) | [Path](../schema/search.md#match-nxos-gnmi-and-openconfig) | [Strict 1](../../fixtures/research/nxos.json#L577) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | [documented 19](#source-19) | [Path](../schema/search.md#match-nxos-vendor-apis) | [Strict 1](../../fixtures/research/nxos.json#L584) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | [documented 19](#source-19) | [Path](../schema/search.md#match-nxos-telemetry) | [Strict 5](../../fixtures/research/nxos.json#L129) · [Inspect 1](../../fixtures/research/nxos.json#L143) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | — | [Path](../schema/search.md#match-nxos-syslog) | [Strict 11](../../fixtures/research/nxos.json#L122) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | — | [Path](../schema/search.md#match-nxos-snmp) | [Vector 2](../../fixtures/typed/nxos.json#L1511) · [Strict 4](../../fixtures/research/nxos.json#L339) · [Inspect 2](../../fixtures/research/nxos.json#L101) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | — | [Path](../schema/search.md#match-nxos-netflow-and-ipfix) | [Strict 3](../../fixtures/research/nxos.json#L759) | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | — | [Path](../schema/search.md#match-nxos-sflow) | [Strict 1](../../fixtures/research/nxos.json#L773) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | — | [Strict 4](../../fixtures/research/nxos.json#L780) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L1487) · [Inspect 1](../../fixtures/research/nxos.json#L1494) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | P | — | [Path](../schema/search.md#match-nxos-active-probes) | [Strict 3](../../fixtures/research/nxos.json#L794) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | [Strict 2](../../fixtures/research/nxos.json#L1305) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | [Plan 2](../../fixtures/hardware/nxos.json#L138) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | — | [Path](../schema/search.md#match-nxos-ethernet-identity) | [Vector 3](../../fixtures/typed/nxos.json#L1743) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | — | [Path](../schema/search.md#match-nxos-administrative-state) | [Vector 2](../../fixtures/typed/nxos.json#L1800) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | [Path](../schema/search.md#match-nxos-frame-size) | [Vector 3](../../fixtures/typed/nxos.json#L1686) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Path](../schema/search.md#match-nxos-port-speed-and-duplex) | [Plan 2](../../fixtures/hardware/nxos.json#L102) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | — | [Plan 6](../../fixtures/hardware/nxos.json#L48) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | — | [Plan 1](../../fixtures/hardware/nxos.json#L84) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-nxos-breakout-and-lanes) | [Plan 3](../../fixtures/hardware/nxos.json#L12) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | [documented 298](#source-298) | [Path](../schema/search.md#match-nxos-poe) | [Plan 4](../../fixtures/hardware/nxos.json#L201) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | — | [Plan 2](../../fixtures/hardware/nxos.json#L129) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L808) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | T | [vendor-pass 14](#source-14) | — | [Strict 1](../../fixtures/research/nxos.json#L1200) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | P | [documented 440](#source-440) · [documented 441](#source-441) | [Path](../schema/search.md#match-nxos-ethernet-wan) | [Strict 2](../../fixtures/research/nxos.json#L1599) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | T | [vendor-pass 14](#source-14) | — | [Strict 1](../../fixtures/research/nxos.json#L185) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 17](#source-17) · [documented 93](#source-93) | — | [Vector 3](../../fixtures/typed/nxos.json#L1199) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | — | — | [Strict 4](../../fixtures/research/nxos.json#L815) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | T | [vendor-pass 14](#source-14) · [documented 16](#source-16) · [documented 959](#source-959) | — | [Vector 1](../../fixtures/typed/nxos.json#L2385) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | [documented 16](#source-16) · [documented 959](#source-959) | [Path](../schema/search.md#match-nxos-lacp) | [Vector 2](../../fixtures/typed/nxos.json#L2341) · [Strict 12](../../fixtures/research/nxos.json#L24) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-vlan-database) | [Vector 3](../../fixtures/typed/nxos.json#L2037) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | — | [Path](../schema/search.md#match-nxos-access-vlan) | [Vector 3](../../fixtures/typed/nxos.json#L2056) · [Strict 2](../../fixtures/research/nxos.json#L10) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-trunk-vlans) | [Vector 9](../../fixtures/typed/nxos.json#L2154) · [Strict 3](../../fixtures/research/nxos.json#L17) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | T | [vendor-pass 14](#source-14) · [documented 17](#source-17) | — | [Strict 2](../../fixtures/research/nxos.json#L3) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | P | [documented 296](#source-296) · [platform-limit 297](#source-297) | [Path](../schema/search.md#match-nxos-vtp-and-dtp) | [Strict 4](../../fixtures/research/nxos.json#L822) | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | — | [Path](../schema/search.md#match-nxos-private-vlan) | [Strict 1](../../fixtures/research/nxos.json#L829) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | V | [documented 1650](#source-1650) | — | [Vector 3](../../fixtures/typed/nxos.json#L3690) · [Strict 12](../../fixtures/research/nxos.json#L1571) · [Inspect 1](../../fixtures/research/nxos.json#L836) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | T | [vendor-pass 14](#source-14) · [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-stp) | [Strict 5](../../fixtures/research/nxos.json#L1207) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | V | [documented 1862](#source-1862) · [documented 1870](#source-1870) | [Path](../schema/search.md#match-nxos-stp-edge-protection) | [Vector 1](../../fixtures/typed/nxos.json#L2407) · [Strict 28](../../fixtures/research/nxos.json#L3426) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L843) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | T | [vendor-pass 14](#source-14) · [documented 17](#source-17) | [Path](../schema/search.md#match-nxos-cdp) | [Strict 3](../../fixtures/research/nxos.json#L1179) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-lldp) | [Strict 10](../../fixtures/research/nxos.json#L346) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | T | [vendor-pass 14](#source-14) · [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-multichassis-aggregation) | [Strict 1](../../fixtures/research/nxos.json#L31) · [Plan 3](../../fixtures/hardware/nxos.json#L39) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | H | [documented 830](#source-830) · [documented 835](#source-835) | [Path](../schema/search.md#match-nxos-fabric-extenders) | [Plan 6](../../fixtures/hardware/nxos.json#L93) | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | H | — | — | [Vector 2](../../fixtures/typed/nxos.json#L4362) · [Plan 1](../../fixtures/hardware/nxos.json#L174) | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | H | — | [Path](../schema/search.md#match-nxos-storage-ethernet) | [Vector 2](../../fixtures/typed/nxos.json#L4324) · [Plan 1](../../fixtures/hardware/nxos.json#L183) | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | T | [vendor-pass 14](#source-14) | [Path](../schema/search.md#match-nxos-port-security) | [Strict 6](../../fixtures/research/nxos.json#L647) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | — | [Path](../schema/search.md#match-nxos-802-1x-and-mab) | [Vector 1](../../fixtures/typed/nxos.json#L3784) · [Strict 1](../../fixtures/research/nxos.json#L1613) · [Inspect 2](../../fixtures/research/nxos.json#L87) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | P | — | — | [Strict 6](../../fixtures/research/nxos.json#L619) · [Inspect 1](../../fixtures/research/nxos.json#L73) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | — | — | [Strict 18](../../fixtures/research/nxos.json#L1543) · [Inspect 1](../../fixtures/research/nxos.json#L626) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L633) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | ? | [caveat 857](#source-857) | — | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | [caveat 857](#source-857) | — | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | — | — | [Vector 3](../../fixtures/typed/nxos.json#L1838) · [Strict 3](../../fixtures/research/nxos.json#L2362) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | — | — | [Vector 2](../../fixtures/typed/nxos.json#L1901) · [Strict 1](../../fixtures/research/nxos.json#L857) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | — | — | [Strict 4](../../fixtures/research/nxos.json#L1249) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | — | — | — | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [documented 1516](#source-1516) | [Path](../schema/search.md#match-nxos-vrf-and-route-leaking) | [Vector 5](../../fixtures/typed/nxos.json#L1943) · [Strict 1](../../fixtures/research/nxos.json#L199) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | X | [excluded 15](#source-15) · [caveat 491](#source-491) · [caveat 636](#source-636) · [caveat 843](#source-843) | — | — | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | — | — | [Vector 1](../../fixtures/typed/nxos.json#L2942) · [Strict 5](../../fixtures/research/nxos.json#L80) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | P | — | — | [Vector 3](../../fixtures/typed/nxos.json#L5637) · [Strict 11](../../fixtures/research/nxos.json#L1018) · [Inspect 1](../../fixtures/research/nxos.json#L864) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | ? | — | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | T | [vendor-pass 14](#source-14) · [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-fhrp-hsrp) | [Vector 4](../../fixtures/typed/nxos.json#L1265) · [Strict 3](../../fixtures/research/nxos.json#L360) | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | — | [Path](../schema/search.md#match-nxos-fhrp-vrrp) | [Vector 2](../../fixtures/typed/nxos.json#L1385) · [Strict 3](../../fixtures/research/nxos.json#L381) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | P | — | — | [Strict 4](../../fixtures/research/nxos.json#L1312) | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L1669) · [Inspect 1](../../fixtures/research/nxos.json#L1319) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | — | — | [Strict 3](../../fixtures/research/nxos.json#L871) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | [caveat 796](#source-796) · [caveat 797](#source-797) | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | — | — | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | P | — | [Path](../schema/search.md#match-nxos-reverse-path-validation) | [Vector 6](../../fixtures/typed/nxos.json#L4865) · [Strict 1](../../fixtures/research/nxos.json#L1060) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | — | — | [Vector 9](../../fixtures/typed/nxos.json#L3562) · [Strict 3](../../fixtures/research/nxos.json#L1368) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [documented 1516](#source-1516) | [Path](../schema/search.md#match-nxos-static-routes) | [Vector 6](../../fixtures/typed/nxos.json#L2621) · [Strict 3](../../fixtures/research/nxos.json#L850) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | P | — | [Path](../schema/search.md#match-nxos-policy-based-routing) | [Vector 4](../../fixtures/typed/nxos.json#L3578) · [Strict 2](../../fixtures/research/nxos.json#L885) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | [documented 17](#source-17) | [Path](../schema/search.md#match-nxos-ecmp-and-hashing) | [Strict 10](../../fixtures/research/nxos.json#L899) · [Inspect 1](../../fixtures/research/nxos.json#L983) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | P | — | [Path](../schema/search.md#match-nxos-bfd) | [Strict 2](../../fixtures/research/nxos.json#L906) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | P | [documented 384](#source-384) · [caveat 783](#source-783) · [caveat 807](#source-807) · [documented 1895](#source-1895) | — | [Vector 1](../../fixtures/typed/nxos.json#L3859) · [Strict 21](../../fixtures/research/nxos.json#L913) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | V | — | [Path](../schema/search.md#match-nxos-eigrp) | [Strict 4](../../fixtures/research/nxos.json#L927) | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | V | [documented 17](#source-17) | [Path](../schema/search.md#match-nxos-ospfv2) | [Vector 3](../../fixtures/typed/nxos.json#L793) · [Strict 2](../../fixtures/research/nxos.json#L45) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | [documented 17](#source-17) · [caveat 1307](#source-1307) | [Path](../schema/search.md#match-nxos-ospfv3) | [Vector 5](../../fixtures/typed/nxos.json#L688) · [Strict 7](../../fixtures/research/nxos.json#L941) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | — | — | [Strict 5](../../fixtures/research/nxos.json#L948) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L955) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [caveat 18](#source-18) | [Path](../schema/search.md#match-nxos-is-is) | [Vector 13](../../fixtures/typed/nxos.json#L4400) · [Strict 20](../../fixtures/research/nxos.json#L2033) · [Inspect 4](../../fixtures/research/nxos.json#L969) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | ? | [caveat 492](#source-492) · [caveat 493](#source-493) | — | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | — | [Path](../schema/search.md#match-nxos-redistribution) | [Vector 6](../../fixtures/typed/nxos.json#L3165) · [Strict 6](../../fixtures/research/nxos.json#L990) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | — | — | [Vector 7](../../fixtures/typed/nxos.json#L1032) · [Strict 4](../../fixtures/research/nxos.json#L213) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L1221) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | V | [documented 1050](#source-1050) | — | [Vector 6](../../fixtures/typed/nxos.json#L4649) · [Strict 3](../../fixtures/research/nxos.json#L2705) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L1235) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [documented 992](#source-992) | — | [Vector 8](../../fixtures/typed/nxos.json#L847) · [Strict 12](../../fixtures/research/nxos.json#L241) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | — | [Path](../schema/search.md#match-nxos-instance-and-as) | [Strict 1](../../fixtures/research/nxos.json#L402) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [documented 17](#source-17) | [Path](../schema/search.md#match-nxos-neighbors) | [Vector 3](../../fixtures/typed/nxos.json#L2717) · [Strict 5](../../fixtures/research/nxos.json#L38) · [Inspect 1](../../fixtures/research/nxos.json#L206) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L409) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [documented 17](#source-17) | — | [Strict 1](../../fixtures/research/nxos.json#L416) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | [Vector 3](../../fixtures/typed/nxos.json#L2815) · [Inspect 1](../../fixtures/research/nxos.json#L423) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | — | [Vector 5](../../fixtures/typed/nxos.json#L2789) · [Strict 2](../../fixtures/research/nxos.json#L430) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L437) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | — | [Strict 7](../../fixtures/research/nxos.json#L444) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | — | — | [Vector 2](../../fixtures/typed/nxos.json#L2896) · [Strict 1](../../fixtures/research/nxos.json#L451) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | — | [Strict 2](../../fixtures/research/nxos.json#L458) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | — | [Strict 7](../../fixtures/research/nxos.json#L465) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | P | — | — | [Vector 4](../../fixtures/typed/nxos.json#L3293) · [Strict 3](../../fixtures/research/nxos.json#L1326) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | P | — | [Path](../schema/search.md#match-nxos-bgp-monitoring) | [Strict 2](../../fixtures/research/nxos.json#L1333) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | ? | [caveat 494](#source-494) | — | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | P | — | — | [Strict 2](../../fixtures/research/nxos.json#L1340) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | [caveat 18](#source-18) | [Path](../schema/search.md#match-nxos-igmp-and-mld) | [Strict 1](../../fixtures/research/nxos.json#L472) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | [Path](../schema/search.md#match-nxos-snooping) | [Strict 1](../../fixtures/research/nxos.json#L479) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | [documented 17](#source-17) | [Path](../schema/search.md#match-nxos-pim) | [Vector 3](../../fixtures/typed/nxos.json#L3972) · [Strict 1](../../fixtures/research/nxos.json#L486) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | [Path](../schema/search.md#match-nxos-msdp-and-anycast-rp) | [Strict 1](../../fixtures/research/nxos.json#L493) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | [Path](../schema/search.md#match-nxos-vpn-multicast) | [Strict 1](../../fixtures/research/nxos.json#L500) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | [documented 17](#source-17) | — | [Strict 1](../../fixtures/research/nxos.json#L507) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | P | — | [Path](../schema/search.md#match-nxos-ldp) | [Strict 1](../../fixtures/research/nxos.json#L514) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | H | [documented 300](#source-300) | — | [Vector 3](../../fixtures/typed/nxos.json#L4157) · [Plan 1](../../fixtures/hardware/nxos.json#L219) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | P | — | — | [Strict 5](../../fixtures/research/nxos.json#L1361) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | H | [documented 299](#source-299) | — | [Strict 4](../../fixtures/research/nxos.json#L1809) · [Plan 1](../../fixtures/hardware/nxos.json#L210) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | P | — | — | [Vector 4](../../fixtures/typed/nxos.json#L3384) · [Strict 7](../../fixtures/research/nxos.json#L521) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | P | — | — | [Strict 3](../../fixtures/research/nxos.json#L528) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | P | — | [Path](../schema/search.md#match-nxos-srv6) | [Strict 3](../../fixtures/research/nxos.json#L1375) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | P | — | [Path](../schema/search.md#match-nxos-sr-policy-and-pcep) | [Strict 10](../../fixtures/research/nxos.json#L1452) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | — | [Plan 2](../../fixtures/hardware/nxos.json#L156) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L1347) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | ? | — | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | V | [documented 16](#source-16) | — | [Strict 1](../../fixtures/research/nxos.json#L535) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | V | [documented 16](#source-16) | [Path](../schema/search.md#match-nxos-evpn) | [Vector 5](../../fixtures/typed/nxos.json#L2983) · [Strict 2](../../fixtures/research/nxos.json#L542) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | P | [documented 1602](#source-1602) · [documented 1603](#source-1603) | [Path](../schema/search.md#match-nxos-evpn-multihoming) | [Vector 10](../../fixtures/typed/nxos.json#L5785) · [Strict 4](../../fixtures/research/nxos.json#L549) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | — | — | [Vector 2](../../fixtures/typed/nxos.json#L4244) · [Strict 2](../../fixtures/research/nxos.json#L2334) · [Inspect 1](../../fixtures/research/nxos.json#L556) | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | H | [documented 881](#source-881) | — | [Vector 4](../../fixtures/typed/nxos.json#L4059) · [Plan 3](../../fixtures/hardware/nxos.json#L489) | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | P | — | — | [Vector 2](../../fixtures/typed/nxos.json#L5119) · [Strict 3](../../fixtures/research/nxos.json#L1354) | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | H | [documented 1401](#source-1401) | — | [Plan 6](../../fixtures/hardware/nxos.json#L561) | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | — | [Strict 1](../../fixtures/research/nxos.json#L598) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | — | — | [Vector 4](../../fixtures/typed/nxos.json#L3) · [Strict 5](../../fixtures/research/nxos.json#L269) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | — | — | [Vector 4](../../fixtures/typed/nxos.json#L200) · [Strict 5](../../fixtures/research/nxos.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | — | [Vector 2](../../fixtures/typed/nxos.json#L3801) · [Strict 1](../../fixtures/research/nxos.json#L605) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [documented 1834](#source-1834) | — | [Vector 4](../../fixtures/typed/nxos.json#L148) · [Strict 6](../../fixtures/research/nxos.json#L52) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | [Path](../schema/search.md#match-nxos-control-plane-policing) | [Strict 1](../../fixtures/research/nxos.json#L612) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | ? | — | — | — | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | - | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | [documented 1539](#source-1539) | [Path](../schema/search.md#match-nxos-macsec-policy) | [Vector 15](../../fixtures/typed/nxos.json#L397) · [Strict 4](../../fixtures/research/nxos.json#L66) · [Inspect 2](../../fixtures/research/nxos.json#L59) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | — | — | [Plan 2](../../fixtures/hardware/nxos.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | X | [excluded 20](#source-20) · [caveat 1307](#source-1307) | — | [Strict 4](../../fixtures/research/nxos.json#L1382) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | - | — | — | — | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | — | — | [Plan 3](../../fixtures/hardware/nxos.json#L192) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | ? | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L654) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L661) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | [Path](../schema/search.md#match-nxos-policing) | [Strict 1](../../fixtures/research/nxos.json#L668) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | [caveat 946](#source-946) | [Path](../schema/search.md#match-nxos-shaping-and-scheduling) | [Strict 2](../../fixtures/research/nxos.json#L675) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | [caveat 946](#source-946) | — | [Strict 9](../../fixtures/research/nxos.json#L689) · [Plan 1](../../fixtures/hardware/nxos.json#L30) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | [caveat 945](#source-945) | — | [Strict 11](../../fixtures/research/nxos.json#L682) · [Plan 2](../../fixtures/hardware/nxos.json#L3) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [caveat 810](#source-810) | — | [Plan 7](../../fixtures/hardware/nxos.json#L21) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| NX-OS feature activation | V | — | [Path](../schema/search.md#match-nxos-nx-os-feature-activation) | [Vector 13](../../fixtures/typed/nxos.json#L2426) | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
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
| Device resource behavior | H | [caveat 811](#source-811) | — | [Plan 3](../../fixtures/hardware/nxos.json#L147) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | [Strict 1](../../fixtures/research/nxos.json#L1480) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | — | — | [Vector 3](../../fixtures/typed/nxos.json#L5035) · [Strict 1](../../fixtures/research/nxos.json#L1424) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | - | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 14

**vendor-pass** · [CML 9500v](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/)

CML 9500v test topology. The multichassis case is vPC.

### Source 15

**excluded** · [CML 9500v](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/)

Server case only. Relay and snooping require independent testing.

### Source 16

**documented** · [9300v Lite 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)

Includes 802.1Q trunks, RST and VXLAN EVPN. No assertion for every variant.

### Source 17

**documented** · [9300v Lite 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)

PIM-SM, BGP and MP-BGP are listed. ECMP does not certify ASIC hash behavior.

### Source 18

**caveat** · [9300v Lite 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)

The Lite table specifies broadcast behavior for IS-IS and L2 multicast. Membership protocol behavior is not established.

### Source 19

**documented** · [9300v Lite 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)

NX-API, DME, YANG and gNMI access. No particular OpenConfig path is qualified by this entry.

### Source 20

**excluded** · [9300v Lite 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html)

Cisco explicitly excludes IPsec on Lite.

### Source 93

**documented** · [NX-OS 10.4(x) layer 3 interfaces](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-104x/m_configuring_layer_3_interfaces_9x.pdf#page=9)

Verify the routed parent, VLAN restrictions and release-specific platform constraints before use.

### Source 296

**documented** · [Nexus 9000 10.4(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-104x/m-configuring-vtp.html)

Transparent VTP relay and local VLAN operation. Check the release before assuming client learning, server operation or pruning.

### Source 297

**platform-limit** · [Catalyst to Nexus 7000 migration](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nvt/phase1/C6toN7/C6toN7Results.pdf#page=6)

DTP negotiation is unsupported for this migration target. Provision the trunk modes at both ends explicitly.

### Source 298

**documented** · [N9K-C93108TC-FX3P](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/hw/n93108tc-fx3p-hig/cisco-nexus-93108tc-fx3p-nx-os-mode-switch-hardware-installation-guide/m_overview1.html)

Physical ports 1 to 48 on the named model support inline power. A guest cannot negotiate a power budget with a powered endpoint.

### Source 299

**documented** · [Nexus 7000 8.x](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_l2vpn_vpls.html)

Licensed MPLS PE and remote pseudowire peer. A Nexus 9000v cannot qualify this chassis-specific service.

### Source 300

**documented** · [Nexus 7000 8.x](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/mpls/config/cisco_mpls_config_guide_8x/mp_te_RSVP.html)

Licensed MPLS traffic engineering with a compatible IGP and explicit reservable bandwidth. Check admission, path and failure handling on a multi-node lab.

### Source 384

**documented** · [Nexus 9300 and 9500 NX-OS 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-configuring-ripng.html)

RIPng on these families from 10.2(3)F. Check IPv6 interface activation, multipath selection and actual peer exchange on the target. The physical guide does not confirm the virtual image.

### Source 440

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-104x/m_configuring_layer_3_interfaces_9x.pdf)

Synthetic untagged point-to-point handoff for Nexus 9000 NX-OS 10.4(x). The interface must be capable of routed Layer 3 operation and the example is not a platform qualification. Verify port mode and hardware support. The /31 is a point-to-point prefix.

### Source 441

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-104x/m_configuring_layer_3_interfaces_9x.pdf)

Synthetic single-tag routed handoff for Nexus 9000 NX-OS 10.4(x). Cisco documents dot1Q encapsulation and IP addressing on routed subinterfaces. Verify SKU, port mode, and subinterface limits. The /31 is a point-to-point prefix.

### Source 491

**caveat** · [Nexus 9000 NX-OS Security Configuration Guide 10.4(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-104x/m-configuring-dhcp.html)

The relay command points to an external DHCP server. The guide also covers the client and snooping roles. The separate server exclusion applies to the CML 9500v image.

### Source 492

**caveat** · [Nexus 9000 NX-OS Unicast Routing Guide 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html)

The OSPF chapter covers SPF optimizations and BFD failure detection. A precomputed OSPF LFA repair path needs separate verification.

### Source 493

**caveat** · [Nexus 9000 NX-OS VXLAN Guide 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.html)

The Layer 2 Fast Reroute example covers EVPN multihoming and host paths. IGP repair support remains unresolved.

### Source 494

**caveat** · [Nexus 9000 NX-OS Unicast Routing Guide 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide.pdf)

The reviewed 10.7 unicast guide did not provide a FlowSpec configuration example or a release and platform support table. Applicability remains open.

### Source 636

**caveat** · [Nexus 9000 NX-OS 10.6(2) and later](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-dhcp.html)

A local Guest Shell or Docker server can be a relay destination under specific conditions. The server is a separate workload. This does not establish native DHCP server CLI or remove the CML exclusion.

### Source 783

**caveat** · [Nexus 9000 NX-OS 10.7(x) RIP](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-rip-93x.html)

The documented physical Nexus IPv4 handoff depends on model, feature activation and interface filters. Verify release support and actual inbound and outbound advertisements on a qualified peer.

### Source 796

**caveat** · [Nexus 9000 NX-OS 9.3(x) NAT](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/interfaces/configuration/guide/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x/b-cisco-nexus-9000-nx-os-interfaces-configuration-guide-93x_chapter_01011.html)

This NAT implementation is limited to IPv4 unicast. It cannot be used to infer NAT64 or NPTv6 availability across NX-OS.

### Source 797

**caveat** · [Nexus 9000 NX-OS 10.5(x) interfaces guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x.pdf#page=407)

The NAT chapter limits translation to IPv4 unicast. Scope any exclusion to this implementation. The 9300v lab does not qualify hardware NAT.

### Source 807

**caveat** · [Nexus 9000 NX-OS 10.7(x) Layer 3 subinterfaces](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html)

The Ethernet subinterface guide distinguishes unit and VLAN ranges. Check the RIP instance, supported hardware and release, reciprocal filters and withdrawal over the actual tagged link.

### Source 810

**caveat** · [Nexus 9000 10.7(x) static egress](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html)

Account for width, supervisor and other allocations. Dynamic TCAM and template-only ASICs need separate qualification. No simulator allocation proof.

### Source 811

**caveat** · [Nexus 9000 10.7(x) host scale](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.pdf#page=21)

Check ASIC and slot eligibility, IPv4 and IPv6 capacity and required reload. Exclude dual-stack host scale on border gateways.

### Source 830

**documented** · [Nexus 9000 NX-OS 10.5(x) FEX parent](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fex/cisco-nexus-2000-series-nx-os-fabric-extender-configuration-guide-for-cisco-nexus-9000-series-switches--release-105x/m-configuring-fex.html)

FEX association needs a supported parent, compatible extender and a working fabric link. Verify port-channel membership, static pinning restrictions and host port availability.

### Source 835

**documented** · [Nexus 6000 static Ethernet fabric links](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/command/reference/fex/7x/n6k-fex-cr/n6k-fex_cmds_p.html)

Use the parent-specific feature activation, verify the allowed static link count on the actual parent and extender and qualify host redistribution during link failure.

### Source 843

**caveat** · [Nexus 9000 NX-OS 10.7(x) hosted server boundary](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html)

The switch can relay DHCPv4 to a separate local Guest Shell or host-networked container process on selected physical ToR systems. This is not a native server-pool command or a Nexus 9000v qualification.

### Source 857

**caveat** · [Nexus 9000 10.6 and 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_layer_3_interfaces_9x.html)

Routed port mode and IPv6 addressing are interface settings. The cited command set does not establish a device-wide switch for either family.

### Source 881

**documented** · [Nexus 7000 NX-OS 8.2(1) line cards](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/lisp/configuration/guide/b_NX-OS_LISP_Configuration_Guide/b_NX-OS_LISP_Configuration_Guide_chapter_01.html)

Global IPv4 and IPv6 ITR and resolver forms on supported hardware. F3 and M3 from 8.2(1), F2 excluded. No 9300v Lite validation.

### Source 945

**caveat** · [Nexus 9000 10.7(x) network policy](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x/configuring-priority-flow-control/enable-priority-flow-control-on-a-traffic-class.html)

Pause and receive-only PFC require compatible classes, interface activation and ASIC headroom. A CONFIG_DB or CLI round trip cannot establish peer behavior. Check the release and line card before applying a global policy.

### Source 946

**caveat** · [Nexus 9000 10.6(x) queue classes](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/qos/cisco-nexus-9000-series-nx-os-quality-of-service-configuration-guide-106x.pdf#page=40)

Queue class declarations describe system classes. Confirm active queue mode and actual class-to-group mapping before interpreting WRED and scheduler settings. Creating custom queue classes is outside the documented MQC procedure.

### Source 959

**documented** · [Nexus 9000 NX-OS 10.7 Ethernet aggregation](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_port_channels_93x.html)

Member priorities, fast negotiation, minimum active links, active-link ceiling and individual suspension. Verify chassis and module limits.

### Source 992

**documented** · [Nexus 9000 NX-OS 9.3 route maps](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/unicast/configuration/guide/b-cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-93x/b-cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-93x_chapter_0100000.html)

Scalar, signed metric and vector fields with an MTU ceiling of 16777215. Check redistribution and peer behavior on the target release.

### Source 1050

**documented** · [Nexus 9000 NX-OS 10.6(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html)

Named sequenced lists and route maps. EVPN requires 10.6(2)F or later. Check release and AF separately on a virtual Nexus.

### Source 1307

**caveat** · [Nexus 9000 10.6(x) OSPFv3 over Ethernet](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ospfv3-93x.html)

Cisco documents OSPFv3 transport protection with feature ospfv3 and feature imp. Key-chain references require separate provisioning from 10.4(1)F. Confirm platform eligibility and matching peers. The Lite exclusion applies to the image. Generic site-to-site IKE remains unqualified.

### Source 1401

**documented** · [Nexus 9000 NX-OS 10.6(x) GENEVE hardware bit](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_g_cmds.html)

Global and analytics enable or disable setting only. Check the ASIC on a physical switch. No GRETAP or tunnel endpoint claim.

### Source 1516

**documented** · [Nexus 9000 NX-OS 10.7(x) named VRF static routes](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_static_routing.pdf#page=7)

IPv4 and IPv6 routes are children of vrf context. Examples cover address next hops within the same VRF. Validate resolution and table membership on the target release.

### Source 1539

**documented** · [Nexus 9000 NX-OS 10.7(x) MACsec](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html)

Explicit confidentiality offsets and alternate EAPoL MAC address and EtherType. Check the ASIC, line card and scope across ports before changing an egress mapping.

### Source 1602

**documented** · [Nexus 9000 NX-OS 10.7(x) Ethernet segment identifiers](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.pdf#page=44)

A Type 0 ESI uses ten bytes starting with 00. For Type 3 the system MAC can be inherited or local. An omitted discriminator uses the port-channel number. Check both endpoints and the actual L2 bundle.

### Source 1603

**documented** · [Nexus 9000 NX-OS 10.7(x) EVPN core-link protection](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/vxlan/cisco-n9000-series-nx-os-vxlan-configuration-guide-release-107x/m_configuring_vpc_multihoming.pdf#page=42)

The physical-IP design needs a unique Layer 2 fast-reroute source per leaf and core tracking on routed spine links. Review election, EAD-EVI advertisement and recovery settings with EVPN peers. This does not demonstrate IGP fast reroute.

### Source 1650

**documented** · [Nexus 9000 NX-OS 10.7 switchport blocking](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-switchport-blocking.html)

Applies across VLANs forwarding on the port and across a switched port channel. Check the specific hardware, VLAN membership and forwarding behavior.

### Source 1834

**documented** · [Nexus 9000 10.5(x) port ACLs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html)

Ingress IPv4 and IPv6 port ACLs have distinct syntax from routed filters. Check platform, TCAM and forwarding on each targeted interface or port channel.

### Source 1853

**documented** · [Nexus 9000 NX-OS 10.7 DNS client](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_dns.html)

The enclosing VRF owns the DNS client. A use-vrf qualifier specifies fallback. Source-interface availability depends on platform and DME support. Check static address family syntax on older versions.

### Source 1862

**documented** · [Nexus 7000 Layer 2 command reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus7000/sw/layer2/command/cisco_nexus7000_layer2_command_ref/cisco_nexus7000_layer2_command_ref_chapter_0111.html)

Global port type edge guard and filter defaults are separate from the default edge role. Check each release and port type.

### Source 1870

**documented** · [Nexus 9000 NX-OS 10.7 errdisable retry](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_basic_interface_parameters_93x.html)

BPDU Guard is a named recovery cause. The shared interval ranges from 30 to 65535 seconds. Confirm whether the condition persists before recovery.

### Source 1895

**documented** · [Nexus 9000 10.7 RIPng poison reverse](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-configuring-ripng.html)

The IPv6 interface setting belongs to the RIPng instance on that port. Check the address family and support for the target Nexus model and release.
