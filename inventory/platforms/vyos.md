# VyOS rolling

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/vyos.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Signed rolling ISO](https://vyos.io/vyos-rolling-release) in an isolated VM.

Of 212 feature families, **144** have primary examples, **142** have strict offline cases and **123** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| V | 101 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 41 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 4 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| N | 4 | The cited platform source expressly limits support. Check the exact vendor distribution and release. |
| ? | 15 | Unresolved applicability or lab path. Do not assume support. |
| - | 47 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [local-readback 615](#source-615) · [local-readback 625](#source-625) | [Path](../schema/search.md#match-vyos-hostname) | [Vector 3](../../fixtures/typed/vyos.json#L1047) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | [local-readback 208](#source-208) | [Path](../schema/search.md#match-vyos-domain-and-resolver) | [Vector 2](../../fixtures/typed/vyos.json#L1086) · [Strict 2](../../fixtures/research/vyos.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | [local-readback 1102](#source-1102) · [local-readback 1103](#source-1103) | [Path](../schema/search.md#match-vyos-banners) | [Strict 4](../../fixtures/research/vyos.json#L339) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | [local-readback 1102](#source-1102) · [local-readback 1103](#source-1103) | [Path](../schema/search.md#match-vyos-clock) | [Strict 2](../../fixtures/research/vyos.json#L325) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [documented 839](#source-839) · [local-readback 844](#source-844) · [local-incomplete 1451](#source-1451) · [local-incomplete 1452](#source-1452) · [local-readback 1456](#source-1456) · [local-readback 1786](#source-1786) · [local-rejection 1787](#source-1787) · [local-mismatch 1788](#source-1788) | [Path](../schema/search.md#match-vyos-ntp) | [Vector 3](../../fixtures/typed/vyos.json#L1171) · [Strict 36](../../fixtures/research/vyos.json#L164) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | ? | [platform-limit 823](#source-823) · [platform-limit 895](#source-895) | [Path](../schema/search.md#match-vyos-ptp-and-synce) | — | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | [local-readback 625](#source-625) · [local-readback 626](#source-626) · [local-control-plane 627](#source-627) | — | [Strict 1](../../fixtures/research/vyos.json#L955) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | P | — | [Path](../schema/search.md#match-vyos-console-and-vty) | [Vector 3](../../fixtures/typed/vyos.json#L4344) · [Strict 1](../../fixtures/research/vyos.json#L689) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | [local-readback 1233](#source-1233) | [Path](../schema/search.md#match-vyos-local-users-and-rbac) | [Strict 2](../../fixtures/research/vyos.json#L696) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | P | [local-readback 777](#source-777) · [local-readback 778](#source-778) | — | [Strict 3](../../fixtures/research/vyos.json#L1305) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | [local-readback 778](#source-778) | [Path](../schema/search.md#match-vyos-radius) | [Strict 6](../../fixtures/research/vyos.json#L1032) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | P | [local-readback 777](#source-777) | [Path](../schema/search.md#match-vyos-tacacs) | [Strict 5](../../fixtures/research/vyos.json#L1200) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | [local-readback 208](#source-208) · [local-readback 625](#source-625) · [local-readback 626](#source-626) | [Path](../schema/search.md#match-vyos-ssh) | [Vector 1](../../fixtures/typed/vyos.json#L1158) · [Strict 3](../../fixtures/research/vyos.json#L353) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | — | — | [Strict 1](../../fixtures/research/vyos.json#L1207) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | P | — | [Path](../schema/search.md#match-vyos-file-services) | [Strict 2](../../fixtures/research/vyos.json#L654) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | - | — | — | — | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | [local-readback 845](#source-845) | — | [Vector 1](../../fixtures/typed/vyos.json#L4625) · [Strict 5](../../fixtures/research/vyos.json#L1319) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | [local-incomplete 1225](#source-1225) · [local-readback 1227](#source-1227) | [Path](../schema/search.md#match-vyos-configuration-transactions) | [Strict 1](../../fixtures/research/vyos.json#L927) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | [local-readback 806](#source-806) | [Path](../schema/search.md#match-vyos-event-automation) | [Strict 2](../../fixtures/research/vyos.json#L710) · [Inspect 1](../../fixtures/research/vyos.json#L983) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | [local-incomplete 1802](#source-1802) · [documented 1803](#source-1803) | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | - | — | — | — | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | ? | [caveat 840](#source-840) | — | — | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | - | [caveat 842](#source-842) | — | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | ? | [caveat 841](#source-841) | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | [local-rejection 846](#source-846) · [local-readback 848](#source-848) | — | [Vector 2](../../fixtures/typed/vyos.json#L4596) · [Strict 3](../../fixtures/research/vyos.json#L703) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | P | [local-readback 806](#source-806) | — | [Strict 2](../../fixtures/research/vyos.json#L969) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | [local-readback 210](#source-210) | [Path](../schema/search.md#match-vyos-syslog) | [Strict 2](../../fixtures/research/vyos.json#L185) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | [local-incomplete 1225](#source-1225) · [local-readback 1230](#source-1230) | [Path](../schema/search.md#match-vyos-snmp) | [Vector 2](../../fixtures/typed/vyos.json#L1117) · [Strict 1](../../fixtures/research/vyos.json#L360) · [Inspect 1](../../fixtures/research/vyos.json#L171) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | V | [local-readback 1102](#source-1102) · [local-readback 1103](#source-1103) | [Path](../schema/search.md#match-vyos-netflow-and-ipfix) | [Strict 39](../../fixtures/research/vyos.json#L647) | Records, exporters, caches, sampling, templates and direction |
| sFlow | V | [local-readback 529](#source-529) | [Path](../schema/search.md#match-vyos-sflow) | [Strict 2](../../fixtures/research/vyos.json#L1151) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | [Path](../schema/search.md#match-vyos-span-and-erspan) | [Strict 2](../../fixtures/research/vyos.json#L1039) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | V | [local-incomplete 1225](#source-1225) · [local-syntax 1231](#source-1231) · [local-syntax 1236](#source-1236) · [local-operation 1364](#source-1364) · [local-operation 1772](#source-1772) | — | — | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | P | — | [Path](../schema/search.md#match-vyos-active-probes) | [Strict 1](../../fixtures/research/vyos.json#L976) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | [local-readback 806](#source-806) | — | [Strict 5](../../fixtures/research/vyos.json#L1109) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | ? | — | — | — | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [local-readback 1456](#source-1456) | [Path](../schema/search.md#match-vyos-ethernet-identity) | [Vector 3](../../fixtures/typed/vyos.json#L1281) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | [local-readback 921](#source-921) | [Path](../schema/search.md#match-vyos-administrative-state) | [Vector 1](../../fixtures/typed/vyos.json#L1338) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | V | [local-readback 921](#source-921) | [Path](../schema/search.md#match-vyos-frame-size) | [Vector 3](../../fixtures/typed/vyos.json#L1224) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | — | [Path](../schema/search.md#match-vyos-port-speed-and-duplex) | [Plan 2](../../fixtures/hardware/vyos.json#L3) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | [caveat 55](#source-55) | — | [Strict 1](../../fixtures/research/vyos.json#L1053) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | — | — | [Plan 1](../../fixtures/hardware/vyos.json#L21) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | P | [documented 826](#source-826) · [local-readback 828](#source-828) · [local-readback 833](#source-833) · [local-mismatch 834](#source-834) | [Path](../schema/search.md#match-vyos-nic-offload) | [Strict 8](../../fixtures/research/vyos.json#L2404) · [Plan 2](../../fixtures/hardware/vyos.json#L30) | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | H | [caveat 827](#source-827) | — | [Strict 12](../../fixtures/research/vyos.json#L2460) · [Plan 1](../../fixtures/hardware/vyos.json#L48) | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | ? | — | — | — | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | - | — | — | — | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | - | — | — | — | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | [local-readback 516](#source-516) | — | [Strict 1](../../fixtures/research/vyos.json#L724) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [local-readback 314](#source-314) · [local-readback 379](#source-379) · [local-readback 761](#source-761) · [local-readback 1456](#source-1456) | [Path](../schema/search.md#match-vyos-loopback) | [Strict 1](../../fixtures/research/vyos.json#L661) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | V | [documented 444](#source-444) · [documented 445](#source-445) · [local-readback 484](#source-484) · [local-readback 604](#source-604) · [local-readback 668](#source-668) · [local-software-forwarding 669](#source-669) · [local-readback 774](#source-774) · [local-control-plane 775](#source-775) | [Path](../schema/search.md#match-vyos-ethernet-wan) | [Strict 2](../../fixtures/research/vyos.json#L1410) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | V | [local-readback 615](#source-615) · [local-readback 625](#source-625) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-software-forwarding 1585](#source-1585) | — | [Strict 1](../../fixtures/research/vyos.json#L731) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 97](#source-97) · [local-readback 210](#source-210) · [local-readback 484](#source-484) · [local-readback 604](#source-604) · [local-control-plane 605](#source-605) · [local-incomplete 1451](#source-1451) · [local-incomplete 1452](#source-1452) · [local-readback 1456](#source-1456) | [Path](../schema/search.md#match-vyos-802-1q-subinterfaces) | [Vector 3](../../fixtures/typed/vyos.json#L937) · [Strict 1](../../fixtures/research/vyos.json#L10) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | V | [local-readback 668](#source-668) · [local-software-forwarding 669](#source-669) | [Path](../schema/search.md#match-vyos-qinq-and-evc) | [Strict 9](../../fixtures/research/vyos.json#L738) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | [local-readback 501](#source-501) · [local-incomplete 505](#source-505) · [local-readback 506](#source-506) · [local-software-forwarding 507](#source-507) · [local-readback 970](#source-970) · [local-incomplete 971](#source-971) · [local-readback 972](#source-972) · [local-control-plane 973](#source-973) · [local-software-forwarding 974](#source-974) · [local-incomplete 975](#source-975) · [local-readback 978](#source-978) · [local-control-plane 979](#source-979) · [local-software-forwarding 980](#source-980) · [local-incomplete 981](#source-981) · [local-readback 982](#source-982) · [local-control-plane 983](#source-983) · [local-software-forwarding 984](#source-984) | [Path](../schema/search.md#match-vyos-port-aggregation) | [Strict 5](../../fixtures/research/vyos.json#L745) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | [local-readback 903](#source-903) · [local-readback 970](#source-970) · [local-incomplete 971](#source-971) · [local-readback 972](#source-972) · [local-control-plane 973](#source-973) · [local-software-forwarding 974](#source-974) · [local-incomplete 975](#source-975) · [local-readback 978](#source-978) · [local-control-plane 979](#source-979) · [local-software-forwarding 980](#source-980) · [local-incomplete 981](#source-981) · [local-readback 982](#source-982) · [local-control-plane 983](#source-983) · [local-software-forwarding 984](#source-984) | [Path](../schema/search.md#match-vyos-lacp) | [Strict 8](../../fixtures/research/vyos.json#L17) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | [local-readback 921](#source-921) | — | [Strict 1](../../fixtures/research/vyos.json#L990) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | [local-readback 921](#source-921) | — | [Strict 2](../../fixtures/research/vyos.json#L1004) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [local-readback 921](#source-921) | — | [Vector 3](../../fixtures/typed/vyos.json#L2969) · [Strict 2](../../fixtures/research/vyos.json#L752) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | V | [local-readback 921](#source-921) | [Path](../schema/search.md#match-vyos-svi-and-irb) | [Vector 6](../../fixtures/typed/vyos.json#L2795) · [Strict 1](../../fixtures/research/vyos.json#L773) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | - | — | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | [caveat 430](#source-430) · [local-readback 446](#source-446) · [documented 1651](#source-1651) · [local-readback 1653](#source-1653) · [local-software-forwarding 1654](#source-1654) · [documented 1675](#source-1675) · [local-mismatch 1676](#source-1676) · [local-software-forwarding 1677](#source-1677) | — | [Strict 9](../../fixtures/research/vyos.json#L1396) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | V | [local-readback 529](#source-529) · [local-readback 582](#source-582) · [local-readback 620](#source-620) · [local-incomplete 1084](#source-1084) · [local-readback 1085](#source-1085) · [local-readback 1091](#source-1091) · [local-software-forwarding 1092](#source-1092) · [local-readback 1653](#source-1653) · [local-software-forwarding 1654](#source-1654) | — | [Vector 7](../../fixtures/typed/vyos.json#L2741) · [Strict 8](../../fixtures/research/vyos.json#L24) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | V | [local-readback 921](#source-921) | [Path](../schema/search.md#match-vyos-stp) | [Vector 12](../../fixtures/typed/vyos.json#L2423) · [Strict 2](../../fixtures/research/vyos.json#L1018) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | P | — | [Path](../schema/search.md#match-vyos-stp-edge-protection) | [Vector 2](../../fixtures/typed/vyos.json#L2687) · [Strict 1](../../fixtures/research/vyos.json#L759) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | ? | [caveat 1080](#source-1080) | — | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | P | [caveat 429](#source-429) · [local-readback 446](#source-446) · [local-incomplete 1740](#source-1740) · [local-control-plane 1741](#source-1741) · [local-mismatch 1742](#source-1742) | [Path](../schema/search.md#match-vyos-cdp) | [Strict 2](../../fixtures/research/vyos.json#L1382) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | [local-readback 210](#source-210) · [local-readback 446](#source-446) · [local-control-plane 1741](#source-1741) · [local-readback 1743](#source-1743) | [Path](../schema/search.md#match-vyos-lldp) | [Vector 1](../../fixtures/typed/vyos.json#L1143) · [Strict 26](../../fixtures/research/vyos.json#L178) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | ? | [caveat 900](#source-900) | — | — | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | - | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | - | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | ? | [caveat 1079](#source-1079) · [caveat 1080](#source-1080) | — | — | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | [documented 829](#source-829) | — | [Strict 8](../../fixtures/research/vyos.json#L1060) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | ? | [caveat 1080](#source-1080) | — | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | [caveat 1080](#source-1080) | — | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Strict 1](../../fixtures/research/vyos.json#L1214) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | P | [documented 580](#source-580) · [local-readback 625](#source-625) · [local-readback 626](#source-626) | — | [Strict 1](../../fixtures/research/vyos.json#L941) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | P | [documented 581](#source-581) · [local-readback 625](#source-625) · [local-readback 626](#source-626) | — | [Strict 1](../../fixtures/research/vyos.json#L948) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [local-readback 375](#source-375) · [local-readback 379](#source-379) · [local-readback 385](#source-385) · [local-readback 484](#source-484) · [local-readback 501](#source-501) · [local-readback 506](#source-506) · [local-readback 534](#source-534) · [local-readback 604](#source-604) · [local-readback 615](#source-615) · [local-readback 625](#source-625) · [local-readback 644](#source-644) · [local-readback 668](#source-668) · [local-software-forwarding 669](#source-669) · [local-readback 928](#source-928) · [local-readback 931](#source-931) · [local-readback 938](#source-938) · [local-readback 970](#source-970) · [local-readback 972](#source-972) · [local-readback 978](#source-978) · [local-readback 982](#source-982) · [local-incomplete 1451](#source-1451) · [local-incomplete 1452](#source-1452) · [local-readback 1456](#source-1456) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-software-forwarding 1585](#source-1585) · [local-readback 1979](#source-1979) · [local-readback 1981](#source-1981) | — | [Vector 3](../../fixtures/typed/vyos.json#L1357) · [Strict 3](../../fixtures/research/vyos.json#L3) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [local-readback 22](#source-22) · [local-readback 208](#source-208) · [local-readback 314](#source-314) · [local-readback 379](#source-379) · [local-readback 484](#source-484) · [local-readback 534](#source-534) · [local-readback 625](#source-625) · [local-readback 644](#source-644) · [local-readback 668](#source-668) · [local-software-forwarding 669](#source-669) · [local-readback 761](#source-761) · [local-readback 931](#source-931) · [local-incomplete 1451](#source-1451) · [local-incomplete 1452](#source-1452) · [local-readback 1456](#source-1456) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-software-forwarding 1585](#source-1585) | — | [Vector 2](../../fixtures/typed/vyos.json#L1420) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | [local-readback 625](#source-625) · [local-readback 626](#source-626) · [documented 1675](#source-1675) · [local-mismatch 1676](#source-1676) · [local-software-forwarding 1677](#source-1677) | [Path](../schema/search.md#match-vyos-neighbor-discovery) | [Strict 12](../../fixtures/research/vyos.json#L920) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | V | [documented 1042](#source-1042) · [local-incomplete 1045](#source-1045) · [local-readback 1046](#source-1046) · [local-control-plane 1047](#source-1047) | [Path](../schema/search.md#match-vyos-pref64-router-advertisements) | [Strict 5](../../fixtures/research/vyos.json#L3167) | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [documented 220](#source-220) · [local-readback 625](#source-625) · [local-readback 1327](#source-1327) | [Path](../schema/search.md#match-vyos-vrf-and-route-leaking) | [Vector 2](../../fixtures/typed/vyos.json#L1462) · [Strict 1](../../fixtures/research/vyos.json#L31) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | V | [local-readback 574](#source-574) · [local-readback 582](#source-582) · [local-control-plane 583](#source-583) | [Path](../schema/search.md#match-vyos-dhcp-server) | [Vector 1](../../fixtures/typed/vyos.json#L2063) · [Strict 6](../../fixtures/research/vyos.json#L80) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | [local-readback 928](#source-928) · [local-readback 931](#source-931) · [local-incomplete 937](#source-937) · [local-readback 938](#source-938) · [local-control-plane 939](#source-939) · [local-readback 940](#source-940) · [local-control-plane 941](#source-941) | [Path](../schema/search.md#match-vyos-dhcp-relay) | [Vector 1](../../fixtures/typed/vyos.json#L1853) · [Strict 11](../../fixtures/research/vyos.json#L143) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | [local-readback 931](#source-931) | [Path](../schema/search.md#match-vyos-dhcpv6) | [Strict 13](../../fixtures/research/vyos.json#L150) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | V | [local-readback 615](#source-615) · [local-readback 620](#source-620) · [local-control-plane 621](#source-621) | [Path](../schema/search.md#match-vyos-dns-proxy-and-forwarding) | [Strict 2](../../fixtures/research/vyos.json#L157) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | - | — | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | [local-readback 210](#source-210) · [local-incomplete 724](#source-724) · [local-commit 725](#source-725) · [local-readback 726](#source-726) · [local-control-plane 727](#source-727) · [local-software-forwarding 728](#source-728) | [Path](../schema/search.md#match-vyos-fhrp-vrrp) | [Vector 2](../../fixtures/typed/vyos.json#L1003) · [Strict 5](../../fixtures/research/vyos.json#L122) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | - | — | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | P | — | [Path](../schema/search.md#match-vyos-anycast-gateway) | [Strict 1](../../fixtures/research/vyos.json#L1165) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | V | [local-readback 375](#source-375) · [local-software-forwarding 376](#source-376) · [local-readback 1979](#source-1979) · [local-software-forwarding 1980](#source-1980) · [local-readback 1981](#source-1981) · [local-software-forwarding 1982](#source-1982) | [Path](../schema/search.md#match-vyos-nat44) | [Strict 7](../../fixtures/research/vyos.json#L73) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | V | [local-readback 628](#source-628) | [Path](../schema/search.md#match-vyos-nat64-and-nptv6) | [Strict 1](../../fixtures/research/vyos.json#L787) | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | P | [local-readback 629](#source-629) | [Path](../schema/search.md#match-vyos-carrier-grade-nat) | [Strict 1](../../fixtures/research/vyos.json#L934) | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | [local-readback 516](#source-516) · [local-readback 1076](#source-1076) · [local-software-forwarding 1077](#source-1077) · [caveat 1078](#source-1078) · [local-readback 1089](#source-1089) · [local-software-forwarding 1090](#source-1090) · [documented 1675](#source-1675) | — | [Vector 27](../../fixtures/typed/vyos.json#L5875) · [Strict 31](../../fixtures/research/vyos.json#L780) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [local-readback 630](#source-630) | — | [Strict 1](../../fixtures/research/vyos.json#L801) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [local-readback 22](#source-22) · [documented 66](#source-66) · [local-readback 208](#source-208) · [local-readback 625](#source-625) · [local-readback 626](#source-626) · [local-control-plane 627](#source-627) · [local-readback 1255](#source-1255) · [local-readback 1264](#source-1264) · [local-readback 1324](#source-1324) · [local-control-plane 1325](#source-1325) · [local-software-forwarding 1326](#source-1326) · [local-readback 1327](#source-1327) · [local-incomplete 1451](#source-1451) · [local-incomplete 1452](#source-1452) · [local-readback 1456](#source-1456) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-readback 1981](#source-1981) · [local-software-forwarding 1982](#source-1982) | [Path](../schema/search.md#match-vyos-static-routes) | [Vector 8](../../fixtures/typed/vyos.json#L1500) · [Strict 39](../../fixtures/research/vyos.json#L38) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | V | [local-readback 534](#source-534) | [Path](../schema/search.md#match-vyos-policy-based-routing) | [Vector 6](../../fixtures/typed/vyos.json#L2261) · [Strict 6](../../fixtures/research/vyos.json#L1452) · [Inspect 1](../../fixtures/research/vyos.json#L192) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | [local-readback 1758](#source-1758) | [Path](../schema/search.md#match-vyos-ecmp-and-hashing) | [Strict 5](../../fixtures/research/vyos.json#L808) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | [local-rejection 377](#source-377) · [local-readback 379](#source-379) · [local-readback 1324](#source-1324) · [local-control-plane 1325](#source-1325) · [local-software-forwarding 1326](#source-1326) · [local-readback 1327](#source-1327) | [Path](../schema/search.md#match-vyos-bfd) | [Strict 3](../../fixtures/research/vyos.json#L115) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | [local-readback 415](#source-415) · [local-readback 484](#source-484) · [local-incomplete 594](#source-594) · [local-readback 597](#source-597) · [local-control-plane 598](#source-598) · [local-readback 604](#source-604) · [local-control-plane 605](#source-605) · [local-readback 774](#source-774) · [local-control-plane 775](#source-775) · [local-incomplete 1254](#source-1254) · [local-readback 1255](#source-1255) · [local-mismatch 1256](#source-1256) · [local-readback 1264](#source-1264) · [local-control-plane 1265](#source-1265) · [local-readback 1897](#source-1897) · [local-control-plane 1898](#source-1898) · [documented 1899](#source-1899) | [Path](../schema/search.md#match-vyos-rip-and-ripng) | [Vector 2](../../fixtures/typed/vyos.json#L4302) · [Strict 11](../../fixtures/research/vyos.json#L479) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | - | — | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | V | [local-readback 208](#source-208) · [local-readback 615](#source-615) · [local-readback 1758](#source-1758) · [local-mismatch 1759](#source-1759) | [Path](../schema/search.md#match-vyos-ospfv2) | [Vector 6](../../fixtures/typed/vyos.json#L439) · [Strict 2](../../fixtures/research/vyos.json#L45) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | [local-readback 314](#source-314) · [local-readback 761](#source-761) | [Path](../schema/search.md#match-vyos-ospfv3) | [Vector 5](../../fixtures/typed/vyos.json#L331) · [Strict 10](../../fixtures/research/vyos.json#L101) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | [local-readback 615](#source-615) | [Path](../schema/search.md#match-vyos-ospf-areas) | [Strict 1](../../fixtures/research/vyos.json#L486) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | [local-readback 615](#source-615) | [Path](../schema/search.md#match-vyos-ospf-convergence) | [Strict 3](../../fixtures/research/vyos.json#L815) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [local-readback 379](#source-379) · [local-readback 711](#source-711) | [Path](../schema/search.md#match-vyos-is-is) | [Strict 1](../../fixtures/research/vyos.json#L108) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | — | [Path](../schema/search.md#match-vyos-igp-fast-reroute) | [Strict 3](../../fixtures/research/vyos.json#L1907) · [Inspect 1](../../fixtures/research/vyos.json#L836) | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | [local-readback 924](#source-924) · [local-readback 926](#source-926) · [local-incomplete 1254](#source-1254) · [local-readback 1255](#source-1255) · [local-readback 1264](#source-1264) · [local-control-plane 1265](#source-1265) | [Path](../schema/search.md#match-vyos-redistribution) | [Vector 2](../../fixtures/typed/vyos.json#L1995) · [Strict 14](../../fixtures/research/vyos.json#L829) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [local-readback 208](#source-208) · [local-readback 309](#source-309) · [local-readback 646](#source-646) · [local-readback 774](#source-774) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) · [local-software-forwarding 1585](#source-1585) | [Path](../schema/search.md#match-vyos-prefix-sets) | [Vector 7](../../fixtures/typed/vyos.json#L770) · [Strict 4](../../fixtures/research/vyos.json#L213) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | [local-readback 309](#source-309) · [local-commit 1074](#source-1074) · [local-readback 1075](#source-1075) | [Path](../schema/search.md#match-vyos-community-sets) | [Strict 1](../../fixtures/research/vyos.json#L843) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | V | [documented 1053](#source-1053) · [local-rejection 1073](#source-1073) · [local-commit 1074](#source-1074) · [local-readback 1075](#source-1075) | [Path](../schema/search.md#match-vyos-bgp-large-communities) | [Vector 5](../../fixtures/typed/vyos.json#L5552) · [Strict 3](../../fixtures/research/vyos.json#L3202) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | [local-readback 309](#source-309) | [Path](../schema/search.md#match-vyos-as-path-lists) | [Strict 1](../../fixtures/research/vyos.json#L850) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [local-readback 208](#source-208) · [local-readback 309](#source-309) · [local-readback 646](#source-646) · [documented 995](#source-995) · [local-readback 1004](#source-1004) · [local-commit 1074](#source-1074) · [local-readback 1075](#source-1075) · [local-readback 1255](#source-1255) · [local-readback 1264](#source-1264) · [local-control-plane 1265](#source-1265) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) · [local-software-forwarding 1585](#source-1585) | [Path](../schema/search.md#match-vyos-route-maps) | [Vector 9](../../fixtures/typed/vyos.json#L556) · [Strict 14](../../fixtures/research/vyos.json#L59) · [Inspect 1](../../fixtures/research/vyos.json#L262) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | [local-readback 208](#source-208) · [local-readback 369](#source-369) · [local-commit 1564](#source-1564) · [local-readback 1565](#source-1565) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) | [Path](../schema/search.md#match-vyos-instance-and-as) | [Strict 1](../../fixtures/research/vyos.json#L381) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [local-readback 208](#source-208) · [local-readback 369](#source-369) · [local-readback 646](#source-646) · [local-commit 1564](#source-1564) · [local-readback 1565](#source-1565) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-incomplete 1581](#source-1581) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) · [local-software-forwarding 1585](#source-1585) | [Path](../schema/search.md#match-vyos-neighbors) | [Vector 3](../../fixtures/typed/vyos.json#L1628) · [Strict 1](../../fixtures/research/vyos.json#L52) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | [caveat 925](#source-925) · [local-readback 926](#source-926) | [Path](../schema/search.md#match-vyos-templates) | [Strict 2](../../fixtures/research/vyos.json#L388) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [local-readback 208](#source-208) · [local-readback 369](#source-369) · [local-readback 646](#source-646) · [local-commit 1564](#source-1564) · [local-readback 1565](#source-1565) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-incomplete 1581](#source-1581) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) · [local-software-forwarding 1585](#source-1585) | [Path](../schema/search.md#match-vyos-address-families) | [Strict 1](../../fixtures/research/vyos.json#L395) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | [local-readback 646](#source-646) | — | [Vector 3](../../fixtures/typed/vyos.json#L1726) · [Strict 2](../../fixtures/research/vyos.json#L402) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | [local-readback 369](#source-369) · [local-readback 646](#source-646) · [local-commit 1564](#source-1564) · [local-readback 1565](#source-1565) | [Path](../schema/search.md#match-vyos-timers-and-restart) | [Vector 3](../../fixtures/typed/vyos.json#L1700) · [Strict 3](../../fixtures/research/vyos.json#L409) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [local-readback 646](#source-646) · [local-commit 1579](#source-1579) · [local-readback 1580](#source-1580) · [local-incomplete 1581](#source-1581) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) · [local-software-forwarding 1585](#source-1585) · [documented 1623](#source-1623) · [local-incomplete 1624](#source-1624) · [local-readback 1625](#source-1625) · [local-control-plane 1626](#source-1626) · [local-readback 1627](#source-1627) · [local-control-plane 1628](#source-1628) | — | [Vector 2](../../fixtures/typed/vyos.json#L6543) · [Strict 7](../../fixtures/research/vyos.json#L416) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | [local-readback 369](#source-369) · [local-readback 1022](#source-1022) · [local-readback 1617](#source-1617) · [local-incomplete 1618](#source-1618) · [local-readback 1619](#source-1619) · [local-control-plane 1620](#source-1620) · [local-incomplete 1624](#source-1624) · [local-readback 1625](#source-1625) · [local-readback 1627](#source-1627) | [Path](../schema/search.md#match-vyos-prefix-limits) | [Strict 9](../../fixtures/research/vyos.json#L423) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | [local-readback 208](#source-208) · [local-readback 369](#source-369) · [local-commit 1582](#source-1582) · [local-readback 1583](#source-1583) · [local-control-plane 1584](#source-1584) | — | [Vector 2](../../fixtures/typed/vyos.json#L1807) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | [local-readback 924](#source-924) · [local-readback 926](#source-926) | [Path](../schema/search.md#match-vyos-path-selection) | [Strict 2](../../fixtures/research/vyos.json#L430) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | [local-readback 369](#source-369) | [Path](../schema/search.md#match-vyos-route-reflection) | [Strict 8](../../fixtures/research/vyos.json#L437) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | V | [local-readback 574](#source-574) · [local-readback 582](#source-582) | [Path](../schema/search.md#match-vyos-rpki) | [Vector 1](../../fixtures/typed/vyos.json#L2043) · [Strict 3](../../fixtures/research/vyos.json#L444) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | [local-readback 1102](#source-1102) | [Path](../schema/search.md#match-vyos-bgp-monitoring) | [Strict 7](../../fixtures/research/vyos.json#L451) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | [documented 219](#source-219) · [local-commit 738](#source-738) · [local-readback 739](#source-739) | — | [Strict 2](../../fixtures/research/vyos.json#L1067) | Match components, address families, validation, actions and TCAM distribution |
| Link state | P | [documented 219](#source-219) | — | [Strict 5](../../fixtures/research/vyos.json#L1074) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | [local-rejection 414](#source-414) · [local-readback 415](#source-415) | [Path](../schema/search.md#match-vyos-igmp-and-mld) | [Vector 3](../../fixtures/typed/vyos.json#L4473) · [Strict 6](../../fixtures/research/vyos.json#L500) · [Inspect 1](../../fixtures/research/vyos.json#L528) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | — | [Path](../schema/search.md#match-vyos-snooping) | [Strict 1](../../fixtures/research/vyos.json#L682) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | [local-readback 415](#source-415) · [local-readback 446](#source-446) | [Path](../schema/search.md#match-vyos-pim) | [Vector 3](../../fixtures/typed/vyos.json#L4395) · [Strict 8](../../fixtures/research/vyos.json#L493) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | ? | [caveat 556](#source-556) | — | — | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | N | [platform-limit 218](#source-218) | — | — | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | V | [local-readback 517](#source-517) | [Path](../schema/search.md#match-vyos-mpls-forwarding) | [Strict 1](../../fixtures/research/vyos.json#L535) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | [local-readback 517](#source-517) | [Path](../schema/search.md#match-vyos-ldp) | [Strict 2](../../fixtures/research/vyos.json#L542) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | N | [platform-limit 218](#source-218) | — | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | N | [platform-limit 218](#source-218) | — | — | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | N | [platform-limit 894](#source-894) | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | P | [documented 219](#source-219) · [documented 220](#source-220) | — | [Vector 4](../../fixtures/typed/vyos.json#L2109) · [Strict 1](../../fixtures/research/vyos.json#L465) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | V | [local-readback 711](#source-711) | — | [Strict 6](../../fixtures/research/vyos.json#L1816) · [Inspect 1](../../fixtures/research/vyos.json#L556) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | V | [local-incomplete 1225](#source-1225) · [local-readback 1229](#source-1229) | [Path](../schema/search.md#match-vyos-srv6) | [Strict 3](../../fixtures/research/vyos.json#L570) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | P | — | — | [Strict 6](../../fixtures/research/vyos.json#L1851) · [Inspect 1](../../fixtures/research/vyos.json#L563) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | ? | — | — | — | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | [local-readback 385](#source-385) · [local-software-forwarding 386](#source-386) | [Path](../schema/search.md#match-vyos-gre-and-ip-tunnels) | [Strict 1](../../fixtures/research/vyos.json#L864) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | P | [local-commit 738](#source-738) · [local-readback 739](#source-739) | [Path](../schema/search.md#match-vyos-dmvpn-and-nhrp) | [Strict 5](../../fixtures/research/vyos.json#L1081) | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | V | [local-readback 552](#source-552) · [local-readback 563](#source-563) · [local-software-forwarding 564](#source-564) | [Path](../schema/search.md#match-vyos-vxlan) | [Vector 2](../../fixtures/typed/vyos.json#L1883) · [Strict 4](../../fixtures/research/vyos.json#L129) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | V | [documented 219](#source-219) · [local-readback 552](#source-552) | [Path](../schema/search.md#match-vyos-evpn) | [Vector 2](../../fixtures/typed/vyos.json#L1907) · [Strict 4](../../fixtures/research/vyos.json#L472) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | P | [documented 899](#source-899) · [caveat 901](#source-901) · [local-readback 903](#source-903) | — | [Vector 6](../../fixtures/typed/vyos.json#L5371) · [Strict 2](../../fixtures/research/vyos.json#L1172) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | - | — | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | V | [local-commit 735](#source-735) · [local-readback 736](#source-736) · [local-software-forwarding 737](#source-737) | [Path](../schema/search.md#match-vyos-geneve-and-gretap) | [Strict 17](../../fixtures/research/vyos.json#L857) | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | [local-readback 210](#source-210) | — | [Strict 2](../../fixtures/research/vyos.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [local-readback 210](#source-210) · [local-readback 1833](#source-1833) | — | [Vector 2](../../fixtures/typed/vyos.json#L3) · [Strict 3](../../fixtures/research/vyos.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [local-rejection 209](#source-209) · [local-readback 210](#source-210) · [local-readback 1833](#source-1833) · [local-readback 1845](#source-1845) | [Path](../schema/search.md#match-vyos-ipv6-acls) | [Vector 2](../../fixtures/typed/vyos.json#L79) · [Strict 2](../../fixtures/research/vyos.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | [local-readback 529](#source-529) · [local-readback 1091](#source-1091) · [local-software-forwarding 1092](#source-1092) | — | [Vector 8](../../fixtures/typed/vyos.json#L3058) · [Strict 1](../../fixtures/research/vyos.json#L871) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | V | [local-incomplete 1225](#source-1225) · [local-mismatch 1226](#source-1226) · [local-readback 1228](#source-1228) | — | [Strict 2](../../fixtures/research/vyos.json#L1095) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | — | [Strict 1](../../fixtures/research/vyos.json#L878) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | V | [local-readback 630](#source-630) · [local-readback 644](#source-644) · [local-software-forwarding 645](#source-645) · [local-readback 1091](#source-1091) · [local-software-forwarding 1092](#source-1092) | [Path](../schema/search.md#match-vyos-firewall) | [Vector 30](../../fixtures/typed/vyos.json#L3282) · [Strict 9](../../fixtures/research/vyos.json#L66) | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | P | [local-readback 887](#source-887) | — | [Vector 2](../../fixtures/typed/vyos.json#L4798) · [Strict 1](../../fixtures/research/vyos.json#L885) | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | V | [local-incomplete 348](#source-348) · [local-incomplete 349](#source-349) · [local-incomplete 350](#source-350) · [local-incomplete 351](#source-351) · [local-incomplete 354](#source-354) · [local-incomplete 364](#source-364) · [local-incomplete 365](#source-365) · [local-incomplete 366](#source-366) · [local-commit 367](#source-367) · [local-commit 608](#source-608) · [local-readback 1357](#source-1357) | [Path](../schema/search.md#match-vyos-macsec-policy) | [Vector 11](../../fixtures/typed/vyos.json#L155) · [Strict 3](../../fixtures/research/vyos.json#L87) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | P | [local-incomplete 348](#source-348) · [local-incomplete 349](#source-349) · [local-incomplete 350](#source-350) · [local-incomplete 351](#source-351) · [local-incomplete 354](#source-354) · [local-incomplete 364](#source-364) · [local-incomplete 365](#source-365) · [local-incomplete 366](#source-366) · [local-software-forwarding 368](#source-368) · [local-incomplete 606](#source-606) · [local-software-forwarding 609](#source-609) | — | [Strict 1](../../fixtures/research/vyos.json#L1193) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | V | [local-readback 633](#source-633) | [Path](../schema/search.md#match-vyos-ipsec-and-ike) | [Strict 3](../../fixtures/research/vyos.json#L584) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | V | [local-readback 1361](#source-1361) | [Path](../schema/search.md#match-vyos-remote-access) | [Vector 6](../../fixtures/typed/vyos.json#L4995) · [Strict 2](../../fixtures/research/vyos.json#L962) | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | V | [documented 837](#source-837) · [local-rejection 1235](#source-1235) · [local-readback 1358](#source-1358) | [Path](../schema/search.md#match-vyos-wireguard) | [Vector 2](../../fixtures/typed/vyos.json#L4849) · [Strict 12](../../fixtures/research/vyos.json#L136) | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | V | [documented 838](#source-838) · [local-rejection 1234](#source-1234) · [local-readback 1359](#source-1359) · [local-mismatch 1360](#source-1360) · [local-rejection 1362](#source-1362) · [local-readback 1363](#source-1363) | [Path](../schema/search.md#match-vyos-openvpn-and-sstp) | [Vector 3](../../fixtures/typed/vyos.json#L4902) · [Strict 8](../../fixtures/research/vyos.json#L598) | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | - | — | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | P | [documented 882](#source-882) · [local-incomplete 888](#source-888) · [local-readback 890](#source-890) | [Path](../schema/search.md#match-vyos-bng-and-service-policies) | [Vector 4](../../fixtures/typed/vyos.json#L4640) · [Strict 1](../../fixtures/research/vyos.json#L2775) | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | V | [local-mismatch 670](#source-670) · [local-mismatch 672](#source-672) · [local-readback 673](#source-673) · [local-readback 1107](#source-1107) | — | [Strict 3](../../fixtures/research/vyos.json#L1753) · [Inspect 1](../../fixtures/research/vyos.json#L899) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | V | [local-readback 630](#source-630) · [local-readback 644](#source-644) · [local-software-forwarding 645](#source-645) | — | [Strict 7](../../fixtures/research/vyos.json#L906) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | V | [local-mismatch 670](#source-670) · [local-mismatch 672](#source-672) · [local-readback 673](#source-673) | — | [Strict 3](../../fixtures/research/vyos.json#L913) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | V | [local-mismatch 670](#source-670) · [local-readback 671](#source-671) · [local-readback 673](#source-673) · [local-readback 1107](#source-1107) | [Path](../schema/search.md#match-vyos-shaping-and-scheduling) | [Vector 3](../../fixtures/typed/vyos.json#L5279) · [Strict 7](../../fixtures/research/vyos.json#L1760) · [Inspect 2](../../fixtures/research/vyos.json#L633) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | P | [local-readback 717](#source-717) · [local-readback 718](#source-718) | [Path](../schema/search.md#match-vyos-buffers-and-wred) | [Strict 5](../../fixtures/research/vyos.json#L1963) · [Plan 1](../../fixtures/hardware/vyos.json#L12) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | ? | — | — | — | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | - | — | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| VyOS configuration tree | V | [local-readback 1232](#source-1232) | — | [Strict 1](../../fixtures/research/vyos.json#L1179) | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | P | [caveat 1079](#source-1079) | [Path](../schema/search.md#match-vyos-vyos-vpp) | [Vector 4](../../fixtures/typed/vyos.json#L5827) · [Strict 5](../../fixtures/research/vyos.json#L2320) · [Plan 1](../../fixtures/hardware/vyos.json#L57) | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |
| SONiC counter polling | - | — | — | — | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | P | [caveat 815](#source-815) · [local-readback 817](#source-817) | — | [Strict 5](../../fixtures/research/vyos.json#L1186) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | [local-readback 501](#source-501) · [local-incomplete 505](#source-505) · [local-readback 506](#source-506) · [local-software-forwarding 507](#source-507) · [local-incomplete 975](#source-975) · [local-incomplete 981](#source-981) · [local-software-forwarding 984](#source-984) | — | [Strict 3](../../fixtures/research/vyos.json#L1431) · [Plan 1](../../fixtures/hardware/vyos.json#L66) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | [local-rejection 847](#source-847) · [local-rejection 849](#source-849) · [local-readback 850](#source-850) | — | [Vector 3](../../fixtures/typed/vyos.json#L4545) · [Strict 4](../../fixtures/research/vyos.json#L1221) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | ? | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 22

**local-readback** · [2026.12.24-0014-rolling](../../fixtures/captures/vyos/provenance.json)

Same-session allowlisted readback after commit. Description, dual-stack addresses, IPv6 loopback, static next hops and one NTP server.

### Source 55

**caveat** · [Ethernet transceiver inspection](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Read-only inspection on a physical port with module EEPROM and driver support. Use show interfaces ethernet eth5 transceiver and check media, link and peer. No generic optics configuration is assumed.

### Source 66

**documented** · [VyOS rolling static routes](https://docs.vyos.io/en/rolling/configuration/protocols/static.html)

Reject and blackhole have different ICMP behavior. Preserve the explicit action and address family.

### Source 97

**documented** · [VyOS rolling Ethernet](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

The Ethernet vif argument supplies the tag. Verify parent link and MTU separately.

### Source 208

**local-readback** · [2026.12.24-0014-rolling routing](../../fixtures/captures/vyos/routing/running-readback.set)

All 32 selected statements were present after commit. Policy references, protocol neighbors and network statements are configuration only.

### Source 209

**local-rejection** · [2026.12.24-0014-rolling first services pass](../../fixtures/captures/vyos/services-rejected/provenance.json)

The router-solicitation value was rejected for ICMPv6. The resulting unattached accept rule lacked its intended type condition. See the observed running configuration alongside the candidate.

### Source 210

**local-readback** · [2026.12.24-0014-rolling second services pass](../../fixtures/captures/vyos/services/running-readback.set)

36 statements read back after a fresh boot and the routing commit. The named firewall rule retained nd-router-solicit. Sets were not attached and no operational peer or filtering was tested.

### Source 218

**platform-limit** · [Rolling MPLS guide](https://docs.vyos.io/en/rolling/configuration/protocols/mpls.html)

The MPLS guide excludes MPLS L2VPN and mVPN services and RSVP-TE. This scope does not include EVPN or VRF route exchange.

### Source 219

**documented** · [Rolling BGP guide](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)

The BGP guide lists FlowSpec, BGP-LS, EVPN and VPN address families. Advertising an address family does not establish label switching or forwarding.

### Source 220

**documented** · [Rolling VRF guide](https://docs.vyos.io/en/rolling/configuration/vrf/)

BGP VRF export/import into the VPN SAFI is described for L3VPN. Check route leaking and forwarding independently on the installed build.

### Source 309

**local-readback** · [2026.12.24-0014-rolling policy](../../fixtures/captures/vyos/policy/provenance.json)

All 34 statements matched the same-session configuration after commit. Dual-stack policy sets were unattached. No route exchange or persistence check.

### Source 314

**local-readback** · [2026.12.24-0014-rolling OSPFv3](../../fixtures/captures/vyos/ospfv3/provenance.json)

Five post-commit statements matched, including direct interface cost 30, area 0 and router ID. No adjacency or route exchange tested.

### Source 348

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 1](../../fixtures/captures/vyos/macsec/trial-1.json)

Script checksum record was malformed. No verified probe execution or traffic result.

### Source 349

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 2](../../fixtures/captures/vyos/macsec/trial-2.json)

No launch confirmation after login. No verified probe execution or traffic result.

### Source 350

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 3](../../fixtures/captures/vyos/macsec/trial-3.json)

Timeout while awaiting an exact launch milestone. No verified probe execution or traffic result.

### Source 351

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 4](../../fixtures/captures/vyos/macsec/trial-4.json)

File verified. No confirmed probe start, commit or traffic counters.

### Source 354

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 5](../../fixtures/captures/vyos/macsec/trial-5.json)

Script started. Guest preflight failed before key creation, configuration or packet checks.

### Source 364

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 6](../../fixtures/captures/vyos/macsec/trial-6.json)

Guest preflight stopped at the initial link inventory. No commit or packet checks.

### Source 365

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 7](../../fixtures/captures/vyos/macsec/trial-7.json)

Commit and both secure channel checks passed. The ping check failed before a verified traffic sample. No readback or hardware result.

### Source 366

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec trial 8](../../fixtures/captures/vyos/macsec/trial-8.json)

Readiness ping passed. The measurement used a fractional deadline and failed before a verified traffic sample.

### Source 367

**local-commit** · [VyOS rolling 2026.12.24-0014 MACsec trial 9](../../fixtures/captures/vyos/macsec/trial-9.json)

Committed a GCM-AES-128 MKA configuration with ephemeral material generated in the live guest. No key export, native readback or persistence check.

### Source 368

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 MACsec trial 9](../../fixtures/captures/vyos/macsec/trial-9.json)

Three of three measured requests returned over one guest's isolated link. Each endpoint encrypted four more packets. VyOS and the peer decrypted 316 and 258 more octets respectively. No offload, rollover or replay test.

### Source 369

**local-readback** · [2026.12.24-0014-rolling BGP peer controls](../../fixtures/captures/vyos/bgpcontrols/provenance.json)

All 15 commands matched after commit, including timers, two eBGP limits and two iBGP client flags. No adjacencies, advertisements, restart or enforcement observed.

### Source 375

**local-readback** · [VyOS rolling 2026.12.24-0014 NAT trial 1](../../fixtures/captures/vyos/nat44/running-readback.set)

Eleven committed statements matched in the two-rule case. Quote locations were retained in candidate order. No startup persistence check.

### Source 376

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 NAT trial 1](../../fixtures/captures/vyos/nat44/trial-1.json)

