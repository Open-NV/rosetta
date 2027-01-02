# Community SONiC

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/sonic.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [SONiC VS](https://github.com/sonic-net/sonic-buildimage/blob/master/platform/vs/README.vsdocker.md) CONFIG_DB and software paths.

Of 212 feature families, **124** have primary examples, **122** have strict offline cases and **128** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| V | 57 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 66 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 12 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| N | 1 | The cited platform source expressly limits support. Check the exact vendor distribution and release. |
| ? | 34 | Unresolved applicability or lab path. Do not assume support. |
| - | 42 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | [local-readback 920](#source-920) | [Path](../schema/search.md#match-sonic-hostname) | [Vector 3](../../fixtures/typed/sonic.json#L1022) · [Strict 3](../../fixtures/research/sonic.json#L2719) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | [local-readback 82](#source-82) · [local-readback 265](#source-265) · [local-readback 266](#source-266) · [local-readback 267](#source-267) · [local-readback 1852](#source-1852) | [Path](../schema/search.md#match-sonic-domain-and-resolver) | [Vector 2](../../fixtures/typed/sonic.json#L1061) · [Strict 9](../../fixtures/research/sonic.json#L311) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | P | [local-readback 85](#source-85) | [Path](../schema/search.md#match-sonic-banners) | [Strict 1](../../fixtures/research/sonic.json#L332) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | [local-readback 347](#source-347) | [Path](../schema/search.md#match-sonic-clock) | [Strict 1](../../fixtures/research/sonic.json#L1221) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [local-readback 44](#source-44) · [local-readback 84](#source-84) · [local-readback 310](#source-310) · [local-readback 1785](#source-1785) | [Path](../schema/search.md#match-sonic-ntp) | [Vector 5](../../fixtures/typed/sonic.json#L1144) · [Strict 11](../../fixtures/research/sonic.json#L157) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | [caveat 562](#source-562) | — | — | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | [local-readback 222](#source-222) · [local-readback 622](#source-622) | — | [Strict 2](../../fixtures/research/sonic.json#L353) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | P | [local-readback 259](#source-259) · [local-readback 260](#source-260) · [local-readback 261](#source-261) · [documented 575](#source-575) | [Path](../schema/search.md#match-sonic-console-and-vty) | [Vector 4](../../fixtures/typed/sonic.json#L3313) · [Strict 3](../../fixtures/research/sonic.json#L612) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | P | [local-readback 713](#source-713) | — | [Strict 9](../../fixtures/research/sonic.json#L2439) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | P | [local-readback 223](#source-223) · [local-readback 310](#source-310) | [Path](../schema/search.md#match-sonic-aaa-method-lists) | [Strict 2](../../fixtures/research/sonic.json#L360) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | [local-readback 224](#source-224) | [Path](../schema/search.md#match-sonic-radius) | [Strict 1](../../fixtures/research/sonic.json#L367) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | [local-readback 225](#source-225) | [Path](../schema/search.md#match-sonic-tacacs) | [Strict 1](../../fixtures/research/sonic.json#L374) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | [local-readback 226](#source-226) · [local-readback 294](#source-294) · [local-readback 622](#source-622) | [Path](../schema/search.md#match-sonic-ssh) | [Strict 4](../../fixtures/research/sonic.json#L381) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | [local-readback 284](#source-284) · [local-readback 622](#source-622) · [local-readback 1782](#source-1782) | — | [Strict 6](../../fixtures/research/sonic.json#L787) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | ? | [caveat 701](#source-701) | — | — | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | [local-readback 676](#source-676) · [local-readback 677](#source-677) | — | [Strict 2](../../fixtures/research/sonic.json#L2264) · [Plan 2](../../fixtures/hardware/sonic.json#L66) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | [local-readback 682](#source-682) · [local-readback 683](#source-683) · [local-readback 684](#source-684) · [local-readback 685](#source-685) · [local-readback 686](#source-686) · [local-readback 687](#source-687) | — | [Strict 6](../../fixtures/research/sonic.json#L2341) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | [local-readback 310](#source-310) | — | [Strict 1](../../fixtures/research/sonic.json#L885) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | P | [local-readback 688](#source-688) · [local-readback 689](#source-689) · [local-readback 690](#source-690) · [local-readback 691](#source-691) · [local-readback 692](#source-692) · [local-readback 693](#source-693) · [local-readback 694](#source-694) · [local-readback 695](#source-695) | — | [Strict 8](../../fixtures/research/sonic.json#L2383) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | [local-readback 262](#source-262) · [local-readback 263](#source-263) · [local-readback 264](#source-264) · [local-readback 634](#source-634) | [Path](../schema/search.md#match-sonic-zero-touch-provisioning) | [Strict 5](../../fixtures/research/sonic.json#L633) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | ? | [caveat 702](#source-702) | — | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | P | [caveat 301](#source-301) · [caveat 703](#source-703) · [documented 1639](#source-1639) · [documented 1640](#source-1640) · [caveat 1641](#source-1641) · [local-incomplete 1642](#source-1642) · [local-readback 1643](#source-1643) | — | [Strict 6](../../fixtures/research/sonic.json#L4420) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | P | [local-readback 346](#source-346) | — | [Strict 1](../../fixtures/research/sonic.json#L1214) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | [local-readback 227](#source-227) · [local-readback 622](#source-622) · [local-readback 1782](#source-1782) | [Path](../schema/search.md#match-sonic-gnmi-and-openconfig) | [Strict 4](../../fixtures/research/sonic.json#L388) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | [local-readback 229](#source-229) · [local-readback 622](#source-622) | — | [Strict 2](../../fixtures/research/sonic.json#L402) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | [local-readback 45](#source-45) · [local-readback 622](#source-622) · [local-readback 1782](#source-1782) | [Path](../schema/search.md#match-sonic-telemetry) | [Strict 17](../../fixtures/research/sonic.json#L164) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | [local-mismatch 83](#source-83) · [local-readback 398](#source-398) | [Path](../schema/search.md#match-sonic-syslog) | [Strict 2](../../fixtures/research/sonic.json#L318) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | [local-readback 87](#source-87) | [Path](../schema/search.md#match-sonic-snmp) | [Vector 2](../../fixtures/typed/sonic.json#L1092) · [Strict 1](../../fixtures/research/sonic.json#L346) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | ? | — | — | — | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | [local-readback 230](#source-230) · [local-readback 231](#source-231) | [Path](../schema/search.md#match-sonic-sflow) | [Vector 9](../../fixtures/typed/sonic.json#L3169) · [Strict 2](../../fixtures/research/sonic.json#L409) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | [local-readback 40](#source-40) | [Path](../schema/search.md#match-sonic-span-and-erspan) | [Strict 1](../../fixtures/research/sonic.json#L129) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | [local-readback 310](#source-310) | — | [Strict 1](../../fixtures/research/sonic.json#L899) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | P | [documented 818](#source-818) · [caveat 819](#source-819) · [local-readback 825](#source-825) | — | [Strict 10](../../fixtures/research/sonic.json#L2502) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | [local-readback 232](#source-232) · [local-readback 634](#source-634) · [local-readback 678](#source-678) · [local-readback 679](#source-679) · [local-readback 680](#source-680) · [local-readback 681](#source-681) | — | [Strict 7](../../fixtures/research/sonic.json#L423) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | [local-readback 607](#source-607) · [local-readback 1781](#source-1781) | — | [Strict 8](../../fixtures/research/sonic.json#L1809) · [Plan 1](../../fixtures/hardware/sonic.json#L93) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | [local-readback 920](#source-920) | [Path](../schema/search.md#match-sonic-ethernet-identity) | [Vector 3](../../fixtures/typed/sonic.json#L1300) · [Strict 4](../../fixtures/research/sonic.json#L2740) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | [local-readback 23](#source-23) · [local-readback 1962](#source-1962) | [Path](../schema/search.md#match-sonic-administrative-state) | [Vector 2](../../fixtures/typed/sonic.json#L1357) · [Strict 1](../../fixtures/research/sonic.json#L3) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | [local-readback 1436](#source-1436) | [Path](../schema/search.md#match-sonic-frame-size) | [Vector 3](../../fixtures/typed/sonic.json#L1243) · [Strict 12](../../fixtures/research/sonic.json#L4000) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [local-readback 1638](#source-1638) | [Path](../schema/search.md#match-sonic-port-speed-and-duplex) | [Vector 6](../../fixtures/typed/sonic.json#L24) · [Strict 7](../../fixtures/research/sonic.json#L4371) · [Plan 2](../../fixtures/hardware/sonic.json#L30) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-sonic-optics-and-phy) | [Vector 4](../../fixtures/typed/sonic.json#L138) · [Plan 1](../../fixtures/hardware/sonic.json#L39) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | N | [platform-limit 54](#source-54) | — | — | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | [local-readback 49](#source-49) | [Path](../schema/search.md#match-sonic-breakout-and-lanes) | [Vector 1](../../fixtures/typed/sonic.json#L214) · [Strict 1](../../fixtures/research/sonic.json#L192) · [Plan 1](../../fixtures/hardware/sonic.json#L3) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | ? | [caveat 977](#source-977) | — | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | [local-readback 607](#source-607) | [Path](../schema/search.md#match-sonic-chassis-and-stacking) | [Strict 3](../../fixtures/research/sonic.json#L1837) · [Plan 1](../../fixtures/hardware/sonic.json#L102) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | [local-readback 310](#source-310) | — | [Strict 1](../../fixtures/research/sonic.json#L906) · [Plan 1](../../fixtures/hardware/sonic.json#L165) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | [local-readback 28](#source-28) · [local-readback 41](#source-41) | [Path](../schema/search.md#match-sonic-loopback) | [Strict 2](../../fixtures/research/sonic.json#L38) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | P | [documented 442](#source-442) · [documented 443](#source-443) · [local-readback 478](#source-478) · [local-readback 479](#source-479) · [local-readback 480](#source-480) · [local-readback 481](#source-481) · [local-readback 482](#source-482) · [local-readback 483](#source-483) · [local-control-plane 1708](#source-1708) | [Path](../schema/search.md#match-sonic-ethernet-wan) | [Strict 6](../../fixtures/research/sonic.json#L1648) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | V | [local-readback 27](#source-27) · [local-software-forwarding 1546](#source-1546) · [local-software-forwarding 1549](#source-1549) · [local-mismatch 1836](#source-1836) | — | [Strict 1](../../fixtures/research/sonic.json#L31) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [local-readback 33](#source-33) · [local-readback 1499](#source-1499) · [local-readback 1501](#source-1501) · [local-readback 1542](#source-1542) · [local-software-forwarding 1546](#source-1546) · [local-software-forwarding 1549](#source-1549) | [Path](../schema/search.md#match-sonic-802-1q-subinterfaces) | [Vector 4](../../fixtures/typed/sonic.json#L485) · [Strict 1](../../fixtures/research/sonic.json#L73) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | ? | [caveat 976](#source-976) · [caveat 1083](#source-1083) | — | — | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | [local-readback 29](#source-29) · [local-readback 38](#source-38) · [local-readback 676](#source-676) · [local-readback 677](#source-677) · [local-readback 985](#source-985) · [documented 1551](#source-1551) · [caveat 1552](#source-1552) · [local-readback 1553](#source-1553) · [local-mismatch 1554](#source-1554) · [local-incomplete 1555](#source-1555) | [Path](../schema/search.md#match-sonic-port-aggregation) | [Vector 6](../../fixtures/typed/sonic.json#L443) · [Strict 4](../../fixtures/research/sonic.json#L45) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | [local-readback 25](#source-25) · [local-readback 985](#source-985) · [documented 1551](#source-1551) · [caveat 1552](#source-1552) · [local-readback 1553](#source-1553) · [local-mismatch 1554](#source-1554) · [local-incomplete 1555](#source-1555) | — | [Strict 8](../../fixtures/research/sonic.json#L17) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | [local-readback 920](#source-920) · [local-readback 1491](#source-1491) | [Path](../schema/search.md#match-sonic-vlan-database) | [Vector 5](../../fixtures/typed/sonic.json#L363) · [Strict 3](../../fixtures/research/sonic.json#L2761) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | [local-readback 24](#source-24) · [local-readback 1491](#source-1491) | — | [Vector 1](../../fixtures/typed/sonic.json#L329) · [Strict 4](../../fixtures/research/sonic.json#L10) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [local-readback 920](#source-920) · [local-readback 1491](#source-1491) | — | [Vector 2](../../fixtures/typed/sonic.json#L312) · [Strict 9](../../fixtures/research/sonic.json#L2782) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | V | [local-readback 26](#source-26) · [local-readback 37](#source-37) | [Path](../schema/search.md#match-sonic-svi-and-irb) | [Vector 2](../../fixtures/typed/sonic.json#L401) · [Strict 2](../../fixtures/research/sonic.json#L24) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | - | — | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | ? | [caveat 1662](#source-1662) | — | — | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | V | [local-readback 310](#source-310) · [local-readback 1701](#source-1701) | — | [Strict 8](../../fixtures/research/sonic.json#L892) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | P | [local-readback 42](#source-42) · [local-readback 1857](#source-1857) · [local-readback 1876](#source-1876) · [local-incomplete 1877](#source-1877) | [Path](../schema/search.md#match-sonic-stp) | [Strict 11](../../fixtures/research/sonic.json#L143) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | P | [local-readback 235](#source-235) · [local-readback 1857](#source-1857) · [local-readback 1876](#source-1876) · [local-incomplete 1877](#source-1877) | [Path](../schema/search.md#match-sonic-stp-edge-protection) | [Strict 6](../../fixtures/research/sonic.json#L444) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | [local-readback 233](#source-233) · [local-readback 234](#source-234) | — | [Strict 2](../../fixtures/research/sonic.json#L430) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | P | [local-control-plane 1739](#source-1739) | — | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | [local-mismatch 86](#source-86) · [local-readback 398](#source-398) · [local-readback 1711](#source-1711) · [local-readback 1737](#source-1737) · [local-mismatch 1738](#source-1738) · [local-control-plane 1744](#source-1744) · [local-mismatch 1745](#source-1745) · [local-mismatch 1746](#source-1746) | [Path](../schema/search.md#match-sonic-lldp) | [Vector 2](../../fixtures/typed/sonic.json#L1118) · [Strict 24](../../fixtures/research/sonic.json#L339) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | P | [local-readback 236](#source-236) · [local-readback 676](#source-676) · [local-readback 677](#source-677) · [caveat 1662](#source-1662) · [local-readback 1663](#source-1663) · [local-rejection 1664](#source-1664) · [local-readback 1665](#source-1665) · [local-syntax 1666](#source-1666) | [Path](../schema/search.md#match-sonic-multichassis-aggregation) | [Strict 25](../../fixtures/research/sonic.json#L451) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | - | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | [local-readback 283](#source-283) · [local-readback 288](#source-288) · [local-readback 289](#source-289) | — | [Strict 3](../../fixtures/research/sonic.json#L780) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | [local-mismatch 399](#source-399) · [local-readback 400](#source-400) | — | [Strict 4](../../fixtures/research/sonic.json#L1340) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | P | [caveat 496](#source-496) · [caveat 1082](#source-1082) · [documented 1128](#source-1128) · [documented 1129](#source-1129) | — | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | [caveat 704](#source-704) | — | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | [documented 1488](#source-1488) · [local-readback 1489](#source-1489) · [local-control-plane 1490](#source-1490) | — | [Strict 11](../../fixtures/research/sonic.json#L4182) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | ? | [caveat 861](#source-861) | — | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | ? | [caveat 861](#source-861) | — | — | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | [local-readback 920](#source-920) · [local-readback 1499](#source-1499) · [local-readback 1501](#source-1501) · [local-readback 1542](#source-1542) · [local-software-forwarding 1546](#source-1546) · [local-software-forwarding 1549](#source-1549) · [local-readback 1962](#source-1962) | — | [Vector 3](../../fixtures/typed/sonic.json#L1395) · [Strict 4](../../fixtures/research/sonic.json#L2810) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [local-readback 36](#source-36) · [local-readback 920](#source-920) · [local-readback 1962](#source-1962) | — | [Vector 2](../../fixtures/typed/sonic.json#L1458) · [Strict 1](../../fixtures/research/sonic.json#L101) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | [local-readback 237](#source-237) · [local-readback 631](#source-631) · [local-readback 1093](#source-1093) · [local-readback 1101](#source-1101) | [Path](../schema/search.md#match-sonic-neighbor-discovery) | [Vector 12](../../fixtures/typed/sonic.json#L2731) · [Strict 24](../../fixtures/research/sonic.json#L458) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | — | — | — | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [local-readback 32](#source-32) · [local-readback 310](#source-310) · [local-mismatch 342](#source-342) · [local-mismatch 410](#source-410) · [local-readback 632](#source-632) · [local-readback 634](#source-634) · [local-readback 948](#source-948) | [Path](../schema/search.md#match-sonic-vrf-and-route-leaking) | [Vector 5](../../fixtures/typed/sonic.json#L236) · [Strict 15](../../fixtures/research/sonic.json#L66) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | P | [local-readback 269](#source-269) · [local-readback 270](#source-270) · [local-readback 271](#source-271) · [local-readback 272](#source-272) · [local-readback 273](#source-273) · [local-readback 567](#source-567) · [local-readback 568](#source-568) · [local-readback 569](#source-569) · [local-readback 570](#source-570) · [local-readback 571](#source-571) · [local-readback 572](#source-572) · [documented 576](#source-576) · [documented 1670](#source-1670) · [local-readback 1671](#source-1671) · [local-rejection 1672](#source-1672) · [local-syntax 1673](#source-1673) · [local-syntax 1674](#source-1674) · [local-readback 1678](#source-1678) · [local-syntax 1679](#source-1679) · [local-control-plane 1680](#source-1680) · [local-mismatch 1681](#source-1681) | [Path](../schema/search.md#match-sonic-dhcp-server) | [Vector 7](../../fixtures/typed/sonic.json#L2582) · [Strict 49](../../fixtures/research/sonic.json#L703) · [Inspect 9](../../fixtures/research/sonic.json#L682) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | [local-readback 43](#source-43) · [local-readback 268](#source-268) · [local-readback 949](#source-949) | [Path](../schema/search.md#match-sonic-dhcp-relay) | [Vector 2](../../fixtures/typed/sonic.json#L1819) · [Strict 3](../../fixtures/research/sonic.json#L150) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | [local-readback 238](#source-238) · [local-readback 397](#source-397) | [Path](../schema/search.md#match-sonic-dhcpv6) | [Strict 3](../../fixtures/research/sonic.json#L465) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | ? | — | — | — | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | ? | [local-rejection 1975](#source-1975) | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | P | [local-readback 345](#source-345) · [local-readback 355](#source-355) · [local-readback 356](#source-356) · [local-readback 357](#source-357) · [local-readback 358](#source-358) | — | [Strict 5](../../fixtures/research/sonic.json#L1207) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | - | — | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | P | [local-readback 239](#source-239) · [local-readback 553](#source-553) | — | [Strict 2](../../fixtures/research/sonic.json#L472) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | [local-readback 240](#source-240) · [local-readback 241](#source-241) · [local-readback 371](#source-371) · [local-readback 372](#source-372) · [local-readback 373](#source-373) · [local-readback 374](#source-374) | [Path](../schema/search.md#match-sonic-nat44) | [Strict 6](../../fixtures/research/sonic.json#L479) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | [caveat 800](#source-800) · [caveat 801](#source-801) | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | — | — | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | ? | [caveat 704](#source-704) · [caveat 1081](#source-1081) | — | — | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [local-reachability 753](#source-753) · [local-reachability 756](#source-756) · [caveat 861](#source-861) · [local-incomplete 1365](#source-1365) · [local-operation 1366](#source-1366) · [local-readback 1406](#source-1406) · [local-syntax 1407](#source-1407) · [local-reachability 1684](#source-1684) · [local-reachability 1686](#source-1686) · [local-reachability 1710](#source-1710) · [local-reachability 1721](#source-1721) · [local-reachability 1797](#source-1797) | — | [Strict 4](../../fixtures/research/sonic.json#L3888) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [local-readback 35](#source-35) · [local-readback 310](#source-310) · [local-readback 948](#source-948) · [local-readback 986](#source-986) · [local-incomplete 1541](#source-1541) · [local-readback 1542](#source-1542) · [local-control-plane 1543](#source-1543) · [local-software-forwarding 1546](#source-1546) · [local-mismatch 1547](#source-1547) · [local-control-plane 1548](#source-1548) · [local-software-forwarding 1549](#source-1549) | [Path](../schema/search.md#match-sonic-static-routes) | [Vector 9](../../fixtures/typed/sonic.json#L645) · [Strict 17](../../fixtures/research/sonic.json#L94) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | P | [caveat 561](#source-561) · [local-syntax 565](#source-565) · [local-incomplete 1274](#source-1274) · [local-incomplete 1275](#source-1275) · [local-incomplete 1276](#source-1276) · [local-incomplete 1277](#source-1277) · [local-readback 1278](#source-1278) · [local-software-forwarding 1279](#source-1279) · [local-readback 1468](#source-1468) · [local-readback 1469](#source-1469) · [local-readback 1470](#source-1470) · [local-readback 1471](#source-1471) · [local-readback 1472](#source-1472) · [local-readback 1473](#source-1473) · [local-readback 1475](#source-1475) · [local-readback 1476](#source-1476) · [local-readback 1477](#source-1477) · [local-readback 1478](#source-1478) · [local-readback 1479](#source-1479) · [local-readback 1480](#source-1480) · [local-control-plane 1482](#source-1482) · [local-rejection 1483](#source-1483) · [local-control-plane 1485](#source-1485) · [local-rejection 1486](#source-1486) · [local-incomplete 1545](#source-1545) · [local-syntax 1682](#source-1682) | — | [Strict 12](../../fixtures/research/sonic.json#L4084) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | [local-readback 242](#source-242) · [local-readback 631](#source-631) · [local-readback 1749](#source-1749) · [local-control-plane 1750](#source-1750) · [local-reachability 1751](#source-1751) · [local-incomplete 1752](#source-1752) · [local-incomplete 1753](#source-1753) · [local-readback 1754](#source-1754) · [local-control-plane 1755](#source-1755) · [local-control-plane 1756](#source-1756) · [local-reachability 1757](#source-1757) | [Path](../schema/search.md#match-sonic-ecmp-and-hashing) | [Strict 5](../../fixtures/research/sonic.json#L493) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | P | [local-readback 310](#source-310) · [local-mismatch 409](#source-409) · [local-readback 632](#source-632) · [local-readback 948](#source-948) · [caveat 1032](#source-1032) | [Path](../schema/search.md#match-sonic-bfd) | [Strict 7](../../fixtures/research/sonic.json#L913) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | P | [caveat 485](#source-485) · [local-syntax 542](#source-542) · [local-readback 744](#source-744) · [local-control-plane 745](#source-745) · [local-readback 746](#source-746) · [local-control-plane 747](#source-747) · [caveat 1032](#source-1032) · [local-readback 1237](#source-1237) · [local-control-plane 1238](#source-1238) · [local-readback 1239](#source-1239) · [local-control-plane 1240](#source-1240) · [local-readback 1241](#source-1241) · [local-control-plane 1242](#source-1242) · [local-readback 1243](#source-1243) · [local-control-plane 1244](#source-1244) · [local-readback 1245](#source-1245) · [local-control-plane 1246](#source-1246) · [caveat 1293](#source-1293) · [caveat 1295](#source-1295) · [caveat 1296](#source-1296) · [local-readback 1497](#source-1497) · [local-control-plane 1498](#source-1498) · [local-incomplete 1500](#source-1500) · [local-incomplete 1502](#source-1502) · [local-incomplete 1544](#source-1544) · [local-syntax 1550](#source-1550) · [local-control-plane 1708](#source-1708) · [local-reachability 1710](#source-1710) · [local-readback 1890](#source-1890) · [local-control-plane 1891](#source-1891) · [local-readback 1900](#source-1900) · [local-control-plane 1901](#source-1901) · [local-syntax 1961](#source-1961) · [local-incomplete 1963](#source-1963) · [local-readback 1964](#source-1964) · [local-incomplete 1966](#source-1966) | — | — | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | P | [local-syntax 1723](#source-1723) · [local-incomplete 1724](#source-1724) · [local-readback 1725](#source-1725) · [local-rejection 1726](#source-1726) · [local-control-plane 1727](#source-1727) · [local-reachability 1728](#source-1728) · [local-mismatch 1729](#source-1729) · [local-reachability 1730](#source-1730) · [local-mismatch 1731](#source-1731) · [local-incomplete 1798](#source-1798) · [local-mismatch 1799](#source-1799) · [local-mismatch 1800](#source-1800) · [local-reachability 1801](#source-1801) · [local-incomplete 1804](#source-1804) · [local-mismatch 1805](#source-1805) · [local-mismatch 1806](#source-1806) · [local-reachability 1807](#source-1807) · [local-mismatch 1808](#source-1808) · [local-mismatch 1809](#source-1809) · [local-mismatch 1810](#source-1810) · [local-mismatch 1811](#source-1811) · [local-mismatch 1812](#source-1812) · [local-syntax 1961](#source-1961) · [local-incomplete 1963](#source-1963) · [local-incomplete 1966](#source-1966) | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | V | [local-readback 315](#source-315) · [local-readback 316](#source-316) · [local-readback 317](#source-317) · [local-readback 322](#source-322) · [local-readback 323](#source-323) · [local-readback 332](#source-332) · [local-readback 333](#source-333) · [local-mismatch 341](#source-341) · [local-readback 401](#source-401) · [local-readback 402](#source-402) · [local-readback 403](#source-403) · [local-readback 404](#source-404) · [local-readback 405](#source-405) · [local-readback 406](#source-406) · [local-readback 407](#source-407) · [local-readback 408](#source-408) · [local-mismatch 410](#source-410) · [local-readback 1749](#source-1749) · [local-control-plane 1750](#source-1750) · [local-reachability 1751](#source-1751) · [local-incomplete 1752](#source-1752) · [local-incomplete 1753](#source-1753) · [local-readback 1754](#source-1754) · [local-control-plane 1755](#source-1755) · [local-control-plane 1756](#source-1756) · [local-reachability 1757](#source-1757) · [local-readback 1821](#source-1821) · [local-readback 1822](#source-1822) · [local-syntax 1823](#source-1823) · [local-syntax 1961](#source-1961) · [local-incomplete 1963](#source-1963) · [local-incomplete 1966](#source-1966) · [local-syntax 1976](#source-1976) | — | [Strict 16](../../fixtures/research/sonic.json#L1011) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | P | [caveat 561](#source-561) · [local-syntax 565](#source-565) · [local-syntax 748](#source-748) · [local-incomplete 750](#source-750) · [local-readback 751](#source-751) · [local-control-plane 752](#source-752) · [local-reachability 753](#source-753) · [local-incomplete 1545](#source-1545) · [local-syntax 1682](#source-1682) · [local-control-plane 1683](#source-1683) · [local-reachability 1684](#source-1684) · [documented 1717](#source-1717) · [documented 1718](#source-1718) · [local-incomplete 1719](#source-1719) · [local-control-plane 1720](#source-1720) · [local-reachability 1721](#source-1721) · [local-syntax 1961](#source-1961) · [local-incomplete 1963](#source-1963) · [local-incomplete 1966](#source-1966) | — | — | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | P | [local-readback 324](#source-324) · [local-readback 325](#source-325) · [local-readback 326](#source-326) · [local-readback 327](#source-327) · [local-readback 328](#source-328) · [local-readback 329](#source-329) · [local-readback 330](#source-330) · [local-readback 331](#source-331) · [local-mismatch 342](#source-342) | — | [Strict 8](../../fixtures/research/sonic.json#L1074) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | P | [local-readback 318](#source-318) · [local-readback 319](#source-319) · [local-readback 320](#source-320) · [local-readback 321](#source-321) · [local-readback 334](#source-334) · [local-mismatch 409](#source-409) · [local-readback 1821](#source-1821) · [local-readback 1822](#source-1822) · [local-syntax 1823](#source-1823) | — | [Strict 6](../../fixtures/research/sonic.json#L1032) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | P | [caveat 561](#source-561) · [local-syntax 565](#source-565) · [local-syntax 748](#source-748) · [local-rejection 749](#source-749) · [local-incomplete 750](#source-750) · [local-readback 754](#source-754) · [local-control-plane 755](#source-755) · [local-reachability 756](#source-756) · [local-incomplete 1545](#source-1545) · [local-syntax 1682](#source-1682) · [local-control-plane 1685](#source-1685) · [local-reachability 1686](#source-1686) · [local-mismatch 1687](#source-1687) · [local-control-plane 1796](#source-1796) · [local-reachability 1797](#source-1797) · [local-syntax 1961](#source-1961) · [local-incomplete 1963](#source-1963) · [local-incomplete 1966](#source-1966) | — | — | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | [documented 1732](#source-1732) · [local-readback 1733](#source-1733) · [local-control-plane 1734](#source-1734) · [local-reachability 1735](#source-1735) · [local-mismatch 1736](#source-1736) | — | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | [local-readback 310](#source-310) | — | [Vector 3](../../fixtures/typed/sonic.json#L2001) · [Strict 1](../../fixtures/research/sonic.json#L927) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [local-readback 68](#source-68) · [local-readback 69](#source-69) · [local-readback 70](#source-70) · [local-readback 71](#source-71) · [local-readback 634](#source-634) · [documented 1589](#source-1589) · [local-incomplete 1590](#source-1590) · [local-incomplete 1591](#source-1591) · [local-incomplete 1592](#source-1592) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [documented 1597](#source-1597) · [local-control-plane 1598](#source-1598) · [local-software-forwarding 1599](#source-1599) · [local-control-plane 1600](#source-1600) · [local-software-forwarding 1601](#source-1601) · [local-readback 1967](#source-1967) · [local-control-plane 1968](#source-1968) · [local-software-forwarding 1969](#source-1969) · [local-readback 1970](#source-1970) · [local-control-plane 1971](#source-1971) · [local-software-forwarding 1972](#source-1972) | [Path](../schema/search.md#match-sonic-prefix-sets) | [Vector 7](../../fixtures/typed/sonic.json#L855) · [Strict 7](../../fixtures/research/sonic.json#L213) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | [local-readback 243](#source-243) | [Path](../schema/search.md#match-sonic-community-sets) | [Strict 1](../../fixtures/research/sonic.json#L500) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | P | [documented 1054](#source-1054) · [caveat 1055](#source-1055) · [local-readback 1056](#source-1056) · [local-readback 1058](#source-1058) · [local-syntax 1059](#source-1059) · [local-mismatch 1060](#source-1060) · [local-rejection 1061](#source-1061) | — | [Strict 6](../../fixtures/research/sonic.json#L3384) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | [local-readback 244](#source-244) | [Path](../schema/search.md#match-sonic-as-path-lists) | [Strict 1](../../fixtures/research/sonic.json#L507) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [local-readback 72](#source-72) · [local-readback 73](#source-73) · [local-readback 74](#source-74) · [local-readback 75](#source-75) · [documented 996](#source-996) · [local-readback 1003](#source-1003) · [documented 1589](#source-1589) · [local-incomplete 1590](#source-1590) · [local-incomplete 1591](#source-1591) · [local-incomplete 1592](#source-1592) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [documented 1597](#source-1597) · [local-control-plane 1598](#source-1598) · [local-software-forwarding 1599](#source-1599) · [local-control-plane 1600](#source-1600) · [local-software-forwarding 1601](#source-1601) · [local-syntax 1976](#source-1976) | [Path](../schema/search.md#match-sonic-route-maps) | [Vector 3](../../fixtures/typed/sonic.json#L790) · [Strict 14](../../fixtures/research/sonic.json#L241) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | ? | [local-rejection 1975](#source-1975) | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | [local-readback 251](#source-251) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [documented 1597](#source-1597) · [local-control-plane 1598](#source-1598) · [local-syntax 1961](#source-1961) · [local-readback 1962](#source-1962) · [local-readback 1964](#source-1964) | [Path](../schema/search.md#match-sonic-instance-and-as) | [Strict 1](../../fixtures/research/sonic.json#L556) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [local-readback 30](#source-30) · [local-readback 47](#source-47) · [local-readback 632](#source-632) · [local-readback 1003](#source-1003) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [local-control-plane 1598](#source-1598) · [local-software-forwarding 1599](#source-1599) · [local-control-plane 1600](#source-1600) · [local-software-forwarding 1601](#source-1601) · [local-readback 1770](#source-1770) · [local-syntax 1961](#source-1961) · [local-readback 1962](#source-1962) · [local-readback 1964](#source-1964) · [local-readback 1967](#source-1967) · [local-control-plane 1968](#source-1968) · [local-software-forwarding 1969](#source-1969) · [local-readback 1970](#source-1970) · [local-control-plane 1971](#source-1971) · [local-software-forwarding 1972](#source-1972) | [Path](../schema/search.md#match-sonic-neighbors) | [Vector 3](../../fixtures/typed/sonic.json#L1640) · [Strict 4](../../fixtures/research/sonic.json#L52) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | [local-readback 46](#source-46) · [local-readback 632](#source-632) | [Path](../schema/search.md#match-sonic-templates) | [Strict 4](../../fixtures/research/sonic.json#L171) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | P | [local-readback 258](#source-258) · [local-readback 632](#source-632) · [local-readback 1003](#source-1003) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [local-control-plane 1598](#source-1598) · [local-software-forwarding 1599](#source-1599) · [local-control-plane 1600](#source-1600) · [local-software-forwarding 1601](#source-1601) · [local-readback 1770](#source-1770) · [local-syntax 1961](#source-1961) · [local-readback 1962](#source-1962) · [local-readback 1964](#source-1964) · [local-control-plane 1965](#source-1965) · [local-readback 1967](#source-1967) · [local-control-plane 1968](#source-1968) · [local-software-forwarding 1969](#source-1969) · [local-readback 1970](#source-1970) · [local-control-plane 1971](#source-1971) · [local-software-forwarding 1972](#source-1972) | [Path](../schema/search.md#match-sonic-address-families) | [Strict 2](../../fixtures/research/sonic.json#L605) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | [local-readback 920](#source-920) | — | [Vector 3](../../fixtures/typed/sonic.json#L1738) · [Strict 4](../../fixtures/research/sonic.json#L2838) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | [local-readback 254](#source-254) | — | [Vector 1](../../fixtures/typed/sonic.json#L1712) · [Strict 1](../../fixtures/research/sonic.json#L577) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [local-readback 257](#source-257) · [local-readback 632](#source-632) · [local-readback 634](#source-634) · [local-readback 1003](#source-1003) · [documented 1589](#source-1589) · [local-incomplete 1590](#source-1590) · [local-incomplete 1591](#source-1591) · [local-incomplete 1592](#source-1592) · [local-readback 1593](#source-1593) · [local-control-plane 1594](#source-1594) · [local-readback 1595](#source-1595) · [local-mismatch 1596](#source-1596) · [documented 1597](#source-1597) · [local-control-plane 1598](#source-1598) · [local-software-forwarding 1599](#source-1599) · [local-control-plane 1600](#source-1600) · [local-software-forwarding 1601](#source-1601) · [local-readback 1967](#source-1967) · [local-control-plane 1968](#source-1968) · [local-software-forwarding 1969](#source-1969) · [local-readback 1970](#source-1970) · [local-control-plane 1971](#source-1971) · [local-software-forwarding 1972](#source-1972) | — | [Strict 4](../../fixtures/research/sonic.json#L598) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | [local-readback 256](#source-256) · [local-readback 359](#source-359) · [local-readback 360](#source-360) · [local-readback 361](#source-361) · [local-readback 632](#source-632) · [local-readback 1018](#source-1018) · [local-readback 1770](#source-1770) | — | [Strict 14](../../fixtures/research/sonic.json#L591) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | [local-readback 253](#source-253) · [local-readback 632](#source-632) · [local-readback 634](#source-634) · [local-syntax 1961](#source-1961) · [local-readback 1962](#source-1962) · [local-readback 1964](#source-1964) · [local-control-plane 1965](#source-1965) · [local-readback 1967](#source-1967) · [local-control-plane 1968](#source-1968) · [local-readback 1970](#source-1970) · [local-control-plane 1971](#source-1971) | [Path](../schema/search.md#match-sonic-origination) | [Strict 7](../../fixtures/research/sonic.json#L570) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | [local-readback 252](#source-252) · [local-readback 632](#source-632) | — | [Strict 4](../../fixtures/research/sonic.json#L563) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | [local-readback 255](#source-255) · [local-readback 362](#source-362) · [local-readback 363](#source-363) · [local-readback 632](#source-632) · [local-readback 1770](#source-1770) | — | [Strict 10](../../fixtures/research/sonic.json#L584) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | ? | [documented 1610](#source-1610) · [local-rejection 1614](#source-1614) | — | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | [local-readback 245](#source-245) · [local-readback 310](#source-310) | [Path](../schema/search.md#match-sonic-bgp-monitoring) | [Strict 2](../../fixtures/research/sonic.json#L514) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | [caveat 1609](#source-1609) · [documented 1610](#source-1610) · [local-incomplete 1611](#source-1611) · [local-readback 1612](#source-1612) · [local-control-plane 1613](#source-1613) · [local-readback 1615](#source-1615) · [local-control-plane 1616](#source-1616) | — | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | P | [caveat 1609](#source-1609) · [documented 1610](#source-1610) · [local-readback 1612](#source-1612) · [local-control-plane 1613](#source-1613) · [local-readback 1615](#source-1615) · [local-control-plane 1616](#source-1616) | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | P | [local-readback 338](#source-338) · [local-readback 339](#source-339) · [local-readback 340](#source-340) · [local-readback 1111](#source-1111) · [local-control-plane 1112](#source-1112) | — | [Strict 15](../../fixtures/research/sonic.json#L1172) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | ? | [caveat 705](#source-705) · [caveat 947](#source-947) | — | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | P | [local-readback 335](#source-335) · [local-readback 336](#source-336) · [local-readback 337](#source-337) | — | [Strict 3](../../fixtures/research/sonic.json#L1151) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | ? | — | — | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | ? | — | — | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | [local-readback 310](#source-310) | — | [Strict 1](../../fixtures/research/sonic.json#L934) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | ? | — | — | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | ? | — | — | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | ? | — | — | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | ? | — | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | P | [local-readback 250](#source-250) · [local-readback 944](#source-944) | — | [Strict 3](../../fixtures/research/sonic.json#L549) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | P | [local-syntax 712](#source-712) | — | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | P | [local-readback 247](#source-247) · [local-readback 634](#source-634) | — | [Strict 3](../../fixtures/research/sonic.json#L528) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | — | — | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | ? | [caveat 706](#source-706) | — | — | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | P | [local-readback 248](#source-248) | — | [Strict 1](../../fixtures/research/sonic.json#L535) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | - | — | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | V | [local-readback 34](#source-34) · [local-readback 543](#source-543) · [local-readback 544](#source-544) · [local-readback 545](#source-545) · [local-readback 944](#source-944) · [local-syntax 1301](#source-1301) · [local-rejection 1302](#source-1302) · [local-readback 1303](#source-1303) · [local-readback 1304](#source-1304) | [Path](../schema/search.md#match-sonic-vxlan) | [Vector 2](../../fixtures/typed/sonic.json#L1843) · [Strict 15](../../fixtures/research/sonic.json#L1704) · [Inspect 1](../../fixtures/research/sonic.json#L80) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | P | [local-readback 48](#source-48) · [local-readback 546](#source-546) · [local-readback 547](#source-547) · [local-readback 548](#source-548) · [local-readback 944](#source-944) · [local-syntax 1301](#source-1301) · [local-rejection 1302](#source-1302) · [local-readback 1303](#source-1303) · [local-readback 1304](#source-1304) | [Path](../schema/search.md#match-sonic-evpn) | [Vector 2](../../fixtures/typed/sonic.json#L1917) · [Strict 11](../../fixtures/research/sonic.json#L1725) · [Inspect 1](../../fixtures/research/sonic.json#L185) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | P | [local-readback 246](#source-246) · [local-readback 554](#source-554) · [local-readback 555](#source-555) | [Path](../schema/search.md#match-sonic-evpn-multihoming) | [Strict 3](../../fixtures/research/sonic.json#L521) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | - | — | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | [caveat 707](#source-707) | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | [local-readback 76](#source-76) · [local-readback 77](#source-77) | — | [Strict 2](../../fixtures/research/sonic.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [local-readback 31](#source-31) · [local-readback 78](#source-78) · [local-readback 79](#source-79) · [local-readback 1474](#source-1474) · [local-control-plane 1482](#source-1482) · [local-control-plane 1485](#source-1485) · [local-readback 1489](#source-1489) · [local-control-plane 1490](#source-1490) · [local-rejection 1831](#source-1831) · [local-control-plane 1832](#source-1832) · [local-mismatch 1836](#source-1836) | — | [Strict 5](../../fixtures/research/sonic.json#L59) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [local-readback 39](#source-39) · [local-readback 80](#source-80) · [local-readback 81](#source-81) · [local-readback 1481](#source-1481) · [local-control-plane 1482](#source-1482) · [local-readback 1484](#source-1484) · [local-control-plane 1485](#source-1485) · [documented 1487](#source-1487) · [local-readback 1489](#source-1489) · [local-control-plane 1490](#source-1490) · [local-rejection 1831](#source-1831) · [local-control-plane 1832](#source-1832) · [local-mismatch 1836](#source-1836) · [local-control-plane 1844](#source-1844) | — | [Vector 12](../../fixtures/typed/sonic.json#L2074) · [Strict 5](../../fixtures/research/sonic.json#L122) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | [caveat 502](#source-502) | — | [Strict 2](../../fixtures/research/sonic.json#L1690) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [local-readback 343](#source-343) · [local-control-plane 1832](#source-1832) · [local-mismatch 1836](#source-1836) · [local-control-plane 1844](#source-1844) | — | [Strict 1](../../fixtures/research/sonic.json#L1193) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | [local-readback 282](#source-282) · [local-readback 293](#source-293) · [local-readback 634](#source-634) · [local-readback 1406](#source-1406) · [local-syntax 1407](#source-1407) · [local-rejection 1408](#source-1408) | [Path](../schema/search.md#match-sonic-control-plane-policing) | [Strict 16](../../fixtures/research/sonic.json#L773) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | ? | — | — | — | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | - | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | [local-readback 378](#source-378) · [caveat 1294](#source-1294) | [Path](../schema/search.md#match-sonic-macsec-policy) | [Vector 1](../../fixtures/typed/sonic.json#L3) · [Strict 7](../../fixtures/research/sonic.json#L87) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | — | — | [Plan 1](../../fixtures/hardware/sonic.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | ? | — | — | — | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | - | — | — | — | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | ? | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | - | — | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | - | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | [local-readback 274](#source-274) · [local-readback 275](#source-275) · [local-readback 276](#source-276) · [local-readback 277](#source-277) · [local-readback 280](#source-280) · [local-readback 285](#source-285) · [local-readback 286](#source-286) · [local-readback 942](#source-942) · [local-readback 950](#source-950) | — | [Strict 14](../../fixtures/research/sonic.json#L717) · [Inspect 1](../../fixtures/research/sonic.json#L801) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | [local-readback 278](#source-278) · [local-readback 279](#source-279) · [local-readback 950](#source-950) | — | [Strict 3](../../fixtures/research/sonic.json#L745) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | [local-readback 344](#source-344) | [Path](../schema/search.md#match-sonic-policing) | [Strict 1](../../fixtures/research/sonic.json#L1200) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | [local-readback 50](#source-50) · [local-readback 281](#source-281) · [local-readback 287](#source-287) · [local-readback 290](#source-290) · [local-readback 291](#source-291) · [local-readback 292](#source-292) · [local-readback 599](#source-599) · [local-readback 943](#source-943) | [Path](../schema/search.md#match-sonic-shaping-and-scheduling) | [Strict 8](../../fixtures/research/sonic.json#L199) · [Plan 2](../../fixtures/hardware/sonic.json#L48) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | [local-readback 599](#source-599) | [Path](../schema/search.md#match-sonic-buffers-and-wred) | [Plan 1](../../fixtures/hardware/sonic.json#L21) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | P | [local-readback 870](#source-870) · [local-readback 942](#source-942) | [Path](../schema/search.md#match-sonic-lossless-ethernet) | [Vector 4](../../fixtures/typed/sonic.json#L3093) · [Strict 21](../../fixtures/research/sonic.json#L2656) · [Plan 3](../../fixtures/hardware/sonic.json#L12) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [local-readback 674](#source-674) | — | [Strict 1](../../fixtures/research/sonic.json#L2250) · [Plan 1](../../fixtures/hardware/sonic.json#L84) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| SONiC persistence | V | [local-readback 228](#source-228) · [local-readback 622](#source-622) · [local-readback 1499](#source-1499) · [local-readback 1501](#source-1501) · [local-incomplete 1541](#source-1541) · [local-readback 1542](#source-1542) · [local-mismatch 1547](#source-1547) · [local-control-plane 1548](#source-1548) | — | [Strict 2](../../fixtures/research/sonic.json#L395) | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | H | [local-readback 607](#source-607) | — | [Strict 2](../../fixtures/research/sonic.json#L1858) · [Plan 1](../../fixtures/hardware/sonic.json#L111) | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |
| SONiC counter polling | P | [caveat 431](#source-431) · [local-readback 447](#source-447) · [local-readback 448](#source-448) · [local-readback 449](#source-449) · [local-readback 450](#source-450) · [local-readback 451](#source-451) · [local-readback 452](#source-452) · [local-readback 453](#source-453) · [local-readback 454](#source-454) · [local-readback 455](#source-455) · [local-readback 456](#source-456) · [local-readback 457](#source-457) · [local-readback 458](#source-458) · [local-readback 459](#source-459) · [local-readback 460](#source-460) · [local-readback 461](#source-461) · [local-readback 462](#source-462) · [local-readback 463](#source-463) · [local-readback 464](#source-464) · [local-readback 465](#source-465) · [local-readback 466](#source-466) · [local-readback 467](#source-467) · [local-readback 468](#source-468) · [local-readback 469](#source-469) · [local-readback 470](#source-470) · [local-readback 471](#source-471) · [local-readback 472](#source-472) · [local-readback 473](#source-473) · [local-readback 474](#source-474) · [local-readback 475](#source-475) · [local-readback 476](#source-476) | [Path](../schema/search.md#match-sonic-sonic-counter-polling) | [Strict 30](../../fixtures/research/sonic.json#L1438) | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | [local-readback 675](#source-675) | — | [Strict 1](../../fixtures/research/sonic.json#L2257) · [Plan 1](../../fixtures/hardware/sonic.json#L120) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | [local-readback 249](#source-249) · [local-readback 634](#source-634) · [local-readback 682](#source-682) · [local-readback 683](#source-683) · [local-readback 684](#source-684) · [local-readback 685](#source-685) · [local-readback 686](#source-686) · [local-readback 687](#source-687) | — | [Strict 3](../../fixtures/research/sonic.json#L542) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | [documented 1336](#source-1336) · [local-readback 1337](#source-1337) · [local-mismatch 1338](#source-1338) · [local-mismatch 1339](#source-1339) · [local-rejection 1340](#source-1340) | — | [Strict 24](../../fixtures/research/sonic.json#L3720) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | - | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 23

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-port-basic.json)

sonic-port-basic provided fields only. Services, hardware behavior and persistence unverified.

### Source 24

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vlan-members.json)

sonic-vlan-members provided fields only. Services, hardware behavior and persistence unverified.

### Source 25

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-portchannel-lacp.json)

