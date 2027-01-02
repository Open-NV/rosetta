# IOS XR

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxr.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [IOS XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed XRd.

Of 212 feature families, **160** have primary examples, **137** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 2 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 86 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 53 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 20 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 12 | Unresolved applicability or lab path. Do not assume support. |
| - | 39 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | — | [Path](../schema/search.md#match-iosxr-hostname) | [Vector 3](../../fixtures/typed/iosxr.json#L1295) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | — | [Path](../schema/search.md#match-iosxr-domain-and-resolver) | [Vector 2](../../fixtures/typed/iosxr.json#L1334) · [Strict 3](../../fixtures/research/iosxr.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | — | [Path](../schema/search.md#match-iosxr-banners) | [Vector 2](../../fixtures/typed/iosxr.json#L1391) · [Strict 1](../../fixtures/research/iosxr.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | — | [Path](../schema/search.md#match-iosxr-clock) | [Strict 1](../../fixtures/research/iosxr.json#L2376) · [Candidate 1](../../fixtures/research/iosxr.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | — | [Path](../schema/search.md#match-iosxr-ntp) | [Vector 5](../../fixtures/typed/iosxr.json#L1443) · [Candidate 1](../../fixtures/research/iosxr.json#L122) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | [Path](../schema/search.md#match-iosxr-ptp-and-synce) | [Plan 3](../../fixtures/hardware/iosxr.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | — | — | [Strict 1](../../fixtures/research/iosxr.json#L787) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | — | [Path](../schema/search.md#match-iosxr-console-and-vty) | [Vector 3](../../fixtures/typed/iosxr.json#L3287) · [Strict 1](../../fixtures/research/iosxr.json#L794) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | — | [Path](../schema/search.md#match-iosxr-local-users-and-rbac) | [Strict 2](../../fixtures/research/iosxr.json#L801) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | — | [Path](../schema/search.md#match-iosxr-aaa-method-lists) | [Strict 1](../../fixtures/research/iosxr.json#L808) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | — | [Path](../schema/search.md#match-iosxr-radius) | [Strict 9](../../fixtures/research/iosxr.json#L815) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | — | [Path](../schema/search.md#match-iosxr-tacacs) | [Strict 1](../../fixtures/research/iosxr.json#L822) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | — | [Path](../schema/search.md#match-iosxr-ssh) | [Vector 1](../../fixtures/typed/iosxr.json#L1430) · [Candidate 1](../../fixtures/research/iosxr.json#L339) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | — | [Path](../schema/search.md#match-iosxr-tls-and-trust) | [Strict 1](../../fixtures/research/iosxr.json#L829) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | — | [Path](../schema/search.md#match-iosxr-file-services) | [Strict 2](../../fixtures/research/iosxr.json#L1228) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | [Strict 2](../../fixtures/research/iosxr.json#L2579) · [Plan 1](../../fixtures/hardware/iosxr.json#L129) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | [documented 1415](#source-1415) · [documented 1416](#source-1416) | — | [Plan 13](../../fixtures/hardware/iosxr.json#L480) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | — | — | [Candidate 1](../../fixtures/research/iosxr.json#L66) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | P | — | [Path](../schema/search.md#match-iosxr-event-automation) | [Vector 3](../../fixtures/typed/iosxr.json#L4214) · [Strict 1](../../fixtures/research/iosxr.json#L1291) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | [caveat 790](#source-790) | [Path](../schema/search.md#match-iosxr-zero-touch-provisioning) | [Strict 6](../../fixtures/research/iosxr.json#L2831) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | — | [Path](../schema/search.md#match-iosxr-licensing) | [Vector 2](../../fixtures/typed/iosxr.json#L3509) · [Strict 3](../../fixtures/research/iosxr.json#L1235) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | V | — | [Path](../schema/search.md#match-iosxr-netconf) | [Strict 1](../../fixtures/research/iosxr.json#L836) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | P | [caveat 495](#source-495) · [caveat 585](#source-585) · [caveat 586](#source-586) · [caveat 587](#source-587) · [caveat 590](#source-590) · [caveat 699](#source-699) · [platform-limit 1104](#source-1104) | [Path](../schema/search.md#match-iosxr-restconf) | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | — | [Path](../schema/search.md#match-iosxr-gnmi-and-openconfig) | [Strict 1](../../fixtures/research/iosxr.json#L843) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | — | — | [Strict 5](../../fixtures/research/iosxr.json#L1270) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | — | [Path](../schema/search.md#match-iosxr-telemetry) | [Strict 2](../../fixtures/research/iosxr.json#L73) · [Inspect 2](../../fixtures/research/iosxr.json#L87) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | — | [Path](../schema/search.md#match-iosxr-syslog) | [Strict 2](../../fixtures/research/iosxr.json#L2383) · [Candidate 2](../../fixtures/research/iosxr.json#L129) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | — | [Path](../schema/search.md#match-iosxr-snmp) | [Vector 2](../../fixtures/typed/iosxr.json#L1365) · [Strict 2](../../fixtures/research/iosxr.json#L4259) · [Candidate 1](../../fixtures/research/iosxr.json#L346) · [Inspect 1](../../fixtures/research/iosxr.json#L136) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | — | [Path](../schema/search.md#match-iosxr-netflow-and-ipfix) | [Strict 1](../../fixtures/research/iosxr.json#L773) | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | — | [Path](../schema/search.md#match-iosxr-sflow) | [Strict 1](../../fixtures/research/iosxr.json#L850) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | [Path](../schema/search.md#match-iosxr-span-and-erspan) | [Strict 2](../../fixtures/research/iosxr.json#L857) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | — | — | [Strict 6](../../fixtures/research/iosxr.json#L1165) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | — | [Path](../schema/search.md#match-iosxr-active-probes) | [Strict 1](../../fixtures/research/iosxr.json#L864) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | [Strict 6](../../fixtures/research/iosxr.json#L871) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | — | [Plan 2](../../fixtures/hardware/iosxr.json#L147) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | — | — | [Vector 3](../../fixtures/typed/iosxr.json#L1600) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | — | — | [Vector 2](../../fixtures/typed/iosxr.json#L1657) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | [documented 1437](#source-1437) | [Path](../schema/search.md#match-iosxr-frame-size) | [Vector 3](../../fixtures/typed/iosxr.json#L1543) · [Strict 12](../../fixtures/research/iosxr.json#L3671) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [documented 1636](#source-1636) | — | [Plan 5](../../fixtures/hardware/iosxr.json#L48) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-iosxr-optics-and-phy) | [Plan 1](../../fixtures/hardware/iosxr.json#L21) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | — | [Plan 1](../../fixtures/hardware/iosxr.json#L111) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-iosxr-breakout-and-lanes) | [Plan 3](../../fixtures/hardware/iosxr.json#L12) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | ? | — | — | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | [documented 1417](#source-1417) · [caveat 1418](#source-1418) | — | [Plan 27](../../fixtures/hardware/iosxr.json#L120) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | — | [Path](../schema/search.md#match-iosxr-link-detection) | [Plan 3](../../fixtures/hardware/iosxr.json#L39) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | — | [Path](../schema/search.md#match-iosxr-loopback) | [Strict 2](../../fixtures/research/iosxr.json#L1774) · [Candidate 1](../../fixtures/research/iosxr.json#L206) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | P | [documented 438](#source-438) · [documented 439](#source-439) · [documented 647](#source-647) | [Path](../schema/search.md#match-iosxr-ethernet-wan) | [Strict 3](../../fixtures/research/iosxr.json#L1396) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | V | — | — | [Strict 1](../../fixtures/research/iosxr.json#L878) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 94](#source-94) · [caveat 95](#source-95) | [Path](../schema/search.md#match-iosxr-802-1q-subinterfaces) | [Vector 3](../../fixtures/typed/iosxr.json#L1229) · [Strict 5](../../fixtures/research/iosxr.json#L3573) · [Candidate 1](../../fixtures/research/iosxr.json#L10) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | [documented 647](#source-647) | [Path](../schema/search.md#match-iosxr-qinq-and-evc) | [Vector 13](../../fixtures/typed/iosxr.json#L2711) · [Strict 5](../../fixtures/research/iosxr.json#L885) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | — | — | [Strict 3](../../fixtures/research/iosxr.json#L1788) · [Candidate 2](../../fixtures/research/iosxr.json#L52) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | — | [Path](../schema/search.md#match-iosxr-lacp) | [Strict 7](../../fixtures/research/iosxr.json#L892) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | P | — | — | [Strict 1](../../fixtures/research/iosxr.json#L1221) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | P | [documented 577](#source-577) | [Path](../schema/search.md#match-iosxr-access-vlan) | [Strict 1](../../fixtures/research/iosxr.json#L899) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | P | — | — | [Strict 1](../../fixtures/research/iosxr.json#L906) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | P | [documented 1660](#source-1660) | [Path](../schema/search.md#match-iosxr-svi-and-irb) | [Strict 4](../../fixtures/research/iosxr.json#L913) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | ? | — | [Path](../schema/search.md#match-iosxr-vtp-and-dtp) | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | [caveat 917](#source-917) · [documented 1658](#source-1658) · [documented 1659](#source-1659) | — | [Strict 12](../../fixtures/research/iosxr.json#L3860) · [Plan 1](../../fixtures/hardware/iosxr.json#L1200) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | V | [documented 1658](#source-1658) | [Path](../schema/search.md#match-iosxr-bridging-and-fdb) | [Strict 5](../../fixtures/research/iosxr.json#L1830) · [Inspect 1](../../fixtures/research/iosxr.json#L920) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | P | [documented 578](#source-578) | [Path](../schema/search.md#match-iosxr-stp) | [Strict 1](../../fixtures/research/iosxr.json#L927) · [Plan 1](../../fixtures/hardware/iosxr.json#L273) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | P | — | [Path](../schema/search.md#match-iosxr-stp-edge-protection) | [Plan 2](../../fixtures/hardware/iosxr.json#L192) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | — | [Path](../schema/search.md#match-iosxr-storm-control) | [Strict 1](../../fixtures/research/iosxr.json#L934) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | V | — | [Path](../schema/search.md#match-iosxr-cdp) | [Strict 4](../../fixtures/research/iosxr.json#L941) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | — | [Path](../schema/search.md#match-iosxr-lldp) | [Vector 1](../../fixtures/typed/iosxr.json#L1417) · [Strict 8](../../fixtures/research/iosxr.json#L4021) · [Candidate 1](../../fixtures/research/iosxr.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | P | [caveat 781](#source-781) | — | [Strict 9](../../fixtures/research/iosxr.json#L948) · [Plan 2](../../fixtures/hardware/iosxr.json#L345) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | H | [documented 1289](#source-1289) · [caveat 1290](#source-1290) | [Path](../schema/search.md#match-iosxr-fabric-extenders) | [Plan 3](../../fixtures/hardware/iosxr.json#L453) | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | — | — | [Plan 3](../../fixtures/hardware/iosxr.json#L174) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | H | — | [Path](../schema/search.md#match-iosxr-802-1x-and-mab) | [Plan 3](../../fixtures/hardware/iosxr.json#L201) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | P | — | — | [Vector 3](../../fixtures/typed/iosxr.json#L3653) · [Strict 1](../../fixtures/research/iosxr.json#L955) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | — | [Path](../schema/search.md#match-iosxr-arp-inspection-and-ip-source-guard) | [Plan 3](../../fixtures/hardware/iosxr.json#L183) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | H | [caveat 1403](#source-1403) · [documented 1419](#source-1419) · [caveat 1420](#source-1420) · [caveat 1421](#source-1421) | — | [Plan 15](../../fixtures/hardware/iosxr.json#L768) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | ? | [caveat 648](#source-648) · [caveat 858](#source-858) | — | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | [caveat 648](#source-648) · [caveat 858](#source-858) | — | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | — | [Path](../schema/search.md#match-iosxr-ipv4-addressing) | [Vector 3](../../fixtures/typed/iosxr.json#L1695) · [Strict 2](../../fixtures/research/iosxr.json#L3230) · [Candidate 1](../../fixtures/research/iosxr.json#L3) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | — | [Path](../schema/search.md#match-iosxr-ipv6-addressing) | [Vector 2](../../fixtures/typed/iosxr.json#L1758) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | [documented 1402](#source-1402) | [Path](../schema/search.md#match-iosxr-neighbor-discovery) | [Strict 12](../../fixtures/research/iosxr.json#L962) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | — | — | — | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [documented 1517](#source-1517) | [Path](../schema/search.md#match-iosxr-vrf-and-route-leaking) | [Vector 2](../../fixtures/typed/iosxr.json#L1800) · [Candidate 2](../../fixtures/research/iosxr.json#L59) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | P | — | — | [Vector 1](../../fixtures/typed/iosxr.json#L2414) · [Strict 5](../../fixtures/research/iosxr.json#L969) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | — | [Path](../schema/search.md#match-iosxr-dhcp-relay) | [Strict 6](../../fixtures/research/iosxr.json#L2285) · [Inspect 1](../../fixtures/research/iosxr.json#L976) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | P | — | [Path](../schema/search.md#match-iosxr-dhcpv6) | [Strict 5](../../fixtures/research/iosxr.json#L1382) · [Inspect 1](../../fixtures/research/iosxr.json#L983) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | ? | — | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | V | — | [Path](../schema/search.md#match-iosxr-fhrp-hsrp) | [Strict 4](../../fixtures/research/iosxr.json#L2593) · [Candidate 10](../../fixtures/research/iosxr.json#L367) | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | — | [Path](../schema/search.md#match-iosxr-fhrp-vrrp) | [Strict 4](../../fixtures/research/iosxr.json#L2621) · [Candidate 10](../../fixtures/research/iosxr.json#L381) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | [platform-limit 100](#source-100) · [platform-limit 649](#source-649) | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | V | — | — | [Strict 2](../../fixtures/research/iosxr.json#L990) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | — | — | [Strict 1](../../fixtures/research/iosxr.json#L1256) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | [caveat 794](#source-794) · [caveat 795](#source-795) | [Path](../schema/search.md#match-iosxr-nat64-and-nptv6) | [Strict 5](../../fixtures/research/iosxr.json#L1263) | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | H | — | [Path](../schema/search.md#match-iosxr-carrier-grade-nat) | [Plan 1](../../fixtures/hardware/iosxr.json#L84) | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | — | [Path](../schema/search.md#match-iosxr-reverse-path-validation) | [Vector 6](../../fixtures/typed/iosxr.json#L4068) · [Strict 1](../../fixtures/research/iosxr.json#L997) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | — | [Path](../schema/search.md#match-iosxr-icmp-and-path-discovery) | [Vector 11](../../fixtures/typed/iosxr.json#L2662) · [Strict 5](../../fixtures/research/iosxr.json#L1431) · [Inspect 1](../../fixtures/research/iosxr.json#L1004) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [documented 1517](#source-1517) | [Path](../schema/search.md#match-iosxr-static-routes) | [Vector 6](../../fixtures/typed/iosxr.json#L1837) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | P | — | [Path](../schema/search.md#match-iosxr-policy-based-routing) | [Strict 1](../../fixtures/research/iosxr.json#L1011) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | [Path](../schema/search.md#match-iosxr-ecmp-and-hashing) | [Strict 8](../../fixtures/research/iosxr.json#L1018) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | — | [Path](../schema/search.md#match-iosxr-bfd) | [Strict 4](../../fixtures/research/iosxr.json#L2397) · [Candidate 1](../../fixtures/research/iosxr.json#L143) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | [documented 1896](#source-1896) | [Path](../schema/search.md#match-iosxr-rip-and-ripng) | [Vector 2](../../fixtures/typed/iosxr.json#L3072) · [Strict 9](../../fixtures/research/iosxr.json#L1025) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | P | — | [Path](../schema/search.md#match-iosxr-eigrp) | [Strict 4](../../fixtures/research/iosxr.json#L1242) | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | V | — | [Path](../schema/search.md#match-iosxr-ospfv2) | [Vector 5](../../fixtures/typed/iosxr.json#L790) · [Strict 1](../../fixtures/research/iosxr.json#L4161) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | — | [Path](../schema/search.md#match-iosxr-ospfv3) | [Vector 5](../../fixtures/typed/iosxr.json#L670) · [Strict 7](../../fixtures/research/iosxr.json#L1032) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | — | [Path](../schema/search.md#match-iosxr-ospf-areas) | [Strict 1](../../fixtures/research/iosxr.json#L2390) · [Candidate 1](../../fixtures/research/iosxr.json#L38) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | — | — | [Strict 2](../../fixtures/research/iosxr.json#L1039) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | — | [Path](../schema/search.md#match-iosxr-is-is) | [Strict 4](../../fixtures/research/iosxr.json#L2712) · [Candidate 1](../../fixtures/research/iosxr.json#L150) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | — | [Path](../schema/search.md#match-iosxr-igp-fast-reroute) | [Strict 5](../../fixtures/research/iosxr.json#L1046) | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | — | [Path](../schema/search.md#match-iosxr-redistribution) | [Vector 2](../../fixtures/typed/iosxr.json#L2339) · [Strict 6](../../fixtures/research/iosxr.json#L1053) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [documented 1587](#source-1587) | [Path](../schema/search.md#match-iosxr-prefix-sets) | [Vector 7](../../fixtures/typed/iosxr.json#L1076) · [Strict 7](../../fixtures/research/iosxr.json#L17) · [Candidate 1](../../fixtures/research/iosxr.json#L164) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | — | [Path](../schema/search.md#match-iosxr-community-sets) | [Strict 1](../../fixtures/research/iosxr.json#L1060) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | V | [documented 1051](#source-1051) | [Path](../schema/search.md#match-iosxr-bgp-large-communities) | [Vector 6](../../fixtures/typed/iosxr.json#L3924) · [Strict 5](../../fixtures/research/iosxr.json#L3370) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | — | [Path](../schema/search.md#match-iosxr-as-path-lists) | [Strict 1](../../fixtures/research/iosxr.json#L1067) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | - | — | — | — | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | V | [documented 993](#source-993) · [documented 1588](#source-1588) | [Path](../schema/search.md#match-iosxr-routing-policy-language) | [Vector 6](../../fixtures/typed/iosxr.json#L979) · [Strict 16](../../fixtures/research/iosxr.json#L24) · [Candidate 2](../../fixtures/research/iosxr.json#L157) | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | — | [Path](../schema/search.md#match-iosxr-instance-and-as) | [Strict 1](../../fixtures/research/iosxr.json#L1207) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [documented 1586](#source-1586) | [Path](../schema/search.md#match-iosxr-neighbors) | [Vector 3](../../fixtures/typed/iosxr.json#L1933) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | — | [Path](../schema/search.md#match-iosxr-templates) | [Strict 2](../../fixtures/research/iosxr.json#L1074) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [documented 1586](#source-1586) | — | [Strict 8](../../fixtures/research/iosxr.json#L738) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | — | — | [Vector 3](../../fixtures/typed/iosxr.json#L2031) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | — | [Path](../schema/search.md#match-iosxr-timers-and-restart) | [Vector 1](../../fixtures/typed/iosxr.json#L2005) · [Strict 1](../../fixtures/research/iosxr.json#L752) · [Candidate 1](../../fixtures/research/iosxr.json#L1669) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [documented 1586](#source-1586) | — | [Strict 7](../../fixtures/research/iosxr.json#L2768) · [Candidate 3](../../fixtures/research/iosxr.json#L31) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | — | [Path](../schema/search.md#match-iosxr-prefix-limits) | [Strict 12](../../fixtures/research/iosxr.json#L1312) · [Candidate 2](../../fixtures/research/iosxr.json#L1655) · [Inspect 1](../../fixtures/research/iosxr.json#L178) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | — | — | [Vector 2](../../fixtures/typed/iosxr.json#L2112) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | — | — | [Strict 2](../../fixtures/research/iosxr.json#L745) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | — | [Path](../schema/search.md#match-iosxr-route-reflection) | [Strict 12](../../fixtures/research/iosxr.json#L759) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | V | — | [Path](../schema/search.md#match-iosxr-rpki) | [Vector 1](../../fixtures/typed/iosxr.json#L2387) · [Strict 3](../../fixtures/research/iosxr.json#L1081) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | — | [Path](../schema/search.md#match-iosxr-bgp-monitoring) | [Strict 2](../../fixtures/research/iosxr.json#L1088) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | — | [Path](../schema/search.md#match-iosxr-flowspec) | [Strict 2](../../fixtures/research/iosxr.json#L780) | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | — | — | [Strict 6](../../fixtures/research/iosxr.json#L1095) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | — | [Path](../schema/search.md#match-iosxr-igmp-and-mld) | [Strict 4](../../fixtures/research/iosxr.json#L675) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | [Path](../schema/search.md#match-iosxr-snooping) | [Strict 1](../../fixtures/research/iosxr.json#L1102) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | — | [Path](../schema/search.md#match-iosxr-pim) | [Vector 3](../../fixtures/typed/iosxr.json#L3341) · [Strict 3](../../fixtures/research/iosxr.json#L654) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | — | [Path](../schema/search.md#match-iosxr-msdp-and-anycast-rp) | [Strict 2](../../fixtures/research/iosxr.json#L703) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | [Path](../schema/search.md#match-iosxr-vpn-multicast) | [Strict 3](../../fixtures/research/iosxr.json#L717) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | V | — | [Path](../schema/search.md#match-iosxr-mpls-forwarding) | [Strict 1](../../fixtures/research/iosxr.json#L430) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | — | [Path](../schema/search.md#match-iosxr-ldp) | [Strict 5](../../fixtures/research/iosxr.json#L395) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | V | — | [Path](../schema/search.md#match-iosxr-rsvp-te) | [Strict 20](../../fixtures/research/iosxr.json#L437) · [Inspect 1](../../fixtures/research/iosxr.json#L458) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | T | [vendor-pass 21](#source-21) | [Path](../schema/search.md#match-iosxr-l2vpn) | [Strict 5](../../fixtures/research/iosxr.json#L472) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | V | [documented 1658](#source-1658) | — | [Strict 7](../../fixtures/research/iosxr.json#L486) · [Inspect 1](../../fixtures/research/iosxr.json#L493) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | T | [vendor-pass 21](#source-21) | — | [Vector 4](../../fixtures/typed/iosxr.json#L2446) · [Strict 31](../../fixtures/research/iosxr.json#L507) · [Inspect 2](../../fixtures/research/iosxr.json#L500) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | V | — | [Path](../schema/search.md#match-iosxr-sr-mpls) | [Vector 6](../../fixtures/typed/iosxr.json#L4317) · [Strict 6](../../fixtures/research/iosxr.json#L570) · [Inspect 3](../../fixtures/research/iosxr.json#L528) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | V | — | [Path](../schema/search.md#match-iosxr-srv6) | [Strict 3](../../fixtures/research/iosxr.json#L577) · [Inspect 2](../../fixtures/research/iosxr.json#L584) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | V | — | [Path](../schema/search.md#match-iosxr-sr-policy-and-pcep) | [Strict 10](../../fixtures/research/iosxr.json#L556) · [Inspect 2](../../fixtures/research/iosxr.json#L549) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | [Path](../schema/search.md#match-iosxr-ethernet-oam) | [Plan 1](../../fixtures/hardware/iosxr.json#L75) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | — | [Path](../schema/search.md#match-iosxr-gre-and-ip-tunnels) | [Strict 1](../../fixtures/research/iosxr.json#L1109) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | - | — | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | P | — | [Path](../schema/search.md#match-iosxr-vxlan) | [Strict 4](../../fixtures/research/iosxr.json#L1529) · [Inspect 1](../../fixtures/research/iosxr.json#L1116) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | V | [documented 1659](#source-1659) · [documented 1660](#source-1660) · [documented 1661](#source-1661) | [Path](../schema/search.md#match-iosxr-evpn) | [Vector 5](../../fixtures/typed/iosxr.json#L2158) · [Strict 18](../../fixtures/research/iosxr.json#L605) · [Plan 2](../../fixtures/hardware/iosxr.json#L1209) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | V | [documented 1659](#source-1659) · [documented 1661](#source-1661) | [Path](../schema/search.md#match-iosxr-evpn-multihoming) | [Strict 4](../../fixtures/research/iosxr.json#L640) · [Inspect 1](../../fixtures/research/iosxr.json#L633) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | — | — | [Vector 2](../../fixtures/typed/iosxr.json#L3840) · [Strict 1](../../fixtures/research/iosxr.json#L1333) | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | P | [documented 1556](#source-1556) · [documented 1557](#source-1557) | [Path](../schema/search.md#match-iosxr-lisp-and-fabric-access) | [Vector 4](../../fixtures/typed/iosxr.json#L3407) · [Strict 9](../../fixtures/research/iosxr.json#L3755) | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | — | — | [Strict 2](../../fixtures/research/iosxr.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [documented 1419](#source-1419) | — | [Vector 4](../../fixtures/typed/iosxr.json#L3) · [Strict 3](../../fixtures/research/iosxr.json#L283) · [Candidate 1](../../fixtures/research/iosxr.json#L45) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [documented 1419](#source-1419) | [Path](../schema/search.md#match-iosxr-ipv6-acls) | [Vector 4](../../fixtures/typed/iosxr.json#L200) · [Strict 4](../../fixtures/research/iosxr.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | [documented 1419](#source-1419) · [caveat 1420](#source-1420) | — | [Vector 2](../../fixtures/typed/iosxr.json#L3014) · [Strict 2](../../fixtures/research/iosxr.json#L1410) · [Inspect 1](../../fixtures/research/iosxr.json#L1123) · [Plan 6](../../fixtures/hardware/iosxr.json#L1038) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [documented 1419](#source-1419) · [caveat 1420](#source-1420) · [caveat 1421](#source-1421) | — | [Vector 4](../../fixtures/typed/iosxr.json#L148) · [Plan 15](../../fixtures/hardware/iosxr.json#L903) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | — | [Vector 1](../../fixtures/typed/iosxr.json#L3535) · [Strict 5](../../fixtures/research/iosxr.json#L1130) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | H | [documented 1621](#source-1621) · [caveat 1622](#source-1622) | — | [Vector 3](../../fixtures/typed/iosxr.json#L903) · [Plan 6](../../fixtures/hardware/iosxr.json#L1110) | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | - | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | [caveat 1290](#source-1290) · [documented 1540](#source-1540) | [Path](../schema/search.md#match-iosxr-macsec-policy) | [Vector 14](../../fixtures/typed/iosxr.json#L397) · [Candidate 3](../../fixtures/research/iosxr.json#L101) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | [caveat 1290](#source-1290) | — | [Plan 2](../../fixtures/hardware/iosxr.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | P | [documented 886](#source-886) | [Path](../schema/search.md#match-iosxr-ipsec-and-ike) | [Vector 2](../../fixtures/typed/iosxr.json#L3553) · [Strict 1](../../fixtures/research/iosxr.json#L3034) · [Inspect 1](../../fixtures/research/iosxr.json#L1137) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | ? | [caveat 700](#source-700) | — | — | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | [documented 821](#source-821) | — | [Plan 1](../../fixtures/hardware/iosxr.json#L390) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | P | — | — | [Vector 3](../../fixtures/typed/iosxr.json#L4613) · [Strict 4](../../fixtures/research/iosxr.json#L1144) | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | [documented 865](#source-865) | [Path](../schema/search.md#match-iosxr-classification) | [Vector 1](../../fixtures/typed/iosxr.json#L3131) · [Strict 1](../../fixtures/research/iosxr.json#L2992) · [Candidate 1](../../fixtures/research/iosxr.json#L199) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | [documented 865](#source-865) | — | [Strict 1](../../fixtures/research/iosxr.json#L1151) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | [documented 865](#source-865) | [Path](../schema/search.md#match-iosxr-policing) | [Vector 1](../../fixtures/typed/iosxr.json#L3223) · [Strict 2](../../fixtures/research/iosxr.json#L1158) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | [documented 865](#source-865) | [Path](../schema/search.md#match-iosxr-shaping-and-scheduling) | [Vector 1](../../fixtures/typed/iosxr.json#L3174) · [Strict 2](../../fixtures/research/iosxr.json#L766) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | [Path](../schema/search.md#match-iosxr-buffers-and-wred) | [Strict 12](../../fixtures/research/iosxr.json#L2089) · [Plan 1](../../fixtures/hardware/iosxr.json#L93) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | — | [Path](../schema/search.md#match-iosxr-lossless-ethernet) | [Plan 2](../../fixtures/hardware/iosxr.json#L30) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [caveat 812](#source-812) · [caveat 1421](#source-1421) | [Path](../schema/search.md#match-iosxr-tcam-and-hardware-profiles) | [Plan 4](../../fixtures/hardware/iosxr.json#L102) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| IOS XR hierarchy | V | — | — | [Strict 6](../../fixtures/research/iosxr.json#L1214) | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | - | — | — | — | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |
| SONiC counter polling | - | — | — | — | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | [caveat 813](#source-813) | — | [Plan 3](../../fixtures/hardware/iosxr.json#L138) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | [Strict 1](../../fixtures/research/iosxr.json#L1277) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | [documented 1124](#source-1124) | — | [Vector 3](../../fixtures/typed/iosxr.json#L4270) · [Strict 8](../../fixtures/research/iosxr.json#L1284) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | - | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 21

**vendor-pass** · [CML 2.9 XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/)

CML sample MPLS VPN cases. No claim of physical forwarding rates.

### Source 94

**documented** · [NCS 6000 XR 7.0](https://www.cisco.com/c/en/us/td/docs/routers/ncs6000/software/ncs6k-r7-0/interfaces/configuration/guide/b-interfaces-hardware-component-cg-ncs6000-70x.pdf#page=128)

The L2 attachment procedure specifies l2transport and single, fixed double or wildcard inner VLAN matches. The routed examples separately illustrate dot1q vlan. Confirm the target hardware and train.

### Source 95

**caveat** · [ASR 9000 interface command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/vlan-subinterface-commands.pdf#page=2)

Cisco notes that encapsulation dot1q replaced dot1q vlan on this product line. Preserve the original spelling as an explicit choice.

### Source 100

**platform-limit** · [ASR 9000 IOS XR 7.9.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-79x/implementing-hsrp.html)

Cisco explicitly excludes GLBP on ASR 9000. Other XR families remain unresolved.

### Source 438

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html)

IOS XR 7.x routed Ethernet VLAN subinterface with a single dot1q attachment VLAN and documentation-prefix IPv4 /31 plus IPv6 /127 endpoints. Verify interface path syntax, IPv6 feature availability, and carrier VLAN on the exact ASR 9000/NCS platform and release.

### Source 439

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/m-implement-point-to-point-layer-2-services.html)

IOS XR ASR 9000 L2VPN point-to-point Ethernet service where a VLAN-matched EFP is attached to an xconnect and remote PE over MPLS pseudowire. Requires a supported line card, a reachable MPLS/LDP core and reciprocal remote configuration with matching pseudowire ID. 192.0.2.2 and ID 120 are lab documentation values.

### Source 495

**caveat** · [NCS 5500 IOS XR 7.11.x System Security Guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/711x/configuration/guide/b-system-security-cg-ncs5500-711x/configuring-aaa-services.html)

The AAA section lists RESTCONF as future work. Require separate evidence of an inbound device service on this target. An outbound bootstrap client cannot establish listener support.

### Source 577

**documented** · [ASR 9000 IOS XR 24.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-24xx/carrier-ethernet-model.html)

Check an untagged Ethernet attachment circuit in a bridge domain on an appropriate XR image. The service is distinct from Catalyst PVID, voice VLAN and fallback behavior.

### Source 578

**documented** · [Cisco 8000 IOS XR 7.8.x](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/78x/b-l2vpn-cg-cisco8000-78x/m-multiple-spanning-tree-protocol.html)

MSTP has region and interface configuration. Check support on the chosen virtual platform before testing BPDUs, root election and physical convergence.

### Source 585

**caveat** · [NCS 5500 IOS XR 25.1.x–25.4.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/25xx/configuration/guide/b-system-security-cg-ncs5500-25xx.pdf#page=72)

The AAA section lists RESTCONF as future work. Require separate evidence of an inbound device service on this target. An outbound bootstrap client cannot establish listener support.

### Source 586

**caveat** · [NCS 560 IOS XR 25.1.x–25.4.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/system-security/25xx/b-system-security-cg-25xx-ncs560.pdf#page=85)

The AAA section lists RESTCONF as future work. Require separate evidence of an inbound device service on this target. An outbound bootstrap client cannot establish listener support.

### Source 587

**caveat** · [NCS 540 IOS XR 24.1.x–24.4.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-security/24xx/b-system-security-cg-24xx-ncs540/configuring-aaa-services.html)

The AAA section lists RESTCONF as future work. Require separate evidence of an inbound device service on this target. An outbound bootstrap client cannot establish listener support.

### Source 590

**caveat** · [IOS XR 24.2.1 vendor YANG](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xr/2421/Cisco-IOS-XR-man-restconf-cfg.yang)

The pinned module defines a RESTCONF agent with enable and request limits. A schema alone cannot demonstrate a working device service on a given release.

### Source 647

**documented** · [IOS XR 7.2 NCS 5500 and NCS 560](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5000/interfaces/72x/configuration/guide/b-interfaces-hardware-component-cg-ncs5000-72x/b-interfaces-hardware-component-cg-ncs5000-71x_chapter_01000.html)

Layer 3 QinQ in the default VRF. Check dual-tag support, outer protocol and service scale. MPLS is excluded on this attachment.

### Source 648

**caveat** · [IOS XR NCS 540](https://www.cisco.com/c/en/us/products/collateral/routers/network-convergence-system-500-series-routers/ncs-540-large-density-router-ds.html)

The platform sheet lists dual-stack routing. Global activation and deactivation controls and XRv behavior remain unresolved.

### Source 649

**platform-limit** · [ASR 9000 IOS XR 26.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/ip-addresses/configuration/guide/b-ip-addresses-cg-asr9000-26xx/implementing-hsrp.html)

GLBP is explicitly unsupported on ASR 9000. Applicability remains open for other XR platforms.

### Source 699

**caveat** · [NCS 5500 IOS XR 26.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/26xx/configuration/guide/b-system-security-cg-ncs5500-26xx.pdf#page=72)

The AAA section lists RESTCONF as future work. Require separate evidence of an inbound device service on this target. An outbound bootstrap client cannot establish listener support.

### Source 700

**caveat** · [NCS 5500 IOS XR 26.x management IPsec](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/26xx/configuration/guide/b-system-security-cg-ncs5500-26xx/ipsec-management-traffic.html)

Protecting management traffic to and from a router does not establish a current client remote-access VPN service. Verify the release and exact role.

### Source 781

**caveat** · [ASR 9000 ICCP and mLACP](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-26xx/configuring-link-bundling.html)

Check LDP reachability, peer synchronization, backbone isolation, dual-homed partner selection and physical recovery. Documentation alone cannot establish XRv image support.

### Source 790

**caveat** · [Cisco 8000 IOS XR 24.3.1 and 24.4.1](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html)

Bootz server metadata and management VRF configuration are release specific. Device onboarding and standby card provisioning remain untested.

### Source 794

**caveat** · [ASR 9000 CGv6 over VSM 26.1.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx/cgipv6-over-vsm.html)

ServiceApp bindings and IPv4 pools use a VSM placement. Neither the XRd candidate nor an XRv parser run would qualify that hardware or its translation capacity.

### Source 795

**caveat** · [ASR 9000 CGv6 command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/cgnat/command/reference/b-cgnat-cr-asr9000/b-cgnat-cr-asr9000_chapter_01.html)

Stateful NAT64 permits up to eight IPv4 pools per instance and documents a default IPv6 prefix. Verify effective configuration, platform and resources separately.

### Source 812

**caveat** · [NCS 5500 ACL user-defined keys](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/access-list-commands.html)

Match exact qualifier order to the line card, address family and installed filters. Verify reload requirements and programming.

### Source 813

**caveat** · [Cisco 8000 LPM profile](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/m-cisco-express-forwarding-commands.pdf#page=25)

Route-scale modes depend on the hardware and release. Review classification capacity and resulting FIB, including IPv6 lengths, after reload.

### Source 821

**documented** · [ASR 9000 Enhanced Ethernet](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_010.html)

A global hardware setting enables CTS on eligible line cards. Qualify tagged packet propagation with a peer and test enforcement separately.

### Source 858

**caveat** · [NCS 540 IOS XR 7.7](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/ipaddress/77x/b-ip-addresses-cg-77x-ncs540.pdf)

Addressing examples apply on Ethernet interfaces. A global toggle remains unresolved across XR releases.

### Source 865

**documented** · [NCS 5500 IOS XR 7.10.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/qos/710x/configuration/guide/b-qos-cg-ncs5500-710x.pdf)

Check the ingress or egress direction, class match and supported hardware before measuring DSCP, queue and rate behavior.

### Source 886

**documented** · [NCS 540 IOS XR 26.3.1 selected models](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-security/26xx/b-system-security-cg-26xx-ncs540/m-ipsec-ncs540.html)

IPv4 tunnel mode for locally sourced management traffic. Confirm hardware PID, mirrored policy, interface support and secure provisioning separately. No XRv platform inference.

### Source 917

**caveat** · [ASR 9000 IOS XR 7.9.x Ethernet features](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-9/lxvpn/configuration/guide/b-l2vpn-cg-asr9000-79x/ethernet-features.html)

Bridge domain membership and attachment circuit split horizon leave primary, isolated and community VLAN configuration unverified.

### Source 993

**documented** · [Cisco 8000 routing policy actions](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/cumulative/command/reference/b-routing-cr-cisco8000/m-rpl-commands-1.html)

Absolute MED, signed offsets, outbound IGP cost and max-reachable. Preserve numeric maximum separately and confirm next-hop resolution.

### Source 1051

**documented** · [NCS 5500 IOS XR 26.x](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/26xx/configuration/guide/b-bgp-cg-ncs5500-26xx/implementing-bgp.html)

RPL large-community sets and inline expressions. Verify set contents, control flow, peer type and transmission on the target release.

### Source 1104

**platform-limit** · [DevNet IOS XR Always On sandbox](https://developer.cisco.com/docs/sandbox/getting-started/)

The sandbox guide says RESTCONF is unavailable. Its NETCONF and gNMI examples can test other protocols. Scope this limit to the documented lab.

### Source 1124

**documented** · [ASR 9000 application hosting](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/app-hosting/b-application-hosting-configuration-guide-asr9000/access-the-networking-stack.html)

Linux traffic protection restricts delivery to local applications by service and interface. Confirm both permitted and denied traffic on the selected image. This is separate from transit policy.

### Source 1289

**documented** · [ASR 9000 XR 26.2.1 nV 8011 hosts](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=19)

Fifth-generation high-density Ethernet line cards only. Check 8011 identity, supported inter-chassis link speeds, optics and actual access ports. Distinct from Nexus FEX.

### Source 1290

**caveat** · [ASR 9000 XR 26.2.1 nV 8011 satellite restrictions](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=57)

Cisco excludes MACsec on these satellite port extenders in 26.2.1. Do not infer satellite forwarding from policy syntax or a different physical XR port.

### Source 1402

**documented** · [Cisco 8000 IOS XR 25.4.1 router advertisements](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-stack-traffic-control-and-address-management/ipv6-neighbor-discovery.html)

Control unsolicited messages separately from replies to solicitations. Confirm interface and release support before testing with hosts.

### Source 1403

**caveat** · [Cisco 8000 IOS XR local router advertisement controls](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-stack-traffic-control-and-address-management/ipv6-neighbor-discovery.html)

Outgoing router advertisement settings do not establish that the router filters advertisements from an untrusted sender.

### Source 1415

**documented** · [Cisco 8000 XR firmware settings](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/b-setup-and-upgrade-cisco8k/m_upgrading_fpd_on_cisco_ios_xr_software-8k.pdf#page=10)

Automatic firmware upgrade, card reload and power module selection are saved settings. Power supply defaults vary by release and model. Actual programming requires hardware.

### Source 1416

**documented** · [ASR 9000 64-bit XR line cards](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/system-setup/configuration/guide/b-system-setup-cg-asr9000-26xx/m_upgrading_fpd_on_cisco_ios_xr_software.html)

Global firmware upgrade and reload switches differ from System Admin syntax. Verify programmed and active card firmware on hardware.

### Source 1417

**documented** · [Cisco 8000 chassis controls](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/hw-redundancy-node-admin-commands.html)

Chassis wattage, feed redundancy, fabric monitoring and node shutdown require compatible physical modules, feeds and software.

### Source 1418

**caveat** · [Cisco 8200 and 8800 Q200 processors](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/77x/b-interfaces-config-guide-cisco8k-r77x/m-managing-router-hardware-8k.html)

Fixed and modular profiles have different scopes. High mode is unavailable on some line cards. Activation requires a router or card restart on matching hardware.

### Source 1419

**documented** · [Cisco 8000 XR Layer 2 access lists](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Ingress IPv6 advertisement filtering with an IP ACL on physical and bundle main ports, starting on select systems in 24.2.11. Coexistence with IPv4 and Ethernet filters is hardware dependent.

### Source 1420

**caveat** · [Cisco 8000 XR 26.4.1 egress filters](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ipaddresses-and-services/configuration-guide/ip-addresses-and-services-config-cisco8000/network-protocol-and-interface-integration-overview/ipv4-and-ipv6-acls-in-layer-2.html)

Egress filters need compatible hardware and release. An outgoing advertisement filter does not protect the ingress port. No dedicated RA Guard policy or DHCPv6 guard inference.

### Source 1421

**caveat** · [Cisco 8000 ACL permit statistics](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/access-list-commands.pdf#page=30)

Permit statistics can require a restart and conflict with bridged IP filters. Check additional FlowSpec and MPLS counter limits on the target processor.

### Source 1437

**documented** · [Cisco 8000 IP MTU guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/mtu-overview/ip-mtu.html)

Ethernet MTU on a main port includes a 14-byte header. Verify tag handling and ASIC-specific enforcement. No router trial.

### Source 1517

**documented** · [Cisco 8000 IOS XR 7.0.x static routes in a VRF](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/70x/b-routing-cg-cisco8000-70x.pdf#page=169)

Use router static then the VRF and unicast address family. Rosetta keeps the global address families separate. Check route resolution on the target before use.

### Source 1540

**documented** · [Cisco 8000 IOS XR MACsec command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/security/b-system-security-cr-cisco8000/macsec-encryption-commands.html)

Explicit byte offsets, VLAN tag visibility and LACP, LLDP and PAUSE exceptions. Check release and hardware support for each option and combination.

### Source 1556

**documented** · [ASR 9000 IOS XR routing command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/lisp-commands.html)

IPv4 and IPv6 unicast proxy roles with an IPv4 proxy ingress source and a separate map resolver. Confirm the CLI on the target release. No local XRv or XRd result.

### Source 1557

**documented** · [ASR 9000 IOS XR 26.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/routing/configuration/guide/b-routing-cg-asr9000-26xx/implementing-data-plane-security.html)

Per-instance xTR and map server examples. High Density 100GE cards exclude LISP IPv6 RLOC and data plane security support. Check other cards individually.

### Source 1586

**documented** · [Cisco NCS 540 IOS XR 25.1.x to 25.4.x BGP neighbor policy](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=184)

Attach each direction under the explicit neighbor address family. The examples assume a configured BGP process and a reachable peer. Check both ends of the session on the target release.

### Source 1587

**documented** · [Cisco NCS 540 IOS XR 25.1.x to 25.4.x prefix sets](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=195)

Use canonical IPv4 or IPv6 prefixes with exact or bounded lengths. The offline examples cover ordinary single-family sets only. Verify wildcard and mixed-family sets separately.

### Source 1588

**documented** · [Cisco NCS 540 IOS XR 25.1.x to 25.4.x RPL](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/routing/25xx/b-routing-cg-25xx-ncs540.pdf#page=206)

A pass can be overridden by later actions. Only a single ordered destination chain with no attribute changes or later actions is mapped to OpenConfig. No device trial.

### Source 1621

**documented** · [ASR 9000 IOS XR 26.x VSM NAT44](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=132)

The inside VRF can check TCP sequence numbers against CGN session state and filter return traffic by remote address and optionally port. This covers only NAT44 service traffic.

### Source 1622

**caveat** · [ASR 9000 IOS XR 26.x VSM NAT44](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=54)

Cisco describes a service module. Confirm the VSM, release, numeric TCP window and counter behavior on hardware. XRd and XRv configuration acceptance cannot establish this behavior.

### Source 1636

**documented** · [ASR 9000 IOS XR Gigabit Ethernet](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html)

Explicit negotiation on and off. Combining a manual speed and disabled negotiation assumes a supported copper module. Check the line card and software release before use.

### Source 1658

**documented** · [Cisco 8000 split horizon](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html)

Attachment circuits in group 2 block known and flooded frames within their group. Group 0 stays unrestricted by this mechanism. Verify the target line card. No primary or secondary VLAN mapping is implied.

### Source 1659

**documented** · [Cisco 8000 EVPN E-Tree](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/evpn/evpn-config-cisco8000/wrapper-evpn-e-tree-for-evpn-e-lan/e-tree-implementation-scenarios.html)

Mixed leaf and root sites in one EVI use per-attachment scope. Check remote label signaling, MAC routes and unknown unicast suppression. The RT leaf mode requires separate multihoming checks.

### Source 1660

**documented** · [NCS 5500 IOS XR 25.x E-Tree](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/25xx/configuration/guide/b-l2vpn-cg-ncs5500-25xx/m-configure-evpn-irb-ncs5500.html)

EVI or bridge leaf marking applies to eligible local attachments. Use EVI scope with IRB and verify that the BVI remains a root. NCS57 line cards are excluded from this example.

### Source 1661

**documented** · [NCS 5500 E-Tree command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/b-ncs5500-vpn-cli-reference/m-evpn-commands.html)

Leaf indication and route-target-based all-active leaf operation are separate commands. Verify release support and inspect the remote advertisements.

### Source 1896

**documented** · [NCS 5500 RIP loop prevention](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/m-rip-commands-fretta.html)

Per-interface split-horizon disable takes precedence over poison reverse. Confirm reset syntax and returned configuration on the target release.