TCP requests and replies passed for an explicitly masqueraded client, a second client routed without translation and inbound port 8443 translated to 2443. One guest and two isolated LANs. No hardware or scale claim.

### Source 377

**local-rejection** · [2026.12.24-0014-rolling IGP trial 1](../../fixtures/captures/vyos/igp/rejected-interface-only.set)

All 20 commands reached commit. IPv6 BFD failed validation with only a source interface. The revised candidate adds a local address.

### Source 379

**local-readback** · [2026.12.24-0014-rolling IGP trial 2](../../fixtures/captures/vyos/igp/provenance.json)

All 21 commands matched after commit on the corrected candidate. Explicit IPv6 BFD source, profile and two passive IS-IS interfaces. No peer, adjacency or persistence claim.

### Source 385

**local-readback** · [VyOS rolling 2026.12.24-0014 GRE trial 1](../../fixtures/captures/vyos/gre/running-readback.set)

Five committed statements matched, including the underlay address, GRE mode, both endpoints and tunnel address. No startup persistence check.

### Source 386

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 GRE trial 1](../../fixtures/captures/vyos/gre/trial-1.json)

All three echo requests in each direction received replies. VyOS sent six GRE packets and received seven, matching the Linux peer counters. One shared guest kernel.

### Source 414

**local-rejection** · [VyOS rolling 2026.12.24-0014 multicast trial 1](../../fixtures/captures/vyos/multicast/rejected-mld-timer.set)