sonic-portchannel-lacp provided fields only. Services, hardware behavior and persistence unverified.

### Source 26

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vlan-interface-ipv4.json)

sonic-vlan-interface-ipv4 provided fields only. Services, hardware behavior and persistence unverified.

### Source 27

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-routed-interface-ipv4.json)

sonic-routed-interface-ipv4 provided fields only. Services, hardware behavior and persistence unverified.

### Source 28

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-loopback-addresses.json)

sonic-loopback-addresses provided fields only. Services, hardware behavior and persistence unverified.

### Source 29

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-portchannel-address.json)

sonic-portchannel-address provided fields only. Services, hardware behavior and persistence unverified.

### Source 30

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-bgp-neighbor.json)

sonic-bgp-neighbor provided fields only. Services, hardware behavior and persistence unverified.

### Source 31

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-acl-table-rule.json)

sonic-acl-table-rule provided fields only. Services, hardware behavior and persistence unverified.

### Source 32

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vrf.json)

sonic-vrf provided fields only. Services, hardware behavior and persistence unverified.

### Source 33

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vlan-subinterface.json)

sonic-vlan-subinterface provided fields only. Services, hardware behavior and persistence unverified.

### Source 34

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vxlan-tunnel.json)

sonic-vxlan-tunnel provided fields only. Services, hardware behavior and persistence unverified.