All 22 commands reached commit. The PIM6 template failed while converting a 9000 ms MLD maximum response time. The retry omits that single line.

### Source 415

**local-readback** · [VyOS rolling 2026.12.24-0014 multicast trial 2](../../fixtures/captures/vyos/multicast/provenance.json)

All 21 committed statements matched including both RP families, IGMPv3, MLDv2, a static multicast route and IPv4 RIP send, receive and timers. No packet or adjacency test.

### Source 429

**caveat** · [VyOS rolling LLDP](https://docs.vyos.io/en/rolling/configuration/service/lldp.html)

CDP interoperability is a legacy protocol option of the LLDP service. Confirm reception and advertisement with a separate neighbor.

### Source 430

**caveat** · [VyOS rolling proxy ARP](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Only local proxy ARP for isolated hosts. L2 port isolation remains a switch dependency.

### Source 444

**documented** · [Ethernet handoff guidance](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Synthetic untagged point-to-point handoff using the current VyOS rolling Ethernet interface model. Confirm the target release and actual interface name. The /31 is a point-to-point prefix.

### Source 445

**documented** · [Ethernet handoff guidance](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Synthetic 802.1Q VLAN 410 point-to-point handoff using a VyOS Ethernet VIF. Confirm target release support and that the upstream peer sends VLAN 410. The /31 is a point-to-point prefix.

### Source 446

**local-readback** · [VyOS rolling 2026.12.24-0014 discovery trial 1](../../fixtures/captures/vyos/discovery/provenance.json)

All 11 settings matched. Proxy ARP on Ethernet and VIF only. No L2 isolation, discovery exchanges or PIM neighbors tested.

### Source 484

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet WAN trial 1](../../fixtures/captures/vyos/wan/provenance.json)

All 11 committed statements matched. Separate timers and networks for RIPv2 and RIPng on VLAN 410 with IPv4 /31 and IPv6 /127 addressing. No route exchange or packet forwarding tested.

### Source 501

**local-readback** · [VyOS rolling 2026.12.24-0014 bond trial 1](../../fixtures/captures/vyos/bond/provenance.json)

Seven settings matched after ordinary commit. Active-backup with two named members, IPv4 /30, history depth and reload preference. No failover, timed recovery or restart tested.

### Source 505

**local-incomplete** · [VyOS rolling 2026.12.24-0014 active-backup trial 1](../../fixtures/captures/vyos/failover/trial-1.json)

The script digest matched. No confirmed launch, configuration readback, member change or traffic result.

### Source 506

**local-readback** · [VyOS rolling 2026.12.24-0014 active-backup trial 2](../../fixtures/captures/vyos/failover/trial-2.json)

All seven bond, addressing and history settings matched by command tokens after a normal commit. No timed rollback or persistent restart.

### Source 507

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 active-backup trial 2](../../fixtures/captures/vyos/failover/trial-2.json)

Three of three ICMP replies at baseline, after active member shutdown and after both members returned up. The other member became active. Guest namespace peer only. No physical failure, LACP or convergence time measured.

### Source 516

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet and labels trial 1](../../fixtures/captures/vyos/links/running-readback.set)

eth0 retained disabled link detection, IPv4 strict and IPv6 loose settings after commit. No real carrier transition or source traffic test.

### Source 517

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet and labels trial 1](../../fixtures/captures/vyos/links/running-readback.set)