### Source 35

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-static-route.json)

sonic-static-route provided fields only. Services, hardware behavior and persistence unverified.

### Source 36

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-interface-ipv6.json)

sonic-interface-ipv6 provided fields only. Services, hardware behavior and persistence unverified.

### Source 37

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vlan-ipv6.json)

sonic-vlan-ipv6 provided fields only. Services, hardware behavior and persistence unverified.

### Source 38

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-portchannel-l3-v6.json)

sonic-portchannel-l3-v6 provided fields only. Services, hardware behavior and persistence unverified.

### Source 39

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-acl-ipv6.json)

sonic-acl-ipv6 provided fields only. Services, hardware behavior and persistence unverified.

### Source 40

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-mirror-session.json)

sonic-mirror-session provided fields only. Services, hardware behavior and persistence unverified.

### Source 41

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-loopback-v6.json)

sonic-loopback-v6 provided fields only. Services, hardware behavior and persistence unverified.

### Source 42

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-stp-global.json)

sonic-stp-global provided fields only. Services, hardware behavior and persistence unverified.

### Source 43

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-dhcp-relay.json)

sonic-dhcp-relay provided fields only. Services, hardware behavior and persistence unverified.

### Source 44

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-ntp.json)

sonic-ntp provided fields only. Services, hardware behavior and persistence unverified.

### Source 45

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-telemetry.json)

sonic-telemetry provided fields only. Services, hardware behavior and persistence unverified.

### Source 46

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-bgp-peer-group.json)

sonic-bgp-peer-group provided fields only. Services, hardware behavior and persistence unverified.

### Source 47

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-bgp-ipv6-neighbor.json)

sonic-bgp-ipv6-neighbor provided fields only. Services, hardware behavior and persistence unverified.

### Source 48

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-vxlan-evpn-vlan.json)

sonic-vxlan-evpn-vlan provided fields only. Services, hardware behavior and persistence unverified.

### Source 49

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-port-breakout-doc-shape.json)

sonic-port-breakout-doc-shape provided fields only. Services, hardware behavior and persistence unverified.

### Source 50

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/sonic-qos-queue-map.json)

sonic-qos-queue-map provided fields only. Services, hardware behavior and persistence unverified.

### Source 54

**platform-limit** · [Community SONiC FAQ](https://github.com/sonic-net/SONiC/wiki/technical_faq)

The upstream FAQ documents priority flow control only. Verify any vendor-specific global pause extensions separately.

### Source 68

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-prefix-v4-exact.json)

sonic-prefix-v4-exact. Supplied fields matched exactly. No service or forwarding test.

### Source 69

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-prefix-v4-range.json)

sonic-prefix-v4-range. Supplied fields matched exactly. No service or forwarding test.

### Source 70

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-prefix-v6-exact.json)

sonic-prefix-v6-exact. Supplied fields matched exactly. No service or forwarding test.

### Source 71

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-prefix-v6-range.json)

sonic-prefix-v6-range. Supplied fields matched exactly. No service or forwarding test.

### Source 72

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-local-preference.json)

sonic-route-map-local-preference. Supplied fields matched exactly. No service or forwarding test.

### Source 73

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-deny-statement.json)

sonic-route-map-deny-statement. Supplied fields matched exactly. No service or forwarding test.

### Source 74

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-med.json)

sonic-route-map-set-med. Supplied fields matched exactly. No service or forwarding test.

### Source 75

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-community.json)

sonic-route-map-set-community. Supplied fields matched exactly. No service or forwarding test.

### Source 76

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-standard-subnet-permit.json)

sonic-acl-standard-subnet-permit. Supplied fields matched exactly. No service or forwarding test.

### Source 77

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-standard-host-deny.json)

sonic-acl-standard-host-deny. Supplied fields matched exactly. No service or forwarding test.

### Source 78

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-extended-tcp-destination-port.json)

sonic-acl-extended-tcp-destination-port. Supplied fields matched exactly. No service or forwarding test.

### Source 79

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-extended-udp-range-drop.json)

sonic-acl-extended-udp-range-drop. Supplied fields matched exactly. No service or forwarding test.

### Source 80

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-ipv6-source-drop.json)

sonic-acl-ipv6-source-drop. Supplied fields matched exactly. No service or forwarding test.

### Source 81

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-acl-ipv6-icmpv6-allow.json)

sonic-acl-ipv6-icmpv6-allow. Supplied fields matched exactly. No service or forwarding test.

### Source 82

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-domain-resolver.json)

sonic-system-domain-resolver. Supplied fields matched exactly. No service or forwarding test.

### Source 83

**local-mismatch** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-syslog.json)

sonic-system-syslog. The port number came back as a string. One strict JSON type mismatch.

### Source 84

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-clock-ntp.json)

sonic-system-clock-ntp. Supplied fields matched exactly. No service or forwarding test.

### Source 85

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-banner.json)

sonic-system-banner. Supplied fields matched exactly. No service or forwarding test.

### Source 86

**local-mismatch** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-lldp.json)

sonic-system-lldp. Two booleans and two numbers came back as strings. Four strict JSON type mismatches.

### Source 87

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-system-snmp-metadata.json)

sonic-system-snmp-metadata. Supplied fields matched exactly. No service or forwarding test.

### Source 222

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-mgmt-vrf-state.json)

sonic-mgmt-vrf-state. Exact supplied rows and field types. No service or forwarding evidence.

### Source 223

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-aaa-auth-order.json)

sonic-aaa-auth-order. Exact supplied rows and field types. No service or forwarding evidence.

### Source 224

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-radius-timeout.json)

sonic-radius-timeout. Exact supplied rows and field types. No service or forwarding evidence.

### Source 225

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-tacacs-order.json)

sonic-tacacs-order. Exact supplied rows and field types. No service or forwarding evidence.

### Source 226

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-ssh-policy.json)

sonic-ssh-policy. Exact supplied rows and field types. No service or forwarding evidence.

### Source 227

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-gnmi-vrf.json)

sonic-gnmi-vrf. Exact supplied rows and field types. No service or forwarding evidence.

### Source 228

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-gnmi-save.json)

sonic-gnmi-save. Exact supplied rows and field types. No service or forwarding evidence.

### Source 229

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-rest-client-auth.json)

sonic-rest-client-auth. Exact supplied rows and field types. No service or forwarding evidence.

### Source 230

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-sflow-dual-collectors.json)

sonic-sflow-dual-collectors. Exact supplied rows and field types. No service or forwarding evidence.

### Source 231

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-sflow-port.json)

sonic-sflow-port. Exact supplied rows and field types. No service or forwarding evidence.

### Source 232

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-crm-route-limits.json)

sonic-crm-route-limits. Exact supplied rows and field types. No service or forwarding evidence.

### Source 233

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-storm-broadcast.json)

sonic-storm-broadcast. Exact supplied rows and field types. No service or forwarding evidence.

### Source 234

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-storm-unknown.json)

sonic-storm-unknown. Exact supplied rows and field types. No service or forwarding evidence.

### Source 235

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-stp-host-guard.json)

sonic-stp-host-guard. Exact supplied rows and field types. No service or forwarding evidence.

### Source 236

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-mclag-domain-and-member.json)

sonic-mclag-domain-and-member. Exact supplied rows and field types. No service or forwarding evidence.

### Source 237

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nd-ra-options.json)

sonic-nd-ra-options. Exact supplied rows and field types. No service or forwarding evidence.

### Source 238

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-relay6-servers.json)

sonic-relay6-servers. Exact supplied rows and field types. No service or forwarding evidence.

### Source 239

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-sag-gateway.json)

sonic-sag-gateway. Exact supplied rows and field types. No service or forwarding evidence.

### Source 240

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-static-destination.json)

sonic-nat-static-destination. Exact supplied rows and field types. No service or forwarding evidence.

### Source 241

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nat-lifetime.json)

sonic-nat-lifetime. Exact supplied rows and field types. No service or forwarding evidence.

### Source 242

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-fg-ecmp.json)

sonic-fg-ecmp. Exact supplied rows and field types. No service or forwarding evidence.

### Source 243

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-policy-community.json)

sonic-policy-community. Exact supplied rows and field types. No service or forwarding evidence.

### Source 244

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-policy-aspath.json)

sonic-policy-aspath. Exact supplied rows and field types. No service or forwarding evidence.

### Source 245

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bmp-table-switch.json)

sonic-bmp-table-switch. Exact supplied rows and field types. No service or forwarding evidence.

### Source 246

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-evpn-mh-delay.json)

sonic-evpn-mh-delay. Exact supplied rows and field types. No service or forwarding evidence.

### Source 247

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-srv6-locator.json)

sonic-srv6-locator. Exact supplied rows and field types. No service or forwarding evidence.

### Source 248

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-nvgre-vsid.json)

sonic-nvgre-vsid. Exact supplied rows and field types. No service or forwarding evidence.

### Source 249

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-warm-restart-timers.json)

sonic-warm-restart-timers. Exact supplied rows and field types. No service or forwarding evidence.

### Source 250

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-vxlan-l3-association.json)

sonic-vxlan-l3-association. Exact supplied rows and field types. No service or forwarding evidence.

### Source 251

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-instance-id.json)

sonic-bgp-instance-id. Exact supplied rows and field types. No service or forwarding evidence.

### Source 252

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-med-selection.json)

sonic-bgp-med-selection. Exact supplied rows and field types. No service or forwarding evidence.

### Source 253

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-path-originate.json)

sonic-bgp-path-originate. Exact supplied rows and field types. No service or forwarding evidence.

### Source 254

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-timed-neighbor.json)

sonic-bgp-timed-neighbor. Exact supplied rows and field types. No service or forwarding evidence.

### Source 255

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-family-rr.json)

sonic-bgp-family-rr. Exact supplied rows and field types. No service or forwarding evidence.

### Source 256

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-family-limits.json)

sonic-bgp-family-limits. Exact supplied rows and field types. No service or forwarding evidence.

### Source 257

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-family-outbound.json)

sonic-bgp-family-outbound. Exact supplied rows and field types. No service or forwarding evidence.

### Source 258

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-family-v6.json)

sonic-bgp-family-v6. Exact supplied rows and field types. No service or forwarding evidence.

### Source 259

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-console-port-serial.json)

sonic-more-console-port-serial. Exact supplied rows and field types. No service or forwarding evidence.

### Source 260

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-console-port-log-policy.json)

sonic-more-console-port-log-policy. Exact supplied rows and field types. No service or forwarding evidence.

### Source 261

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-console-switch-management.json)

sonic-more-console-switch-management. Exact supplied rows and field types. No service or forwarding evidence.

### Source 262

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-ztp-inband-v4.json)

sonic-more-ztp-inband-v4. Exact supplied rows and field types. No service or forwarding evidence.

### Source 263

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-ztp-outofband-v6.json)

sonic-more-ztp-outofband-v6. Exact supplied rows and field types. No service or forwarding evidence.

### Source 264

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-ztp-profile-default.json)

sonic-more-ztp-profile-default. Exact supplied rows and field types. No service or forwarding evidence.

### Source 265

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dns-nameserver-v4.json)

sonic-more-dns-nameserver-v4. Exact supplied rows and field types. No service or forwarding evidence.

### Source 266

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dns-nameserver-v6.json)

sonic-more-dns-nameserver-v6. Exact supplied rows and field types. No service or forwarding evidence.

### Source 267

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dns-resolver-options.json)

sonic-more-dns-resolver-options. Exact supplied rows and field types. No service or forwarding evidence.

### Source 268

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-interface-address.json)

sonic-more-dhcp-server-interface-address. Exact supplied rows and field types. No service or forwarding evidence.

### Source 269

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-vlan-pool.json)

sonic-more-dhcp-server-vlan-pool. Exact supplied rows and field types. No service or forwarding evidence.

### Source 270

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-range.json)

sonic-more-dhcp-server-range. Exact supplied rows and field types. No service or forwarding evidence.

### Source 271

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-port-ranges.json)

sonic-more-dhcp-server-port-ranges. Exact supplied rows and field types. No service or forwarding evidence.

### Source 272

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-option60-match.json)

sonic-more-dhcp-server-option60-match. Exact supplied rows and field types. No service or forwarding evidence.

### Source 273

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dhcp-server-custom-option.json)

sonic-more-dhcp-server-custom-option. Exact supplied rows and field types. No service or forwarding evidence.

### Source 274

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-dscp-to-tc.json)

sonic-more-qos-dscp-to-tc. Exact supplied rows and field types. No service or forwarding evidence.

### Source 275

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-dscp-default-classes.json)

sonic-more-qos-dscp-default-classes. Exact supplied rows and field types. No service or forwarding evidence.

### Source 276

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-dot1p-to-tc.json)

sonic-more-qos-dot1p-to-tc. Exact supplied rows and field types. No service or forwarding evidence.

### Source 277

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-tc-to-queue.json)

sonic-more-qos-tc-to-queue. Exact supplied rows and field types. No service or forwarding evidence.

### Source 278

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-tc-to-dscp.json)

sonic-more-qos-tc-to-dscp. Exact supplied rows and field types. No service or forwarding evidence.

### Source 279

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-port-marking-map.json)