The MPLS interface, maximum TTL, no-propagate-ttl, LDP router ID, transport and both interfaces matched. No label exchange or forwarding test.

### Source 529

**local-readback** · [VyOS rolling 2026.12.24-0014 access trial 1](../../fixtures/captures/vyos/access/running-readback.set)

The br10 address, two members, bridge filter and sFlow settings matched all 14 scoped statements after commit. No FDB learning, packet filtering or sampling delivery was tested.

### Source 534

**local-readback** · [VyOS rolling 2026.12.24-0014 PBR trial 1](../../fixtures/captures/vyos/pbr/provenance.json)

All 12 committed statements matched for eth0, source filters, table selection and IPv4 and IPv6 attachment. No table creation or forwarding test.

### Source 552

**local-readback** · [VyOS rolling 2026.12.24-0014 fabric trial 1](../../fixtures/captures/vyos/fabric/provenance.json)

All 11 statements matched after commit. Verified the isolated Ethernet underlay, single VXLAN device with a VLAN mapping, bridge membership, BGP AS, EVPN replication and explicit VNI RD and route targets. No peer, MAC exchange or packet test.

### Source 556

**caveat** · [VyOS rolling PIM and native command paths](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html)

The PIM guide and indexed PIM paths describe static RP group assignments. The indexed CLI has no MSDP or anycast RP path. Static RP readback and upstream FRR options leave this VyOS feature unverified.

### Source 563

**local-readback** · [VyOS rolling 2026.12.24-0014 VXLAN trial 1](../../fixtures/captures/vyos/vxlan/running-readback.set)

All six committed statements matched including VNI, source, unicast remote, explicit UDP port and an inner /30. No BGP EVPN setup or persistence.

### Source 564

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 VXLAN trial 1](../../fixtures/captures/vyos/vxlan/trial-1.json)

Three inner echo requests each way received replies. VyOS transmitted seven packets and received twelve, matching the opposite endpoint counters. The Linux peer shares the guest kernel. No hardware or EVPN control-plane test.

### Source 574

**local-readback** · [VyOS rolling 2026.12.24-0014 DHCP and RPKI trial 1](../../fixtures/captures/vyos/dhcp-rpki/provenance.json)

The guest committed 14 statements and returned the interface, DHCP scope, options and both RPKI caches with preferences and polling interval. No lease or cache exchange in this trial.

### Source 580

**documented** · [VyOS rolling IPv4](https://docs.vyos.io/en/rolling/configuration/system/ip.html)

The documented global forwarding disable is a disruptive offline case. Verify IPv4 state, loss of forwarding, restoration and IPv6 independence in an isolated guest.

### Source 581

**documented** · [VyOS rolling IPv6](https://docs.vyos.io/en/rolling/configuration/system/ipv6.html)

The documented global forwarding disable is a disruptive offline case. Check both families and restoration on an isolated guest. Router advertisement behavior is separate.

### Source 582

**local-readback** · [VyOS rolling 2026.12.24-0014 DHCP client trial 1](../../fixtures/captures/vyos/dhcp-lease/trial-1/running-readback.set)

The guest returned all 15 bridge, scope, option and cache statements. Only bridge membership and address were checked at runtime. No FDB, STP, cache or origin validation claim.

### Source 583

**local-control-plane** · [VyOS rolling 2026.12.24-0014 DHCP client trial 1](../../fixtures/captures/vyos/dhcp-lease/trial-1/trial.json)

An isolated client received a matching OFFER and ACK with an in-pool address, mask, gateway, DNS address and 3600 second lease. The probe installed and checked the address and default route. No DNS lookup, renewal, persistence or packet forwarding check.

### Source 594

**local-incomplete** · [VyOS rolling 2026.12.24-0014 RIP partner trial 1](../../fixtures/captures/vyos/rip/trial-1/trial.json)

The guest verified the probe archive but the startup marker was not observed. No configuration, route exchange or forwarding is credited.

### Source 597

**local-readback** · [VyOS rolling 2026.12.24-0014 RIP partner trial 2](../../fixtures/captures/vyos/rip/trial-2/running-readback.set)

All 25 candidate statements matched including bidirectional prefix filters and RIPv2 send and receive on Ethernet. RIPng was outside this trial.

### Source 598

**local-control-plane** · [VyOS rolling 2026.12.24-0014 RIP partner trial 2](../../fixtures/captures/vyos/rip/trial-2/trial.json)

An isolated RIPv2 peer observed the permitted export. Import samples excluded the blocked prefix, accepted the allowed prefix and removed it after metric 16. No forwarding, authentication or independent router interoperability check.

### Source 604

**local-readback** · [VyOS rolling 2026.12.24-0014 VLAN 217 RIP trial 1](../../fixtures/captures/vyos/rip-tagged/trial-1/running-readback.set)

All 25 statements matched. The handoff used eth0.217, an IPv4 /30, RIPv2 send and receive settings and separate inbound and outbound prefix filters.

### Source 605

**local-control-plane** · [VyOS rolling 2026.12.24-0014 VLAN 217 RIP trial 1](../../fixtures/captures/vyos/rip-tagged/trial-1/trial.json)

Learned and withdrew the permitted route through eth0.217. The peer received the expected export. No denied import or unexpected export appeared in samples. No second router OS, physical wire capture, authentication or data forwarding.

### Source 606

**local-incomplete** · [VyOS rolling 2026.12.24-0014 MACsec recovery trial 1](../../fixtures/captures/vyos/macsec-recovery/trial-1.json)

The outage check stopped at down_ping. The first probe combined a packet count with an iputils deadline. No complete outage or recovered traffic sample was retained.

### Source 608

**local-commit** · [VyOS rolling 2026.12.24-0014 MACsec recovery trial 2](../../fixtures/captures/vyos/macsec-recovery/trial-2.json)

The guest applied the nonsecret settings and ephemeral key material. Both endpoints reported active MKA channels before and after the private peer Ethernet interruption. No persistence or rollover test.

### Source 609

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 MACsec recovery trial 2](../../fixtures/captures/vyos/macsec-recovery/trial-2.json)

Three replies before peer eth1 went down, zero while down and three after restoration. Both endpoints showed positive encrypted packet and decrypted byte deltas in each successful sample. No physical link, wire inspection, key rollover or ASIC offload.

### Source 615

**local-readback** · [2026.12.24-0014-rolling edge services](../../fixtures/captures/vyos/edge-services/provenance.json)

Nine selected statements matched after commit, including OSPF area 0, explicit cost and timers, a local DNS listener, restricted clients and a synthetic upstream. No peer adjacency or DNS response was tested.

### Source 620

**local-readback** · [VyOS rolling 2026.12.24-0014 DNS trial 1](../../fixtures/captures/vyos/dns-probe/trial-1/running-readback.set)

A guest Ethernet bridge, address and three forwarding settings matched after commit in observed order. No dynamic FDB behavior was checked.

### Source 621

**local-control-plane** · [VyOS rolling 2026.12.24-0014 DNS trial 1](../../fixtures/captures/vyos/dns-probe/trial-1/trial.json)

Two allowed UDP A queries reached a guest-only upstream and returned the synthetic answer. The out-of-prefix query between them never reached the upstream. No public resolution, DNSSEC or external traffic.

### Source 625

**local-readback** · [VyOS rolling 2026.12.24-0014 management trial 1](../../fixtures/captures/vyos/mgmt/provenance.json)

Seventeen settings matched after commit, including VRF assignment, dual-stack next hops, SSH binding, disabled forwarding, DAD and router advertisement timers and prefix lifetimes. No traffic, route lookup, route leaking, SSH session or RA daemon binding tested.

### Source 626

**local-readback** · [VyOS rolling 2026.12.24-0014 management trial 2](../../fixtures/captures/vyos/mgmt/trial-2/provenance.json)

A second commit matched all seventeen statements under stricter Ethernet, VRF and static-route scope. Kernel forwarding switches were zero and exactly one IPv4 TCP listener was bound to 192.0.2.1 on port 22. No authentication or remote connection attempted.

### Source 627

**local-control-plane** · [VyOS rolling 2026.12.24-0014 management trial 2](../../fixtures/captures/vyos/mgmt/trial-2/provenance.json)

The guest kernel installed both exact static prefixes via their configured next hops on eth0 in VRF table 1001. Neither exact prefix was present in the main table. No gateway or destination traffic, return path or general route leak test.

### Source 628

**local-readback** · [VyOS rolling 2026.12.24-0014 NAT64 trial 1](../../fixtures/captures/vyos/nat64/provenance.json)

All seven statements matched after commit. The source NAT64 rule retained its /96 prefix, numeric pool, IPv4 address, port range, TCP and UDP. No NPTv6, DNS64, packet translation or session state tested.

### Source 629

**local-readback** · [VyOS rolling 2026.12.24-0014 CGNAT trial 1](../../fixtures/captures/vyos/cgnat/provenance.json)

Nine statements matched after commit, including internal and external pools, the external port range, per-user port limit, pool binding and allocation logging. No traffic, port allocation, exhaustion or log delivery tested.

### Source 630

**local-readback** · [VyOS rolling 2026.12.24-0014 firewall trial 1](../../fixtures/captures/vyos/filter/provenance.json)

All twelve statements matched after commit. Input default drop, established accept, a source-scoped ICMP rate and numeric DSCP 46 on a forward rule were retained. No packet filtering, burst rate, path MTU discovery or on-wire DSCP tested.

### Source 633

**local-readback** · [VyOS rolling 2026.12.24-0014 IPsec trial 1](../../fixtures/captures/vyos/ipsec/provenance.json)

Thirteen statements matched after commit, including the IKEv2 and ESP proposal groups. No credentials, peer, tunnel negotiation or traffic were involved.

### Source 644

**local-readback** · [VyOS rolling 2026.12.24-0014 forwarding trial 1](../../fixtures/captures/vyos/forwarding/running-readback.set)

Twenty-two statements matched for two dual-stack Ethernet ports, stateful return traffic, UDP filters and DSCP rewrite. Candidate-relative quotes preserved.

### Source 645

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 forwarding trial 1](../../fixtures/captures/vyos/forwarding/trial-1.json)

Twelve UDP requests and replies passed with DSCP 8 rewritten to 46 for IPv4 or 34 for IPv6 at the receiver. Twelve controls reached the drop rule with zero delivery. Verified per-rule deltas on two private Ethernet links. No hardware QoS assertion.

### Source 646

**local-readback** · [VyOS rolling 2026.12.24-0014 BGP policy trial 1](../../fixtures/captures/vyos/bgppolicy/provenance.json)

One isolated dual-stack Ethernet port, two remote AS definitions, IPv4 and IPv6 import and export policies, TTL security and graceful restart. All 26 statements matched after commit. No neighbor session or forwarding test.

### Source 668

**local-readback** · [VyOS rolling 2026.12.24-0014 QinQ](../../fixtures/captures/vyos/qinq/trial-1.json)

Six statements committed and read back for a nested vif-s 301 and vif-c 110 and one untagged routed Ethernet interface.

### Source 669

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 QinQ](../../fixtures/captures/vyos/qinq/trial-1.json)

Isolated IPv4 and IPv6 UDP through a double-tagged Ethernet handoff. 12 matching requests and replies, zero of 12 delivered with an incorrect outer or inner VLAN. Static test peers and one guest only.

### Source 670

**local-mismatch** · [Rolling 2026.12.24-0014 QoS trial 1](../../fixtures/captures/vyos/qos/trial-1/trial.json)

Cumulative readback incomplete for all groups. The candidate included out-of-range Fair Queue and nonnumeric RTT. The failure cannot identify a particular rejected statement.

### Source 671

**local-readback** · [Rolling 2026.12.24-0014 QoS trial 2](../../fixtures/captures/vyos/qos/trial-2/trial.json)

Eight statements for CAKE and Fair Queue matched. The guest reported the expected cake and sfq root disciplines. No traffic measurements.

### Source 672

**local-mismatch** · [Rolling 2026.12.24-0014 QoS trial 2](../../fixtures/captures/vyos/qos/trial-2/trial.json)

Cumulative readback incomplete for Priority Queue and limiter. Check case-sensitive DSCP syntax separately. No independent limiter result.

### Source 673

**local-readback** · [Rolling 2026.12.24-0014 QoS trial 3](../../fixtures/captures/vyos/qos/trial-3/trial.json)

All 15 statements matched independently by port. The guest reported cake, sfq, prio and ingress. No traffic or rate measurement.

### Source 711

**local-readback** · [VyOS rolling 2026.12.24-0014 segment routing](../../fixtures/captures/vyos/segment/provenance.json)

Seven statements committed and matched on passive Ethernet, including a NET, SRGB, maximum label depth and a Prefix-SID index. No adjacency, label programming or forwarding was checked.

### Source 717

**local-readback** · [VyOS rolling 2026.12.24-0014 rings trial 1](../../fixtures/captures/vyos/rings/trial-1.json)

The initial sanitizer stopped on an unchanged factory hostname. Replaying the same isolated guest record confirmed both virtual Ethernet rings changed from 256 to 128. No traffic or physical NIC test.

### Source 718

**local-readback** · [VyOS rolling 2026.12.24-0014 rings trial 2](../../fixtures/captures/vyos/rings/trial-2.json)

A second guest matched the Ethernet address and both ring settings. Independent ethtool queries showed 256 before and 128 after on both RX and TX. No ASIC buffer, WRED or traffic test.

### Source 724

**local-incomplete** · [VyOS rolling 2026.12.24-0014 VRRP trial 1](../../fixtures/captures/vyos/vrrp/trial-1.json)

Startup failed before configuration because the shared preflight expected a standalone file instead of a ZIP member.

### Source 725

**local-commit** · [VyOS rolling 2026.12.24-0014 VRRP trial 2](../../fixtures/captures/vyos/vrrp/trial-2.json)

Three successful commits activated, disabled and restored a single group on Ethernet. No save or reboot.

### Source 726

**local-readback** · [VyOS rolling 2026.12.24-0014 VRRP trial 2](../../fixtures/captures/vyos/vrrp/trial-2.json)

Six scoped commands, seven including disable and the original six after restoration. Capture fields follow candidate order.

### Source 727

**local-control-plane** · [VyOS rolling 2026.12.24-0014 VRRP trial 2](../../fixtures/captures/vyos/vrrp/trial-2.json)

Kernel VIP ownership on eth0 was present, absent, then present in three consecutive samples per phase. No VRRP peer, packet exchange between routers or daemon role assertion.

### Source 728

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 VRRP trial 2](../../fixtures/captures/vyos/vrrp/trial-2.json)

Three routed echo replies through the virtual gateway, zero while disabled and three after restoration. Direct controls all passed. Two internal QEMU Ethernet hubs.

### Source 735

**local-commit** · [VyOS rolling 2026.12.24-0014 Ethernet tunnels trial 1](../../fixtures/captures/vyos/ethernet_tunnels/trial-1.json)

The isolated guest committed eleven statements for Ethernet, Geneve on UDP 6082 and IPv4 GRETAP on the same underlay.

### Source 736

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet tunnels trial 1](../../fixtures/captures/vyos/ethernet_tunnels/running-readback.set)

All eleven statements matched. No defaults beyond the fixed boot ports were assumed. No persistence check.

### Source 737

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 Ethernet tunnels trial 1](../../fixtures/captures/vyos/ethernet_tunnels/trial-1.json)

Three 1400-byte IPv4 replies each direction over both tunnels. Wrong VNI blocked Geneve only. Correct VNI restored delivery. The peer is Linux in the same guest.

### Source 738

**local-commit** · [VyOS rolling 2026.12.24-0014 transit trial 1](../../fixtures/captures/vyos/transit/provenance.json)

One commit combined dual-stack Ethernet, a GRE tunnel with dynamic multicast mapping, NHRP holdtime and redirect, and two BGP FlowSpec neighbors.

### Source 739

**local-readback** · [VyOS rolling 2026.12.24-0014 transit trial 1](../../fixtures/captures/vyos/transit/running-readback.set)

All seventeen statements matched on the running guest. No NHRP registration, encryption, BGP adjacency, rule exchange or enforcement was tested.

### Source 761

**local-readback** · [2026.12.24-0014-rolling OSPFv3 link controls](../../fixtures/captures/vyos/v3links/provenance.json)

All 16 statements matched after commit. An independent FRR query matched 11 settings including the two-second retransmission timer and passive loopback. No peer or route exchange.

### Source 774

**local-readback** · [VyOS 2026.12.24-0014 rolling Ethernet passive imports](../../fixtures/captures/vyos/rip-guard/running-readback.set)

The baseline and guarded commits matched. All 30 guarded statements included the explicit deny and its two per-port receive bindings.

### Source 775

**local-control-plane** · [VyOS 2026.12.24-0014 rolling Ethernet passive imports](../../fixtures/captures/vyos/rip-guard/trial.json)

Two passive LANs learned and withdrew their synthetic prefixes before the guard. Neither prefix appeared in twelve guarded samples per port. The independent partner exchange and withdrawal passed on a third private hub.

### Source 777

**local-readback** · [VyOS 2026.12.24-0014 rolling TACACS+ login controls](../../fixtures/captures/vyos/aaa/running-readback.set)

One active and one disabled endpoint, request source, global timeout and mandatory mode matched after commit. Seven settings include the Ethernet source address. No external login or fallback test.

### Source 778

**local-readback** · [VyOS 2026.12.24-0014 rolling RADIUS login controls](../../fixtures/captures/vyos/aaa-radius/running-readback.set)

Eleven scoped settings matched after commit. Both address families, request sources, port, priority, timeout and mandatory mode were retained. The test used no remote service.

### Source 806

**local-readback** · [VyOS rolling 2026.12.24-0014 monitoring trial 1](../../fixtures/captures/vyos/monitoring/provenance.json)

All three settings matched after commit. Node Exporter was configured for loopback and a link event was selected. No scrape, link transition, event delivery or forwarding check.

### Source 815

**caveat** · [VyOS rolling system conntrack](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html)

Table, bucket and expectation limits are distinct settings. Check memory, platform defaults and live state under load.

### Source 817

**local-readback** · [VyOS rolling 2026.12.24-0014 conntrack sizing](../../fixtures/captures/vyos/conntrack/provenance.json)

The table limit, hash bucket count and expected connection limit matched after a clean commit. No traffic was generated and no live kernel, memory, capacity or restart check was performed.

### Source 823