sonic-more-qos-port-marking-map. Exact supplied rows and field types. No service or forwarding evidence.

### Source 280

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-port-classifier-map.json)

sonic-more-qos-port-classifier-map. Exact supplied rows and field types. No service or forwarding evidence.

### Source 281

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-scheduler-meter.json)

sonic-more-qos-scheduler-meter. Exact supplied rows and field types. No service or forwarding evidence.

### Source 282

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-copp-meter-group.json)

sonic-more-copp-meter-group. Exact supplied rows and field types. No service or forwarding evidence.

### Source 283

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-mac-move-guard-global.json)

sonic-more-mac-move-guard-global. Exact supplied rows and field types. No service or forwarding evidence.

### Source 284

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-telemetry-tls-file-references.json)

sonic-more-telemetry-tls-file-references. Exact supplied rows and field types. No service or forwarding evidence.

### Source 285

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-dot1p-port-map.json)

sonic-more-qos-dot1p-port-map. Exact supplied rows and field types. No service or forwarding evidence.

### Source 286

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-portchannel-map.json)

sonic-more-qos-portchannel-map. Exact supplied rows and field types. No service or forwarding evidence.

### Source 287

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-packet-meter.json)

sonic-more-qos-packet-meter. Exact supplied rows and field types. No service or forwarding evidence.

### Source 288

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-mac-move-guard-learn-action.json)

sonic-more-mac-move-guard-learn-action. Exact supplied rows and field types. No service or forwarding evidence.

### Source 289

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-mac-move-guard-disabled.json)

sonic-more-mac-move-guard-disabled. Exact supplied rows and field types. No service or forwarding evidence.

### Source 290

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-meter-bytes-egress.json)

sonic-more-qos-meter-bytes-egress. Exact supplied rows and field types. No service or forwarding evidence.

### Source 291

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-meter-packets-low-rate.json)

sonic-more-qos-meter-packets-low-rate. Exact supplied rows and field types. No service or forwarding evidence.

### Source 292

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-meter-packets-high-rate.json)

sonic-more-qos-meter-packets-high-rate. Exact supplied rows and field types. No service or forwarding evidence.

### Source 293

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-copp-meter-drop-profile.json)

sonic-more-copp-meter-drop-profile. Exact supplied rows and field types. No service or forwarding evidence.

### Source 294

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-console-ssh-hardening.json)

sonic-more-console-ssh-hardening. Exact supplied rows and field types. No service or forwarding evidence.

### Source 301

**caveat** · [SONiC Management Framework design](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/Management%20Framework.md)

The architecture lists NETCONF as a northbound service. Release packaging, an enabled server and actual model capabilities must be verified separately.

### Source 310

**local-readback** · [Docker VS master.1318746-cbd805516 routing and services](../../fixtures/captures/sonic/campaigns/sonic-research-21/manifest.json)

21 CONFIG_DB matches. Includes gNMI save flag, ERSPAN session, fast-linkup settings, route flags and positional next-hop columns. No service, policy, BFD, traffic, MPLS or cross-VRF behavior checked.

### Source 315

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-router.json)

sonic-frr-router. Exact supplied rows and field types. No service or forwarding evidence.

### Source 316

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-passive-false.json)

sonic-frr-passive-false. Exact supplied rows and field types. No service or forwarding evidence.

### Source 317

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-compatibility.json)

sonic-frr-compatibility. Exact supplied rows and field types. No service or forwarding evidence.

### Source 318

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-throttle.json)

sonic-frr-throttle. Exact supplied rows and field types. No service or forwarding evidence.

### Source 319

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-lsa-timers.json)

sonic-frr-lsa-timers. Exact supplied rows and field types. No service or forwarding evidence.

### Source 320

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-startup-drain.json)

sonic-frr-startup-drain. Exact supplied rows and field types. No service or forwarding evidence.

### Source 321

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-maintenance.json)

sonic-frr-maintenance. Exact supplied rows and field types. No service or forwarding evidence.

### Source 322

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-distances.json)

sonic-frr-distances. Exact supplied rows and field types. No service or forwarding evidence.

### Source 323

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-global-distance.json)

sonic-frr-global-distance. Exact supplied rows and field types. No service or forwarding evidence.

### Source 324

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-stub.json)

sonic-frr-stub. Exact supplied rows and field types. No service or forwarding evidence.

### Source 325

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-stub-no-summary.json)

sonic-frr-stub-no-summary. Exact supplied rows and field types. No service or forwarding evidence.

### Source 326

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-area-filter.json)

sonic-frr-area-filter. Exact supplied rows and field types. No service or forwarding evidence.

### Source 327

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-network.json)

sonic-frr-network. Exact supplied rows and field types. No service or forwarding evidence.

### Source 328

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-range-metric.json)

sonic-frr-range-metric. Exact supplied rows and field types. No service or forwarding evidence.

### Source 329

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-range-hide.json)

sonic-frr-range-hide. Exact supplied rows and field types. No service or forwarding evidence.

### Source 330

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-passive-loopback.json)

sonic-frr-passive-loopback. Exact supplied rows and field types. No service or forwarding evidence.

### Source 331

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-vrf-isolation.json)

sonic-frr-vrf-isolation. Exact supplied rows and field types. No service or forwarding evidence.

### Source 332

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-link-ptp.json)

sonic-frr-link-ptp. Exact supplied rows and field types. No service or forwarding evidence.

### Source 333

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-link-broadcast.json)

sonic-frr-link-broadcast. Exact supplied rows and field types. No service or forwarding evidence.

### Source 334

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-link-address.json)

sonic-frr-link-address. Exact supplied rows and field types. No service or forwarding evidence.

### Source 335

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-pim-sm.json)

sonic-frr-pim-sm. Exact supplied rows and field types. No service or forwarding evidence.

### Source 336

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-pim-ecmp.json)

sonic-frr-pim-ecmp. Exact supplied rows and field types. No service or forwarding evidence.

### Source 337

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-pim-ssm.json)

sonic-frr-pim-ssm. Exact supplied rows and field types. No service or forwarding evidence.

### Source 338

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-igmp-v2.json)

sonic-frr-igmp-v2. Exact supplied rows and field types. No service or forwarding evidence.

### Source 339

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-igmp-v3.json)

sonic-frr-igmp-v3. Exact supplied rows and field types. No service or forwarding evidence.

### Source 340

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-frr-26/sonic-frr-igmp-disable.json)

sonic-frr-igmp-disable. Exact supplied rows and field types. No service or forwarding evidence.

### Source 341

**local-mismatch** · [Docker VS master.1318746-cbd805516 static ospfd template](../../fixtures/captures/sonic/templates/ospf-render.json)

The false passive default flag emitted an enabled passive-interface default command. The database value matched. No daemon activation.

### Source 342

**local-mismatch** · [Docker VS master.1318746-cbd805516 static ospfd template](../../fixtures/captures/sonic/templates/ospf-render.json)

Two networks from disjoint VRFs were rendered under both OSPF instances. No live forwarding or RIB leak was tested.

### Source 343

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-acl-portchannel-binding.json)

sonic-acl-portchannel-binding. Exact supplied rows and field types. No service or forwarding evidence.

### Source 344

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-policer-bytes-sr-tcm-profile.json)

sonic-policer-bytes-sr-tcm-profile. Exact supplied rows and field types. No service or forwarding evidence.

### Source 345

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-vrrp-ipv4-configdb.json)

sonic-vrrp-ipv4-configdb. Exact supplied rows and field types. No service or forwarding evidence.

### Source 346

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-restconf-listener-port.json)

sonic-restconf-listener-port. Exact supplied rows and field types. No service or forwarding evidence.

### Source 347

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-services-5/sonic-clock-timezone-configdb.json)

sonic-clock-timezone-configdb. Exact supplied rows and field types. No service or forwarding evidence.

### Source 355

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-vrrp-dual-vip-v2.json)

sonic-vrrp-dual-vip-v2. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 356

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-vrrp-dual-vip-v6.json)

sonic-vrrp-dual-vip-v6. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 357

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-vrrp-portchannel-v3.json)

sonic-vrrp-portchannel-v3. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 358

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-vrrp-ethernet-v6.json)

sonic-vrrp-ethernet-v6. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 359

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-bgp-af-max-prefix-warning-percent.json)

sonic-bgp-af-max-prefix-warning-percent. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 360

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-bgp-af-max-prefix-restart-seconds.json)

sonic-bgp-af-max-prefix-restart-seconds. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 361

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-bgp-af-max-prefix-warning-only.json)

sonic-bgp-af-max-prefix-warning-only. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 362

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-bgp-af-route-reflector-client-ipv4.json)

sonic-bgp-af-route-reflector-client-ipv4. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 363

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-gateway-9/sonic-bgp-af-route-reflector-client-ipv6.json)

sonic-bgp-af-route-reflector-client-ipv6. Exact supplied rows and field types. No peer, daemon or forwarding evidence.

### Source 371

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-nat-4/sonic-nat44-two-protocols.json)

sonic-nat44-two-protocols. Exact supplied rows and field types. No service or forwarding evidence.

### Source 372

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-nat-4/sonic-nat44-pool-pat.json)

sonic-nat44-pool-pat. Exact supplied rows and field types. No service or forwarding evidence.

### Source 373

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-nat-4/sonic-nat44-disabled-timeouts.json)

sonic-nat44-disabled-timeouts. Exact supplied rows and field types. No service or forwarding evidence.

### Source 374

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-nat-4/sonic-nat44-twice-id.json)

sonic-nat44-twice-id. Exact supplied rows and field types. No service or forwarding evidence.

### Source 378

**local-readback** · [SONiC VS 70edc086 CONFIG_DB MACsec metadata](../../fixtures/captures/sonic/macsec/metadata.json)

Four independent profile and port comparisons matched inside VS with disposable fields. No validation by MKA, no forwarding, no hardware programming.

### Source 397

**local-readback** · [SONiC VS 70edc086 CONFIG_DB relay and PAC](../../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json)

Both Interface-ID variants retained the provided VLAN and DHCP_RELAY fields including types. No relay daemon or client traffic.

### Source 398

**local-readback** · [SONiC VS 70edc086 CONFIG_DB relay and PAC](../../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json)

New inputs using the earlier observed string values matched exactly. The original numeric and boolean input differences remain recorded. No service behavior tested.

### Source 399

**local-mismatch** · [SONiC VS 70edc086 CONFIG_DB relay and PAC](../../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json)

Two PAC variants returned string values for both numeric fields. No authentication daemon or authorization test.

### Source 400

**local-readback** · [SONiC VS 70edc086 CONFIG_DB relay and PAC](../../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json)

Both conflicting PAC spellings matched when the timer and client limit were encoded as strings. Database storage cannot resolve service semantics.

### Source 401

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-cost-1.json)

sonic-ospf-scope-cost-1. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 402

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-cost-2.json)

sonic-ospf-scope-cost-2. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 403

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-area-1.json)

sonic-ospf-scope-area-1. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 404

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-area-2.json)

sonic-ospf-scope-area-2. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 405

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-bfd-1.json)

sonic-ospf-scope-bfd-1. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 406

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-bfd-2.json)

sonic-ospf-scope-bfd-2. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 407

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-vrf-1.json)

sonic-ospf-scope-vrf-1. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 408

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/sonic-ospf-scope-vrf-2.json)

sonic-ospf-scope-vrf-2. Exact OSPF router and interface rows before static template rendering. No daemon test.

### Source 409

**local-mismatch** · [Docker VS master.1318746-cbd805516 static ospfd template](../../fixtures/captures/sonic/templates/ospf-scope.json)

Changing the local address on a BFD row left the interface command unchanged. Cost and area controls retained their address. No BFD peer tested.

### Source 410

**local-mismatch** · [Docker VS master.1318746-cbd805516 static ospfd template](../../fixtures/captures/sonic/templates/ospf-scope.json)

Changing only the OSPF interface VRF produced identical commands. Verify actual interface ownership and runtime scope separately.

### Source 431

**caveat** · [SONiC CONFIG_DB 07b0b1a](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-flex_counter.yang)

The schema documents group-specific fields and interval limits. A stored polling configuration cannot establish SAI object availability, counter accuracy or polling overhead.

### Source 442

**documented** · [Ethernet handoff guidance](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang)

Synthetic SONiC CONFIG_DB L3 physical Ethernet interface. The interface must be a configured port in the target platform inventory. A /31 is used for the routed point-to-point handoff. This fragment does not add a PORT entry or platform-specific port setup.

### Source 443

**documented** · [Ethernet handoff guidance](https://github.com/sonic-net/SONiC/blob/master/doc/subport/sonic-sub-port-intf-hld.md)

Synthetic SONiC CONFIG_DB long-name VLAN subinterface and IPv4 address entry for a dot1Q handoff. SONiC's sub-port design treats the suffix in the long name as the VLAN ID; `vlan` is only for short-name subinterfaces. Platform support, parent port inventory, and release behavior still require target validation. The /31 is a point-to-point prefix.

### Source 447

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-buffer-pool-watermark.json)

sonic-flex-buffer-pool-watermark. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 448

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-debug-counter.json)

sonic-flex-debug-counter. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 449

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-eni.json)

sonic-flex-eni. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 450

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-dash-meter.json)

sonic-flex-dash-meter. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 451

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-ha-set.json)

sonic-flex-ha-set. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 452

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-icmp-session.json)

sonic-flex-icmp-session. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 453

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-pfcwd.json)

sonic-flex-pfcwd. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 454

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-pg-drop.json)

sonic-flex-pg-drop. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 455

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-pg-watermark.json)

sonic-flex-pg-watermark. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 456

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-port.json)

sonic-flex-port. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 457

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-port-rates.json)

sonic-flex-port-rates. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 458

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-port-buffer-drop.json)

sonic-flex-port-buffer-drop. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 459

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-port-phy-attr.json)

sonic-flex-port-phy-attr. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 460

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-queue.json)

sonic-flex-queue. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 461

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-queue-watermark.json)

sonic-flex-queue-watermark. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 462

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-rif.json)

sonic-flex-rif. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 463

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-rif-rates.json)

sonic-flex-rif-rates. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 464

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-acl.json)

sonic-flex-acl. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 465

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-flow-cnt-trap.json)

sonic-flex-flow-cnt-trap. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 466

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-flow-cnt-route.json)

sonic-flex-flow-cnt-route. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 467

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-tunnel.json)

sonic-flex-tunnel. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 468

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-wred-ecn-queue.json)

sonic-flex-wred-ecn-queue. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 469

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-wred-ecn-port.json)

sonic-flex-wred-ecn-port. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 470

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-srv6.json)

sonic-flex-srv6. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 471

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-switch.json)

sonic-flex-switch. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 472

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-copp-stats.json)

sonic-flex-copp-stats. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 473

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-icmp-min.json)

sonic-flex-icmp-min. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 474

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-icmp-max.json)

sonic-flex-icmp-max. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 475

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-queue-delay.json)

sonic-flex-queue-delay. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 476

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-flex-30/sonic-flex-disabled.json)

sonic-flex-disabled. All supplied fields matched. No counter updates, SAI behavior or polling overhead tested.

### Source 478

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-routed-physical-31.json)

sonic-wan-routed-physical-31. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 479

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-dot1q-subinterface-31.json)

sonic-wan-dot1q-subinterface-31. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 480

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-tagged-down.json)

sonic-wan-tagged-down. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 481

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-tagged-v6.json)

sonic-wan-tagged-v6. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 482

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-tagged-partner.json)

sonic-wan-tagged-partner. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 483

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-wan-6/sonic-wan-bundle-partner.json)

sonic-wan-bundle-partner. Exact supplied fields. No carrier, tag forwarding, operational IP or VRF reachability checked.

### Source 485

**caveat** · [Community SONiC VS cbd805516](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py)

No RIP process mapping found in the reviewed frrcfgd handlers or the separately pinned SONiC YANG path index. FRR documentation alone cannot establish support in this distribution. Confirm the image, daemon and configuration workflow.

### Source 496

**caveat** · [Community SONiC pinned YANG 07b0b1a](https://github.com/sonic-net/SONiC/issues/2446)

The pinned YANG index did not establish a DHCP snooping CONFIG_DB table. The linked issue tracks design review. Verify schema availability on the target build.

### Source 502

**caveat** · [Netberg Aurora 721 sonic-broadcom-202311.n0](https://netbergtw.com/top-support/netberg-sonic/access-control-lists-acls/)

The vendor lists MAC qualifiers for L3 and L3V6. Both CONFIG_DB tables remain unverified in the pinned community index. Test ASIC capabilities and packet counters separately.

### Source 542

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged FRR](../../fixtures/captures/sonic/rip/vtysh.json)

The bundled vtysh dry run accepted ten RIPv2 and RIPng inputs and rejected four deliberate errors. Both executables exist with packaged daemon settings off. No CONFIG_DB input, running daemon or route exchange test.

### Source 543

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-l2-static.json)

sonic-vxlan-l2-static. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 544

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-l2-pipe.json)

sonic-vxlan-l2-pipe. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 545

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-l2-uniform.json)

sonic-vxlan-l2-uniform. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 546

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-nvo.json)

sonic-vxlan-nvo. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 547

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-nvo-pair.json)

sonic-vxlan-nvo-pair. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 548

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-fabric-6/sonic-vxlan-nvo-ipv6.json)

sonic-vxlan-nvo-ipv6. Exact VLAN, VTEP, mapping and optional NVO fields. No tunnel manager, EVPN session, SAI or data-plane check.

### Source 553

**local-readback** · [SONiC VS 70edc086 fabric globals](../../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/sonic-sag-gateway-alternate.json)

sonic-sag-gateway-alternate. Exact singleton fields after loading an isolated CONFIG_DB. No daemon processing, timer behavior, election or gateway traffic tested.

### Source 554

**local-readback** · [SONiC VS 70edc086 fabric globals](../../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/sonic-evpn-mh-global-startup-delay.json)

sonic-evpn-mh-global-startup-delay. Exact singleton fields after loading an isolated CONFIG_DB. No daemon processing, timer behavior, election or gateway traffic tested.

### Source 555

**local-readback** · [SONiC VS 70edc086 fabric globals](../../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/sonic-evpn-mh-global-default-delay.json)

sonic-evpn-mh-global-default-delay. Exact singleton fields after loading an isolated CONFIG_DB. No daemon processing, timer behavior, election or gateway traffic tested.

### Source 561

**caveat** · [Community SONiC DEVICE_METADATA](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-device_metadata.yang)

Split and split-unified allow FRR configuration outside CONFIG_DB. Verify individual packaged daemons, their startup settings, route programming and hardware before attributing upstream FRR functionality to a switch image.

### Source 562

**caveat** · [Community SONiC PTP](https://github.com/sonic-net/SONiC/blob/master/doc/ptp/ptp.md)

LinuxPTP requires platform clock and timestamp support for hardware validation. Verify PHC, supported ports and SyncE separately. A software clock cannot qualify line timing.

### Source 565

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged FRR](../../fixtures/captures/sonic/split/vtysh.json)

The bundled vtysh dry run accepted two cases and rejected one deliberate error per family. All three daemon binaries exist with startup flags off. No CONFIG_DB path, route installation or traffic tested.

### Source 567

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-port-ips.json)

sonic-dhcp4-port-ips. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 568

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-port-ranges.json)

sonic-dhcp4-port-ranges. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 569

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-option60-address.json)

sonic-dhcp4-option60-address. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 570

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-and-ranges.json)

sonic-dhcp4-and-ranges. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 571

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-circuit-range.json)

sonic-dhcp4-circuit-range. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 572

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-dhcp-6/sonic-dhcp4-custom-port.json)

sonic-dhcp4-custom-port. Combined server and binding fields matched. No DHCP daemon activation, port validation or lease exchange was measured.

### Source 575

**documented** · [Community SONiC CONSOLE_PORT](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-console.yang)

The schema and local database checks cover serial line settings. Actual sessions require a console-capable device and attached endpoint. VTY behavior remains unverified.

### Source 576

**documented** · [Community SONiC DHCPv4](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang)

The upstream model and VS database cover VLAN server and binding settings. Verify installed packages, daemon activation and an actual client lease separately.

### Source 599

**local-readback** · [Docker VS master.1318746-cbd805516 buffer trial 1](../../fixtures/captures/sonic/buffers/trial-1.json)

Seven synthetic CONFIG_DB tables returned matching pool, profile, priority group, queue, scheduler and WRED values on a disposable VS. No orchagent, ASIC programming, queue service, ECN marking or traffic test.

### Source 607

**local-readback** · [Docker VS master.1318746-cbd805516 chassis trial 1](../../fixtures/captures/sonic/campaigns/sonic-chassis-9/manifest.json)

Nine isolated CONFIG_DB comparisons matched four thermal polling configurations, three chassis module policies and two VoQ Ethernet topologies. No sensor event, module action, queue programming or forwarding was tested.