**platform-limit** · [VyOS rolling NTP service](https://docs.vyos.io/en/rolling/configuration/service/ntp.html)

The guide explicitly excludes native PTP. NTP over PTP uses encapsulation for timestamping. SyncE applicability is still open.

### Source 826

**documented** · [VyOS rolling Ethernet offload controls](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html)

Verify scatter-gather before enabling segmentation. Keep large receive offload off forwarding and bridge paths. Confirm switchdev separately on compatible hardware.

### Source 827

**caveat** · [VyOS kernel flowtables](https://docs.vyos.io/en/rolling/configuration/firewall/flowtables.html)

Software enrollment exercises only kernel processing. Every hardware member needs driver support and traffic-control offload enabled. Check fallback and policy ordering for each flow.

### Source 828

**local-readback** · [VyOS 2026.12.24-0014 rolling virtio trial 1](../../fixtures/captures/vyos/offload/trial-1.json)

The Ethernet address, four offload requests and two software flowtable settings matched after commit. Driver and post-commit kernel observations were inconclusive. No connections or traffic were generated.

### Source 829

**documented** · [VyOS 1.6 wired supplicant](https://docs.vyos.io/en/1.6/configuration/interfaces/ethernet.html)

Ethernet EAPOL uses CA and client certificate references. Verify identity, key possession, trust and authentication in a lab with an authenticator. No MAB support is inferred.

### Source 833

**local-readback** · [VyOS 2026.12.24-0014 rolling virtio trial 2](../../fixtures/captures/vyos/offload/repeat/trial-2.json)

All seven committed settings returned. Both IP families showed LABFLOW bound to eth0 at ingress. No enrollment or traffic was attempted.

### Source 834

**local-mismatch** · [VyOS 2026.12.24-0014 rolling virtio driver trial 2](../../fixtures/captures/vyos/offload/repeat/provenance.json)

Only GRO became active. Scatter-gather and TSO stayed off. GSO was requested but inactive both before and after commit. These virtual driver states do not qualify physical acceleration.

### Source 837

**documented** · [VyOS rolling WireGuard interface](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html)

Keep synthetic key reference names external. Verify each peer's identity, allowed prefixes, reachability, routes and path MTU on an isolated link. No real keys are contained in the examples.

### Source 838

**documented** · [VyOS rolling OpenVPN interfaces](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html)

OpenVPN only. Resolve PKI names outside Rosetta. Check the mode, device type, local and remote addressing, negotiation, policy and state on both peers. This source does not establish SSTP support.

### Source 839

**documented** · [VyOS rolling NTP encapsulation](https://docs.vyos.io/en/rolling/configuration/service/ntp.html)

NTP over PTP requires transport support at both ends. Ordinary and encapsulated upstreams can coexist. Test timestamp accuracy and NIC support separately.

### Source 840

**caveat** · [VyOS NETCONF tracker](https://vyos.dev/T4074)

The upstream request describes a NETCONF server. Verify the actual release and its CLI before adding activation syntax. No such server path was found in the pinned CLI index.

### Source 841

**caveat** · [VyOS OpenConfig tracker](https://vyos.dev/T5765)

The upstream issue describes desired gNMI integration. The pinned CLI does not establish a gNMI server or path mapping.

### Source 842

**caveat** · [VyOS RESTCONF tracker](https://vyos.dev/T5784)

This request is for a YANG-based RESTCONF API. The existing VyOS HTTP API uses different operations and cannot establish RESTCONF support.

### Source 844

**local-readback** · [VyOS 2026.12.24-0014 rolling NTP encapsulation](../../fixtures/captures/vyos/ntpptp/trial-1.json)

Four settings matched after commit including encapsulation, preferred upstream and ordinary upstream. There was no peer, synchronization, native PTP or timestamp accuracy measurement.

### Source 845

**local-readback** · [VyOS 2026.12.24-0014 rolling update checks](../../fixtures/captures/vyos/updates/trial-1.json)

Both explicit update-check settings matched after commit. The isolated guest had no update service or external connectivity. No download, installation or reboot was tested.

### Source 846

**local-rejection** · [VyOS 2026.12.24-0014 rolling REST without authentication](../../fixtures/captures/vyos/reststrict/trial-1.json)

The isolated REST strict setting reached commit and failed. The fresh guest required an HTTPS API key or an alternative authentication method.

### Source 847

**local-rejection** · [VyOS 2026.12.24-0014 rolling log driver without an image](../../fixtures/captures/vyos/containerlog/trial-1.json)

The log driver reached commit. VyOS required an image for the placeholder definition. No workload was started.

### Source 848

**local-readback** · [VyOS 2026.12.24-0014 rolling REST with temporary authentication](../../fixtures/captures/vyos/restauth/trial-1.json)

The same REST strict command committed and was read back with a temporary API key. The key was excluded from logging and export. No API request, authorization behavior or restart was tested.

### Source 849

**local-rejection** · [VyOS 2026.12.24-0014 rolling disabled container log driver](../../fixtures/captures/vyos/containeridle/trial-1.json)

Adding a reserved image reference and disabling the definition passed the image field check. VyOS warned the image was absent locally and rejected commit because the definition had no network. No workload was started.

### Source 850

**local-readback** · [VyOS 2026.12.24-0014 rolling disabled definition on a guest-only bridge](../../fixtures/captures/vyos/containerbridge/trial-1.json)

The log driver matched on a disabled definition with a guest-only bridge and reserved image reference. The guest warned that no image was present. No workload was started or logs collected.

### Source 882

**documented** · [VyOS rolling IPoE server](https://docs.vyos.io/en/rolling/configuration/service/ipoe-server.html)

Local authentication by MAC and interface, DHCP session start on shared Ethernet, IPv4 client ranges or a subnet, fixed leases and paired traffic limits. Subscriber behavior and accounting require independent tests.

### Source 887

**local-readback** · [VyOS rolling 2026.12.24-0014 webproxy](../../fixtures/captures/vyos/webproxy/provenance.json)

Four statements retained after commit. Isolated Ethernet listener on port 3128, transparent mode disabled and one blocked domain. Listener key quoting changed. No HTTP, filtering, interception or persistence test.

### Source 888

**local-incomplete** · [VyOS rolling 2026.12.24-0014 IPoE trial 1](../../fixtures/captures/vyos/ipoe/trial-1.json)

The boot interface guard failed after the commit attempt. The guard also depended on all required statements being present. The cause is unconfirmed. No verified readback or session.

### Source 890

**local-readback** · [VyOS rolling 2026.12.24-0014 IPoE trial 2](../../fixtures/captures/vyos/ipoe/provenance.json)

Eleven returned statements represent the twelve committed inputs. The client address and both rate limits retain the MAC parent. No DHCP client, subscriber session, accounting or traffic test.

### Source 894

**platform-limit** · [VyOS 1.5.x Circinus MPLS guide](https://docs.vyos.io/en/1.5/configuration/protocols/mpls.html)

The guide excludes MPLS L2VPN services. This applies to MPLS VPLS per RFC 4664 section 3.1.2. No conclusion about EVPN or software bridging.

### Source 895

**platform-limit** · [VyOS 1.5.x Circinus NTP guide](https://docs.vyos.io/en/1.5/configuration/service/ntp.html)

Standalone IEEE 1588 is excluded. NTP over PTP is an encapsulation option. SyncE remains unresolved.

### Source 899

**documented** · [VyOS 1.5.x bonding and multihoming](https://docs.vyos.io/en/1.5/configuration/interfaces/bonding.html)

Bonding commands select a shared Ethernet segment, DF preference and uplink tracking. Confirm shared identity, VXLAN and BGP EVPN reachability across the participating PEs.

### Source 900

**caveat** · [VyOS 1.5.x bonding and multihoming](https://docs.vyos.io/en/1.5/configuration/interfaces/bonding.html)

EVPN multihoming is an alternative for a multihomed CE. The guide does not establish conventional MLAG, a peer link or state synchronization support.

### Source 901

**caveat** · [VyOS vyos-1x 879ddc3b bonding XML](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bonding.xml.in#L61-L109)

The es-id numeric help lists a 24-bit maximum but the pinned validator ends at 65535. Preserve the narrower numeric range until confirmed on the running release. Ten-octet ESI syntax is separate.

### Source 903

**local-readback** · [VyOS 2026.12.24-0014 rolling EVPN bond trial 1](../../fixtures/captures/vyos/evpnbond/provenance.json)

Five statements matched after commit on one isolated guest. The 802.3ad bond mode, Ethernet member, numeric segment ID, system MAC and designated forwarder preference were present. No LACP partner, EVPN peer, DF election, failover or forwarding was tested.

### Source 921

**local-readback** · [VyOS 2026.12.24-0014 rolling bridge VLAN trial 1](../../fixtures/captures/vyos/bridgevlans/provenance.json)

Ten commands matched after commit. VLANs 10 and 20 used bridge VIFs. Tagged eth0 allowed 10-20, native eth1 used 10, br100 had STP and MTU 1500, disabled br101 used MTU 1400. No spanning tree convergence, tagged forwarding or MTU boundary traffic was tested.

### Source 924

**local-readback** · [VyOS 2026.12.24-0014 rolling BGP redistribution trial 1](../../fixtures/captures/vyos/bgpedge/provenance.json)

All 14 statements matched after commit, including local preference 200, eBGP maximum paths 2 and a static redistribution policy. No route, adjacency or multipath forwarding was demonstrated. The peer-group member produced an address-family warning.

### Source 925

**caveat** · [VyOS 2026.12.24-0014 rolling BGP peer group trial 1](https://docs.vyos.io/en/1.5/configuration/protocols/bgp.html)

Use the address family needed by each neighbor. Verify activation and exchange after applying peer-group settings. The first local redistribution trial retained the group binding but warned about its missing family.

### Source 926

**local-readback** · [VyOS 2026.12.24-0014 rolling BGP peer group trial 2](../../fixtures/captures/vyos/bgpedge-af/provenance.json)

Fifteen statements matched. Adding a scoped IPv4 unicast import map to the peer-group member removed the missing address-family warning. No peer, forwarding or route advertisement was tested.

### Source 928

**local-readback** · [VyOS 2026.12.24-0014 rolling DHCP relay trial 1](../../fixtures/captures/vyos/relayedge/provenance.json)

The corrected verifier matched all six commands from one commit, including the listen and upstream interfaces, one server and discard policy. Empty Ethernet parents were replaced by their exact addresses. No client or relay traffic was generated.

### Source 931

**local-readback** · [VyOS 2026.12.24-0014 rolling dual-stack relay trial 1](../../fixtures/captures/vyos/relaydual/provenance.json)

All 14 statements matched, including two IPv4 servers, the exact IPv6 listener and upstream addresses, the interface ID option and separate hop limits. No DHCP requests, lease allocation or packet forwarding were measured.

### Source 937

**local-incomplete** · [VyOS rolling 2026.12.24-0014 DHCP relay packet trial 1](../../fixtures/captures/vyos/relayprobe/trial-1/trial.json)

The guest verified the probe digest. The host saw no bounded startup marker after that point. No readback or packet exchange was confirmed. This is an inconclusive harness result.

### Source 938

**local-readback** · [VyOS rolling 2026.12.24-0014 DHCP relay packet trial 2](../../fixtures/captures/vyos/relayprobe/trial-2/running-readback.set)

A fresh four-interface guest returned the six commands including the downstream and upstream addresses, listener, upstream port, server and discard policy. The capture preserves guest quoting in candidate order.

### Source 939

**local-control-plane** · [VyOS rolling 2026.12.24-0014 DHCP relay packet trial 2](../../fixtures/captures/vyos/relayprobe/trial-2/trial.json)

The relay carried DISCOVER and REQUEST to a synthetic server and returned OFFER and ACK to an isolated client. Both segments, the relay address, transaction and client identity matched. No installation, renewal, Option 82 discard or physical forwarding claim.

### Source 940

**local-readback** · [VyOS rolling 2026.12.24-0014 DHCP relay Option 82 trial 1](../../fixtures/captures/vyos/relayguard/trial-1/trial.json)

The three six-command snapshots retained forward, discard, then forward. The first and restored configurations matched byte for byte. Only the relay-agent policy changed between commits.

### Source 941

**local-control-plane** · [VyOS rolling 2026.12.24-0014 DHCP relay Option 82 trial 1](../../fixtures/captures/vyos/relayguard/trial-1/trial.json)

The upstream server received 3 of 3 existing Circuit IDs in forward, 0 of 3 in discard, and 3 of 3 after restore with an external nonzero giaddr. All six unmarked controls arrived. Each phase observed seven seconds in a single isolated guest.

### Source 970

**local-readback** · [VyOS rolling 2026.12.24-0014 LACP trial 1](../../fixtures/captures/vyos/lacp/trial-1.json)

All eight selected statements matched after commit, including both members, a minimum of one, fast LACP, transmit hash and IPv4 /30.

### Source 971

**local-incomplete** · [VyOS rolling 2026.12.24-0014 LACP trial 1](../../fixtures/captures/vyos/lacp/trial-1.json)

The reciprocal state check timed out before the first sample on default virtual link settings. No negotiated membership or traffic verified.

### Source 972

**local-readback** · [VyOS rolling 2026.12.24-0014 LACP trial 2](../../fixtures/captures/vyos/lacp/trial-2.json)

The same eight commands matched after commit on a fresh guest with four virtual adapters advertising 1000 Mb/s and full duplex.

### Source 973

**local-control-plane** · [VyOS rolling 2026.12.24-0014 LACP trial 2 negotiation](../../fixtures/captures/vyos/lacp/trial-2.json)

With both links up, both endpoints reported matching LACP keys, identities and both members synchronized, collecting and distributing before and after traffic.

### Source 974

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 LACP trial 2 baseline](../../fixtures/captures/vyos/lacp/trial-2.json)

At the two-member baseline, three of three IPv4 ICMP requests succeeded in each direction between the VyOS bond and a Linux bond in a separate namespace. No other traffic outcome recorded.

### Source 975

**local-incomplete** · [VyOS rolling 2026.12.24-0014 LACP trial 2 withdrawal](../../fixtures/captures/vyos/lacp/trial-2.json)

The state check timed out after disabling eth0 on one end. No validated single-member traffic or recovery result from this attempt.

### Source 978

**local-readback** · [VyOS rolling 2026.12.24-0014 LACP trial 3](../../fixtures/captures/vyos/lacp/trial-3.json)

All eight selected settings matched after commit before QEMU carrier changes.

### Source 979

**local-control-plane** · [VyOS rolling 2026.12.24-0014 LACP trial 3 negotiation](../../fixtures/captures/vyos/lacp/trial-3.json)

Both members negotiated at baseline. During loss of the first pair both endpoints reported one active port and only the second carrier up. The test rejected withdrawn actor flags before recording a traffic sample for that stage.

### Source 980

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 LACP trial 3 baseline](../../fixtures/captures/vyos/lacp/trial-3.json)

The two-member baseline returned three of three pings in each direction. No validated survivor traffic on this run.

### Source 981

**local-incomplete** · [VyOS rolling 2026.12.24-0014 LACP trial 3 withdrawal](../../fixtures/captures/vyos/lacp/trial-3.json)

The first carrier withdrawal reached a state that failed the combined synchronization, collection and distribution flag check. The report cannot distinguish which of the three flags was set.

### Source 982

**local-readback** · [VyOS rolling 2026.12.24-0014 LACP trial 4](../../fixtures/captures/vyos/lacp/trial-4.json)

All eight selected commands matched after commit including the two Ethernet members, fast rate, hash policy, minimum of one link and IPv4 address.

### Source 983

**local-control-plane** · [VyOS rolling 2026.12.24-0014 LACP trial 4 negotiation](../../fixtures/captures/vyos/lacp/trial-4.json)

At both ends the selected members negotiated reciprocal identities, keys and state before and after traffic at five checkpoints. Each withdrawn pair had both carriers down and actor state 15 with collection and distribution off.

### Source 984

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 LACP trial 4 reachability](../../fixtures/captures/vyos/lacp/trial-4.json)

Three of three replies in each direction with both links, each surviving member alone and each restored pair. Both endpoints shared one kernel. No timing, physical switch interoperability or throughput measurement.

### Source 995

**documented** · [VyOS rolling route map policy](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html)

Numeric metrics, signed changes and round-trip time operands. Check image validation, commit and FRR behavior separately.

### Source 1004

**local-readback** · [VyOS rolling 2026.12.24-0014 route metric trial 1](../../fixtures/captures/vyos/metric/trial-1.json)

Eight clauses committed. All 16 canonical statements returned in device order with equivalent typed models. No peer, traffic or restart test.

### Source 1022

**local-readback** · [VyOS rolling 2026.12.24-0014 dual-stack limits](../../fixtures/captures/vyos/aflimits/provenance.json)

Six statements committed. The IPv4 peer showed separate inbound and outbound caps and the IPv6 peer showed only the outbound cap. Address quoting changed. No peers or persistence exercise.

### Source 1042

**documented** · [VyOS rolling router-advert service](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html)

Multiple prefixes and lifetime in seconds. Packet encoding and translator reachability require separate checks.

### Source 1045

**local-incomplete** · [VyOS rolling 2026.12.24-0014 verification trial 1](../../fixtures/captures/vyos/pref64/trial-1/trial.json)

The probe stopped at the readback gate. No matching command set was exported. The failure reason cannot identify the differing command.

### Source 1046

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet trial 2](../../fixtures/captures/vyos/pref64/trial-2/running-readback.set)

Eight commands matched, including all six lengths, three explicit lifetimes and three implicit lifetimes. Quote styles preserved in candidate order.

### Source 1047

**local-control-plane** · [VyOS rolling 2026.12.24-0014 RA receipt](../../fixtures/captures/vyos/pref64/trial-2/trial.json)

The second Ethernet port received all six option 38 values in one checksum-valid RA. Implicit lifetimes were 65528 seconds. No client synthesis, withdrawal or forwarded traffic tested.

### Source 1053

**documented** · [VyOS rolling policy](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html)

Large-community route map matches and add, replace, delete and clear actions. Verify rule scope and FRR behavior separately.

### Source 1073

**local-rejection** · [VyOS rolling 2026.12.24-0014 regex trial 1](../../fixtures/captures/vyos/largecomm/trial-1/attempt.json)

The sixth statement failed value validation. The list regex included a comma in a bounded repeat. The guest exited before commit or readback.

### Source 1074

**local-commit** · [VyOS rolling 2026.12.24-0014 regex trial 2](../../fixtures/captures/vyos/largecomm/provenance.json)

Committed 16 statements for two lists and four route maps. This trial used a digit class and plus in place of the rejected bounded repeat. No peer or persistence check.

### Source 1075

**local-readback** · [VyOS rolling 2026.12.24-0014 policy trial 2](../../fixtures/captures/vyos/largecomm/running-readback.set)

The CLI quoted several values. The returned commands preserved both replacement leaves, match, add, named deletion and clear. Typed models agreed.

### Source 1076

**local-readback** · [VyOS rolling 2026.12.24-0014 source validation](../../fixtures/captures/vyos/urpf/trial.json)

Both families retained strict, loose, explicit disable and restored strict. Eight selected set statements per stage were reconstructed in input order with observed quoting.

### Source 1077

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 source validation](../../fixtures/captures/vyos/urpf/trial.json)

Two isolated Ethernet links. Of 96 UDP datagrams, the destination received all 48 connected controls, 12 of 24 asymmetric probes and 6 of 24 unrouted probes. Both families matched all four modes including restoration. No per-drop attribution.

### Source 1078

**caveat** · [VyOS rolling global options](https://docs.vyos.io/en/rolling/configuration/firewall/global-options.html)

Check combined global and per-interface policy separately. Omission and explicit disable are distinct in the configuration model. The two transit trials exercised explicit port settings alone and with global settings. Test omitted values separately.

### Source 1079

**caveat** · [VyOS VPP L2 learning](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/l2learn.html)

Global learned address capacity in the VPP dataplane has a different scope from per-port source limits and violation actions. Confirm CPU isolation, hugepages, reboot and actual dataplane activation first.

### Source 1080

**caveat** · [VyOS pinned command paths 879ddc3](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_ethernet.xml.in)

The reviewed Ethernet paths do not establish category-specific storm thresholds, violation modes or learned DHCP and ARP bindings. Verify product and release before substituting an ingress policer or a static filter.

### Source 1084

**local-incomplete** · [VyOS rolling 2026.12.24-0014 bridge aging trial 1](../../fixtures/captures/vyos/bridgeaging-trial-1/trial.json)

The guest retained seven statements and the three timers. Its first local ping passed, then the FDB check stopped. The original reader did not handle the iproute2 JSON format.

### Source 1085

**local-readback** · [VyOS rolling 2026.12.24-0014 bridge aging trial 2](../../fixtures/captures/vyos/bridgeaging/trial.json)

Read back 10, 300 and zero seconds in both configuration and sysfs. The linked ten-second bridge learned its peer and the entry was absent after 15688 ms. No peer entry was observed after the zero-aging ping. No transit or flooding credit.

### Source 1089

**local-readback** · [VyOS rolling 2026.12.24-0014 global and ingress policies](../../fixtures/captures/vyos/rpfpolicy/provenance.json)

All four dual-stack global and per-port policy combinations matched the complete typed input after each commit. Both families were set explicitly.

### Source 1090

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 source validation precedence](../../fixtures/captures/vyos/rpfpolicy/trial.json)

All 48 connected controls arrived. Explicit strict or loose interface choices matched their own pattern over opposite global settings. Per-port disable under global strict still gave the strict pattern. Both disabled delivered every test datagram.

### Source 1091

**local-readback** · [VyOS rolling 2026.12.24-0014 bridge policy](../../fixtures/captures/vyos/bridgepolicy/provenance.json)

All 27 statements matched the saved model, including two bridge members and four ingress, MAC and UDP rules. This sample uses explicit accept and drop with default accept.

### Source 1092

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 bridge transit](../../fixtures/captures/vyos/bridgepolicy/trial.json)

On two isolated Ethernet segments, both allowed datagrams and four controls arrived. Neither denied datagram arrived. Each of four static rules counted one packet. No dynamic bindings or offload tested.

### Source 1102

**local-readback** · [VyOS rolling 2026.12.24-0014 scoped services](../../fixtures/captures/vyos/observability/provenance.json)

All six committed lines matched. A pre-login banner, Etc/UTC, NetFlow v9 on eth0 with an IPv4 collector and the FRR BMP flag were observed. No export, login, clock, target or peer behavior checked.

### Source 1103

**local-readback** · [VyOS rolling 2026.12.24-0014 dual-stack IPFIX](../../fixtures/captures/vyos/ipfix/provenance.json)

All eleven committed lines matched. Separate login stages, UTC, two monitored ports, IPv4 and IPv6 collectors with different UDP ports, version 10, active and inactive timeouts and sampling survived readback. No flow delivery, login or timekeeping checks.

### Source 1107

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet QoS trial 4](../../fixtures/captures/vyos/qos/trial-4/trial.json)

All 16 lines matched. The guest reported prio on eth0 with Ethernet and dual-stack DSCP selectors, cake on eth1 and sfq on eth2. No packet classification, scheduling or performance test.

### Source 1225

**local-incomplete** · [VyOS rolling 2026.12.24-0014 configuration trial 1](../../fixtures/captures/vyos/commit-review/trial-1/provenance.json)

Readbacks ended after the SNMP phase. The console closed before monitor completion or normal shutdown. Retry separately recorded.

### Source 1226

**local-mismatch** · [VyOS rolling 2026.12.24-0014 configuration trial 1](../../fixtures/captures/vyos/commit-review/trial-1/provenance.json)

The first selected IPv4 drop action disappeared from later reads. Terminal framing was not normalized. Do not infer a rule deletion or successful filtering.

### Source 1227

**local-readback** · [VyOS rolling 2026.12.24-0014 configuration trial 2](../../fixtures/captures/vyos/commit-review/trial-2/provenance.json)

Discard kept the live CD default 100. A separate commit returned retention 20 twice. No pruning, off-device archive or startup persistence test.

### Source 1228

**local-readback** · [VyOS rolling 2026.12.24-0014 configuration trial 2](../../fixtures/captures/vyos/commit-review/trial-2/provenance.json)

IPv4 and IPv6 input actions and documentation source prefixes matched on both reads at each completed stage. No traffic or effective enforcement check.

### Source 1229

**local-readback** · [VyOS rolling 2026.12.24-0014 configuration trial 2](../../fixtures/captures/vyos/commit-review/trial-2/provenance.json)

The static IPv6 prefix, next hop and ordered segments matched on two reads. No peer, route installation or transit packet result.

### Source 1230

**local-readback** · [VyOS rolling 2026.12.24-0014 configuration trial 2](../../fixtures/captures/vyos/commit-review/trial-2/provenance.json)

Contact and location appeared after the isolated metadata-only commit. No community, user, polling or reachability check.

### Source 1231

**local-syntax** · [VyOS rolling 2026.12.24-0014 configuration trial 2](../../fixtures/captures/vyos/commit-review/trial-2/provenance.json)

The fixed foreground ICMP command entered listening state on eth0 and stopped with zero packets. Command lifecycle only. No filter effectiveness, file or persistent setting verified.

### Source 1232

**local-readback** · [VyOS rolling 2026.12.24-0014 access trial 3](../../fixtures/captures/vyos/commit-review/trial-3/provenance.json)

History retention changed from 100 to 30 in both reads and remained present through subsequent commits. No archive, reboot or persistence check.

### Source 1233

**local-readback** · [VyOS rolling 2026.12.24-0014 access trial 3](../../fixtures/captures/vyos/commit-review/trial-3/provenance.json)

The LAB-OPS operator group allowed show in both selected configuration reads. No user assignment, login or effective authorization check.

### Source 1234

**local-rejection** · [VyOS rolling 2026.12.24-0014 access trial 3](../../fixtures/captures/vyos/commit-review/trial-3/provenance.json)

The eight OpenVPN server statements returned prompts. Commit returned a diagnostic. Neither read contained the tunnel. Referenced certificates were absent. No SSTP test.

### Source 1235

**local-rejection** · [VyOS rolling 2026.12.24-0014 access trial 3](../../fixtures/captures/vyos/commit-review/trial-3/provenance.json)

A disabled interface and an address without keys or peers returned prompts, then a commit diagnostic. No selected WireGuard settings appeared. No handshake test.

### Source 1236

**local-syntax** · [VyOS rolling 2026.12.24-0014 access trial 3](../../fixtures/captures/vyos/commit-review/trial-3/provenance.json)

The second foreground ICMP filter entered listening state on eth0 and stopped with zero packets. No filter accuracy, packet file or persistent setting verified.

### Source 1254

**local-incomplete** · [VyOS rolling 2026.12.24-0014 static RIP trial 1](../../fixtures/captures/vyos/rip-static/trial-1/provenance.json)

The guest reported a readback failure before confirming the first projection. No command-level result was retained. The exact cause is unknown.

### Source 1255

**local-readback** · [VyOS rolling 2026.12.24-0014 static RIP trial 2](../../fixtures/captures/vyos/rip-static/trial-2/provenance.json)

Two successive commits retained all ten leaf commands per case, including both RIPv2 version settings. The second replaced the static export policy and removed the first case. No neighbor or export test.

### Source 1256

**local-mismatch** · [VyOS rolling 2026.12.24-0014 static RIP trial 2](../../fixtures/captures/vyos/rip-static/trial-2/trial.json)

Both projections lack the standalone interface command present in the candidate. The explicit enablement differs in the model. The operational consequence remains unknown.

### Source 1264

**local-readback** · [VyOS rolling 2026.12.24-0014 active static export](../../fixtures/captures/vyos/rip-export/trial-1/provenance.json)

Three sequential commits retained 19, 19 and 18 selected commands. Reconstructed quoting differs but all three projections match their intended typed states.

### Source 1265

**local-control-plane** · [VyOS rolling 2026.12.24-0014 active static export](../../fixtures/captures/vyos/rip-export/trial-1/trial.json)

Two permitted route selections had 13 of 13 updates each and no complementary reachable route while both static next hops were installed. All 16 responses after removal carried the /25 at metric 16. No forwarding test.

### Source 1324

**local-readback** · [VyOS rolling 2026.12.24-0014 static BFD settings](../../fixtures/captures/vyos/bfd-static/trial-1/provenance.json)

The signed guest committed eight Ethernet, BFD and route statements. Two scoped reads agreed across expiry and recovery, including the single untracked alternate at distance 200.

### Source 1325

**local-control-plane** · [VyOS rolling 2026.12.24-0014 static BFD selection](../../fixtures/captures/vyos/bfd-static/trial-1/observations.json)

Two samples per stable stage agreed on FRR peer state, selected distance and Linux routes. Two primaries appeared on negotiation, withdrew on silence and returned on recovery. Only the second prefix had a backup.

### Source 1326

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 static BFD forwarding](../../fixtures/captures/vyos/bfd-static/trial-1/observations.json)

Interruption affected only peer BFD messages. In the withdrawn stage all 16 floating probes returned via the backup and no single-path probe exited. Both destinations returned all 16 via the primary after recovery.

### Source 1327

**local-readback** · [VyOS rolling 2026.12.24-0014 dual-stack static paths](../../fixtures/captures/vyos/staticpaths/provenance.json)

The second isolated guest retained all 31 statements, including IPv6 multihop BFD, an explicit default-table lookup from GREEN, two interface-only paths, disabled settings and tagged discards. No peer or forwarding check ran in this phase.

### Source 1357

**local-readback** · [VyOS rolling 2026.12.24-0014 MACsec policy trial 1](../../fixtures/captures/vyos/macsec-policy/trial-1/provenance.json)

Four commits returned the selected macsec0 settings. Priority changed from 10 to 20. An IPv6 address, description, MTU 1400 and replay window 64 were then added. Restoring the initial settings reproduced all five public lines. No keys exported, traffic or restart tested.

### Source 1358

**local-readback** · [VyOS rolling 2026.12.24-0014 VPN settings trial 1](../../fixtures/captures/vyos/vpn-policy/trial-1/provenance.json)

The disabled wg23 interface returned its address and disable setting after a temporary key was provided. Adding a peer returned the port and two allowed prefixes. Key values were omitted. No handshake or traffic.

### Source 1359

**local-readback** · [VyOS rolling 2026.12.24-0014 VPN settings trial 1](../../fixtures/captures/vyos/vpn-policy/trial-1/provenance.json)

An OpenVPN server returned its seven public options with temporary PKI. Adding a push route and a client limit returned nine options. The role variation is recorded separately. No client connection or SSTP test.

### Source 1360

**local-mismatch** · [VyOS rolling 2026.12.24-0014 VPN settings trial 1](../../fixtures/captures/vyos/vpn-policy/trial-1/provenance.json)

The selection after adding a passive TLS role was incomplete. This trial did not identify which line was absent or establish the cause. The host recorded a partial result.

### Source 1361

**local-readback** · [VyOS rolling 2026.12.24-0014 VPN settings trial 1](../../fixtures/captures/vyos/vpn-policy/trial-1/provenance.json)

Two standalone IPsec prefix pools with DNS servers and two explicit start and stop ranges returned their public settings across IPv4 and IPv6. No remote-access connection, address allocation or authentication was exercised.

### Source 1362

**local-rejection** · [VyOS rolling 2026.12.24-0014 OpenVPN role trial 2](../../fixtures/captures/vyos/vpn-policy/trial-2/provenance.json)

Adding an explicit passive TLS role to the certificate-only server produced the client-server mode diagnostic and left all seven selected lines unchanged. This applies to the tested OpenVPN case only.

### Source 1363

**local-readback** · [VyOS rolling 2026.12.24-0014 OpenVPN role trial 2](../../fixtures/captures/vyos/vpn-policy/trial-2/provenance.json)

OpenVPN returned the passive role together with a TLS authentication key reference. Removing those two settings restored the original seven public server lines. Temporary keys stayed in the guest. No client session or SSTP test.

### Source 1364

**local-operation** · [VyOS rolling 2026.12.24-0014 packet monitor trial 1](../../fixtures/captures/vyos/packet-monitor/trial-1/provenance.json)

Two foreground filters counted six and four packets during each mixed ICMP test. Both save commands matched those counts and the guest checked the endpoints in both directions. Zero kernel drops. No packet data retained.

### Source 1451

**local-incomplete** · [VyOS rolling 2026.12.24-0014 nested configuration trial 1](../../fixtures/captures/vyos/brace/trial-1.json)

A guest timeout ended the comparison of nested configuration and set commands. The stage was not recorded. No commit or configuration readback was confirmed.

### Source 1452

**local-incomplete** · [VyOS rolling 2026.12.24-0014 nested configuration trial 2](../../fixtures/captures/vyos/brace/trial-2.json)

The signed ISO verified. Boot timed out before a login was observed. Host sleep overlapped the run. No commands were tested on this guest.

### Source 1456

**local-readback** · [VyOS rolling 2026.12.24-0014 nested configuration trial 3](../../fixtures/captures/vyos/brace/trial-3.json)

After commit both live configuration views preserved seven selected paths. The command list left the NTP address unquoted. Offline comparison used the same saved outputs. No reboot, forwarding or clock synchronization claim.

### Source 1564

**local-commit** · [VyOS 2026.12.24-0014 rolling OpenConfig BGP](../../fixtures/captures/vyos/openconfig-bgp/provenance.json)

Committed the translated IPv4 peer and then a separate IPv6 peer on the same isolated router.

### Source 1565

**local-readback** · [VyOS 2026.12.24-0014 rolling OpenConfig BGP](../../fixtures/captures/vyos/openconfig-bgp/observations.json)

Two reads matched after each commit, first seven commands and then nine. Both unicast families survived without extra peer controls. No live peer, expiry or restart test.

### Source 1579

**local-commit** · [VyOS 2026.12.24-0014 rolling translated BGP filters](../../fixtures/captures/vyos/openconfig-filters/provenance.json)

One isolated guest committed twenty IPv4 statements translated from IOS XE through OpenConfig. A second commit added eighteen IPv6 statements, sharing the original local AS and router ID.

### Source 1580

**local-readback** · [VyOS 2026.12.24-0014 rolling translated BGP filters](../../fixtures/captures/vyos/openconfig-filters/observations.json)

Two configuration reads after each commit retained all 20 and then 38 commands, including explicit import and export on each family. No peering, forwarding or restart claim.

### Source 1581

**local-incomplete** · [VyOS 2026.12.24-0014 rolling BGP transit trial 1](../../fixtures/captures/vyos/bgp-transit/trial-1/provenance.json)

The test peer failed while handling BGP updates after the first successful 50-command readback. No route exchange or traffic result was recorded.

### Source 1582

**local-commit** · [VyOS 2026.12.24-0014 rolling BGP transit trial 2](../../fixtures/captures/vyos/bgp-transit/trial-2/provenance.json)

VyOS committed the 38 translated policy and neighbor commands plus twelve lab settings, then removed and restored two local BGP network statements.

### Source 1583

**local-readback** · [VyOS 2026.12.24-0014 rolling BGP transit trial 2](../../fixtures/captures/vyos/bgp-transit/trial-2/observations.json)

The initial, reduced and restored configurations returned the exact expected sets of 50, 48 and 50 commands.

### Source 1584

**local-control-plane** · [VyOS 2026.12.24-0014 rolling BGP transit trial 2](../../fixtures/captures/vyos/bgp-transit/trial-2/observations.json)

The IPv4 and IPv6 peers each sent two routes. Only the permitted route entered each BGP table. The peer saw only the permitted local export per family, then its withdrawal and return.

### Source 1585

**local-software-forwarding** · [VyOS 2026.12.24-0014 rolling BGP transit trial 2](../../fixtures/captures/vyos/bgp-transit/trial-2/observations.json)

Across four stages, all 64 control packets arrived. Both permitted destinations received eight packets each while advertised and after restoration, zero before advertisement and during withdrawal. Neither blocked destination received traffic.

### Source 1617

**local-readback** · [VyOS rolling 2026.12.24-0014 inbound route limits trial 1](../../fixtures/captures/vyos/bgp-limits/trial-1/readback.set)

VyOS returned both one-prefix limits and the two related Ethernet addresses. The guest did not learn either advertised route in the last sample.

### Source 1618

**local-incomplete** · [VyOS rolling 2026.12.24-0014 inbound route limits trial 1](../../fixtures/captures/vyos/bgp-limits/trial-1/progress.txt)

Both sessions connected. Neither first route appeared in the final BGP or kernel table sample. The trial stopped before overflow. The cause remains open.

### Source 1619

**local-readback** · [VyOS rolling 2026.12.24-0014 inbound route limits trial 2](../../fixtures/captures/vyos/bgp-limits/trial-2/readback.set)

All 32 commands returned, including both receive limits and the explicit import and export filters generated from the IOS XE example through OpenConfig.

### Source 1620

**local-control-plane** · [VyOS rolling 2026.12.24-0014 inbound route limits trial 2](../../fixtures/captures/vyos/bgp-limits/trial-2/observations.json)

Each session retained one route across a repeated announcement. On a second distinct IPv4 prefix the peer received Cease 6/1 and only the IPv4 path disappeared. Repeating with IPv6 cleared the remaining route. No packet test.

### Source 1623

**documented** · [VyOS rolling explicit eBGP policy requirement](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html)

The process setting requires an explicit policy in each direction on external sessions. A prefix limit alone is not a filter. Check the running default and both address families on each release.

### Source 1624

**local-incomplete** · [VyOS rolling 2026.12.24-0014 unfiltered eBGP diagnosis](../../fixtures/captures/vyos/bgp-limits/policy-first/progress.txt)

Each neighbor was established before the first advertisement. The next sample showed one update received per peer and neither still established. The probe ended before the repeat. The backend did not require explicit eBGP policy.

### Source 1625

**local-readback** · [VyOS 2026.12.24-0014 eBGP filter comparison](../../fixtures/captures/vyos/bgp-limits/policy/progress.txt)

Three complete settings readbacks match the original configuration, the explicit eBGP policy requirement and the addition of only an IPv4 import filter. The fourth phase timed out before readback.

### Source 1626

**local-control-plane** · [VyOS 2026.12.24-0014 eBGP filter comparison](../../fixtures/captures/vyos/bgp-limits/policy/observations.json)

With the requirement off, both routes appeared and the test peer received both prefixes back. Requiring filters prevented both imports. Attaching an IPv4 import map admitted only IPv4. Both sessions received updates at each stage.

### Source 1627

**local-readback** · [VyOS 2026.12.24-0014 eBGP import filters on both sessions](../../fixtures/captures/vyos/bgp-limits/policy-dual/import46.set)

On a fresh guest all 23 commands came back, including both import maps, the explicit eBGP policy requirement and each receive limit.

### Source 1628

**local-control-plane** · [VyOS 2026.12.24-0014 eBGP import filters on both sessions](../../fixtures/captures/vyos/bgp-limits/policy-dual/observations.json)

Both sessions received one route and a repeat. Both routes appeared in the BGP and kernel tables. The outgoing filter requirement remained unsatisfied on both sessions. No packet delivery test here.

### Source 1651

**documented** · [VyOS bridge member definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in)

The isolated option belongs to an individual bridge member. It does not create Cisco primary or secondary VLAN relationships. Check live bridge flags and restore behavior after a restart.

### Source 1653

**local-readback** · [VyOS rolling 2026.12.24-0014 bridge isolation](../../fixtures/captures/vyos/bridgeisolation/trial-1.json)

After each of four commits the guest checked br70 membership and the expected set of isolated ports before sending pings. Only per-member isolation was tested.

### Source 1654

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 bridge isolation](../../fixtures/captures/vyos/bridgeisolation/trial-1.json)

One IPv4 ping in each direction passed with neither or just one member isolated. Both failed with two isolated members and both passed after removing isolation.

### Source 1675

**documented** · [VyOS rolling bridge IP settings](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)

Check ARP replies and reverse-path policy separately on a bridge and its VLAN interfaces. Local proxy ARP can answer for a client on the same subnet independently of ordinary proxy ARP.

### Source 1676

**local-mismatch** · [VyOS rolling 2026.12.24-0014 local proxy ARP first pings](../../fixtures/captures/vyos/bridgeproxy/trial-1.json)

Both clients reached the gateway. Neither reached the other before or after local proxy ARP. With it enabled only one of two first pings arrived. One probe cannot determine steady-state reachability.

### Source 1677

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 isolated clients with local proxy ARP repeated measurements](../../fixtures/captures/vyos/bridgeproxy/trial-2.json)

Peer pings arrived 0 of 6 before, 5 of 6 with local proxy ARP and 0 of 6 after removal. Both clients learned the bridge MAC for their peer only while enabled. All 18 gateway pings arrived. First peer ping missed with proxy enabled, so the trial retains a mismatch.

### Source 1740

**local-incomplete** · [VyOS 2026.12.24 CDP rollback trial 1](../../fixtures/captures/discovery/vyos-1.json)

The first run stopped at a configuration difference after removing CDP. It recorded both protocol versions before removal. The post-removal behavior was unmeasured.

### Source 1741

**local-control-plane** · [VyOS 2026.12.24 CDP rollback trial 2](../../fixtures/captures/discovery/vyos-2.json)

The Ethernet peer observed LLDP in all four control windows. VyOS learned and answered CDPv1 and CDPv2 when enabled. Both entries were gone at the 22 second checks. No CDP neighbor or reply was seen before activation or after removal.

### Source 1742

**local-mismatch** · [VyOS 2026.12.24 CDP rollback trial 2](../../fixtures/captures/discovery/vyos-2.json)

Removing only the CDP child left an empty legacy-protocols container. Explicitly removing the empty container restored the expected command tree in the subsequent location test.

### Source 1743

**local-readback** · [VyOS 2026.12.24 management address and LLDP-MED coordinates](../../fixtures/captures/discovery/vyos-2.json)

The Ethernet address, management address, latitude, longitude, altitude and datum matched the six input commands after commit. The trial did not inspect location advertisements or emergency calls.

### Source 1758

**local-readback** · [VyOS rolling 2026.12.24 OSPFv2 path limit](../../fixtures/captures/ospf-paths/vyos-1.json)

Both VyOS and FRR returned limits 2, 1, 4 and 64, then omitted the setting after its removal. No neighbor or forwarding trial.

### Source 1759

**local-mismatch** · [VyOS rolling 2026.12.24 OSPFv2 cleanup](../../fixtures/captures/ospf-paths/vyos-1.json)

Removing the OSPF process left an empty set protocols line that was absent at startup. No final FRR query. Keep this extra line visible during comparison.

### Source 1772

**local-operation** · [VyOS rolling 2026.12.24-0014 directional captures](../../fixtures/captures/vyos/packet-directions/trial-1/provenance.json)

IPv4 and IPv6 foreground counts matched three and two packets. Saved captures verified three IPv4 replies and two IPv6 requests with zero reverse packets and zero drops. Temporary files deleted. No persistent setting tested.

### Source 1786

**local-readback** · [VyOS 2026.12.24-0014 rolling NTP server settings](../../fixtures/captures/vyos/ntp-review/settings.json)

Two reads per step confirmed the transport port, peer options, pool, NTS flag, client prefixes, stratum, leap policy and loopback bindings. The service stayed active through those changes. No upstream was reachable.

### Source 1787

**local-rejection** · [VyOS 2026.12.24-0014 rolling NTP commit checks](../../fixtures/captures/vyos/ntp-review/settings.json)

A peer using PTP without the global transport and three explicit timestamp filters were rejected. Both reads after each rejection kept the previous configuration.

### Source 1788

**local-mismatch** · [VyOS 2026.12.24-0014 rolling NTP timestamp recovery](../../fixtures/captures/vyos/ntp-review/recovery.json)

The guest saved eth0 timestamping both alone and with receive-filter none. Both times chrony stopped responding and recovered after removal. The wildcard left chrony responsive. Physical timestamps and clock accuracy remain unverified.

### Source 1802

**local-incomplete** · [VyOS 2026.12.24-0014 generic rolling ISO](../../fixtures/captures/vyos/cloud/manifest.json)

The signed live ISO manifest lists 791 packages and no cloud-init package. Use a cloud-init-enabled image to test first boot, save and restart.

### Source 1803

**documented** · [VyOS 1.5 cloud-init NoCloud](https://docs.vyos.io/en/1.5/automation/cloud-init.html#nocloud)

The cloud image build and seed file are separate deployment inputs. Verify the ordered command payload on first boot and confirm settings survive removal of the seed.

### Source 1833

**local-readback** · [2026.12.24-0014-rolling named firewall lists from IOS](../../fixtures/captures/vyos/acl-review/observations.json)

The guest committed 11 IPv4 commands, then 11 IPv6 commands. Both final readings mapped back to the same OpenConfig definitions. The lists remained unattached. No packet or reboot test.

### Source 1845

**local-readback** · [VyOS 2026.12.24-0014 rolling ICMPv6 types and codes](../../fixtures/captures/vyos/icmp-review/observations.json)

The guest committed 23 commands and returned all 23 twice. Both reads preserved the OpenConfig definition, including codes zero and four. The named list was unattached. No forwarding test.

### Source 1897

**local-readback** · [VyOS rolling 2026.12.24-0014 Ethernet split horizon](../../fixtures/captures/vyos/rip-horizon/running-readback.set)

The signed guest returned all 37 candidate statements, including both IPv4 split horizon choices and the two partner policies. Only the matched commands and quote placement were retained.

### Source 1898

**local-control-plane** · [VyOS rolling 2026.12.24-0014 Ethernet poison reverse](../../fixtures/captures/vyos/rip-horizon/trial.json)

With two private links, the partner saw its own learned route return at metric 16 on eth0 and its other route at a usable metric on eth2. The two learned routes used the expected Ethernet ports. The denied route stayed out of the sampled table. No forwarding or RIPng claim.

### Source 1899

**documented** · [VyOS rolling RIPng split horizon structure](https://github.com/vyos/vyos-1x/blob/rolling/src/conf_mode/protocols_ripng.py)

The RIPng interface model shares split horizon options with IPv4. Its validator rejects setting disable and poison reverse together. Verify generated FRR syntax and updates separately on the target image.

### Source 1979

**local-readback** · [VyOS rolling 2026.12.24-0014 NAT source exemption](../../fixtures/captures/vyos/nat44-exempt/running-readback.set)

The committed settings matched 14 commands including a host exclusion at rule 10, subnet masquerade at rule 110 and inbound TCP forwarding at rule 210.

### Source 1980

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 NAT source exemption](../../fixtures/captures/vyos/nat44-exempt/trial-1.json)

Three TCP request and reply exchanges passed on two virtual Ethernet segments. The exempt source kept its address, another client used the WAN address and port 8443 reached the server on 2443.

### Source 1981

**local-readback** · [VyOS rolling 2026.12.24-0014 NAT port boundaries](../../fixtures/captures/vyos/nat44-ports/running-readback.set)

All 26 statements matched after commit, including a route to the partner network, a TCP and UDP port range with a separate single port, a disabled port forward and an active redirect.

### Source 1982

**local-software-forwarding** · [VyOS rolling 2026.12.24-0014 NAT port boundaries](../../fixtures/captures/vyos/nat44-ports/trial-1.json)

Seven TCP and three UDP exchanges passed across two internal Ethernet segments. Nine tested source selection, including eight using the route to 203.0.113.0/24. The tenth tested the inbound redirect. The missing inbound mapping on port 8444 was checked offline only.