### Source 622

**local-readback** · [Docker VS master.1318746-cbd805516 management trial 1](../../fixtures/captures/sonic/campaigns/sonic-management-9/manifest.json)

All nine isolated CONFIG_DB projections retained the supplied fields and scalar types, including gNMI save-on-set intent. No daemon activation, file access, trust, client, save or reload check.

### Source 631

**local-readback** · [Docker VS master.1318746-cbd805516 ECMP and RA trial 1](../../fixtures/captures/sonic/campaigns/sonic-ecmp-ra-9/manifest.json)

Four fine-grained ECMP cases and five VLAN router advertisement cases matched all CONFIG_DB fields and types. All three match modes, explicit prefix-mode limits, timer boundaries, omitted versus false flags and VRF scope were represented. No ASIC programming, hashing, packet or host behavior tested.

### Source 632

**local-readback** · [Docker VS master.1318746-cbd805516 routing trial 1](../../fixtures/captures/sonic/campaigns/sonic-routing-18/manifest.json)

Eighteen CONFIG_DB row and field projections matched including identical peer addresses in two VRFs. Five tests retain missing named policy dependencies. No peer, BFD session, route installation or forwarding was tested.

### Source 634

**local-readback** · [Docker VS master.1318746-cbd805516 policy controls trial 1](../../fixtures/captures/sonic/campaigns/sonic-policy-controls-18/manifest.json)

Eighteen isolated database projections matched. These include five route-map sets, three prefix-set bindings and ten operating controls. No enforcement, startup, warm restart or protocol behavior was exercised.

### Source 674

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-acl-entry-tcam-thresholds.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 675

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-ipv4-route-scale-thresholds.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 676

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-mclag-portchannel-peer-a.json)

One peer configuration at a time. PortChannel and MCLAG fields stored, no negotiation, peer formation or forwarding tested.

### Source 677

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-mclag-portchannel-peer-b.json)

One peer configuration at a time. PortChannel and MCLAG fields stored, no negotiation, peer formation or forwarding tested.

### Source 678

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-ip-forwarding.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 679

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-fdb-acl.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 680

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-nat-multicast.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 681

**local-readback** · [SONiC VS 70edc086 CONFIG_DB resources](../../fixtures/captures/sonic/campaigns/sonic-resources-8/sonic-crm-mpls-srv6.json)

Exact CRM threshold field storage only. No resource consumption, ASIC limits, events or recovery measured.

### Source 682

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-teamd-min-timer.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 683

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-teamd-max-timer.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 684

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-swss-min-timer.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 685

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-swss-max-timer.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 686

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-teamd-swss-independent-timers.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 687

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-warm-bgp-teamd-swss-modules.json)

Warm-restart timer storage only. No restart, upgrade, neighbor recovery or forwarding continuity measured.

### Source 688

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-global-baseline.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 689

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-global-off-and-cleanup-disabled.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 690

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-global-precise-decimal-spelling.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 691

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-global-iso-since.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 692

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-feature-disabled-swss.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 693

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-feature-enabled-bgp.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 694

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-feature-memory-disabled-zero.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 695

**local-readback** · [SONiC VS 70edc086 CONFIG_DB restart and events](../../fixtures/captures/sonic/campaigns/sonic-restart-events-14/sonic-techsupport-feature-mixed-overrides.json)

Event-driven diagnostics settings stored. No trigger, archive generation, retention, cleanup or resource threshold tested.

### Source 701

**caveat** · [Community user manual](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md)

SCP transfer of a configuration file is a documented operation. Portable service controls and VRF binding remain unresolved.

### Source 702

**caveat** · [Community SONiC and SAI](https://github.com/sonic-net/SONiC/wiki/FAQ)

Confirm vendor SDK and distribution requirements separately. A portable entitlement configuration was not established.

### Source 703

**caveat** · [Separately built SONiC NETCONF service](https://github.com/sonic-net/sonic-netconf-server)

Verify the component build and image packaging before testing management RPCs. A build recipe alone cannot qualify the pinned VS image.

### Source 704

**caveat** · [Community schema review 07b0b1a](https://github.com/sonic-net/sonic-buildimage/tree/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models)

The pinned community schema review did not identify these controls. Verify the distribution, classifier implementation and persistent configuration first.

### Source 705

**caveat** · [IGMP and MLD snooping development](https://github.com/sonic-net/SONiC/issues/2528)

Upstream issue tracking and downstream builds cannot establish released community support. IGMP query settings are separate.

### Source 706

**caveat** · [Community EVPN tunnel design](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md)

Tunnel status and statistics do not establish Ethernet CFM endpoints or Y.1731 measurements. Verify the SKU and a supported control surface.

### Source 707

**caveat** · [Community tunnel YANG 07b0b1a](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tunnel.yang)

The generic table models IP-in-IP. Separate VXLAN and NVGRE tables and Linux kernel interfaces do not establish a native Geneve or GRETAP service.

### Source 712

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged FRR](../../fixtures/captures/sonic/segment/vtysh.json)

The vtysh dry run accepted four IS-IS segment-routing fragments and rejected both deliberately invalid controls. No CONFIG_DB, daemon startup, label programming or forwarding was tested.

### Source 713

**local-readback** · [SONiC VS master.1318746-cbd805516 password policy](../../fixtures/captures/sonic/campaigns/sonic-passwh-9/manifest.json)

Nine global PASSW_HARDENING policy configurations matched the isolated CONFIG_DB readback. No account, credential, authorization decision or policy enforcement was tested.

### Source 744

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 partner A](../../fixtures/captures/sonic/rip/partner/partner-a.cfg)

Both router sections, four prefix lists and the interface filter bindings matched before and after route exchange. Direct startup bypassed CONFIG_DB.

### Source 745

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 partner A](../../fixtures/captures/sonic/rip/partner/partner-a.json)

One IPv4 and one IPv6 route passed each direction. Both learned routes disappeared on withdrawal. No normal switch startup, CONFIG_DB or forwarding test.

### Source 746

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 partner B](../../fixtures/captures/sonic/rip/partner/partner-b.cfg)

The four opposite prefix selections and both protocols matched before and after exchange on a fresh start. No normal startup or CONFIG_DB.

### Source 747

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 partner B](../../fixtures/captures/sonic/rip/partner/partner-b.json)

Only the opposite IPv4 and IPv6 prefixes were learned and advertised. Both learned routes disappeared on withdrawal. No CONFIG_DB or traffic forwarding test.

### Source 748

**local-syntax** · [SONiC VS master.1318746-cbd805516 direct FRR interior grammar](../../fixtures/captures/sonic/split/interior/syntax.json)

The packaged CLI accepted 19 inputs and rejected nine negative controls. No routing process ran in this phase.

### Source 749

**local-rejection** · [SONiC VS direct FRR 10.7.1 initial IS-IS metric](../../fixtures/captures/sonic/split/interior/exploration.json)

Both loads rejected a metric followed by the level. The final trials place the level before the metric.

### Source 750

**local-incomplete** · [SONiC VS direct FRR 10.7.1 initial IS-IS and OSPFv3](../../fixtures/captures/sonic/split/interior/exploration.json)

A short IS-IS observation showed an Up neighbor without remote routes. The initial OSPFv3 recovery check lacked restored IPv6 addresses. Later probes checked both route tables and both directions.

### Source 751

**local-readback** · [SONiC VS direct FRR 10.7.1 OSPFv3 pair](../../fixtures/captures/sonic/split/interior/ospf6.json)

Router IDs, area zero, link type, timers, cost and passive loopback matched before and after the outage on both endpoints. Direct startup bypassed CONFIG_DB.

### Source 752

**local-control-plane** · [SONiC VS direct FRR 10.7.1 OSPFv3 pair](../../fixtures/captures/sonic/split/interior/ospf6.json)

Both neighbors reached Full and IPv6 host routes were selected and installed. Routes went away with the link down and returned after interface and address restoration.

### Source 753

**local-reachability** · [SONiC VS direct FRR 10.7.1 OSPFv3 endpoints](../../fixtures/captures/sonic/split/interior/ospf6.json)

Twelve IPv6 echo replies across two endpoints before and after recovery. No forwarding through a third interface, path MTU discovery or ASIC test.

### Source 754

**local-readback** · [SONiC VS direct FRR 10.7.1 level 2 pair](../../fixtures/captures/sonic/split/interior/isis.json)

Both NETs, passive loopbacks, dual-stack attachments, separate level metrics and timers were checked before and after the outage. FRR expanded the generation interval into a combined timer command. No CONFIG_DB test.

### Source 755

**local-control-plane** · [SONiC VS direct FRR 10.7.1 level 2 pair](../../fixtures/captures/sonic/split/interior/isis.json)

Level 2 adjacencies and all four remote IPv4 and IPv6 host routes were checked before outage and after restoration. Withdrawal was verified in zebra and Linux.

### Source 756

**local-reachability** · [SONiC VS direct FRR 10.7.1 level 2 endpoints](../../fixtures/captures/sonic/split/interior/isis.json)

Twenty-four IPv4 and IPv6 echo replies across the two endpoints before and after recovery. Endpoints were in the same guest. No transit forwarding or hardware qualification.

### Source 800

**caveat** · [Community SONiC NAT design](https://github.com/sonic-net/SONiC/blob/master/doc/nat/nat_design_spec.md)

The documented NAT pool and translation schema uses IPv4 addresses. A CONFIG_DB readback cannot establish NAT64 or NPTv6 support on VS or on an ASIC.

### Source 801

**caveat** · [Dell Enterprise SONiC NAT](https://www.dell.com/support/kbdoc/en-ca/000220835/dell-networking-sonic-network-address-translation-nat?lang=en)

The illustrated IPv4 translations do not establish IPv6 translation support. Check the software bundle, switch family and exact CLI.

### Source 818

**documented** · [Community SONiC dual-ToR link prober](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang)

The upstream schema defines heartbeat intervals, signal counts, source MAC selection and loss reporting for ICMP link probes. Verify the installed link manager and peer topology.

### Source 819

**caveat** · [Community SONiC MUX cable](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-cable.yang)

Per-port server and system-on-chip host routes require matching cable and endpoint capabilities. Hardware probing and switchover need compatible equipment on both sides.

### Source 825

**local-readback** · [SONiC VS master.1318746-cbd805516 link probes](../../fixtures/captures/sonic/campaigns/sonic-mux-10/manifest.json)

All ten MUX cable and link probe examples matched CONFIG_DB values and types in isolation. No dual-ToR pair, probes, NIC, hardware driver or failure transition was exercised.

### Source 861

**caveat** · [SONiC Linux host forwarding](https://docs.kernel.org/networking/ip-sysctl.html)

Separate kernel configuration examples. No CONFIG_DB mapping, platform persistence, packet or ASIC test.

### Source 870

**local-readback** · [SONiC VS master.1318746-cbd805516 PFC watchdog](../../fixtures/captures/sonic/campaigns/sonic-pfcwd-9/manifest.json)

Nine filtered CONFIG_DB comparisons covered explicit actions, timing bounds, history, global controls, multiple ports and priority masks. No ASIC, daemon, congestion or recovery test.

### Source 920

**local-readback** · [SONiC VS master.1318746-cbd805516 Ethernet and BGP](../../fixtures/captures/sonic/campaigns/sonic-ethernet-22/manifest.json)

All 22 cases retained their supplied CONFIG_DB fields and types. Cases include priority tagging, two ports, mixed-case names, dual stack and eBGP multihop TTL bounds. No GTSM, BGP session, forwarding, physical lane mapping or persistence across restart was tested.

### Source 942

**local-readback** · [SONiC VS master.1318746-cbd805516 priority groups](../../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json)

Global and physical bindings, PFC and TC maps, forwarding classes, MPLS TC, per-port overrides, empty and absent masks matched CONFIG_DB. No traffic marking, watchdog recovery, queue headroom or peer pause was measured.

### Source 943

**local-readback** · [SONiC VS master.1318746-cbd805516 port schedulers](../../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json)

Byte and packet meter port profiles and their referenced SCHEDULER entries matched CONFIG_DB. No scheduler programming, burst or wire rate was observed.

### Source 944

**local-readback** · [SONiC VS master.1318746-cbd805516 VXLAN tunnel pairs](../../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json)

Ten overlay cases retained the supplied keys and types, including two tunnels, source VTEP selection, distinct VRFs, VNI bounds and both VLAN spellings. No BGP exchange, tunnel establishment or forwarding was exercised.

### Source 947

**caveat** · [Supermicro Enterprise Advanced SONiC CLI guide revision 1.0](https://www.supermicro.com/en/support/manuals/product/network/enterprise-advanced-sonic-cli-reference-guide/Content/cli-reference/commands-i-j.htm)

Vendor VLAN IGMP snooping edits include a querier, fast leave, timers, multicast router ports and static groups. This reference does not establish the image release, hardware SKU, MLD syntax, community CONFIG_DB support or packet behavior.

### Source 948

**local-readback** · [SONiC VS master.1318746-cbd805516 static next hops](../../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json)

Twenty route cases retained all supplied fields with local definitions. Includes six positional empty-slot cases in both orders. No route installation, BFD adjacency or forwarding check.

### Source 949

**local-readback** · [SONiC VS master.1318746-cbd805516 relay SVI](../../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json)

The relay and its VLAN interface retained the submitted values. No relay delivery was tested.

### Source 950

**local-readback** · [SONiC VS master.1318746-cbd805516 port QoS references](../../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json)

Three port and map combinations retained their values. No traffic classification, marking or hardware queue programming was measured.

### Source 976

**caveat** · [Community SONiC VLAN stacking proposal 915](https://github.com/sonic-net/SONiC/pull/915)

The upstream design proposes VLAN stacking. Confirm an implemented schema and release before building service instances. Verify outer and inner tag behavior on physical Ethernet ports.

### Source 977

**caveat** · [Community SONiC pinned YANG 07b0b1a PoE review](https://github.com/sonic-net/sonic-buildimage/tree/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models)

No dedicated power sourcing table was identified in the pinned community index. Establish configuration ownership on the target SKU and measure power delivery and budget enforcement with a physical load.

### Source 985

**local-readback** · [SONiC VS master.1318746-cbd805516 Ethernet member minima](../../fixtures/captures/sonic/campaigns/sonic-lacp-4/manifest.json)

Four isolated CONFIG_DB writes and readbacks matched submitted values and types, with one or two required links and two or three declared members per group. No LACP negotiation, active-link threshold enforcement or data plane tested.

### Source 986

**local-readback** · [SONiC VS master.1318746-cbd805516 tagged PortChannel route](../../fixtures/captures/sonic/campaigns/sonic-lacp-4/sonic-lacp-tagged-route.json)

The route through PortChannel24.345, tagged subinterface, parent, two members and port definitions matched as stored CONFIG_DB rows. Route installation and traffic remain unverified.

### Source 996

**documented** · [Community SONiC route map schema 07b0b1a0](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang)

Named sets and statements with MED, local preference and inline community fields. Check both CONFIG_DB storage and application by the routing daemon.

### Source 1003

**local-readback** · [SONiC VS master.1318746-cbd805516 declared maps](../../fixtures/captures/sonic/campaigns/sonic-route-map-actions-6/manifest.json)

Six CONFIG_DB cases matched including numeric-string MED, local preference, two inline communities in order, an explicit set and an IPv4 neighbor export list. No policy evaluation or BGP session tested.

### Source 1018

**local-readback** · [SONiC VS master.1318746-cbd805516 prefix caps](../../fixtures/captures/sonic/campaigns/sonic-prefix-limits-9/manifest.json)

Nine IPv4 neighbor AF projections matched including unsigned limits, threshold endpoints, explicit true and false flags and restart intervals of 1 and 65535 seconds. No daemon enforcement, restart timing or routing behavior was tested.

### Source 1032

**caveat** · [D-Link DQS-5000-56ZS SONiC image datasheet v1.02](https://www.dlink.com/en/-/media/product-pages/dqs/dqs-5000-56zs/dqs500056zsa1datasheetv102ww.pdf#page=3)

D-Link lists RIPv1, RIPv2 and RIPng, including BFD for RIP and RIPng, on this switch. The product sheet leaves the daemon controls, persistence and CONFIG_DB representation on community SONiC VS open.

### Source 1054

**documented** · [SONiC BGP YANG 07b0b1a](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang)

Neighbor AF send_community supports large. Do not infer matching or mutation from peer selection.

### Source 1055

**caveat** · [SONiC route-map YANG 07b0b1a](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang)

The referenced CONFIG_DB model has standard and extended community actions. No equivalent large-community match or action is established here.

### Source 1056

**local-readback** · [SONiC VS master.1318746-cbd805516](../../fixtures/captures/sonic/campaigns/sonic-routing-18/sonic-bgp-family-reflect-self.json)

The neighbor IPv4 unicast family retained send_community large in CONFIG_DB. No daemon, route policy or BGP UPDATE assertion.

### Source 1058

**local-readback** · [SONiC VS master.1318746-cbd805516 peer export controls](../../fixtures/captures/sonic/campaigns/sonic-large-communities-6/manifest.json)

Six independent CONFIG_DB submissions matched on IPv4 and IPv6 unicast peers with large, all and standard selectors. Routing daemon and UPDATE behavior require separate testing.

### Source 1059

**local-syntax** · [SONiC VS packaged FRR](../../fixtures/captures/sonic/largecomm/syntax.json)

vtysh checked standard and expanded lists, matching, replacement, addition and a large send selector. The parser cannot establish bgpd behavior.

### Source 1060

**local-mismatch** · [SONiC VS packaged FRR controls](../../fixtures/captures/sonic/largecomm/syntax.json)

The dry run accepted none, a two-field value and a 32-bit overflow without a diagnostic. Keep the stricter literal checks and qualify clear against the daemon.

### Source 1061

**local-rejection** · [SONiC VS packaged FRR deletion](../../fixtures/captures/sonic/largecomm/syntax.json)

The selective deletion fragment and the invalid send selector each produced an unknown-command diagnostic. This checks whole fragments, without attributing a failure to a specific token.

### Source 1081

**caveat** · [AsterNOS Enterprise v6](https://docs.asternos.com/enterprise/v6/command-line-reference/ethernet-switching/urpf-configuration/)

This vendor CLI documents an ingress strict or loose setting, ECMP limitations and peer reachability risks. Validate the distribution and SKU. No upstream CONFIG_DB mapping is established.

### Source 1082

**caveat** · [Community SONiC DHCP snooping development](https://github.com/sonic-net/SONiC/issues/2446)

Upstream issue 2446 discusses a planned implementation. Check the exact build for a released table and operational binding database. A distribution CLI or a DHCP relay alone cannot establish either.

### Source 1083

**caveat** · [Community SONiC proposal comparison](https://github.com/sonic-net/SONiC/pull/915/files)

Two candidate table shapes from the upstream discussion are stored as negative parser tests pending release-specific CONFIG_DB evidence.

### Source 1093

**local-readback** · [SONiC VS master.1318746-cbd805516 proxy and gratuitous ARP](../../fixtures/captures/sonic/campaigns/sonic-arp-12/manifest.json)

All 12 isolated database writes retained their requested fields and types on physical and VLAN base rows, including distinct VRF-scoped controls. The comparison projects only supplied fields. No ARP packet, kernel, persistence or ASIC checks.

### Source 1101

**local-readback** · [SONiC VS master.1318746-cbd805516 advertised MTU](../../fixtures/captures/sonic/campaigns/sonic-ra-mtu-6/manifest.json)

All six isolated CONFIG_DB comparisons matched, including VRF scope, VLAN RA options, an omitted MTU and a separate port MTU. Only supplied fields were compared. No RA packets, PMTU behavior, host acceptance or hardware checks.

### Source 1111

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-igmp-12/manifest.json)

All 12 query and source-specific join cases matched in the database. Includes Ethernet, VLAN and port channel keys. No native daemon delivery, MLD or forwarding checked.

### Source 1112

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct FRR 10.7.1](../../fixtures/captures/sonic/igmp/direct-frr.json)

The manually started IPv4 daemon reported local querier state, timers and source join through a timer change, restoration and withdrawal. Packaged pimd was disabled by default. No CONFIG_DB delivery, MLD or forwarding checked.

### Source 1128

**documented** · [Micas Enterprise SONiC 4.4.0](https://www.micasnetworks.com/uploads/restricted/2024-12-25/203e6af0-6539-438d-87d7-ee1bf559e1771735116952484.pdf#page=121)

IPv4 and stateful DHCPv6 use distribution CLI commands for global and VLAN settings, trust, verification exceptions and static bindings. Check release, server path and lease behavior. No common table inferred.

### Source 1129

**documented** · [Dell Enterprise SONiC](https://www.dell.com/support/kbdoc/en-us/000218723/dell-networking-sonic-dynamic-host-configuration-protocol-dhcp-snooping)

Dell documents global enablement, per-VLAN settings and trusted server interfaces. Confirm the release-specific control-plane policy and stateful server prerequisites on the exact PowerSwitch.

### Source 1237

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 cross-a](../../fixtures/captures/sonic/rip/partner/partner-cross-a.json)

Both daemon sections and filters matched before and after the exchange. Normal startup and CONFIG_DB are untested.

### Source 1238

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 cross-a](../../fixtures/captures/sonic/rip/partner/partner-cross-a.json)

IPv4 import A and export B, IPv6 import B and export A. The two permitted learned routes disappeared after withdrawal. No transit forwarding measurement.

### Source 1239

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 cross-b](../../fixtures/captures/sonic/rip/partner/partner-cross-b.json)

Both daemon sections and filters matched before and after the exchange. Normal startup and CONFIG_DB are untested.

### Source 1240

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 cross-b](../../fixtures/captures/sonic/rip/partner/partner-cross-b.json)

IPv4 import B and export A, IPv6 import A and export B. The two permitted learned routes disappeared after withdrawal. No transit forwarding measurement.

### Source 1241

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive4](../../fixtures/captures/sonic/rip/partner/partner-passive4.json)

Both daemon sections and filters matched before and after the exchange. Normal startup and CONFIG_DB are untested.

### Source 1242

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive4](../../fixtures/captures/sonic/rip/partner/partner-passive4.json)

Both families learned permitted routes. Only the IPv6 test prefix was observed as reachable by the peer. Withdrawal cleared the learned set. No transit forwarding measurement.

### Source 1243

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive6](../../fixtures/captures/sonic/rip/partner/partner-passive6.json)

Both daemon sections and filters matched before and after the exchange. Normal startup and CONFIG_DB are untested.

### Source 1244

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive6](../../fixtures/captures/sonic/rip/partner/partner-passive6.json)

Both families learned permitted routes. Only the IPv4 test prefix was observed as reachable by the peer. Withdrawal cleared the learned set. No transit forwarding measurement.

### Source 1245

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive-both](../../fixtures/captures/sonic/rip/partner/partner-passive-both.json)

Both daemon sections and filters matched before and after the exchange. Normal startup and CONFIG_DB are untested.

### Source 1246

**local-control-plane** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 passive-both](../../fixtures/captures/sonic/rip/partner/partner-passive-both.json)

Both families learned permitted routes. The peer observed neither test prefix as reachable during the announcement window. Withdrawal cleared the learned set. No transit forwarding measurement.

### Source 1274

**local-incomplete** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 1](../../fixtures/captures/sonic/split/pbr/trial-1/provenance.json)

Interactive removal stopped before rollback verification. No result credited.

### Source 1275

**local-incomplete** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 2](../../fixtures/captures/sonic/split/pbr/trial-2/provenance.json)

File removal stopped before rollback verification. No result credited.

### Source 1276

**local-incomplete** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 3](../../fixtures/captures/sonic/split/pbr/trial-3/provenance.json)

The withdrawal check stopped with all three routing daemons still running. No result credited.

### Source 1277

**local-incomplete** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 4](../../fixtures/captures/sonic/split/pbr/trial-4/provenance.json)

A combined CLI diagnostic stopped the run despite a zero exit and a detached policy. No rollback traffic result.

### Source 1278

**local-readback** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 5](../../fixtures/captures/sonic/split/pbr/trial-5/provenance.json)

The combined readback matched the attached policy and its removal via pbrd. Packaged daemons only, no normal startup, CONFIG_DB or persistence.

### Source 1279

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 direct packaged FRR 10.7.1 PBR trial 5](../../fixtures/captures/sonic/split/pbr/trial-5/provenance.json)

All 18 ICMP probes returned. Only 198.51.100.10 moved to Ethernet8 under policy and back to Ethernet4 after removal. The control stayed on Ethernet4. Isolated Linux paths only, no ASIC or CONFIG_DB.

### Source 1293

**caveat** · [D-Link DQS-5000-56ZS SONiC CLI v1.00](https://ftp.dlink.ru/pub/Switch/DQS-5000-56ZS/Description/DQS-5000-56ZS%20A1%20SONiC%20OS%20Command%20Line%20Interface%20%28CLI%29%20Manual_v1.0.pdf#page=172)

Protocol queries on pages 172 and 175 and a route legend on page 170 cannot establish configured Ethernet neighbors or routing support on the selected build.

### Source 1294

**caveat** · [D-Link DQS-5000-56ZS SONiC CLI v1.00](https://ftp.dlink.ru/pub/Switch/DQS-5000-56ZS/Description/DQS-5000-56ZS%20A1%20SONiC%20OS%20Command%20Line%20Interface%20%28CLI%29%20Manual_v1.0.pdf#page=274)

An example package list includes docker-macsec. Check port capability, configuration, MKA and encrypted frames independently.

### Source 1295

**caveat** · [AsterNOS Routing and Gateway CLI](https://docs.asternos.com/routing/command-line-reference/ip-unicast-routing/rip-configuration/)

The vendor documents RIP on Ethernet. Confirm the exact software release and product. This CLI leaves community CONFIG_DB ownership open.

### Source 1296

**caveat** · [AsterNOS Routing and Gateway CLI](https://docs.asternos.com/routing/command-line-reference/ip-unicast-routing/ripng-configuration/)

The vendor documents RIPng on Ethernet. Confirm the product, saved configuration and actual filtered prefix exchange on the target release.

### Source 1301

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/vxlan-schema/trial-1/provenance.json)

The image validator retained all projected fields for 13 of 31 inputs. These include prefixed VLAN map entries, dot-separated identifiers, VNI bounds and a map without a matching VLAN table. Rosetta requires that table for deployment checks.

### Source 1302

**local-rejection** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/vxlan-schema/trial-1/observations.json)

The loader rejected 18 controls including both original fragments and both complete numeric VLAN spellings. These are schema results, independent of storage and orchestration.

### Source 1303

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-vxlan-companions-4/manifest.json)

Exact supplied fields for four complete tunnel and NVO variants, including both numeric spellings rejected by YANG. No peer, forwarding, reload or hardware test.

### Source 1304

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-vxlan-boundaries-8/manifest.json)

Eight exact projections including dotted keys, a digit-leading tunnel name and lower and upper VLAN and VNI boundaries. No orchestration, peer, forwarding, reload or hardware test.

### Source 1336

**documented** · [SONiC Application Extension and FEATURE](https://github.com/sonic-net/SONiC/blob/master/doc/sonic-application-extension/sonic-application-extention-hld.md)

Installed packages register as features. FEATURE covers startup controls. A manifest, service units and the selected image determine installation, dependencies and runtime behavior.

### Source 1337

**local-readback** · [SONiC VS master.1318746-cbd805516 FEATURE](../../fixtures/captures/sonic/campaigns/sonic-feature-24/manifest.json)

Twenty-two exact CONFIG_DB projections for service startup, owner, restart and instance flags. No package, service, orchestration or persistence test.

### Source 1338

**local-mismatch** · [SONiC VS master.1318746-cbd805516 FEATURE](../../fixtures/captures/sonic/campaigns/sonic-feature-24/manifest.json)

Both JSON booleans for has_global_scope returned as title-case strings. The matching string controls were exact. Retain the original types and review before use.

### Source 1339

**local-mismatch** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/feature-schema/trial-1/observations.json)

Installed SonicYang retained 22 of 24 policies exactly and reported two projection differences. It accepted an unknown state string that Rosetta rejects.

### Source 1340

**local-rejection** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/feature-schema/trial-1/observations.json)

The image loader rejected four controls for an unknown owner, invalid readiness flag, overlong name and unmodeled fallback setting. This does not test runtime semantics.

### Source 1365

**local-incomplete** · [SONiC VS master.1318746-cbd805516 path checks trial 1](../../fixtures/captures/sonic/path-checks/trial-1/provenance.json)

The first parser did not recognize the IPv6 local size diagnostic. The generic traceroute executable was absent. See trial 2 for the corrected parser and the separate IPv6 command.

### Source 1366

**local-operation** · [SONiC VS master.1318746-cbd805516 path checks trial 2](../../fixtures/captures/sonic/path-checks/trial-2/provenance.json)

Both ping families reached a directly connected peer. Linux accepted packets of 1500 and 1400 bytes at each matching interface MTU and rejected the next byte locally. Only the separate traceroute6 executable reached the peer. The generic traceroute tool was absent. No transit or path MTU discovery proof.

### Source 1406

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-copp-traps-16/manifest.json)

Sixteen matching CONFIG_DB reads. Four configure rates for routed MTU or TTL exceptions. No evidence of generated ICMP, actual rate limiting, trap activation or persistence.

### Source 1407

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/copp-schema/trial-1/observations.json)

Fifteen of sixteen examples passed the installed validator, including all four MTU or TTL examples. A fabricated trap ID also passed because the schema treats IDs as text.

### Source 1408

**local-rejection** · [SONiC VS master.1318746-cbd805516 packaged YANG](../../fixtures/captures/sonic/copp-schema/trial-2/observations.json)

Both trials rejected the short ip2me policer that CONFIG_DB stored. Explicit nonzero rate and burst together passed the second trial. Adding just a queue or rate did not help.

### Source 1436

**local-readback** · [SONiC VS master.1318746-cbd805516 link MTU](../../fixtures/captures/sonic/campaigns/sonic-mtu-12/manifest.json)

All twelve CONFIG_DB reads matched. The image models also accepted twelve examples, including intentional conflicts, and rejected six range controls. No forwarding, link negotiation or ASIC behavior was measured.

### Source 1468

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-single.json)

sonic-redirect-v4-single matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1469

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-resolved.json)

sonic-redirect-v4-resolved matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1470

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-service.json)

sonic-redirect-v4-service matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1471

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-group.json)

sonic-redirect-v4-group matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1472

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-compat.json)

sonic-redirect-v4-compat matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1473

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-svi.json)

sonic-redirect-v4-svi matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1474

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-port.json)

sonic-redirect-v4-port matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1475

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-single.json)

sonic-redirect-v6-single matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1476

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-resolved.json)

sonic-redirect-v6-resolved matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1477

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-service.json)

sonic-redirect-v6-service matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1478

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-group.json)

sonic-redirect-v6-group matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1479

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-compat.json)

sonic-redirect-v6-compat matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1480

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-link-local.json)

sonic-redirect-v6-link-local matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1481

**local-readback** · [SONiC VS master.1318746-cbd805516 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-port.json)

sonic-redirect-v6-port matched all supplied table and rule fields. Switch programming, restart and forwarding were not tested.

### Source 1482

**local-control-plane** · [SONiC VS master.1318746-cbd805516 isolated ingress ACL trial](../../fixtures/captures/sonic/acl-redirect/unlinked.json)

With TAP disabled and links down, SWSS installed both families after neighbor setup and rule reapplication. Verified ingress binding, masks, target objects, action and removal. No packets were forwarded in this test.

### Source 1483

**local-rejection** · [SONiC VS master.1318746-cbd805516 isolated ingress ACL trial](../../fixtures/captures/sonic/acl-redirect/unlinked.json)

Both rules stayed Inactive for the four-second observation after missing neighbors appeared. With both front-panel links down, the two group rules also remained Inactive. Configuration storage alone missed both conditions.

### Source 1484

**local-readback** · [SONiC VS master.1318746-cbd805516 IPv6 match fields](../../fixtures/captures/sonic/acl-redirect/unlinked.json)

CONFIG_DB preserved NEXT_HEADER and the compatibility spelling IP_PROTOCOL in distinct TCP inputs. Both produced the IPv6 next header selector on the simulated switch. The UDP range also matched NEXT_HEADER.

### Source 1485

**local-control-plane** · [SONiC VS master.1318746-cbd805516 linked virtual switch](../../fixtures/captures/sonic/acl-redirect/linked.json)

Both ingress ACLs selected the intended next hops, direct output ports, protocol and range masks. Each two-member group lost Ethernet4 when the virtual link dropped and recovered it on link up. Removal cleared the test objects. Packet delivery and restart remain unverified.

### Source 1486

**local-rejection** · [SONiC VS master.1318746-cbd805516 linked virtual switch](../../fixtures/captures/sonic/acl-redirect/linked.json)

Both pre-neighbor rules were still Inactive four seconds after neighbor setup. Reapplication activated them. Removing those neighbors left the rules Active and their next hop objects present at the three-second observation. Check actual neighbors and rule status together.

### Source 1487

**documented** · [SWSS IPv6 protocol compatibility](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L1334-L1341)

L3V6 uses NEXT_HEADER for the protocol byte. The pinned ACL implementation warns and maps IP_PROTOCOL to the same match field. Avoid supplying both spellings.

### Source 1488

**documented** · [SWSS built-in L3V6 ingress table](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L4088-L4103)

The community switch agent defines next-header, ICMPv6 type and code, port, prefix and outer VLAN matches. Static filters cover only the stated message patterns.

### Source 1489

**local-readback** · [SONiC VS master.1318746-cbd805516 host ports](../../fixtures/captures/sonic/first-hop/trial.json)

CONFIG_DB returned eleven router advertisement and DHCPv6 filter configurations plus one IPv6 and one IPv4 echo control. The device returned the exact port lists, qualifiers, actions and priorities.

### Source 1490

**local-control-plane** · [SONiC VS master.1318746-cbd805516 host ports](../../fixtures/captures/sonic/first-hop/trial.json)

All 19 rules became Active. Simulated switch entries matched the selected ingress ports, masks, priorities and actions. Removal cleared the test tables between cases. Packet delivery, physical hardware and restart remain unverified.

### Source 1491

**local-readback** · [SONiC VS master.1318746-cbd805516 OpenConfig VLAN translations](../../fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/manifest.json)

Eight conversions from five source profiles returned all supplied CONFIG_DB settings, including 28 VLAN memberships. One source was a saved Arista cEOS trunk. No forwarding, tag rewrite, bundle operation or persistence was tested.

### Source 1497

**local-readback** · [SONiC VS master.1318746-cbd805516 FRR 10.7.1 passive imports](../../fixtures/captures/sonic/rip/guard/provenance.json)

Four fresh isolated guests returned the IPv4 and IPv6 import policies and interface bindings before and after peer exchange. The lab started the packaged processes directly. No normal boot, CONFIG_DB integration or persistence test.

### Source 1498

**local-control-plane** · [SONiC VS master.1318746-cbd805516 FRR 10.7.1 passive imports](../../fixtures/captures/sonic/rip/guard/provenance.json)

Inbound filters blocked IPv4, IPv6 or both on a passive Ethernet port. The other active family exchanged its selected routes. Range filters selected one offer per family. No tested routes remained after withdrawal. No data traffic test.

### Source 1499

**local-readback** · [SONiC VS master.1318746-cbd805516 packaged startup](../../fixtures/captures/sonic/rip/startup/observations.json)

Two restarts of one container restored the expected CONFIG_DB and Linux IPv4 addresses on plain Ethernet and VLAN 217. The separate routing file survived. No hardware reboot or forwarding test.

### Source 1500

**local-incomplete** · [SONiC VS master.1318746-cbd805516 packaged startup](../../fixtures/captures/sonic/rip/startup/observations.json)

The image left both RIP processes disabled. Zebra exited even at baseline. Neither routing query succeeded after either restart. File retention alone does not establish working routing.

### Source 1501

**local-readback** · [SONiC VS master.1318746-cbd805516 split-unified startup](../../fixtures/captures/sonic/rip/startup/split-unified/observations.json)

Two restarts restored the explicit routing mode and management flag plus the selected CONFIG_DB and Linux IPv4 addresses. Both FRR files matched their inputs on the respective boots. Same container only.

### Source 1502

**local-incomplete** · [SONiC VS master.1318746-cbd805516 split-unified startup](../../fixtures/captures/sonic/rip/startup/split-unified/observations.json)

The mode reached CONFIG_DB but neither RIP daemon started. Zebra exited even before staging. Logs indicated a privilege error in the isolated guest. The active routing settings could not be read.

### Source 1541

**local-incomplete** · [SONiC VS master.1318746-cbd805516 static route trial 1](../../fixtures/captures/sonic/rip/startup/routing-control-incomplete/observations.json)

Two restarts installed different gateways. A harness check confused identical routing files and stopped before the withdrawal restart. The guest was removed.

### Source 1542

**local-readback** · [SONiC VS master.1318746-cbd805516 static route trial 2](../../fixtures/captures/sonic/rip/startup/routing-control/observations.json)

Three restarts restored the selected Ethernet settings and reflected the route addition, gateway replacement and withdrawal in CONFIG_DB. The separate routing file retained its contents.

### Source 1543

**local-control-plane** · [SONiC VS master.1318746-cbd805516 static route trial 2](../../fixtures/captures/sonic/rip/startup/routing-control/observations.json)

The active FRR configuration, selected route and Linux route matched on both later readings after addition and replacement. Withdrawal removed the exact prefix. The sampled application database key was absent. No traffic test.

### Source 1544

**local-incomplete** · [SONiC VS master.1318746-cbd805516 static route trial 2](../../fixtures/captures/sonic/rip/startup/routing-control/observations.json)

The packaged routing processes responded across three restarts. The saved RIP file matched but no RIP process responded and no RIP section or tested prefix rule appeared. Only IPv4 RIP was staged.

### Source 1545

**local-incomplete** · [SONiC VS master.1318746-cbd805516 routing startup registration](../../fixtures/captures/sonic/rip/startup/routing-control/observations.json)

The appliance supervisor omitted ospf6d, isisd and pbrd in this build. No matching processes appeared during the static route trial. No configuration for these protocols was applied.

### Source 1546

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 integrated file](../../fixtures/captures/sonic/rip/startup/traffic-integrated/observations.json)

With IPv4 forwarding and fixed neighbors, each selected gateway received eight packets through Ethernet4. The source used untagged Ethernet then VLAN 217. None arrived after withdrawal. Direct and return controls passed.

### Source 1547

**local-mismatch** · [SONiC VS master.1318746-cbd805516 integrated file](../../fixtures/captures/sonic/rip/startup/traffic-integrated/observations.json)

With the separate RIP fragment saved as frr.conf, Linux forwarded via the expected gateways but the FPM session was absent and neither APPL_DB nor ASIC_DB showed the installed prefix. Check file loading and switch programming independently.

### Source 1548

**local-control-plane** · [SONiC VS master.1318746-cbd805516 per-daemon files](../../fixtures/captures/sonic/rip/startup/traffic-per-daemon/observations.json)

With no integrated FRR file, FPM stayed connected. APPL_DB reflected the gateway after each restart and the simulated ASIC table matched after neighbor setup. Both tables cleared the withdrawn prefix.

### Source 1549

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 per-daemon files](../../fixtures/captures/sonic/rip/startup/traffic-per-daemon/observations.json)

Same untagged and VLAN 217 source, fixed neighbors and IPv4 forwarding. Eight packets reached each selected gateway and none followed the withdrawn route. All 72 direct and return controls arrived and all 24 outside-prefix tests stayed off the other link.

### Source 1550

**local-syntax** · [SONiC VS master.1318746-cbd805516 FPM commands](../../fixtures/captures/sonic/rip/fpm-syntax.json)

The packaged FRR shell accepted eight individual FPM forms alongside IPv4 RIP and a combined filtered example. It rejected three malformed ports. No routing daemons were started.

### Source 1551

**documented** · [SONiC PortChannel schema cbd805516](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-portchannel.yang#L80-L150)

The release schema includes lag_type LACP or STATIC, fast_rate and min_links. Check the implementation on the target image.

### Source 1552

**caveat** · [SONiC team manager 7bccf36f2](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/cfgmgr/teammgr.cpp#L805-L825)

The pinned team manager selects the active LACP runner and can request fast timers. It does not select a static runner from lag_type. Verify the exact release before using a static bundle.

### Source 1553

**local-readback** · [SONiC VS master.1318746-cbd805516 explicit bundle settings](../../fixtures/captures/sonic/campaigns/sonic-lag-modes-6/manifest.json)

Six isolated CONFIG_DB write and readback tests preserved the requested type, timer and minimum where supplied, including explicit false and omitted settings. Database checks only.

### Source 1554

**local-mismatch** · [SONiC VS master.1318746-cbd805516 bundle initialization](../../fixtures/captures/sonic/lag/trial.json)

All twelve physical port simulations were up. Both samples showed six stored bundles and twelve members but no team interfaces or running teams. No LACP frames were observed on the unpaired virtual links. No negotiation or traffic claim.

### Source 1555

**local-incomplete** · [SONiC VS master.1318746-cbd805516 team device creation](../../fixtures/captures/sonic/lag/diagnostics.json)

Each of six team processes reported an unsupported operation during team device creation. This host did not expose a team module. Recheck on a host with working kernel team support.

### Source 1589

**documented** · [SONiC VS master.1318746-cbd805516 BGP filter handler selection](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L1958-L1984)

The packaged handler uses match_prefix_set for both IPv4 and IPv6. It selects commands by set mode. The separate match_ipv6_prefix_set schema leaf has no corresponding mapping in this build.

### Source 1590

**local-incomplete** · [SONiC VS master.1318746-cbd805516 BGP filter trial 1](../../fixtures/captures/sonic/bgp-filters/trial-1/provenance.json)

The isolation check rejected inactive tunnel devices before configuration was loaded.

### Source 1591

**local-incomplete** · [SONiC VS master.1318746-cbd805516 BGP filter trial 2](../../fixtures/captures/sonic/bgp-filters/trial-2/provenance.json)

The routing service could not find its packaged database mapping in the empty runtime directory. No candidate was loaded.

### Source 1592

**local-incomplete** · [SONiC VS master.1318746-cbd805516 BGP filter trial 3](../../fixtures/captures/sonic/bgp-filters/trial-3/provenance.json)

The routing service needed a local metadata row before it could load the candidate. No filters were applied.

### Source 1593

**local-readback** · [SONiC VS master.1318746-cbd805516 BGP filter trial 4](../../fixtures/captures/sonic/bgp-filters/trial-4/trial.json)

All seven translated CONFIG_DB tables matched a fresh read. Direct delivery through the packaged configuration handlers produced six prefix lists, six route map statements and four peer bindings in running FRR.

### Source 1594

**local-control-plane** · [SONiC VS master.1318746-cbd805516 BGP filter trial 4](../../fixtures/captures/sonic/bgp-filters/trial-4/trial.json)

One IPv4 and one IPv6 session each accepted one of two partner routes and advertised one of two local routes. Withdrawals and restorations worked in both directions. No normal boot, restart, traffic or hardware check.

### Source 1595

**local-readback** · [SONiC VS master.1318746-cbd805516 supervisor restart](../../fixtures/captures/sonic/bgp-startup/supervised/trial.json)

Two readings after a restart matched all seven supplied BGP filter tables and the three requested metadata settings. The running configuration did not contain the filters.

### Source 1596

**local-mismatch** · [SONiC VS master.1318746-cbd805516 supervisor restart](../../fixtures/captures/sonic/bgp-startup/supervised/trial.json)

Supervisor ran bgpcfgd and bgpd but did not register frrcfgd. Two running configuration samples after restart contained no BGP instance, neighbor, filter or rule. No traffic was attempted in this mode.

### Source 1597

**documented** · [SONiC VS master.1318746-cbd805516 unified restore](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L2646-L2655)

The packaged configuration manager replays stored tables in unified mode when template rendering for restore is false. Both the manager and the routing daemons it requires must actually start.

### Source 1598

**local-control-plane** · [SONiC VS master.1318746-cbd805516 explicit routing services](../../fixtures/captures/sonic/bgp-startup/routing/trial.json)

The packaged frrcfgd executable loaded all rules from CONFIG_DB into initially empty routing services. A live router ID change and reversal reached FRR. The peer observed permitted exports disappear and return when local networks were withdrawn and restored.

### Source 1599

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 explicit routing services](../../fixtures/captures/sonic/bgp-startup/routing/trial.json)

Across four stages on two virtual Ethernet links, all 64 control packets arrived. Only the 32 permitted packets sent while the partner routes existed arrived. None of 64 blocked packets arrived. Linux forwarding only, with explicitly launched services.

### Source 1600

**local-control-plane** · [SONiC VS master.1318746-cbd805516 live export hold](../../fixtures/captures/sonic/bgp-startup/export-hold/trial.json)

Adding two sequence 5 deny clauses through CONFIG_DB withdrew both previously permitted advertisements while their routes remained in the local tables. Removing only those clauses restored both exports. Explicit daemon startup.

### Source 1601

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 live export hold](../../fixtures/captures/sonic/bgp-startup/export-hold/trial.json)

Before changing exports, repeated the two-family import test. The peer received 64 controls, 32 permitted packets and zero blocked packets. Only BGP messages and local tables were checked during the subsequent export change.

### Source 1609

**caveat** · [SONiC VS master.1318746-cbd805516 split routing](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py#L2143)

The pinned frrcfgd address-family mapping lists unicast and EVPN. The separate FRR files below do not establish a CONFIG_DB mapping.

### Source 1610

**documented** · [FRR 10.7 BGP routing files](https://docs.frrouting.org/en/stable-10.7/bgp.html)

The FRR guide documents FlowSpec reception, BGP fabric export and optional RPKI cache commands. Check build options before assuming availability.

### Source 1611

**local-incomplete** · [SONiC VS cbd805516 FRR 10.7.1 trial 1](../../fixtures/captures/sonic/split/bgp/trial-1/trial.json)

The selected running configuration lines appeared but peer startup ended with BgpError before any negotiation was recorded.

### Source 1612

**local-readback** · [SONiC VS cbd805516 FRR 10.7.1 trial 2](../../fixtures/captures/sonic/split/bgp/trial-2/trial.json)

Selected lines returned both FlowSpec families with Ethernet0 and a separate link-state neighbor. Load commands returned zero with diagnostic text. No restart test.

### Source 1613

**local-control-plane** · [SONiC VS cbd805516 FRR 10.7.1 trial 2](../../fixtures/captures/sonic/split/bgp/trial-2/trial.json)

Three peers established sessions. The TCP 443 rules appeared for both families. Withdrawing IPv4 left IPv6 present until its own withdrawal. Link-state negotiation only in this run.

### Source 1614

**local-rejection** · [SONiC VS cbd805516 FRR 10.7.1 trial 3](../../fixtures/captures/sonic/split/bgp/trial-3/trial.json)

The binary reported --disable-rpki, the module was absent and the polling and TCP cache commands failed syntax checks. Other builds need separate validation.

### Source 1615

**local-readback** · [SONiC VS cbd805516 FRR 10.7.1 trial 3](../../fixtures/captures/sonic/split/bgp/trial-3/trial.json)

FRR again returned both FlowSpec families and link-state activation. Fabric export for instance 100 appeared only while enabled.

### Source 1616

**local-control-plane** · [SONiC VS cbd805516 FRR 10.7.1 trial 3](../../fixtures/captures/sonic/split/bgp/trial-3/trial.json)

Independent FlowSpec withdrawals repeated. A peer saw one node and three links in domain 100 and matched all four withdrawals. Local type extraction returned no entries. No packet action or hardware test.

### Source 1638

**local-readback** · [SONiC VS master.1318746-cbd805516 port rates](../../fixtures/captures/sonic/campaigns/sonic-port-rates-7/manifest.json)

Seven PORT rows matched in CONFIG_DB, including fixed, advertised, ordered, all, fallback and dormant values. Storage only. Physical capability and peer negotiation are untested.

### Source 1639

**documented** · [NTT SONiC Japan user group June 2026](https://speakerdeck.com/sonic/sonicjp-20260619-ntt-netconf)

A custom-built VS image used the optional server integration and saved the netconf-server feature state. This does not establish default packaging on other images.

### Source 1640

**documented** · [SONiC feature administration](https://github.com/sonic-net/sonic-utilities/blob/master/config/feature.py)

The feature utility changes the named FEATURE state after checking that the package has an entry. Verify instance scope, startup dependencies and restart support independently.

### Source 1641

**caveat** · [SONiC build integration 19492](https://github.com/sonic-net/sonic-buildimage/pull/19492)

The optional build change was unmerged at review. The startup row controls a preinstalled service. The separate proposed NETCONF_SERVER table is outside the stock projection.

### Source 1642

**local-incomplete** · [SONiC VS master.1318746-cbd805516 NETCONF package check](../../fixtures/captures/sonic/netconf-schema/trial-1.json)

Installed SonicYang validated the two FEATURE states. The proposed table was unmodeled. The expected executable, systemd unit and matching model files were absent from the checked locations. No server operation tested.

### Source 1643

**local-readback** · [SONiC VS master.1318746-cbd805516 NETCONF startup](../../fixtures/captures/sonic/campaigns/sonic-netconf-startup-6/manifest.json)

Six optional netconf-server startup fragments matched in CONFIG_DB. This proves storage only. Service startup, session capabilities and RPCs were not tested on this image.

### Source 1662

**caveat** · [Upstream MCLAG isolation group design](https://github.com/sonic-net/SONiC/blob/master/doc/mclag/MCLAG_Enhancements_HLD.md)

The producer of ISOLATION_GROUP_TABLE is MclagSyncd. Internal peer-link flood control does not establish a user-configurable port isolation table or private VLAN roles in CONFIG_DB.

### Source 1663

**local-readback** · [SONiC VS master.1318746-cbd805516 MCLAG without port lanes](../../fixtures/captures/sonic/campaigns/sonic-mclag-unique-12/manifest.json)

All twelve independent CONFIG_DB inputs matched storage readback. Physical lane assignments were omitted. No peer process or forwarding was tested.

### Source 1664

**local-rejection** · [SONiC VS master.1318746-cbd805516 MCLAG without port lanes](../../fixtures/captures/sonic/mclag/schema-without-lanes.json)

The packaged YANG loader rejected all twelve inputs without port lanes despite successful storage. Six invalid controls also failed to load.

### Source 1665

**local-readback** · [SONiC VS master.1318746-cbd805516 MCLAG with port lanes](../../fixtures/captures/sonic/campaigns/sonic-mclag-lanes-12/manifest.json)

All twelve independent CONFIG_DB inputs with physical lane assignments matched storage readback. The peer pair was compared offline.

### Source 1666

**local-syntax** · [SONiC VS master.1318746-cbd805516 MCLAG with port lanes](../../fixtures/captures/sonic/mclag/schema-with-lanes.json)

All twelve revised inputs passed packaged YANG validation. The loader rejected six deliberately invalid inputs. Physical lane wiring and dual-switch operation remain untested.

### Source 1670

**documented** · [Upstream SONiC DHCP pool generation](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/dhcpservd/dhcp_cfggen.py)

Enabled scopes use connected VLAN prefixes. Port and circuit matches require VLAN membership. Reject ambiguous equally specific matches and partially shared pools. Compare the actual generated pool set before testing clients.

### Source 1671

**local-readback** · [SONiC VS master.1318746-cbd805516 DHCP server with array fields](../../fixtures/captures/sonic/campaigns/sonic-dhcp-yang-20/manifest.json)

Twenty complete CONFIG_DB candidates returned all supplied fields. Previous storage successes with up or scalar lists remain counterexamples for the schema test.

### Source 1672

**local-rejection** · [SONiC VS master.1318746-cbd805516 DHCP server states and lists](../../fixtures/captures/sonic/dhcp/dhcp-schema.json)

The packaged validator rejected up and down plus scalar encodings of all five leaf-lists. The twenty corrected inputs and eight allocation controls passed the schema.

### Source 1673

**local-syntax** · [SONiC VS master.1318746-cbd805516 DHCP server states and lists](../../fixtures/captures/sonic/dhcp/dhcp-schema.json)

The twenty corrected inputs cover both server modes and enabled and disabled states. Validation alone does not establish allocation.

### Source 1674

**local-syntax** · [Upstream pool generator 07b0b1a0 in isolated SONiC VS](../../fixtures/captures/sonic/dhcp/dhcp-gen.json)

The pinned pool methods built pools for 18 enabled examples and none for two disabled examples. Four accepted controls produced no pools and four raised generation errors. No lease exchange or Kea process.

### Source 1678

**local-readback** · [SONiC VS master.1318746-cbd805516 DHCP options and interface masks](../../fixtures/captures/sonic/campaigns/sonic-dhcp-lease-16/manifest.json)

All sixteen additional CONFIG_DB configurations were stored intact. Compare the separately captured replies before relying on option delivery.

### Source 1679

**local-syntax** · [SONiC VS master.1318746-cbd805516 DHCP inputs for client tests](../../fixtures/captures/sonic/dhcp/lease-schema.json)

All 36 Rosetta outputs passed the packaged schema, including the deliberately conflicting mask, DNS type and unsupported options.

### Source 1680

**local-control-plane** · [Upstream SONiC DHCP generator 07b0b1a0 and Debian Kea 2.2.0 in isolated VS](../../fixtures/captures/sonic/dhcp/leases.json)

Across 36 generated configurations, 45 transactions received leases and relayed rebinding acknowledgements. Eleven controls received no offer in two tries each. A second client got the only address after release by the first. Synthetic relay and fixture tables, no switch lease synchronization or hardware validation.

### Source 1681

**local-mismatch** · [SONiC DHCP option and mask differences on relayed clients](../../fixtures/captures/sonic/dhcp/leases.json)

Kea used the VLAN prefix for a conflicting server mask. The pinned generator omitted option 224, a malformed DNS value and the configured domain name. A custom router option did not override the gateway. Rosetta flags each difference for review.

### Source 1682

**local-syntax** · [SONiC VS FRR 10.7.1 routed Ethernet interface names](../../fixtures/captures/sonic/split/link/interfaces.json)

All 24 standalone files passed vtysh syntax checks with VLAN, PortChannel and long and short subinterface spellings. The syntax probe creates no interface or CONFIG_DB entries.

### Source 1683

**local-control-plane** · [SONiC VS FRR 10.7.1 OSPFv3 peer settings](../../fixtures/captures/sonic/split/link/ospf6.json)

Two running instances lost full adjacency and both IPv6 loopback routes during each one-sided hello and dead interval change. Restoring each value restored the routes. Carrier stayed up.

### Source 1684

**local-reachability** · [SONiC VS FRR 10.7.1 OSPFv3 peer traffic](../../fixtures/captures/sonic/split/link/ospf6.json)

Three echoes each way at baseline and both restorations gave 18 replies. Both route lookups reported unreachable for each interval mismatch. Endpoints only.

### Source 1685

**local-control-plane** · [SONiC VS FRR 10.7.1 IS-IS peer settings](../../fixtures/captures/sonic/split/link/isis.json)

The level 2 pair formed across distinct areas. Asymmetric hello timers retained the routes. Making one port passive withdrew both families while carrier stayed up. Reverting restored all four remote host routes.

### Source 1686

**local-reachability** · [SONiC VS FRR 10.7.1 IS-IS peer traffic](../../fixtures/captures/sonic/split/link/isis.json)

36 IPv4 and IPv6 echo replies over three connected stages. Both families reported unreachable on both ends during passive mode. No transit, startup or switch database integration.

### Source 1687

**local-mismatch** · [SONiC VS FRR 10.7.1 IS-IS interval display](../../fixtures/captures/sonic/split/link/isis.json)

The scoped running configuration omitted the explicit three-second hello interval. It displayed the one-second value after a change. Keep omitted settings distinct from explicit values in offline comparisons.

### Source 1701

**local-readback** · [SONiC VS master.1318746-cbd805516 physical port learning](../../fixtures/captures/sonic/campaigns/sonic-learning-7/manifest.json)

All six learn_mode values and a three-port mix matched CONFIG_DB. This checks database storage only. Installed schema acceptance and ASIC behavior remain unverified.

### Source 1708

**local-control-plane** · [SONiC VS FRR 10.7.1 to cEOSarm extranet trials 2 and 3](../../fixtures/captures/extranet/trial-3/provenance.json)

Manually started FRR advertised one of two local subnets, installed the permitted EOS host route, lost and relearned it. No native CONFIG_DB delivery or switch restart tested.

### Source 1710

**local-reachability** · [SONiC VS FRR 10.7.1 to cEOSarm extranet trial 3](../../fixtures/captures/extranet/trial-3/provenance.json)

Three source-specific echo replies before interruption and three after recovery with matching timers and an explicit passive LAN import filter. Linux endpoints only.

### Source 1711

**local-readback** · [SONiC VS master.1318746-cbd805516 LLDP](../../fixtures/captures/sonic/campaigns/sonic-lldp-10/manifest.json)

All ten examples matched in CONFIG_DB. These cover global and port controls, timers, multipliers and one-way modes. No service or packet check.

### Source 1717

**documented** · [Dell Enterprise SONiC OSPFv3 router settings](https://docs.ansible.com/projects/ansible/15/collections/dellemc/enterprise_sonic/sonic_ospfv3_module.html)

Dell's Ansible collection shows the CLI for router IDs, named VRFs, distances, write multiplier, SPF timers and redistribution. The VRF and route map need separate configuration.

### Source 1718

**documented** · [Dell Enterprise SONiC OSPFv3 interface settings](https://docs.ansible.com/projects/ansible/15/collections/dellemc/enterprise_sonic/sonic_ospfv3_interfaces_module.html)

Ethernet examples show area, network type, cost, timers, prefix advertisement, BFD, priority, passive and MTU settings. Check local interface naming and any loopback support on the target.

### Source 1719

**local-incomplete** · [SONiC VS 10.7.1 OSPFv3 translation trial 1](../../fixtures/captures/sonic/split/dell-ospfv3/trial-1.json)

Translated Dell examples exchanged all six baseline echoes. Directly replacing the area stopped at configuration. The saved report does not establish the reason.

### Source 1720

**local-control-plane** · [SONiC VS 10.7.1 OSPFv3 translation trial 2](../../fixtures/captures/sonic/split/dell-ospfv3/trial-2.json)

Two FRR peers with translated settings lost full adjacency and both remote host routes during passive mode and a mismatched area. Both recovered. Ethernet carrier stayed up. This does not test Dell CLI acceptance.

### Source 1721

**local-reachability** · [SONiC VS 10.7.1 OSPFv3 translation trial 2](../../fixtures/captures/sonic/split/dell-ospfv3/trial-2.json)

All 18 IPv6 endpoint echoes succeeded across the three connected stages. Both peers reported unreachable destinations for each fault. Neither transit forwarding nor CONFIG_DB persistence was tested.

### Source 1723

**local-syntax** · [SONiC VS FRR 10.7.1 EIGRP syntax](../../fixtures/captures/sonic/split/eigrp/syntax.json)

The packaged vtysh parser accepted 30 standalone EIGRP files. It rejected an interface used as a network selector and a Cisco-style timer. No routing process started in this check.

### Source 1724

**local-incomplete** · [SONiC VS FRR 10.7.1 EIGRP trials 1 to 4](../../fixtures/captures/sonic/split/eigrp/provenance.json)

The first four trials stopped at a command rejection, file validation, passive interface ordering or a path without a current neighbor. Each partial result and the runner revision are retained.

### Source 1725

**local-readback** · [SONiC VS FRR 10.7.1 EIGRP trial 5 restricted](../../fixtures/captures/sonic/split/eigrp/run-5.json)

The running process returned both exact IPv4 selectors and router IDs. The returned settings matched again after the second link was removed from EIGRP. The image disabled eigrpd by default.

### Source 1726

**local-rejection** · [SONiC VS FRR 10.7.1 EIGRP trial 5 validation](../../fixtures/captures/sonic/split/eigrp/run-5.json)

Both routers rejected the passive default interactively. Each file load returned zero and reported validation failure. Both rejected the named passive port before the network was added.

### Source 1727

**local-control-plane** · [SONiC VS FRR 10.7.1 EIGRP trial 5 neighbors](../../fixtures/captures/sonic/split/eigrp/run-5.json)

Each peer learned the remote IPv4 host route over Ethernet0. Adding a second network before marking Ethernet4 passive left both neighbor relationships active.

### Source 1728

**local-reachability** · [SONiC VS FRR 10.7.1 EIGRP trial 5 endpoint pings](../../fixtures/captures/sonic/split/eigrp/run-5.json)

All 24 loopback pings succeeded over four stages. These were endpoints and the pings do not identify which next hop carried a packet.

### Source 1729

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP trial 5 extra path](../../fixtures/captures/sonic/split/eigrp/run-5.json)

Both routers returned a passive setting yet still used Ethernet4 as an installed next hop. At least 18 seconds after removing its network, the Ethernet4 neighbor was gone but FRR and Linux still listed that hop.

### Source 1730

**local-reachability** · [SONiC VS FRR 10.7.1 EIGRP ingress probes](../../fixtures/captures/sonic/split/eigrp-paths/provenance.json)

In two isolated runs both peers received all 576 UDP probes sent across six stages. The receiving port and source sequence are recorded. The probe endpoints originated and consumed the traffic.

### Source 1731

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP removed path](../../fixtures/captures/sonic/split/eigrp-paths/run-2.json)

In each run 13 of 24 packets in each direction still arrived on Ethernet4 at the last sample, two minutes after removing its network. Both peers had returned to the initial settings and only the Ethernet0 neighbor.

### Source 1732

**documented** · [FRR 10.7 IS-IS local repair](https://docs.frrouting.org/en/stable-10.7/isisd.html)

The daemon guide describes local LFA on a protected interface and excluding a potential backup. Verify native SONiC integration separately.

### Source 1733

**local-readback** · [SONiC VS FRR 10.7.1 IS-IS triangle configuration](../../fixtures/captures/sonic/split/lfa/run-1.json)

Three manually started IS-IS processes returned the reviewed level 2 settings. Both ends returned the Ethernet4 exclusion after adding it and removed it on request despite a no-change message.

### Source 1734

**local-control-plane** · [SONiC VS FRR 10.7.1 IS-IS calculated repair](../../fixtures/captures/sonic/split/lfa/run-1.json)

Both endpoints calculated an alternate via Ethernet4 for each IPv4 and IPv6 loopback. The exclusion removed all four alternates. They reappeared after its removal. This checks FRR backup information, not preinstallation in hardware.

### Source 1735

**local-reachability** · [SONiC VS FRR 10.7.1 IS-IS triangle reachability](../../fixtures/captures/sonic/split/lfa/run-1.json)

The first run returned three echoes for each direction and family in each of five settled stages. After the direct link went down, FRR and Linux selected the longer path through the third router. Restoring the link included reapplying two IPv6 addresses.

### Source 1736

**local-mismatch** · [SONiC VS FRR 10.7.1 IS-IS link interruption](../../fixtures/captures/sonic/split/lfa/run-1.json)

In the first run the red router received 60 of 60 IPv4 replies and 59 of 60 IPv6 replies while disabling Ethernet0. Echo sampling cannot establish a hardware repair time or distinguish immediate repair from reconvergence.

### Source 1737

**local-readback** · [SONiC VS master.1318746-cbd805516 identity and advertisement fields](../../fixtures/captures/sonic/campaigns/sonic-lldp-identity-12/manifest.json)

All 12 configurations returned the expected name, description and explicit advertisement settings from CONFIG_DB. This checks database storage only.

### Source 1738

**local-mismatch** · [SONiC VS master.1318746-cbd805516 startup templates](../../fixtures/captures/discovery/sonic-1.json)

Neither startup template changed for any of the 12 inputs with the same device metadata. Delivery through the SONiC manager remains untested.

### Source 1739

**local-control-plane** · [SONiC VS lldpd 1.0.16 manual launch](../../fixtures/captures/discovery/sonic-1.json)

Only the manual -c runs learned and answered a private Ethernet peer for CDPv1 and CDPv2. Both entries were absent at the 22 second check. SONiC service control and restart persistence remain open.

### Source 1744

**local-control-plane** · [SONiC VS master.1318746-cbd805516 LLDP manager and Ethernet peer](../../fixtures/captures/discovery/manager/provenance.json)

The peer saw each of twelve distinct control hostnames delivered through DEVICE_METADATA plus a final control in each run. The packaged manager and daemon used synthetic port initialization in a private guest.

### Source 1745

**local-mismatch** · [SONiC VS master.1318746-cbd805516 LLDP requested updates](../../fixtures/captures/discovery/manager/run-1.json)

Nine of twelve LLDP GLOBAL examples disagreed with a requested advertisement. The other three requested fields already present. All twelve matched CONFIG_DB before and after observation.

### Source 1746

**local-mismatch** · [SONiC VS master.1318746-cbd805516 LLDP periodic frames](../../fixtures/captures/discovery/manager/run-2.json)

The reverse-order repeat saw the same nine discrepancies without requesting an update. Both fields stayed visible and a periodic frame arrived after the disabled example had been stored for 12 seconds.

### Source 1749

**local-readback** · [SONiC VS FRR 10.7.1 OSPFv2 two-link path selection](../../fixtures/captures/ospf-paths/sonic-1.json)

Manually started FRR returned limits 2, 1 and 2 on the first endpoint and 2 throughout on its peer. This bypassed native switch configuration and startup.

### Source 1750

**local-control-plane** · [SONiC VS FRR 10.7.1 OSPFv2 two-link path selection](../../fixtures/captures/ospf-paths/sonic-1.json)

Both the FRR routing table and Linux changed from two next hops to one and then back to two for the peer loopback. The opposite direction kept both paths.

### Source 1751

**local-reachability** · [SONiC VS FRR 10.7.1 OSPFv2 settled reachability](../../fixtures/captures/ospf-paths/sonic-1.json)

Three replies in each direction at each of three stages. Path lists were stable across samples. This does not measure traffic distribution or loss during a transition.

### Source 1752

**local-incomplete** · [SONiC VS FRR 10.7.1 OSPFv2 cost change trial 2](../../fixtures/captures/ospf-paths/sonic-2.json)

Both path-limit steps completed. The CLI check stopped during the interface cost change. No conclusion about the resulting selection was possible.

### Source 1753

**local-incomplete** · [SONiC VS FRR 10.7.1 OSPFv2 cost change trial 3](../../fixtures/captures/ospf-paths/sonic-3.json)

The first stage timed out. The partial sample does not establish stability or reachability.

### Source 1754

**local-readback** · [SONiC VS FRR 10.7.1 OSPFv2 unequal costs](../../fixtures/captures/ospf-paths/sonic-4.json)

Both interface commands returned a no-change note. Reading the running configuration independently showed Ethernet0 cost 40 and then 10.

### Source 1755

**local-control-plane** · [SONiC VS FRR 10.7.1 OSPFv2 unequal costs](../../fixtures/captures/ospf-paths/sonic-4.json)

Both FRR and Linux selected Ethernet4 after Ethernet0 became more expensive. Increasing the path limit to two left only Ethernet4. Matching the costs restored both paths.

### Source 1756

**local-control-plane** · [SONiC VS FRR 10.7.1 OSPFv2 batch repeat](../../fixtures/captures/ospf-paths/sonic-5.json)

A separate guest run with the shared batch scheduler reproduced all five stages, the route lists in both directions and the 30 settled replies.

### Source 1757

**local-reachability** · [SONiC VS FRR 10.7.1 OSPFv2 unequal costs](../../fixtures/captures/ospf-paths/sonic-4.json)

All 30 echo requests returned after convergence across five stages. No hardware, startup, load sharing or transient loss measurement.

### Source 1770

**local-readback** · [SONiC VS master.1318746-cbd805516 route reflector variants](../../fixtures/captures/sonic/campaigns/sonic-reflector-6/manifest.json)

All six CONFIG_DB reads matched the submitted rows. Includes mixed roles, two unicast families, a receive limit and an explicitly disabled client. BGP neighbor establishment and route propagation remain unverified on this image.

### Source 1781

**local-readback** · [Docker VS master.1318746-cbd805516 thermal limits](../../fixtures/captures/sonic/campaigns/sonic-thermal-4/manifest.json)

All four additional ASIC_SENSORS inputs matched stored fields, including one and 999 seconds with and without a status. Nine earlier chassis cases were replayed in the same batch. No physical sensor or sampling timing was tested.

### Source 1782

**local-readback** · [Docker VS master.1318746-cbd805516 telemetry client and counters](../../fixtures/captures/sonic/campaigns/sonic-telemetry-20/manifest.json)

All 20 inputs matched stored rows including both dial-out key spellings, ordered destinations, subscription paths, client certificate references and four counter object families. Collector delivery, certificate validation and hardware polling remain unverified.

### Source 1785

**local-readback** · [Docker VS master.1318746-cbd805516 NTP sources](../../fixtures/captures/sonic/campaigns/sonic-ntp-8/manifest.json)

All eight inputs matched the NTP_SERVER rows, including named pools, numeric sources, version and burst options. This verifies storage only.

### Source 1796

**local-control-plane** · [SONiC VS FRR 10.7.1 IS-IS to cEOSarm](../../fixtures/captures/extranet/isis/observations.json)

Manually launched FRR installed a route to the EOS loopback at cost 40, withdrew it while adjacency remained Up and installed it again. Linux routing only. No switch startup or CONFIG_DB test.

### Source 1797

**local-reachability** · [SONiC VS FRR 10.7.1 IS-IS to cEOSarm](../../fixtures/captures/extranet/isis/observations.json)

Twelve replies in four groups from the remote EOS loopback. The Linux route lookup returned unreachable before learning and during withdrawal. Endpoint traffic only.

### Source 1798

**local-incomplete** · [SONiC VS FRR 10.7.1 EIGRP rollback sequence](../../fixtures/captures/sonic/split/eigrp-recovery/earlier.json)

First attempt stopped when a child process exited. A second serial run recorded both routing process exits and compared the passive and active cases. No stock SONiC startup test.

### Source 1799

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP active links](../../fixtures/captures/sonic/split/eigrp-recovery/both-active.json)

Without any passive setting, removing the second selector left a path in FRR and Linux after the second neighbor disappeared. In each direction Ethernet4 received 13 of 24 probes after removal.

### Source 1800

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP passive link](../../fixtures/captures/sonic/split/eigrp-recovery/passive.json)

The passive setting returned but did not prevent a neighbor. The extra route survived selector removal. Removing the process interrupted service and both EIGRP daemons exited abnormally.

### Source 1801

**local-reachability** · [SONiC VS FRR 10.7.1 EIGRP reloaded](../../fixtures/captures/sonic/split/eigrp-recovery/both-active.json)

After a service interruption the lab restarted EIGRP and loaded the original configuration. In each of two isolated trials Ethernet0 received all 24 endpoint probes per direction. No production failover or native startup claim.

### Source 1804

**local-incomplete** · [SONiC VS FRR 10.7.1 EIGRP restoration diagnostics](../../fixtures/captures/sonic/split/eigrp-withdrawal/earlier.json)

Three initial trials stopped on interface command output. A repeat recorded the diagnostics and checked the resulting state on both peers.

### Source 1805

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP on-link path](../../fixtures/captures/sonic/split/eigrp-withdrawal/direct.json)

After restoring Ethernet4, FRR and Linux showed a third path with no gateway. The intended configuration listed only the original network and loopback.

### Source 1806

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP path limit](../../fixtures/captures/sonic/split/eigrp-withdrawal/limit.json)

Both routing tables and traffic still used two paths eight seconds after the configuration showed maximum-paths 1. The limit alone did not drain a port.

### Source 1807

**local-reachability** · [SONiC VS FRR 10.7.1 EIGRP first link removed](../../fixtures/captures/sonic/split/eigrp-withdrawal/reverse.json)

With a temporary path limit set before removing the first network, all 24 UDP probes per direction used Ethernet4 two minutes after restoring the default. The opposite experiment retained Ethernet0. FRR endpoints only.

### Source 1808

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP late path limit](../../fixtures/captures/sonic/split/eigrp-withdrawal/late.json)

Applying the same limit after the removal left both paths. The removed link carried 13 of 24 packets per direction after two minutes. All 1452 pings succeeded.

### Source 1809

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP variance](../../fixtures/captures/sonic/split/eigrp-withdrawal/variance.json)

The removed path still carried 13 of 24 packets per direction after restoring both settings. This equal-cost test does not establish unequal-cost behavior.

### Source 1810

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP link delay](../../fixtures/captures/sonic/split/eigrp-withdrawal/delay.json)

The secondary link stopped carrying probes while its delay was raised. A suspect inactive next hop appeared. Traffic returned to the unwanted link after clearing the delay.

### Source 1811

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP shutdown first](../../fixtures/captures/sonic/split/eigrp-withdrawal/before.json)

FRR reported an inactive installed path while Linux used only the primary. Restoring the port brought traffic back to the unwanted link.

### Source 1812

**local-mismatch** · [SONiC VS FRR 10.7.1 EIGRP shutdown last](../../fixtures/captures/sonic/split/eigrp-withdrawal/after.json)

When shutdown followed selector removal, the restored link received 16 of 24 packets in one direction and 13 in the other.

### Source 1821

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-portable-2/sonic-ospf-ethernet-point.json)

sonic-ospf-ethernet-point. Router, Ethernet, backbone area, point-to-point type and cost 45. Storage only.

### Source 1822

**local-readback** · [SONiC VS 70edc086 CONFIG_DB](../../fixtures/captures/sonic/campaigns/sonic-ospf-portable-2/sonic-ospf-ethernet-cost.json)

sonic-ospf-ethernet-cost. Area 7, cost 90, no explicit network type. Storage only.

### Source 1823

**local-syntax** · [Docker VS master.1318746-cbd805516 static ospfd template](../../fixtures/captures/sonic/templates/ospf-portable-render.json)

Both Ethernet inputs rendered the expected router, area and cost. Only the first emitted point-to-point. No daemon, neighbor or route test.

### Source 1831

**local-rejection** · [SONiC VS master.1318746-cbd805516 high ACL priorities](../../fixtures/captures/sonic/acl-portable/trial.json)

Both tables were Active and CONFIG_DB returned all six rules, but all six were Inactive with priorities 65526, 65516 and 65446. No simulated entries appeared. The observed result does not establish a universal hardware limit.

### Source 1832

**local-control-plane** · [SONiC VS master.1318746-cbd805516 compact ACL priorities](../../fixtures/captures/sonic/acl-portable/trial.json)

The translated configuration used priorities 3, 2 and 1. All six rules became Active with six matching simulated entries and counters. Removal and reinstallation reproduced the result. No forwarding test.

### Source 1836

**local-mismatch** · [SONiC VS master.1318746-cbd805516 routed ACL traffic](../../fixtures/captures/sonic/acl-portable/traffic/trial.json)

All 240 packets arrived, including the 60 expected to be denied, with active rules and simulated entries. Removing and reinstalling the ACLs repeated the result. Physical enforcement remains unverified.

### Source 1844

**local-control-plane** · [SONiC VS master.1318746-cbd805516 ICMPv6 header bytes](../../fixtures/captures/sonic/acl-icmp/trial.json)

One L3V6 egress table and seven active rules on Ethernet0. The simulated entries retained next header, type and code with exact byte masks, including explicit code zero, after removal and installation. Packet delivery remains unverified.

### Source 1852

**local-readback** · [SONiC VS master.1318746-cbd805516 DNS options](../../fixtures/captures/sonic/campaigns/sonic-dns-order-5/manifest.json)

Five exact comparisons including nonalphabetical suffixes, singleton and two-item arrays and low and high option values. CONFIG_DB storage leaves actual query behavior open.

### Source 1857

**local-readback** · [SONiC VS master.1318746-cbd805516 spanning tree](../../fixtures/captures/sonic/campaigns/sonic-stp-5/manifest.json)

Five exact CONFIG_DB comparisons for MST and PVST. No STP service, traffic, recovery or restart check.

### Source 1876

**local-readback** · [SONiC VS master.1318746-cbd805516 PVST scope](../../fixtures/captures/sonic/campaigns/sonic-stp-vlan-10/manifest.json)

Ten CONFIG_DB cases returned every submitted field including VLAN cost, priority, timer and VLAN-specific aggregate settings. The isolated database does not enforce the parent references.

### Source 1877

**local-incomplete** · [SONiC VS master.1318746-cbd805516 STP startup](../../fixtures/captures/sonic/stp-service/observation.json)

All 18 input fields were returned. Four STP keys appeared in CONFIG_DB. No STP keys appeared in APPL_DB or STATE_DB and no STP process was observed. Orchagent and start.sh had exited in both snapshots. No BPDU or forwarding result.

### Source 1890

**local-readback** · [SONiC VS master.1318746-cbd805516 FRR 10.7.1 split horizon](../../fixtures/captures/sonic/rip/horizon/observations.json)

After manual daemon startup the independent FRR file matched two scoped reads at each of four stages. Both explicit positive defaults disappeared after restoration. No CONFIG_DB or normal startup inference.

### Source 1891

**local-control-plane** · [SONiC VS FRR 10.7.1 RIP return advertisements](../../fixtures/captures/sonic/rip/horizon/observations.json)

Across 26 updates containing both control networks, the learned partner route was absent with defaults, advertised with metric 16 under poison reverse and metric 2 with split horizon disabled. Two selected routes stayed installed and two denied routes stayed absent at both samples per stage. Both learned routes were removed after withdrawal.

### Source 1900

**local-readback** · [SONiC VS FRR 10.7.1 removing poison reverse](../../fixtures/captures/sonic/rip/horizon/remove/observations.json)

Both negative commands included the poisoned-reverse keyword. The IPv4 line disappeared while the IPv6 interface retained no ipv6 ripng split-horizon. Both reads agreed. The positive split horizon commands removed the residual IPv6 line.

### Source 1901

**local-control-plane** · [SONiC VS FRR 10.7.1 RIP family-specific removal](../../fixtures/captures/sonic/rip/horizon/remove/observations.json)

After negating both full poison commands on Ethernet0, the return updates omitted the IPv4 route and returned the IPv6 route at metric 2. Restoring simple split horizon suppressed both. The 25 complete updates included two independent control prefixes in each family.

### Source 1961

**local-syntax** · [SONiC VS master.1318746-cbd805516 split files trial 1](../../fixtures/captures/sonic/split/startup/trial-1.json)

All seven per-daemon files passed vtysh syntax checks after each restart. Each executable was present. The syntax check alone cannot confirm a running service.

### Source 1962

**local-readback** · [SONiC VS master.1318746-cbd805516 split files trial 1](../../fixtures/captures/sonic/split/startup/trial-1.json)

The switch database returned the test ports and addresses. Both readings after both restarts matched the corresponding BGP model, including the changed router ID and remote AS. No peer exchange was tested.

### Source 1963

**local-incomplete** · [SONiC VS master.1318746-cbd805516 split files trial 1](../../fixtures/captures/sonic/split/startup/trial-1.json)

All seven files persisted in split mode. Both RIP sections appeared in the running configuration, but none of the six non-BGP routing services responded. The packaged supervisor did not register them.

### Source 1964

**local-readback** · [SONiC VS master.1318746-cbd805516 split files trial 2](../../fixtures/captures/sonic/split/startup/trial-2.json)

Both BGP families reflected the intended peer AS. RIP and RIPng displayed the changed timer settings despite missing services. The first readback omitted the initial timers.

### Source 1965

**local-control-plane** · [SONiC VS master.1318746-cbd805516 split files trial 2](../../fixtures/captures/sonic/split/startup/trial-2.json)

The local BGP tables contained the selected IPv4 and IPv6 prefixes after both restarts. The configured peers had no remote endpoint in this trial. No session or remote advertisement was confirmed.

### Source 1966

**local-incomplete** · [SONiC VS master.1318746-cbd805516 split files trial 2](../../fixtures/captures/sonic/split/startup/trial-2.json)

Neither RIP service ran or had its expected UDP port bound. Both changed RIP sections matched the plan. OSPF, IS-IS and EIGRP processes were also absent.

### Source 1967

**local-readback** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 1](../../fixtures/captures/sonic/split/exchange/trial-1.json)

Both restarts preserved the two peers and four local networks. The second restart applied the four direction-specific lists with eight numbered entries.

### Source 1968

**local-control-plane** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 1](../../fixtures/captures/sonic/split/exchange/trial-1.json)

Both sessions established without exchanging prefixes before filtering. With policy each family imported and exported one of two prefixes. Withdrawals and restoration reached BGP, Linux and APPL_DB.

### Source 1969

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 1](../../fixtures/captures/sonic/split/exchange/trial-1.json)

Across both restarts all 64 connected controls arrived. All 16 probes using permitted advertised routes arrived. No excluded, withdrawn or pre-advertisement probe arrived. Static neighbors and one direction only.

### Source 1970

**local-readback** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 2](../../fixtures/captures/sonic/split/exchange/trial-2.json)

Both restarts preserved the two peers and four local networks. The second restart applied the four direction-specific lists with eight numbered entries.

### Source 1971

**local-control-plane** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 2](../../fixtures/captures/sonic/split/exchange/trial-2.json)

Both sessions established without exchanging prefixes before filtering. With policy each family imported and exported one of two prefixes. Withdrawals and restoration reached BGP, Linux and APPL_DB. The unfiltered sessions reported inbound and outbound policy warnings.

### Source 1972

**local-software-forwarding** · [SONiC VS master.1318746-cbd805516 split BGP exchange trial 2](../../fixtures/captures/sonic/split/exchange/trial-2.json)

Across both restarts all 64 connected controls arrived. All 16 probes using permitted advertised routes arrived. No excluded, withdrawn or pre-advertisement probe arrived. Static neighbors and one direction only.

### Source 1975

**local-rejection** · [SONiC VS master.1318746-cbd805516 packaged FRR command check](../../fixtures/captures/sonic/applicability/observations.json)

FRR reported unknown commands in two HSRP and two IOS XR route-policy examples. Only vtysh syntax was checked. CONFIG_DB and other packages remain open.

### Source 1976

**local-syntax** · [SONiC VS master.1318746-cbd805516 packaged FRR command check](../../fixtures/captures/sonic/applicability/observations.json)

The same packaged vtysh parser accepted an OSPF process with router ID and a route map setting local preference. No routing daemon was started.
