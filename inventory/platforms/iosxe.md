# Autonomous IOS XE 17.x

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxe.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/) for routing. Check Catalyst hardware for switching.

Of 212 feature families, **174** have primary examples, **158** have strict offline cases and **85** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| T | 8 | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| V | 79 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 68 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 19 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 6 | Unresolved applicability or lab path. Do not assume support. |
| - | 32 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 383](#source-383) · [local-readback 504](#source-504) · [local-readback 530](#source-530) · [local-readback 591](#source-591) · [local-readback 1912](#source-1912) | [Path](../schema/search.md#match-iosxe-hostname) | [Vector 3](../../fixtures/typed/iosxe.json#L1729) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | [local-readback 1137](#source-1137) · [local-readback 1178](#source-1178) | [Path](../schema/search.md#match-iosxe-domain-and-resolver) | [Vector 2](../../fixtures/typed/iosxe.json#L1768) · [Strict 4](../../fixtures/research/iosxe.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | [local-readback 1393](#source-1393) | [Path](../schema/search.md#match-iosxe-banners) | [Vector 2](../../fixtures/typed/iosxe.json#L1825) · [Strict 3](../../fixtures/research/iosxe.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | [local-readback 1138](#source-1138) · [local-readback 1179](#source-1179) | [Path](../schema/search.md#match-iosxe-clock) | [Strict 1](../../fixtures/research/iosxe.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [local-readback 1139](#source-1139) · [local-readback 1180](#source-1180) | [Path](../schema/search.md#match-iosxe-ntp) | [Vector 5](../../fixtures/typed/iosxe.json#L2057) · [Strict 1](../../fixtures/research/iosxe.json#L143) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | — | [Path](../schema/search.md#match-iosxe-ptp-and-synce) | [Plan 4](../../fixtures/hardware/iosxe.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | [local-readback 1353](#source-1353) | — | [Strict 1](../../fixtures/research/iosxe.json#L997) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | [local-readback 1350](#source-1350) | [Path](../schema/search.md#match-iosxe-console-and-vty) | [Vector 3](../../fixtures/typed/iosxe.json#L4558) · [Strict 4](../../fixtures/research/iosxe.json#L934) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | [local-readback 1394](#source-1394) | [Path](../schema/search.md#match-iosxe-local-users-and-rbac) | [Strict 1](../../fixtures/research/iosxe.json#L1018) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | [documented 954](#source-954) · [local-readback 1328](#source-1328) · [local-mismatch 1329](#source-1329) · [local-readback 1333](#source-1333) · [local-mismatch 1334](#source-1334) | [Path](../schema/search.md#match-iosxe-aaa-method-lists) | [Strict 24](../../fixtures/research/iosxe.json#L1025) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | [local-incomplete 784](#source-784) · [local-rejection 785](#source-785) · [local-readback 791](#source-791) | [Path](../schema/search.md#match-iosxe-radius) | [Strict 5](../../fixtures/research/iosxe.json#L2299) · [Inspect 1](../../fixtures/research/iosxe.json#L101) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | [local-incomplete 784](#source-784) · [local-rejection 785](#source-785) · [local-readback 791](#source-791) | [Path](../schema/search.md#match-iosxe-tacacs) | [Strict 4](../../fixtures/research/iosxe.json#L1039) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | [local-mismatch 1141](#source-1141) · [local-mismatch 1182](#source-1182) · [local-readback 1349](#source-1349) | [Path](../schema/search.md#match-iosxe-ssh) | [Vector 5](../../fixtures/typed/iosxe.json#L1953) · [Strict 1](../../fixtures/research/iosxe.json#L339) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | — | [Path](../schema/search.md#match-iosxe-tls-and-trust) | [Strict 2](../../fixtures/research/iosxe.json#L444) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | [local-readback 1395](#source-1395) | [Path](../schema/search.md#match-iosxe-file-services) | [Strict 2](../../fixtures/research/iosxe.json#L2243) · [Inspect 1](../../fixtures/research/iosxe.json#L1046) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | [Path](../schema/search.md#match-iosxe-redundancy) | [Strict 1](../../fixtures/research/iosxe.json#L1361) · [Plan 1](../../fixtures/hardware/iosxe.json#L75) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | — | [Path](../schema/search.md#match-iosxe-boot-and-upgrade) | [Strict 3](../../fixtures/research/iosxe.json#L1053) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | [local-readback 1147](#source-1147) · [local-readback 1187](#source-1187) | [Path](../schema/search.md#match-iosxe-configuration-transactions) | [Strict 5](../../fixtures/research/iosxe.json#L1060) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | [local-readback 1397](#source-1397) | — | [Strict 7](../../fixtures/research/iosxe.json#L451) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | — | — | [Vector 5](../../fixtures/typed/iosxe.json#L6003) · [Strict 4](../../fixtures/research/iosxe.json#L1277) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | [documented 1422](#source-1422) · [documented 1423](#source-1423) · [local-incomplete 1426](#source-1426) · [local-incomplete 1428](#source-1428) · [local-incomplete 1688](#source-1688) · [local-incomplete 1689](#source-1689) | [Path](../schema/search.md#match-iosxe-licensing) | [Vector 2](../../fixtures/typed/iosxe.json#L4859) · [Strict 17](../../fixtures/research/iosxe.json#L1284) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | T | [vendor-pass 12](#source-12) | — | [Strict 1](../../fixtures/research/iosxe.json#L367) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-iosxe-restconf) | [Strict 1](../../fixtures/research/iosxe.json#L374) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | [local-rejection 1399](#source-1399) | — | [Strict 8](../../fixtures/research/iosxe.json#L507) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | P | — | — | [Strict 1](../../fixtures/research/iosxe.json#L514) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | [local-readback 1398](#source-1398) | — | [Strict 12](../../fixtures/research/iosxe.json#L500) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | [local-readback 1140](#source-1140) · [local-readback 1181](#source-1181) · [local-incomplete 1911](#source-1911) · [local-readback 1912](#source-1912) · [local-incomplete 1918](#source-1918) · [local-incomplete 1919](#source-1919) · [local-incomplete 1920](#source-1920) · [local-operation 1921](#source-1921) · [local-readback 1934](#source-1934) · [local-readback 1959](#source-1959) · [local-readback 1984](#source-1984) | [Path](../schema/search.md#match-iosxe-syslog) | [Vector 3](../../fixtures/typed/iosxe.json#L2018) · [Strict 4](../../fixtures/research/iosxe.json#L157) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | [local-readback 1335](#source-1335) · [local-incomplete 1911](#source-1911) · [local-readback 1912](#source-1912) · [local-incomplete 1918](#source-1918) · [local-incomplete 1919](#source-1919) · [local-incomplete 1920](#source-1920) · [local-operation 1921](#source-1921) · [local-readback 1934](#source-1934) · [local-readback 1959](#source-1959) · [local-readback 1984](#source-1984) | [Path](../schema/search.md#match-iosxe-snmp) | [Vector 2](../../fixtures/typed/iosxe.json#L1799) · [Strict 14](../../fixtures/research/iosxe.json#L346) · [Inspect 1](../../fixtures/research/iosxe.json#L150) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | — | [Path](../schema/search.md#match-iosxe-netflow-and-ipfix) | [Strict 5](../../fixtures/research/iosxe.json#L73) | Records, exporters, caches, sampling, templates and direction |
| sFlow | ? | [caveat 1033](#source-1033) | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | — | [Path](../schema/search.md#match-iosxe-span-and-erspan) | [Strict 3](../../fixtures/research/iosxe.json#L479) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | V | [caveat 1087](#source-1087) · [local-mismatch 1400](#source-1400) · [documented 1424](#source-1424) · [caveat 1425](#source-1425) · [local-mismatch 1427](#source-1427) · [local-incomplete 1902](#source-1902) · [local-operation 1903](#source-1903) | — | [Inspect 15](../../fixtures/research/iosxe.json#L472) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | [local-readback 927](#source-927) · [caveat 951](#source-951) · [local-readback 1703](#source-1703) · [local-mismatch 1705](#source-1705) | [Path](../schema/search.md#match-iosxe-active-probes) | [Strict 10](../../fixtures/research/iosxe.json#L458) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | — | — | [Strict 3](../../fixtures/research/iosxe.json#L465) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | [Path](../schema/search.md#match-iosxe-environmental-alarms) | [Plan 2](../../fixtures/hardware/iosxe.json#L84) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | [local-readback 927](#source-927) | [Path](../schema/search.md#match-iosxe-ethernet-identity) | [Vector 3](../../fixtures/typed/iosxe.json#L2214) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 1352](#source-1352) | [Path](../schema/search.md#match-iosxe-administrative-state) | [Vector 2](../../fixtures/typed/iosxe.json#L2271) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | — | [Path](../schema/search.md#match-iosxe-frame-size) | [Vector 3](../../fixtures/typed/iosxe.json#L2157) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [documented 1634](#source-1634) | [Path](../schema/search.md#match-iosxe-port-speed-and-duplex) | [Plan 6](../../fixtures/hardware/iosxe.json#L21) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | [caveat 63](#source-63) | [Path](../schema/search.md#match-iosxe-optics-and-phy) | [Plan 2](../../fixtures/hardware/iosxe.json#L129) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | [documented 1632](#source-1632) · [documented 1825](#source-1825) · [documented 1826](#source-1826) | [Path](../schema/search.md#match-iosxe-ethernet-pause) | [Plan 8](../../fixtures/hardware/iosxe.json#L93) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-iosxe-breakout-and-lanes) | [Plan 4](../../fixtures/hardware/iosxe.json#L30) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | — | [Path](../schema/search.md#match-iosxe-poe) | [Plan 4](../../fixtures/hardware/iosxe.json#L12) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | [caveat 782](#source-782) | [Path](../schema/search.md#match-iosxe-chassis-and-stacking) | [Strict 18](../../fixtures/research/iosxe.json#L3958) · [Plan 5](../../fixtures/hardware/iosxe.json#L39) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | [local-readback 1703](#source-1703) · [local-rejection 1704](#source-1704) · [local-mismatch 1705](#source-1705) | [Path](../schema/search.md#match-iosxe-link-detection) | [Strict 20](../../fixtures/research/iosxe.json#L647) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 383](#source-383) · [local-readback 530](#source-530) · [local-readback 591](#source-591) · [local-readback 709](#source-709) · [local-readback 1152](#source-1152) · [local-readback 1193](#source-1193) | [Path](../schema/search.md#match-iosxe-loopback) | [Strict 1](../../fixtures/research/iosxe.json#L962) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | V | [documented 435](#source-435) · [documented 436](#source-436) · [local-incomplete 497](#source-497) · [local-readback 504](#source-504) · [local-readback 530](#source-530) · [local-readback 591](#source-591) · [documented 1257](#source-1257) · [documented 1258](#source-1258) · [local-readback 1267](#source-1267) · [local-readback 1270](#source-1270) · [local-readback 1271](#source-1271) · [local-control-plane 1272](#source-1272) · [local-software-forwarding 1273](#source-1273) | [Path](../schema/search.md#match-iosxe-ethernet-wan) | [Strict 7](../../fixtures/research/iosxe.json#L1571) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | V | [local-readback 504](#source-504) · [local-readback 530](#source-530) · [local-readback 591](#source-591) · [local-readback 602](#source-602) · [local-readback 612](#source-612) · [local-incomplete 613](#source-613) · [local-readback 619](#source-619) · [local-readback 709](#source-709) · [local-readback 1271](#source-1271) · [local-control-plane 1507](#source-1507) · [local-software-forwarding 1837](#source-1837) · [local-readback 1912](#source-1912) | — | [Strict 1](../../fixtures/research/iosxe.json#L1067) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | T | [vendor-pass 12](#source-12) · [caveat 13](#source-13) · [documented 90](#source-90) · [local-readback 1505](#source-1505) · [local-incomplete 1506](#source-1506) · [local-control-plane 1507](#source-1507) · [local-readback 1922](#source-1922) · [local-incomplete 1923](#source-1923) · [local-incomplete 1924](#source-1924) · [local-readback 1925](#source-1925) · [local-software-forwarding 1926](#source-1926) · [local-readback 1927](#source-1927) · [local-software-forwarding 1928](#source-1928) · [local-readback 1930](#source-1930) · [local-readback 1932](#source-1932) · [local-software-forwarding 1933](#source-1933) · [local-readback 1944](#source-1944) · [local-software-forwarding 1945](#source-1945) · [local-readback 1946](#source-1946) · [local-software-forwarding 1947](#source-1947) · [local-readback 1948](#source-1948) · [local-software-forwarding 1949](#source-1949) | [Path](../schema/search.md#match-iosxe-802-1q-subinterfaces) | [Vector 4](../../fixtures/typed/iosxe.json#L1361) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | [documented 91](#source-91) · [documented 1257](#source-1257) · [documented 1258](#source-1258) · [documented 1259](#source-1259) · [local-readback 1267](#source-1267) · [local-readback 1270](#source-1270) | [Path](../schema/search.md#match-iosxe-qinq-and-evc) | [Vector 1](../../fixtures/typed/iosxe.json#L1449) · [Strict 8](../../fixtures/research/iosxe.json#L1921) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | P | [documented 958](#source-958) | [Path](../schema/search.md#match-iosxe-port-aggregation) | [Vector 1](../../fixtures/typed/iosxe.json#L2971) · [Strict 1](../../fixtures/research/iosxe.json#L1809) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | P | [documented 958](#source-958) | [Path](../schema/search.md#match-iosxe-lacp) | [Vector 2](../../fixtures/typed/iosxe.json#L2927) · [Strict 11](../../fixtures/research/iosxe.json#L1802) · [Inspect 1](../../fixtures/research/iosxe.json#L59) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | P | — | [Path](../schema/search.md#match-iosxe-vlan-database) | [Vector 3](../../fixtures/typed/iosxe.json#L2623) · [Strict 1](../../fixtures/research/iosxe.json#L52) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | P | [documented 1411](#source-1411) | [Path](../schema/search.md#match-iosxe-access-vlan) | [Vector 3](../../fixtures/typed/iosxe.json#L2642) · [Strict 7](../../fixtures/research/iosxe.json#L4525) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | P | — | [Path](../schema/search.md#match-iosxe-trunk-vlans) | [Vector 9](../../fixtures/typed/iosxe.json#L2740) · [Strict 1](../../fixtures/research/iosxe.json#L1816) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | P | — | [Path](../schema/search.md#match-iosxe-svi-and-irb) | [Strict 1](../../fixtures/research/iosxe.json#L164) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | P | — | [Path](../schema/search.md#match-iosxe-vtp-and-dtp) | [Strict 8](../../fixtures/research/iosxe.json#L528) | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | [documented 1646](#source-1646) | [Path](../schema/search.md#match-iosxe-private-vlan) | [Strict 7](../../fixtures/research/iosxe.json#L542) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | P | [documented 1649](#source-1649) | [Path](../schema/search.md#match-iosxe-bridging-and-fdb) | [Vector 3](../../fixtures/typed/iosxe.json#L4071) · [Strict 20](../../fixtures/research/iosxe.json#L1515) · [Inspect 1](../../fixtures/research/iosxe.json#L1074) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | P | — | [Path](../schema/search.md#match-iosxe-stp) | [Strict 3](../../fixtures/research/iosxe.json#L563) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | P | [documented 1281](#source-1281) · [documented 1861](#source-1861) · [documented 1867](#source-1867) · [documented 1869](#source-1869) | [Path](../schema/search.md#match-iosxe-stp-edge-protection) | [Vector 1](../../fixtures/typed/iosxe.json#L2993) · [Strict 40](../../fixtures/research/iosxe.json#L3573) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | H | — | — | [Plan 14](../../fixtures/hardware/iosxe.json#L633) | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | [documented 896](#source-896) | [Path](../schema/search.md#match-iosxe-storm-control) | [Strict 1](../../fixtures/research/iosxe.json#L556) · [Plan 3](../../fixtures/hardware/iosxe.json#L345) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | T | [vendor-pass 12](#source-12) · [documented 1879](#source-1879) · [local-readback 1881](#source-1881) · [local-mismatch 1882](#source-1882) · [local-readback 1883](#source-1883) · [local-mismatch 1884](#source-1884) · [local-incomplete 1885](#source-1885) · [local-readback 1886](#source-1886) · [local-control-plane 1887](#source-1887) | [Path](../schema/search.md#match-iosxe-cdp) | [Strict 20](../../fixtures/research/iosxe.json#L941) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | [local-readback 1142](#source-1142) · [local-readback 1183](#source-1183) | [Path](../schema/search.md#match-iosxe-lldp) | [Vector 6](../../fixtures/typed/iosxe.json#L1851) · [Strict 10](../../fixtures/research/iosxe.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | P | [caveat 782](#source-782) | [Path](../schema/search.md#match-iosxe-multichassis-aggregation) | [Strict 1](../../fixtures/research/iosxe.json#L1291) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | ? | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | — | [Path](../schema/search.md#match-iosxe-port-security) | [Strict 8](../../fixtures/research/iosxe.json#L570) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | [documented 954](#source-954) · [caveat 955](#source-955) · [documented 1412](#source-1412) · [caveat 1413](#source-1413) · [caveat 1414](#source-1414) | [Path](../schema/search.md#match-iosxe-802-1x-and-mab) | [Vector 3](../../fixtures/typed/iosxe.json#L4172) · [Strict 33](../../fixtures/research/iosxe.json#L108) · [Inspect 2](../../fixtures/research/iosxe.json#L115) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | P | — | [Path](../schema/search.md#match-iosxe-dhcp-snooping) | [Strict 2](../../fixtures/research/iosxe.json#L1480) · [Inspect 2](../../fixtures/research/iosxe.json#L136) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | — | [Path](../schema/search.md#match-iosxe-arp-inspection-and-ip-source-guard) | [Strict 22](../../fixtures/research/iosxe.json#L1487) · [Inspect 1](../../fixtures/research/iosxe.json#L591) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Strict 2](../../fixtures/research/iosxe.json#L598) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | V | [documented 58](#source-58) · [local-mismatch 1143](#source-1143) · [local-mismatch 1184](#source-1184) · [local-readback 1351](#source-1351) | [Path](../schema/search.md#match-iosxe-global-ipv4-routing) | [Vector 2](../../fixtures/typed/iosxe.json#L1309) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | [documented 59](#source-59) · [local-readback 1144](#source-1144) · [local-readback 1185](#source-1185) · [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-global-ipv6-unicast-routing) | [Vector 2](../../fixtures/typed/iosxe.json#L1335) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 383](#source-383) · [local-readback 504](#source-504) · [local-readback 530](#source-530) · [local-readback 591](#source-591) · [local-readback 602](#source-602) · [local-readback 612](#source-612) · [local-readback 619](#source-619) · [local-readback 709](#source-709) · [local-readback 927](#source-927) · [local-readback 1157](#source-1157) · [local-readback 1197](#source-1197) · [local-readback 1271](#source-1271) · [local-readback 1505](#source-1505) · [local-incomplete 1506](#source-1506) · [local-control-plane 1507](#source-1507) · [local-readback 1912](#source-1912) · [local-readback 1922](#source-1922) · [local-readback 1925](#source-1925) · [local-readback 1927](#source-1927) · [local-readback 1930](#source-1930) · [local-readback 1932](#source-1932) · [local-readback 1934](#source-1934) · [local-readback 1944](#source-1944) · [local-readback 1946](#source-1946) · [local-readback 1948](#source-1948) · [local-readback 1959](#source-1959) · [local-readback 1984](#source-1984) · [local-software-forwarding 1985](#source-1985) | [Path](../schema/search.md#match-iosxe-ipv4-addressing) | [Vector 3](../../fixtures/typed/iosxe.json#L2309) · [Strict 2](../../fixtures/research/iosxe.json#L2838) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [local-readback 764](#source-764) · [local-mismatch 1158](#source-1158) · [local-mismatch 1198](#source-1198) | [Path](../schema/search.md#match-iosxe-ipv6-addressing) | [Vector 2](../../fixtures/typed/iosxe.json#L2372) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | [local-mismatch 1159](#source-1159) · [local-mismatch 1199](#source-1199) · [local-readback 1354](#source-1354) | [Path](../schema/search.md#match-iosxe-neighbor-discovery) | [Strict 6](../../fixtures/research/iosxe.json#L1200) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | H | [documented 1041](#source-1041) | — | [Plan 7](../../fixtures/hardware/iosxe.json#L390) | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 383](#source-383) · [local-readback 1922](#source-1922) · [local-readback 1925](#source-1925) · [local-software-forwarding 1926](#source-1926) · [local-readback 1927](#source-1927) · [local-software-forwarding 1928](#source-1928) · [local-incomplete 1929](#source-1929) · [local-readback 1930](#source-1930) · [local-readback 1932](#source-1932) · [local-software-forwarding 1933](#source-1933) · [local-readback 1944](#source-1944) · [local-software-forwarding 1945](#source-1945) · [local-readback 1946](#source-1946) · [local-software-forwarding 1947](#source-1947) · [local-readback 1948](#source-1948) · [local-software-forwarding 1949](#source-1949) | [Path](../schema/search.md#match-iosxe-vrf-and-route-leaking) | [Vector 8](../../fixtures/typed/iosxe.json#L2414) · [Strict 2](../../fixtures/research/iosxe.json#L3) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | T | [vendor-pass 12](#source-12) · [local-readback 602](#source-602) · [local-incomplete 603](#source-603) · [local-readback 612](#source-612) · [local-incomplete 613](#source-613) · [local-readback 619](#source-619) | [Path](../schema/search.md#match-iosxe-dhcp-server) | [Vector 1](../../fixtures/typed/iosxe.json#L3685) · [Strict 4](../../fixtures/research/iosxe.json#L619) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | [local-readback 1160](#source-1160) · [local-readback 1200](#source-1200) · [local-readback 1505](#source-1505) · [local-incomplete 1506](#source-1506) | [Path](../schema/search.md#match-iosxe-dhcp-relay) | [Vector 1](../../fixtures/typed/iosxe.json#L3388) · [Strict 2](../../fixtures/research/iosxe.json#L129) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | [local-readback 1164](#source-1164) · [local-readback 1204](#source-1204) · [local-readback 1774](#source-1774) · [local-rejection 1775](#source-1775) · [local-mismatch 1776](#source-1776) · [local-readback 1777](#source-1777) · [local-rejection 1778](#source-1778) · [local-mismatch 1779](#source-1779) | [Path](../schema/search.md#match-iosxe-dhcpv6) | [Vector 12](../../fixtures/typed/iosxe.json#L6629) · [Strict 19](../../fixtures/research/iosxe.json#L633) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | V | [local-readback 1396](#source-1396) | — | [Strict 3](../../fixtures/research/iosxe.json#L640) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | T | [vendor-pass 12](#source-12) | [Path](../schema/search.md#match-iosxe-fhrp-hsrp) | [Vector 4](../../fixtures/typed/iosxe.json#L1471) · [Strict 2](../../fixtures/research/iosxe.json#L381) | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | [local-mismatch 1161](#source-1161) · [local-mismatch 1201](#source-1201) · [local-readback 1355](#source-1355) | [Path](../schema/search.md#match-iosxe-fhrp-vrrp) | [Vector 2](../../fixtures/typed/iosxe.json#L1675) · [Strict 5](../../fixtures/research/iosxe.json#L395) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | P | — | [Path](../schema/search.md#match-iosxe-fhrp-glbp) | [Vector 3](../../fixtures/typed/iosxe.json#L1591) · [Strict 2](../../fixtures/research/iosxe.json#L409) | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | P | — | [Path](../schema/search.md#match-iosxe-anycast-gateway) | [Strict 2](../../fixtures/research/iosxe.json#L1158) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | T | [vendor-pass 12](#source-12) · [local-incomplete 1911](#source-1911) · [local-readback 1912](#source-1912) · [local-readback 1913](#source-1913) · [local-software-forwarding 1914](#source-1914) · [local-readback 1922](#source-1922) · [local-incomplete 1923](#source-1923) · [local-incomplete 1924](#source-1924) · [local-readback 1925](#source-1925) · [local-software-forwarding 1926](#source-1926) · [local-readback 1927](#source-1927) · [local-software-forwarding 1928](#source-1928) · [local-incomplete 1929](#source-1929) · [local-readback 1930](#source-1930) · [local-incomplete 1931](#source-1931) · [local-readback 1932](#source-1932) · [local-software-forwarding 1933](#source-1933) · [local-readback 1934](#source-1934) · [local-software-forwarding 1935](#source-1935) · [local-readback 1944](#source-1944) · [local-software-forwarding 1945](#source-1945) · [local-readback 1946](#source-1946) · [local-software-forwarding 1947](#source-1947) · [local-readback 1948](#source-1948) · [local-software-forwarding 1949](#source-1949) · [local-readback 1959](#source-1959) · [local-software-forwarding 1960](#source-1960) · [local-readback 1983](#source-1983) · [local-readback 1984](#source-1984) · [local-software-forwarding 1985](#source-1985) | [Path](../schema/search.md#match-iosxe-nat44) | [Strict 26](../../fixtures/research/iosxe.json#L38) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | [caveat 793](#source-793) · [local-readback 802](#source-802) · [local-mismatch 803](#source-803) · [local-rejection 804](#source-804) · [local-incomplete 816](#source-816) · [local-incomplete 824](#source-824) | [Path](../schema/search.md#match-iosxe-nat64-and-nptv6) | [Strict 11](../../fixtures/research/iosxe.json#L2390) · [Inspect 1](../../fixtures/research/iosxe.json#L668) | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | H | [documented 863](#source-863) · [documented 1404](#source-1404) | [Path](../schema/search.md#match-iosxe-carrier-grade-nat) | [Vector 2](../../fixtures/typed/iosxe.json#L4430) · [Strict 1](../../fixtures/research/iosxe.json#L2684) · [Plan 13](../../fixtures/hardware/iosxe.json#L138) | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | [local-readback 530](#source-530) · [local-incomplete 1088](#source-1088) · [local-incomplete 1094](#source-1094) · [local-incomplete 1095](#source-1095) · [local-incomplete 1096](#source-1096) | [Path](../schema/search.md#match-iosxe-reverse-path-validation) | [Vector 9](../../fixtures/typed/iosxe.json#L5782) · [Strict 6](../../fixtures/research/iosxe.json#L654) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [vendor-pass 12](#source-12) · [caveat 13](#source-13) · [local-readback 1145](#source-1145) · [local-mismatch 1146](#source-1146) · [local-readback 1186](#source-1186) | [Path](../schema/search.md#match-iosxe-icmp-and-path-discovery) | [Vector 14](../../fixtures/typed/iosxe.json#L3873) · [Strict 3](../../fixtures/research/iosxe.json#L661) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [local-incomplete 221](#source-221) · [local-incomplete 306](#source-306) · [local-incomplete 370](#source-370) · [local-readback 383](#source-383) · [local-readback 927](#source-927) · [local-readback 1298](#source-1298) · [local-control-plane 1299](#source-1299) · [local-software-forwarding 1300](#source-1300) · [local-readback 1703](#source-1703) · [local-readback 1912](#source-1912) · [local-readback 1922](#source-1922) · [local-readback 1925](#source-1925) · [local-software-forwarding 1926](#source-1926) · [local-readback 1927](#source-1927) · [local-software-forwarding 1928](#source-1928) · [local-readback 1930](#source-1930) · [local-readback 1932](#source-1932) · [local-software-forwarding 1933](#source-1933) · [local-readback 1934](#source-1934) · [local-software-forwarding 1935](#source-1935) · [local-readback 1944](#source-1944) · [local-software-forwarding 1945](#source-1945) · [local-readback 1946](#source-1946) · [local-software-forwarding 1947](#source-1947) · [local-readback 1948](#source-1948) | [Path](../schema/search.md#match-iosxe-static-routes) | [Vector 9](../../fixtures/typed/iosxe.json#L2572) · [Strict 20](../../fixtures/research/iosxe.json#L178) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | V | [local-mismatch 1151](#source-1151) · [local-readback 1191](#source-1191) · [local-mismatch 1192](#source-1192) | [Path](../schema/search.md#match-iosxe-policy-based-routing) | [Vector 3](../../fixtures/typed/iosxe.json#L3977) · [Strict 2](../../fixtures/research/iosxe.json#L45) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | — | — | [Strict 11](../../fixtures/research/iosxe.json#L682) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | [local-mismatch 1172](#source-1172) · [local-mismatch 1211](#source-1211) · [local-readback 1291](#source-1291) · [local-mismatch 1292](#source-1292) · [local-readback 1298](#source-1298) · [local-control-plane 1299](#source-1299) · [local-software-forwarding 1300](#source-1300) | [Path](../schema/search.md#match-iosxe-bfd) | [Strict 10](../../fixtures/research/iosxe.json#L689) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | [local-incomplete 497](#source-497) · [local-readback 504](#source-504) · [local-readback 1271](#source-1271) · [local-control-plane 1272](#source-1272) · [local-software-forwarding 1273](#source-1273) · [documented 1893](#source-1893) | [Path](../schema/search.md#match-iosxe-rip-and-ripng) | [Vector 4](../../fixtures/typed/iosxe.json#L4316) · [Strict 13](../../fixtures/research/iosxe.json#L696) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | V | [local-readback 1165](#source-1165) · [local-mismatch 1166](#source-1166) · [local-readback 1205](#source-1205) · [local-mismatch 1206](#source-1206) | [Path](../schema/search.md#match-iosxe-eigrp) | [Strict 8](../../fixtures/research/iosxe.json#L703) | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | T | [vendor-pass 12](#source-12) · [local-readback 709](#source-709) · [local-readback 1167](#source-1167) · [local-mismatch 1168](#source-1168) · [local-readback 1207](#source-1207) · [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-ospfv2) | [Vector 7](../../fixtures/typed/iosxe.json#L789) · [Strict 2](../../fixtures/research/iosxe.json#L17) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | [local-incomplete 762](#source-762) · [local-readback 764](#source-764) | [Path](../schema/search.md#match-iosxe-ospfv3) | [Vector 5](../../fixtures/typed/iosxe.json#L684) · [Strict 8](../../fixtures/research/iosxe.json#L710) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | [local-readback 1169](#source-1169) · [local-mismatch 1170](#source-1170) · [local-readback 1208](#source-1208) · [local-mismatch 1209](#source-1209) | [Path](../schema/search.md#match-iosxe-ospf-areas) | [Strict 4](../../fixtures/research/iosxe.json#L1081) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | [local-readback 1171](#source-1171) · [local-readback 1210](#source-1210) | — | [Vector 3](../../fixtures/typed/iosxe.json#L6207) · [Strict 2](../../fixtures/research/iosxe.json#L185) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [local-mismatch 1175](#source-1175) · [local-readback 1214](#source-1214) · [local-mismatch 1383](#source-1383) · [documented 1790](#source-1790) | [Path](../schema/search.md#match-iosxe-is-is) | [Strict 10](../../fixtures/research/iosxe.json#L717) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | [local-incomplete 708](#source-708) · [local-rejection 710](#source-710) | [Path](../schema/search.md#match-iosxe-igp-fast-reroute) | [Strict 3](../../fixtures/research/iosxe.json#L724) | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | [caveat 990](#source-990) · [local-mismatch 1173](#source-1173) · [local-mismatch 1212](#source-1212) · [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-redistribution) | [Vector 4](../../fixtures/typed/iosxe.json#L3609) · [Strict 7](../../fixtures/research/iosxe.json#L731) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [local-readback 504](#source-504) · [local-readback 997](#source-997) · [local-readback 1271](#source-1271) · [local-readback 1912](#source-1912) · [local-incomplete 1977](#source-1977) · [local-readback 1978](#source-1978) | [Path](../schema/search.md#match-iosxe-prefix-sets) | [Vector 7](../../fixtures/typed/iosxe.json#L1142) · [Strict 4](../../fixtures/research/iosxe.json#L213) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | [local-readback 997](#source-997) | [Path](../schema/search.md#match-iosxe-community-sets) | [Strict 2](../../fixtures/research/iosxe.json#L969) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | V | [documented 1049](#source-1049) · [local-readback 1057](#source-1057) | [Path](../schema/search.md#match-iosxe-bgp-large-communities) | [Vector 6](../../fixtures/typed/iosxe.json#L5569) · [Strict 3](../../fixtures/research/iosxe.json#L3146) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | [local-readback 997](#source-997) | [Path](../schema/search.md#match-iosxe-as-path-lists) | [Strict 2](../../fixtures/research/iosxe.json#L983) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [documented 989](#source-989) · [caveat 990](#source-990) · [local-readback 997](#source-997) · [local-readback 1248](#source-1248) · [local-readback 1912](#source-1912) · [local-readback 1934](#source-1934) · [local-software-forwarding 1935](#source-1935) | [Path](../schema/search.md#match-iosxe-route-maps) | [Vector 9](../../fixtures/typed/iosxe.json#L928) · [Strict 14](../../fixtures/research/iosxe.json#L192) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | [local-readback 591](#source-591) · [local-incomplete 866](#source-866) · [local-readback 867](#source-867) · [local-readback 1248](#source-1248) · [local-readback 1912](#source-1912) | [Path](../schema/search.md#match-iosxe-instance-and-as) | [Strict 1](../../fixtures/research/iosxe.json#L1102) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [local-incomplete 566](#source-566) · [local-readback 591](#source-591) · [local-readback 867](#source-867) · [local-readback 1248](#source-1248) · [local-readback 1912](#source-1912) · [local-incomplete 1977](#source-1977) · [local-readback 1978](#source-1978) | [Path](../schema/search.md#match-iosxe-neighbors) | [Vector 3](../../fixtures/typed/iosxe.json#L3108) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-templates) | [Strict 5](../../fixtures/research/iosxe.json#L1109) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [local-incomplete 1247](#source-1247) · [local-readback 1248](#source-1248) · [local-incomplete 1977](#source-1977) · [local-readback 1978](#source-1978) | [Path](../schema/search.md#match-iosxe-address-families) | [Strict 1](../../fixtures/research/iosxe.json#L24) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | [local-readback 867](#source-867) | — | [Vector 5](../../fixtures/typed/iosxe.json#L3206) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | [local-readback 880](#source-880) | [Path](../schema/search.md#match-iosxe-timers-and-restart) | [Vector 10](../../fixtures/typed/iosxe.json#L3180) · [Strict 3](../../fixtures/research/iosxe.json#L2705) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [local-readback 867](#source-867) · [local-readback 1248](#source-1248) · [local-incomplete 1911](#source-1911) · [local-readback 1912](#source-1912) · [local-incomplete 1977](#source-1977) · [local-readback 1978](#source-1978) | — | [Vector 4](../../fixtures/typed/iosxe.json#L3333) · [Strict 3](../../fixtures/research/iosxe.json#L1137) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | [local-readback 1005](#source-1005) · [local-mismatch 1006](#source-1006) · [local-mismatch 1026](#source-1026) · [local-readback 1035](#source-1035) · [local-mismatch 1036](#source-1036) · [local-incomplete 1037](#source-1037) · [local-incomplete 1038](#source-1038) · [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-prefix-limits) | [Strict 11](../../fixtures/research/iosxe.json#L1368) · [Inspect 1](../../fixtures/research/iosxe.json#L738) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | [local-readback 867](#source-867) | — | [Vector 6](../../fixtures/typed/iosxe.json#L3287) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-path-selection) | [Strict 14](../../fixtures/research/iosxe.json#L1123) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | [local-readback 1248](#source-1248) | [Path](../schema/search.md#match-iosxe-route-reflection) | [Strict 9](../../fixtures/research/iosxe.json#L745) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | P | [local-incomplete 603](#source-603) · [local-incomplete 613](#source-613) · [local-mismatch 618](#source-618) · [local-readback 619](#source-619) | [Path](../schema/search.md#match-iosxe-rpki) | [Vector 1](../../fixtures/typed/iosxe.json#L3659) · [Strict 3](../../fixtures/research/iosxe.json#L752) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | [local-rejection 1381](#source-1381) | [Path](../schema/search.md#match-iosxe-bgp-monitoring) | [Strict 2](../../fixtures/research/iosxe.json#L1214) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | — | [Path](../schema/search.md#match-iosxe-flowspec) | [Strict 2](../../fixtures/research/iosxe.json#L759) | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | [local-rejection 1174](#source-1174) · [local-rejection 1213](#source-1213) · [local-rejection 1382](#source-1382) | — | [Strict 10](../../fixtures/research/iosxe.json#L1144) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | [local-mismatch 1162](#source-1162) · [local-mismatch 1163](#source-1163) · [local-readback 1202](#source-1202) · [local-mismatch 1203](#source-1203) | [Path](../schema/search.md#match-iosxe-igmp-and-mld) | [Strict 1](../../fixtures/research/iosxe.json#L773) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | [documented 1656](#source-1656) | [Path](../schema/search.md#match-iosxe-snooping) | [Vector 3](../../fixtures/typed/iosxe.json#L4679) · [Strict 10](../../fixtures/research/iosxe.json#L1529) · [Inspect 1](../../fixtures/research/iosxe.json#L766) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | [local-readback 1153](#source-1153) · [local-rejection 1154](#source-1154) · [local-mismatch 1155](#source-1155) · [local-readback 1194](#source-1194) · [local-rejection 1195](#source-1195) | [Path](../schema/search.md#match-iosxe-pim) | [Vector 3](../../fixtures/typed/iosxe.json#L4612) · [Strict 1](../../fixtures/research/iosxe.json#L780) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | [local-readback 1156](#source-1156) · [local-readback 1196](#source-1196) | [Path](../schema/search.md#match-iosxe-msdp-and-anycast-rp) | [Strict 1](../../fixtures/research/iosxe.json#L787) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | [Path](../schema/search.md#match-iosxe-vpn-multicast) | [Strict 1](../../fixtures/research/iosxe.json#L794) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | [local-rejection 531](#source-531) · [local-rejection 1379](#source-1379) | [Path](../schema/search.md#match-iosxe-mpls-forwarding) | [Strict 1](../../fixtures/research/iosxe.json#L801) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | [local-rejection 524](#source-524) · [local-rejection 531](#source-531) · [local-rejection 1380](#source-1380) | [Path](../schema/search.md#match-iosxe-ldp) | [Strict 1](../../fixtures/research/iosxe.json#L808) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | P | [local-incomplete 708](#source-708) · [local-readback 709](#source-709) · [local-rejection 710](#source-710) | [Path](../schema/search.md#match-iosxe-rsvp-te) | [Strict 5](../../fixtures/research/iosxe.json#L815) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | P | — | [Path](../schema/search.md#match-iosxe-l2vpn) | [Strict 3](../../fixtures/research/iosxe.json#L822) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | P | — | — | [Strict 2](../../fixtures/research/iosxe.json#L1914) · [Inspect 1](../../fixtures/research/iosxe.json#L829) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | [local-readback 1377](#source-1377) · [local-rejection 1378](#source-1378) | [Path](../schema/search.md#match-iosxe-l3vpn) | [Vector 4](../../fixtures/typed/iosxe.json#L3709) · [Strict 18](../../fixtures/research/iosxe.json#L1648) · [Inspect 1](../../fixtures/research/iosxe.json#L836) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | P | [local-incomplete 708](#source-708) · [local-rejection 710](#source-710) | [Path](../schema/search.md#match-iosxe-sr-mpls) | [Strict 4](../../fixtures/research/iosxe.json#L1970) · [Inspect 1](../../fixtures/research/iosxe.json#L843) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | P | [documented 864](#source-864) | [Path](../schema/search.md#match-iosxe-srv6) | [Vector 3](../../fixtures/typed/iosxe.json#L4454) · [Strict 1](../../fixtures/research/iosxe.json#L2677) · [Inspect 1](../../fixtures/research/iosxe.json#L857) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | P | [local-incomplete 708](#source-708) · [local-rejection 710](#source-710) | [Path](../schema/search.md#match-iosxe-sr-policy-and-pcep) | [Strict 3](../../fixtures/research/iosxe.json#L850) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | [Path](../schema/search.md#match-iosxe-ethernet-oam) | [Plan 1](../../fixtures/hardware/iosxe.json#L111) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | [local-readback 1130](#source-1130) · [local-incomplete 1131](#source-1131) · [local-incomplete 1132](#source-1132) · [local-incomplete 1133](#source-1133) · [local-incomplete 1134](#source-1134) · [local-incomplete 1135](#source-1135) · [local-readback 1136](#source-1136) · [documented 1768](#source-1768) | [Path](../schema/search.md#match-iosxe-gre-and-ip-tunnels) | [Strict 21](../../fixtures/research/iosxe.json#L864) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | V | [local-readback 1176](#source-1176) · [local-mismatch 1177](#source-1177) · [local-readback 1215](#source-1215) · [local-mismatch 1216](#source-1216) | [Path](../schema/search.md#match-iosxe-dmvpn-and-nhrp) | [Strict 3](../../fixtures/research/iosxe.json#L2166) · [Inspect 1](../../fixtures/research/iosxe.json#L871) | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | P | — | [Path](../schema/search.md#match-iosxe-vxlan) | [Strict 2](../../fixtures/research/iosxe.json#L878) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | P | [local-incomplete 566](#source-566) · [local-incomplete 592](#source-592) | [Path](../schema/search.md#match-iosxe-evpn) | [Vector 5](../../fixtures/typed/iosxe.json#L3427) · [Strict 2](../../fixtures/research/iosxe.json#L885) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | P | — | [Path](../schema/search.md#match-iosxe-evpn-multihoming) | [Strict 3](../../fixtures/research/iosxe.json#L1151) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | [documented 1127](#source-1127) | — | [Strict 8](../../fixtures/research/iosxe.json#L3230) | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | P | — | [Path](../schema/search.md#match-iosxe-lisp-and-fabric-access) | [Vector 2](../../fixtures/typed/iosxe.json#L4821) · [Strict 8](../../fixtures/research/iosxe.json#L1179) | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | P | [documented 831](#source-831) · [caveat 832](#source-832) · [documented 836](#source-836) · [caveat 934](#source-934) | [Path](../schema/search.md#match-iosxe-otv) | [Strict 14](../../fixtures/research/iosxe.json#L1165) · [Inspect 1](../../fixtures/research/iosxe.json#L892) | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | [local-readback 1148](#source-1148) · [local-readback 1188](#source-1188) · [local-readback 1912](#source-1912) · [local-readback 1922](#source-1922) · [local-readback 1925](#source-1925) · [local-readback 1927](#source-1927) · [local-readback 1930](#source-1930) · [local-readback 1932](#source-1932) · [local-readback 1934](#source-1934) · [local-readback 1946](#source-1946) · [local-software-forwarding 1947](#source-1947) · [local-readback 1948](#source-1948) · [local-software-forwarding 1949](#source-1949) | [Path](../schema/search.md#match-iosxe-standard-ipv4-acls) | [Strict 2](../../fixtures/research/iosxe.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [local-readback 1149](#source-1149) · [local-readback 1189](#source-1189) · [local-software-forwarding 1837](#source-1837) · [local-incomplete 1838](#source-1838) · [local-readback 1959](#source-1959) · [local-software-forwarding 1960](#source-1960) | [Path](../schema/search.md#match-iosxe-extended-ipv4-acls) | [Vector 4](../../fixtures/typed/iosxe.json#L3) · [Strict 3](../../fixtures/research/iosxe.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [local-mismatch 1150](#source-1150) · [local-mismatch 1190](#source-1190) · [local-mismatch 1356](#source-1356) · [local-readback 1370](#source-1370) · [local-mismatch 1371](#source-1371) · [local-software-forwarding 1372](#source-1372) · [local-readback 1373](#source-1373) · [local-software-forwarding 1374](#source-1374) · [local-rejection 1375](#source-1375) · [local-mismatch 1376](#source-1376) · [local-software-forwarding 1837](#source-1837) · [local-incomplete 1838](#source-1838) | [Path](../schema/search.md#match-iosxe-ipv6-acls) | [Vector 4](../../fixtures/typed/iosxe.json#L200) · [Strict 8](../../fixtures/research/iosxe.json#L171) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | — | [Path](../schema/search.md#match-iosxe-mac-acls) | [Vector 2](../../fixtures/typed/iosxe.json#L4260) · [Strict 1](../../fixtures/research/iosxe.json#L605) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [local-software-forwarding 1837](#source-1837) · [local-incomplete 1838](#source-1838) · [local-readback 1948](#source-1948) · [local-software-forwarding 1949](#source-1949) · [local-readback 1959](#source-1959) · [local-software-forwarding 1960](#source-1960) | [Path](../schema/search.md#match-iosxe-acl-bindings) | [Vector 4](../../fixtures/typed/iosxe.json#L148) · [Strict 1](../../fixtures/research/iosxe.json#L927) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | — | [Path](../schema/search.md#match-iosxe-control-plane-policing) | [Strict 1](../../fixtures/research/iosxe.json#L612) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | V | [local-rejection 1384](#source-1384) | [Path](../schema/search.md#match-iosxe-firewall) | [Strict 14](../../fixtures/research/iosxe.json#L423) · [Inspect 1](../../fixtures/research/iosxe.json#L430) | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | P | [local-rejection 1457](#source-1457) | — | [Vector 8](../../fixtures/typed/iosxe.json#L4897) · [Strict 1](../../fixtures/research/iosxe.json#L1270) | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | [documented 1538](#source-1538) | [Path](../schema/search.md#match-iosxe-macsec-policy) | [Vector 11](../../fixtures/typed/iosxe.json#L397) · [Strict 5](../../fixtures/research/iosxe.json#L199) · [Inspect 1](../../fixtures/research/iosxe.json#L66) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | — | — | [Plan 4](../../fixtures/hardware/iosxe.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | V | [local-rejection 638](#source-638) · [local-rejection 1385](#source-1385) | [Path](../schema/search.md#match-iosxe-ipsec-and-ike) | [Strict 10](../../fixtures/research/iosxe.json#L437) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | P | [local-rejection 883](#source-883) | — | [Vector 4](../../fixtures/typed/iosxe.json#L5163) · [Strict 1](../../fixtures/research/iosxe.json#L1396) · [Inspect 1](../../fixtures/research/iosxe.json#L1599) | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | — | [Path](../schema/search.md#match-iosxe-trustsec) | [Plan 2](../../fixtures/hardware/iosxe.json#L102) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | P | — | — | [Vector 2](../../fixtures/typed/iosxe.json#L5509) · [Strict 1](../../fixtures/research/iosxe.json#L1592) | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | [local-mismatch 1269](#source-1269) · [local-readback 1270](#source-1270) | [Path](../schema/search.md#match-iosxe-classification) | [Strict 2](../../fixtures/research/iosxe.json#L31) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | — | — | [Strict 1](../../fixtures/research/iosxe.json#L906) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | [documented 1266](#source-1266) · [local-rejection 1268](#source-1268) · [local-readback 1270](#source-1270) | [Path](../schema/search.md#match-iosxe-policing) | [Strict 10](../../fixtures/research/iosxe.json#L913) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | — | [Path](../schema/search.md#match-iosxe-shaping-and-scheduling) | [Strict 1](../../fixtures/research/iosxe.json#L920) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | — | [Path](../schema/search.md#match-iosxe-buffers-and-wred) | [Strict 5](../../fixtures/research/iosxe.json#L2075) · [Plan 2](../../fixtures/hardware/iosxe.json#L48) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | [documented 1825](#source-1825) | — | [Plan 5](../../fixtures/hardware/iosxe.json#L165) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [caveat 809](#source-809) | — | [Plan 2](../../fixtures/hardware/iosxe.json#L147) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| Application optimization | P | [documented 1846](#source-1846) · [caveat 1847](#source-1847) · [local-rejection 1849](#source-1849) | — | [Strict 9](../../fixtures/research/iosxe.json#L5645) · [Plan 1](../../fixtures/hardware/iosxe.json#L966) | Standalone AppNav-XE WAAS policies, managed WAAS interception, AppQoE service nodes, TCP optimization, data redundancy elimination and clustering |
| Endpoint tracking | - | [caveat 951](#source-951) | — | — | Named endpoint-tracker IP, DNS or API target, SLA parameters, Boolean lists and state changes. Autonomous object tracking is under Active probes |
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
| Device resource behavior | H | [caveat 809](#source-809) | — | [Plan 1](../../fixtures/hardware/iosxe.json#L156) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | — | — | [Strict 1](../../fixtures/research/iosxe.json#L1354) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | P | — | — | [Vector 3](../../fixtures/typed/iosxe.json#L621) · [Strict 1](../../fixtures/research/iosxe.json#L1256) | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | [local-incomplete 898](#source-898) · [local-incomplete 902](#source-902) | — | [Vector 3](../../fixtures/typed/iosxe.json#L4885) · [Strict 2](../../fixtures/research/iosxe.json#L1263) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | P | [caveat 914](#source-914) · [documented 952](#source-952) · [documented 1773](#source-1773) | — | [Vector 5](../../fixtures/typed/iosxe.json#L4733) · [Plan 17](../../fixtures/hardware/iosxe.json#L759) | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | P | [documented 1454](#source-1454) · [documented 1455](#source-1455) · [local-rejection 1457](#source-1457) | — | [Vector 6](../../fixtures/typed/iosxe.json#L4935) · [Strict 4](../../fixtures/research/iosxe.json#L4798) | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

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

One explicit inner tag is modeled. Range selectors and wildcard matches need separate support. See the EFP evidence for selected rewrite forms.

### Source 221

**local-incomplete** · [Catalyst 8000V 17.18.5](../../fixtures/captures/iosxe/c8000v-trial-2/result.json)

All 13 inputs returned expected prompts. The first hostname readback timed out. No readback or route leaking verified.

### Source 306

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 3](../../fixtures/captures/iosxe/c8000v-trial-3/result.json)

All 13 input prompts matched. The running-config response did not contain an exact hostname match. Three later queries did not run.

### Source 370

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 4](../../fixtures/captures/iosxe/c8000v-trial-4/result.json)

All 13 input prompts matched. The first hostname response contained an unexpected line after the command echo. Zero verified lines. Three queries did not run.

### Source 383

**local-readback** · [Catalyst 8000V 17.18.5 trial 5](../../fixtures/captures/iosxe/c8000v-trial-5/result.json)

Eight filtered lines matched in a complete running-config stream. VRF definition and scoped static route only. No leak policy, forwarding or administrative state verified.

### Source 435

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/lan-wan/lan-wan/m_lsw-conf-rout-vlan.html)

IOS XE routed Q-in-Q subinterface with one outer provider tag 101 and one inner tag 2001. Confirm support for an unambiguous tag pair and matching tag order with the carrier.

### Source 436

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-evc.html)

Cisco IOS XE 17.x EVC QoS example on an ASR 1000: the service instance classifies VLAN 10, symmetrically rewrites it to VLAN 300, joins bridge-domain 1, and applies an input policy-map to the EFP. The policy matches CoS 2 and applies a synthetic 3000 bps policer. EVC/QoS command availability and policer hardware behavior vary by platform/release. Verify the target router. All names and values are synthetic.

### Source 497

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 6](../../fixtures/captures/iosxe/c8000v-trial-6/result.json)

Stopped at the fresh-guest setup guard. No RIP configuration or readback was confirmed.

### Source 504

**local-readback** · [Catalyst 8000V 17.18.5 trial 7](../../fixtures/captures/iosxe/c8000v-trial-7/result.json)

All 25 inputs confirmed. Nineteen selected lines matched including version 2, exact IPv4 filters, passive settings and two isolated Ethernet addresses. RIPng, interface enablement, forwarding and exchange remain open.

### Source 524

**local-rejection** · [Catalyst 8000V 17.18.5 trial 8](../../fixtures/captures/iosxe/c8000v-trial-8/result.json)

The guest confirmed the loopback commands then rejected mpls ldp router-id Loopback102. No running-config readback. The subsequent Ethernet interface and uRPF commands were never reached.

### Source 530

**local-readback** · [Catalyst 8000V 17.18.5 trial 9](../../fixtures/captures/iosxe/c8000v-trial-9/result.json)

Eight lines matched, including the IPv4 /31 on GigabitEthernet1 and strict IPv4 uRPF. Both no shutdown commands are outside this projection. No traffic or persistence check.

### Source 531

**local-rejection** · [Catalyst 8000V 17.18.5 trial 9](../../fixtures/captures/iosxe/c8000v-trial-9/result.json)

The interface mpls ip and global LDP router ID commands were individually rejected and absent from their readback scopes. Cause unresolved on this image and guest state.

### Source 566

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 10](../../fixtures/captures/iosxe/c8000v-trial-10/result.json)

The runner confirmed 17 prompts and timed out on the EVPN address family. No explicit rejection or running configuration was obtained. The NVE probes were not reached.

### Source 591

**local-readback** · [Catalyst 8000V 17.18.5 trial 11](../../fixtures/captures/iosxe/c8000v-trial-11/result.json)

Verified 11 selected lines before EVPN, including local AS, explicit router ID, remote AS and Ethernet update source. No session or forwarding result.

### Source 592

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 11](../../fixtures/captures/iosxe/c8000v-trial-11/result.json)

The address-family command returned to router configuration without a matching rejection message. No EVPN readback followed. The NVE probes were skipped.

### Source 602

**local-readback** · [Catalyst 8000V 17.18.5 trial 12](../../fixtures/captures/iosxe/c8000v-trial-12/baseline.txt)

Ten baseline lines matched before the RPKI probe. These covered one exclusion, a /24 pool with default router, two DNS servers, option 150, an eight-hour lease and a LAN interface. No client lease was requested.

### Source 603

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 12](../../fixtures/captures/iosxe/c8000v-trial-12/result.json)

The combined readback stopped at an incomplete DHCP pool. The RPKI command returned a prompt but no final readback was verified. The earlier DHCP checkpoint remains independent.

### Source 612

**local-readback** · [Catalyst 8000V 17.18.5 trial 13](../../fixtures/captures/iosxe/c8000v-trial-13/result.json)

The ten-line DHCP and LAN checkpoint matched trial 12 exactly. A client lease remains untested.

### Source 613

**local-incomplete** · [Catalyst 8000V 17.18.5 trial 13](../../fixtures/captures/iosxe/c8000v-trial-13/result.json)

The combined readback was incomplete in the LAN block despite a settling delay. RPKI was not verified. The initial DHCP checkpoint was independent.

### Source 618

**local-mismatch** · [Catalyst 8000V 17.18.5 trial 14](../../fixtures/captures/iosxe/c8000v-trial-14/result.json)

The earlier BGP-only checkpoint did not match the strict verifier. This result is independent of the successful final projection. The cause is unknown.

### Source 619

**local-readback** · [Catalyst 8000V 17.18.5 trial 14](../../fixtures/captures/iosxe/c8000v-trial-14/final-readback.cfg)

The final twelve lines matched the original DHCP pool, Ethernet LAN, BGP process and configured RPKI TCP server address, port and refresh. No cache connectivity, origin validation or client lease tested.

### Source 638

**local-rejection** · [Catalyst 8000V 17.18.5 trial 15](../../fixtures/captures/iosxe/c8000v-trial-15/result.json)

The first named IKEv2 proposal command returned invalid input after global configuration mode and the synthetic hostname were confirmed. The run stopped before any child command or policy. Boot level and rejection cause were not determined.

### Source 708

**local-incomplete** · [Catalyst 8000V 17.18.05 TE trial 1](../../fixtures/captures/iosxe/c8000v-te/provenance.json)

The first boot stopped on a repeated enable prompt before any candidate was sent. The console matcher changed before trial 2.

### Source 709

**local-readback** · [Catalyst 8000V 17.18.05 TE trial 2](../../fixtures/captures/iosxe/c8000v-te/readback.cfg)

The loopback and Ethernet addresses, OSPF router ID and interface RSVP bandwidth matched. Both tunnel sources and destinations persisted without TE mode. No reservation or LSP tested.

### Source 710

**local-rejection** · [Catalyst 8000V 17.18.05 TE trial 2](../../fixtures/captures/iosxe/c8000v-te/results.txt)

Eleven CLI rejections included global and interface TE, both OSPF repair commands, both tunnel modes, tunnel bandwidth and path options, and global and OSPF SR. No PCEP command was attempted.

### Source 762

**local-incomplete** · [Catalyst 8000V 17.18.5 OSPFv3 trial 1](../../fixtures/captures/iosxe/c8000v-ospfv3/trial-1.json)

The isolated baseline passed. All 31 console steps returned their expected prompt. The final scoped configuration was incomplete. No individual line can receive readback credit from this trial.

### Source 764

**local-readback** · [Catalyst 8000V 17.18.5 OSPFv3 trial 2](../../fixtures/captures/iosxe/c8000v-ospfv3/trial-2.json)

All 27 scoped lines matched in one query after 31 console steps. Two processes on distinct Ethernet interfaces retained the addresses, areas, timers, costs, priority zero and point-to-point network types. No peer, forwarding or persistence checks.

### Source 782

**caveat** · [Catalyst StackWise Virtual](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/ha/svl/svl-configuration-guide/configuring_cisco_stackwise_virtual.html)

Applies to eligible Catalyst switches. Port combinations, dual-active detection and redundancy state require a switch pair. A virtual router is insufficient.

### Source 784

**local-incomplete** · [Catalyst 8000V 17.18.5 AAA trial 1](../../fixtures/captures/iosxe/c8000v-aaa/trial-1.json)

The initial running configuration reader stopped on a control character before any endpoint command. No device support or rejection finding.

### Source 785

**local-rejection** · [Catalyst 8000V 17.18.5 AAA trial 2](../../fixtures/captures/iosxe/c8000v-aaa/trial-2.json)

Fresh guest without sending aaa new-model. All six declarations returned invalid input. No dependent commands ran and no target line matched. Verify the AAA prerequisite separately.

### Source 791

**local-readback** · [Catalyst 8000V 17.18.5 AAA trial 3](../../fixtures/captures/iosxe/c8000v-aaa/trial-3.json)

Explicit aaa new-model confirmed. All 26 endpoint and group steps accepted and 20 scoped lines matched, including group order. No live server, authentication or persistence check.

### Source 793

**caveat** · [Autonomous IOS XE 17.x stateful NAT64](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html)

The dedicated VRF procedure requires release and platform qualification. Its same-VRF overload settings differ from the general restrictions. Do not infer NPTv6 or managed mode.

### Source 802

**local-readback** · [Catalyst 8000V 17.18.5 NAT64 trial 1](../../fixtures/captures/iosxe/c8000v-nat64/trial-1.json)

Ten new scoped settings including both Ethernet activations, prefix, pool, overload and static mapping. Only the IPv6 ACL header matched. No forwarding or NPTv6 test.

### Source 803

**local-mismatch** · [Catalyst 8000V 17.18.5 NAT64 trial 1](../../fixtures/captures/iosxe/c8000v-nat64/trial-1.json)

Step 11 produced a diagnostic and no exact permit entry match. One unexpected scoped line remained. Effective ACL behavior is unresolved.

### Source 804

**local-rejection** · [Catalyst 8000V 17.18.5 NAT64 trial 1](../../fixtures/captures/iosxe/c8000v-nat64/trial-1.json)

The additional pool command with a trailing prefix-length 24 returned invalid input. The pool without that suffix matched.

### Source 809

**caveat** · [Catalyst 9500 IOS XE 17.13](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-13/configuration_guide/sys_mgmt/b_1713_sys_mgmt_9500_cg/configuring_sdm_templates.html)

Standard core is the default. Check NAT licensing and exclude standard distribution and NAT templates on C9500X. Verify the active allocation after reload.

### Source 816

**local-incomplete** · [Catalyst 8000V 17.18.5 NAT64 trial 2](../../fixtures/captures/iosxe/c8000v-nat64/trial-2.json)

The runner stopped after sending the ACL exit at step 12 due to a mode mismatch. No final readback was produced. The explicit sequence number has no readback evidence from this run.

### Source 824

**local-incomplete** · [Catalyst 8000V 17.18.5 NAT64 trial 3](../../fixtures/captures/iosxe/c8000v-nat64/trial-3.json)

The runner stopped on a non-success indication at the step 9 interface exit. The intended ACL and translation declarations were never sent. No final readback was obtained.

### Source 831

**documented** · [Autonomous IOS XE Ethernet overlays](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html)

Multicast overlays require the correct site, join interface, multicast routing, group assignments and Ethernet service bindings. Check the platform and release independently.

### Source 832

**caveat** · [ASR 1000 and CSR 1000V unicast adjacency](https://www.cisco.com/c/en/us/support/docs/routers/asr-1000-series-aggregation-services-routers/117158-configure-otv-00.html)

Cisco identifies the CSR 1000V as a virtual candidate. Require reachability between sites, path MTU and compatible licenses. Catalyst 8000V behavior remains unconfirmed.

### Source 836

**documented** · [IOS XE 17.x adjacency server chapter](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html)

A unicast overlay may select a primary and a secondary server. Match overlay numbers and check server reachability, replication, failure detection and recovery on the intended release.

### Source 863

**documented** · [ASR 1000 IOS XE 16](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-16/nat-xe-16-book/iadnat-cgn.html)

Explicit default and CGN modes. Do not change modes on an active NAT device. Existing outside mappings, timeouts and redundancy require review.

### Source 864

**documented** · [Autonomous IOS XE 17.12.1a and later](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/seg_routing/configuration/xe-17/segrt-xe-17-book/m_srv6.html)

Global uSID locators with the 3216 format, up to ten. Verify platform, release, advertisements and forwarding. Catalyst 8000V is listed.

### Source 866

**local-incomplete** · [Catalyst 8000V 17.18.5 direct BGP trial 1](../../fixtures/captures/iosxe/c8000v-bgp/trial-1.json)

An unexpected line interrupted baseline collection before sending BGP configuration. No neighbor command acceptance or post-configuration readback is inferred.

### Source 867

**local-readback** · [Catalyst 8000V 17.18.5 direct BGP trial 2](../../fixtures/captures/iosxe/c8000v-bgp/trial-2.json)

All ten lines matched in the global BGP process including TTL security, unconditional default origination and inbound soft reconfiguration. No peer, forwarding or restart test.

### Source 880

**local-readback** · [Catalyst 8000V 17.18.5 process tuning trial 1](../../fixtures/captures/iosxe/c8000v-tuning/trial-1.json)

All eight commands accepted and matched once in AS 64512, including 30/90/45 process timers, explicit graceful restart with 130/350 timers and a 15/45 peer override. No peer, restart, persistence or forwarding test.

### Source 883

**local-rejection** · [Catalyst 8000V 17.18.5 dual-stack FlexVPN pool trial 1](../../fixtures/captures/iosxe/c8000v-flex/trial-1.json)

Both IPv4 and IPv6 pools matched. IKEv2 authorization policy header rejected. The next two commands ran outside the intended submode. No test of client allocation, negotiation, persistence or forwarding.

### Source 896

**documented** · [Catalyst 8300 with C-NIM-8T switched LAN port](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

Physical switch ports have broadcast, multicast and unicast levels with optional action. The virtual router does not qualify the module.

### Source 898

**local-incomplete** · [Catalyst 8000V 17.18.5 application hosting trial 1](../../fixtures/captures/iosxe/c8000v-hosting/trial-1.json)

Clean preflight. No recognized result prompt after the app ID. The child was not sent and no readback was obtained. This cannot establish rejection or acceptance.

### Source 902

**local-incomplete** · [Catalyst 8000V 17.18.5 application hosting trial 2](../../fixtures/captures/iosxe/c8000v-hosting/trial-2.json)

The retry returned to global configuration after the app ID without a recognized parser verdict. The management interface command was skipped. The runner could not verify the running configuration. Neither acceptance nor rejection was established. The runner sent no IOx enable, installation or start command.

### Source 914

**caveat** · [C8000V 17.14.1a under SD-Routing](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html)

Cisco documents a Manager policy for SD-Routing devices in autonomous routing mode. Confirm onboarding and supported role. A standalone autonomous router without Manager has no verified equivalent here.

### Source 927

**local-readback** · [Catalyst 8000V 17.18.5 IP SLA tracking trial 1](../../fixtures/captures/iosxe/c8000v-track/trial-1.json)

All 13 commands accepted and matched once. Two Ethernet descriptions and IPv4 addresses, unscheduled ICMP echo with a source interface, object tracking and primary and floating backup routes. Autonomous configuration only. No peer, route installation or failover test.

### Source 934

**caveat** · [ASR 1000 OTV over Ethernet](https://www.cisco.com/c/en/us/support/docs/routers/asr-1000-series-aggregation-services-routers/117157-configure-otv-00.html)

Cisco's example targets ASR 1000 running IOS XE 3.5S or later. Validate the join interface, site and extended VLANs, peer adjacency and path MTU separately from any IOSv or Catalyst 8000V parser result.

### Source 951

**caveat** · [IOS XE autonomous object tracking](https://www.cisco.com/c/en/us/support/docs/routers/sd-wan/222761-understand-catalyst-sd-wan-tracker-usabi.html)

Cisco assigns named endpoint-tracker to controller-mode SD-WAN and object tracking to autonomous SD-Routing. IP SLA and object tracking remain in Active probes.

### Source 952

**documented** · [IOS XE 17.14.1a SD-Routing TLS proxy](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/26-x/sd-routing-cisco-ssl-proxy-26-x.html)

Autonomous Catalyst 8000V or 8300 enrolled in Manager. Cisco requires eight vCPUs and at least 8 GB of DRAM, 16 GB on the 8300. No standalone router workflow or local traffic evidence.

### Source 954

**documented** · [Catalyst 9300 IOS XE 17.17](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-17/configuration_guide/sec/b_1717_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.html)

The wired procedure specifies the default RADIUS selection. Confirm named list attachment and server group support separately before deployment.

### Source 955

**caveat** · [Catalyst 9300 IOS XE 17.8 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-8/command_reference/b_178_9300_cr/security_commands.html)

Reauthentication supports up to 1073741823 seconds from 17.5.1. Check downgrade compatibility above the previous 65535 second limit.

### Source 958

**documented** · [Catalyst 9300 IOS XE 17.10 Ethernet aggregation](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-10/configuration_guide/lyr2/b_1710_lyr2_9300_cg/configuring_etherchannels.html)

Autonomous Catalyst member selection, active-link ceiling and minimum. Hardware limits vary by group number. Other XE families can use different syntax.

### Source 989

**documented** · [IOS XE 17.18.1 native routing policy model](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-route-map.yang)

Absolute uint32 or signed change. The route-map model constrains vector loading and MTU to positive values.

### Source 990

**caveat** · [IOS XE EIGRP redistribution caution](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_eigrp-route-map.html)

A signed change can lose its sign under EIGRP redistribution. Verify attachment and effective cost independently.

### Source 997

**local-readback** · [Catalyst 8000V 17.18.5 dual-stack policy trial 1](../../fixtures/captures/iosxe/c8000v-policy/trial-1.json)

All 18 commands were accepted and observed once in the correct scope. Both filter orders matched and the IPv6 permit retained metric 75. No peer, policy attachment, redistribution or forwarding test.

### Source 1005

**local-readback** · [C8000V 17.18.5 global IPv4 caps trial 1](../../fixtures/captures/iosxe/c8000v-limits/trial-1.json)

On nine external peers all 20 commands were accepted. Nineteen lines matched verbatim including plain, percentage, warning-only, restart and both discard-extra forms. No BGP session was established.

### Source 1006

**local-mismatch** · [C8000V 17.18.5 explicit default trial 1](../../fixtures/captures/iosxe/c8000v-limits/readback.txt)

The explicit 75 percent line for 192.0.2.19 was accepted but its literal spelling was absent in global BGP. This trial did not check the form with the threshold omitted.

### Source 1026

**local-mismatch** · [Catalyst 8000V 17.18.5 global default controls trial 1](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-1.json)

All twelve commands were accepted. The post-check matched only the process and router ID. All five neighbor definitions and limits were absent from the scoped match. No alternative threshold spelling was confirmed.

### Source 1033

**caveat** · [IOS XE NBAR Protocol Pack 52.0](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/qos_nbar/prot_lib/config_library/pp5200/nbar-prot-pack5200/s.html)

NBAR identifies sFlow traffic on port 6343. Application recognition gives no evidence of an agent that samples local traffic and exports datagrams.

### Source 1035

**local-readback** · [Catalyst 8000V 17.18.5 global default controls trial 2 immediate](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-2.json)

All twelve commands were accepted. The first scan identified all five peers. Both 180 controls used the short form, 190 retained warning-only, 200 retained 85 restart 7 and 210 retained discard-extra. No peer state was tested.

### Source 1036

**local-mismatch** · [Catalyst 8000V 17.18.5 global default controls trial 2 immediate](../../fixtures/captures/iosxe/c8000v-limitdefaults/initial-projection-2.cfg)

Three explicit 75 values were absent from the immediate global running configuration. The projection differs on input lines 4, 8 and 12. Rosetta keeps absent and explicit thresholds distinct.

### Source 1037

**local-incomplete** · [Catalyst 8000V 17.18.5 global default controls trial 2 delayed](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-2.json)

The second scan after 30 seconds failed the exact command echo check. Every line in that response is unavailable. The earlier scan is preserved separately.

### Source 1038

**local-incomplete** · [Catalyst 8000V 17.18.5 global default controls trial 3](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-3.json)

The first query after twelve accepted commands failed the console framing checks. The runner stopped without requesting a delayed scan. Two identical sanitized files represent one unavailable observation.

### Source 1041

**documented** · [Catalyst 9600 IOS XE 17.11.1](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9600/software/release/17-11/release_notes/ol-17-11-9600/whats_new_in_cisco_ios_dublin_1711x.html)

Release-specific command on an eligible switch. No claim about C8000V or controller-managed equipment.

### Source 1049

**documented** · [Autonomous IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-large-comm.html)

Introduced on specified platforms in 17.4.1a. Standard and expanded lists differ. Exact matching requires a standard list. Do not infer managed support.

### Source 1057

**local-readback** · [C8000V 17.18.5 autonomous](../../fixtures/captures/iosxe/c8000v-largecomm/trial-1.json)

All 18 commands matched. Numbered and named lists were grouped differently on output. The two ordered rules on list 20 retained their order. No peer attachment.

### Source 1087

**caveat** · [IOS XE 17 EPC documented procedure](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book/nm-packet-capture-xe.html)

Bounded named operation with synthetic host pair and cleanup. No external traffic collection or device verification.

### Source 1088

**local-incomplete** · [Catalyst 8000V 17.18.5 dual-stack uRPF trial 1](../../fixtures/captures/iosxe/c8000v-urpf-trial-1/provenance.json)

The CLI returned seven expected prompts and both selected interface blocks matched in isolation. The selected sequence 10 entry lacked its ACL header. The full-scope verifier rejected the record. No exception, packet or managed XE inference.

### Source 1094

**local-incomplete** · [Catalyst 8000V 17.18.5 dual-stack uRPF trial 2](../../fixtures/captures/iosxe/c8000v-urpf-trial-2/provenance.json)

The console reported expected command prompts. The reader stopped on an unexpected line before the configuration frame. No readback was exported. The specific cause of the line remains unknown.

### Source 1095

**local-incomplete** · [Catalyst 8000V 17.18.5 dual-stack uRPF trial 3](../../fixtures/captures/iosxe/c8000v-urpf-trial-3/provenance.json)

All seven fixed probes received expected prompts. The bounded preamble check rejected the stream before extracting any configuration section. The cause was not isolated. No readback credit.

### Source 1096

**local-incomplete** · [Catalyst 8000V 17.18.5 dual-stack uRPF trial 4](../../fixtures/captures/iosxe/c8000v-urpf-trial-4/provenance.json)

The first scoped ACL query stopped on unexpected content before its first confirmed ACL row. No comparison of the two selectors was possible. No inference about actual ACL storage or traffic effects.

### Source 1127

**documented** · [ASR1000 autonomous IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m-evpn-vxlan-l3.html)

Layer 3 VXLAN EVPN interconnect with separate stitching and ordinary route targets. Test the exact platform, overlay and VPN peers. No virtual forwarding claim.

### Source 1130

**local-readback** · [Catalyst 8000V 17.18.05 EoGRE trial 1](../../fixtures/captures/iosxe/c8000v-eogre/trial-1/provenance.json)

Two complete scans matched every selected line for Ethernet over GRE on Tunnel120, Tunnel126, Tunnel128, Tunnel133 and Tunnel135. The four transport addresses also matched. No DHCP service, remote endpoint or forwarding test.

### Source 1131

**local-incomplete** · [Catalyst 8000V 17.18.05 EoGRE trial 1](../../fixtures/captures/iosxe/c8000v-eogre/trial-1/provenance.json)

Only the virtual MAC on Tunnel125 matched in both scans. The address, source, Ethernet GRE mode, key and VLAN were selected in the second scan alone. A serial omission and a device change cannot be distinguished.

### Source 1132

**local-incomplete** · [Catalyst 8000V 17.18.05 EoGRE trial 2](../../fixtures/captures/iosxe/c8000v-eogre/trial-2/provenance.json)

The serial selector rejected a malformed baseline after setup and before applying the fixed underlay or tunnel commands. There is no device acceptance result for this trial.

### Source 1133

**local-incomplete** · [Catalyst 8000V 17.18.05 EoGRE trial 3](../../fixtures/captures/iosxe/c8000v-eogre/trial-3/provenance.json)

The full configuration reader rejected the baseline preamble. No fixed underlay or tunnel command was sent. This checks the serial reader only.

### Source 1134

**local-incomplete** · [Catalyst 8000V 17.18.05 EoGRE trial 4](../../fixtures/captures/iosxe/c8000v-eogre/trial-4/provenance.json)

An interface-only query also stopped at the preamble check. The trial did not enter the fixed tunnel plan. No root cause can be inferred from this stage code alone.

### Source 1135

**local-incomplete** · [Catalyst 8000V 17.18.05 EoGRE trial 5](../../fixtures/captures/iosxe/c8000v-eogre/trial-5/provenance.json)

Startup settling consumed 104 console lines. Both baseline ports appeared and 37 commands returned interface prompts. Each of three filtered reads lacked at least one expected interface header. No complete configuration readback.

### Source 1136

**local-readback** · [Catalyst 8000V 17.18.05 EoGRE trial 6](../../fixtures/captures/iosxe/c8000v-eogre/trial-6/provenance.json)

Two complete running configuration scans matched all 37 selected settings across six Ethernet-over-GRE tunnels and three underlay loopbacks. Static and DHCP client addressing, IPv4 and IPv6 transport, virtual MACs, GRE keys and single VLANs. No lease, forwarding, GRETAP or persistence claim.

### Source 1137

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched resolver host. One DNS server and one static host. No resolver query or proxy traffic.

### Source 1138

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched clock. LAB offset of two hours and thirty minutes. No time source check.

### Source 1139

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched ntp. Preferred server only. No association or synchronized time.

### Source 1140

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched syslog. Trap severity only. No remote receiver or message delivery.

### Source 1141

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for ssh. Protocol version only. No login or transport negotiation.

### Source 1142

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched discovery. Global enable only. No neighbor or advertised fields.

### Source 1143

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for routing4. Explicit IPv4 routing setting. A default can be omitted by the image.

### Source 1144

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched routing6. Global IPv6 unicast switch. No forwarding check.

### Source 1145

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched icmp. Unreachable rate and redirect suppression on the first Ethernet port. No ICMP exchange. Other settings in the group are recorded independently.

### Source 1146

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included redirect. Unreachable rate and redirect suppression on the first Ethernet port. No ICMP exchange. Other settings in the group are recorded independently.

### Source 1147

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched archive-path archive-count. Archive target and retention only. No file write, restore or rollback.

### Source 1148

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched std4. One unbound sequenced IPv4 wildcard permit. No traffic test.

### Source 1149

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched ext4 pbr-acl. A UDP destination port range and a separate policy selector. No packet evaluation.

### Source 1150

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for ext6. One unbound sequenced IPv6 UDP destination range. Case-sensitive expected spelling.

### Source 1151

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included pbr-match pbr-next pbr-binding. RELAY selects PARTNERS and a next hop on GigabitEthernet1. No route decision or reachability proof.

### Source 1152

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched loopback. One dedicated Loopback0 address only.

### Source 1153

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched rp. Multicast routing, static RP and sparse mode on GigabitEthernet1. No join or forwarding. Other settings in the group are recorded independently.

### Source 1154

**local-rejection** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

The CLI rejected multicast. Multicast routing, static RP and sparse mode on GigabitEthernet1. No join or forwarding. Other settings in the group are recorded independently.

### Source 1155

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included pim. Multicast routing, static RP and sparse mode on GigabitEthernet1. No join or forwarding. Other settings in the group are recorded independently.

### Source 1156

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched msdp-peer msdp-id. MSDP peer and originator using Loopback0. No session or anycast test.

### Source 1157

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched port4. Documentation /24 on GigabitEthernet1.

### Source 1158

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for port6. Documentation /64 on GigabitEthernet1.

### Source 1159

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for nd-interval nd-life. RA interval pair and advertised lifetime. No advertisement or host test.

### Source 1160

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched helper. One IPv4 UDP helper. No lease, forwarding or server.

### Source 1161

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for vrrp. VRRP group 1 and a virtual IPv4 address. No election or traffic.

### Source 1162

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for igmp-interval. IGMPv3 and query interval on GigabitEthernet1. No membership or MLD test. Other settings in the group are recorded independently.

### Source 1163

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included igmp-version. IGMPv3 and query interval on GigabitEthernet1. No membership or MLD test. Other settings in the group are recorded independently.

### Source 1164

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched dhcp6. Client rapid commit on GigabitEthernet2. No server or lease.

### Source 1165

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched eigrp-passive. Classic AS 64512 network statement and default passive mode. No adjacency. Other settings in the group are recorded independently.

### Source 1166

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for eigrp-network. Classic AS 64512 network statement and default passive mode. No adjacency. Other settings in the group are recorded independently.

### Source 1167

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched ospf-id. Process 10 router ID and passive default. No adjacency. Other settings in the group are recorded independently.

### Source 1168

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included ospf-passive. Process 10 router ID and passive default. No adjacency. Other settings in the group are recorded independently.

### Source 1169

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched ospf-stub. Two network matches and a stub area with summary suppression. No LSDB check. Other settings in the group are recorded independently.

### Source 1170

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included ospf-backbone ospf-branch. Two network matches and a stub area with summary suppression. No LSDB check. Other settings in the group are recorded independently.

### Source 1171

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched ospf-spf. SPF schedule only. No timing or convergence measurement.

### Source 1172

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included bfd. OSPF process binding only. No BFD peer or timer verification.

### Source 1173

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for redistribution. Unfiltered static export into OSPF with explicit subnet inclusion. No static route, learned route or export test.

### Source 1174

**local-rejection** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

The CLI rejected link-state. OSPF distribute link-state source setting only. No BGP address family or collector test.

### Source 1175

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Only one read included isis-net isis-metric. NET and wide metrics. No attached interface or adjacency.

### Source 1176

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

After a clean baseline both reads matched hub-ip hub-source hub-mode hub-network hub-redirect. Tunnel210, Ethernet source, mGRE and selected NHRP settings. No hub registration, IPsec or peer traffic. Other settings in the group are recorded independently.

### Source 1177

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 1](../../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json)

Neither read contained the expected spelling for hub-map. Tunnel210, Ethernet source, mGRE and selected NHRP settings. No hub registration, IPsec or peer traffic. Other settings in the group are recorded independently.

### Source 1178

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched resolver host. One DNS server and one static host. No resolver query or proxy traffic.

### Source 1179

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched clock. LAB offset of two hours and thirty minutes. No time source check.

### Source 1180

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched ntp. Preferred server only. No association or synchronized time.

### Source 1181

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched syslog. Trap severity only. No remote receiver or message delivery.

### Source 1182

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for ssh. Protocol version only. No login or transport negotiation.

### Source 1183

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched discovery. Global enable only. No neighbor or advertised fields.

### Source 1184

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for routing4. Explicit IPv4 routing setting. A default can be omitted by the image.

### Source 1185

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched routing6. Global IPv6 unicast switch. No forwarding check.

### Source 1186

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched icmp redirect. Unreachable rate and redirect suppression on the first Ethernet port. No ICMP exchange.

### Source 1187

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched archive-path archive-count. Archive target and retention only. No file write, restore or rollback.

### Source 1188

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched std4. One unbound sequenced IPv4 wildcard permit. No traffic test.

### Source 1189

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched ext4 pbr-acl. A UDP destination port range and a separate policy selector. No packet evaluation.

### Source 1190

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for ext6. One unbound sequenced IPv6 UDP destination range. Case-sensitive expected spelling.

### Source 1191

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched pbr-binding. RELAY selects PARTNERS and a next hop on GigabitEthernet1. No route decision or reachability proof. Other settings in the group are recorded independently.

### Source 1192

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Only one read included pbr-match pbr-next. RELAY selects PARTNERS and a next hop on GigabitEthernet1. No route decision or reachability proof. Other settings in the group are recorded independently.

### Source 1193

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched loopback. One dedicated Loopback0 address only.

### Source 1194

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched rp pim. Multicast routing, static RP and sparse mode on GigabitEthernet1. No join or forwarding. Other settings in the group are recorded independently.

### Source 1195

**local-rejection** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

The CLI rejected multicast. Multicast routing, static RP and sparse mode on GigabitEthernet1. No join or forwarding. Other settings in the group are recorded independently.

### Source 1196

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched msdp-peer msdp-id. MSDP peer and originator using Loopback0. No session or anycast test.

### Source 1197

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched port4. Documentation /24 on GigabitEthernet1.

### Source 1198

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Only one read included port6. Documentation /64 on GigabitEthernet1.

### Source 1199

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for nd-interval nd-life. RA interval pair and advertised lifetime. No advertisement or host test.

### Source 1200

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched helper. One IPv4 UDP helper. No lease, forwarding or server.

### Source 1201

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for vrrp. VRRP group 1 and a virtual IPv4 address. No election or traffic.

### Source 1202

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched igmp-version. IGMPv3 and query interval on GigabitEthernet1. No membership or MLD test. Other settings in the group are recorded independently.

### Source 1203

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for igmp-interval. IGMPv3 and query interval on GigabitEthernet1. No membership or MLD test. Other settings in the group are recorded independently.

### Source 1204

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched dhcp6. Client rapid commit on GigabitEthernet2. No server or lease.

### Source 1205

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched eigrp-passive. Classic AS 64512 network statement and default passive mode. No adjacency. Other settings in the group are recorded independently.

### Source 1206

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for eigrp-network. Classic AS 64512 network statement and default passive mode. No adjacency. Other settings in the group are recorded independently.

### Source 1207

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched ospf-id ospf-passive. Process 10 router ID and passive default. No adjacency.

### Source 1208

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched ospf-stub. Two network matches and a stub area with summary suppression. No LSDB check. Other settings in the group are recorded independently.

### Source 1209

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Only one read included ospf-backbone ospf-branch. Two network matches and a stub area with summary suppression. No LSDB check. Other settings in the group are recorded independently.

### Source 1210

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched ospf-spf. SPF schedule only. No timing or convergence measurement.

### Source 1211

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Only one read included bfd. OSPF process binding only. No BFD peer or timer verification.

### Source 1212

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for redistribution. Unfiltered static export into OSPF with explicit subnet inclusion. No static route, learned route or export test.

### Source 1213

**local-rejection** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

The CLI rejected link-state. OSPF distribute link-state source setting only. No BGP address family or collector test.

### Source 1214

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched isis-net isis-metric. NET and wide metrics. No attached interface or adjacency.

### Source 1215

**local-readback** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

After a clean baseline both reads matched hub-ip hub-source hub-mode hub-network hub-redirect. Tunnel210, Ethernet source, mGRE and selected NHRP settings. No hub registration, IPsec or peer traffic. Other settings in the group are recorded independently.

### Source 1216

**local-mismatch** · [Catalyst 8000V 17.18.05 Ethernet handoff trial 2](../../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json)

Neither read contained the expected spelling for hub-map. Tunnel210, Ethernet source, mGRE and selected NHRP settings. No hub registration, IPsec or peer traffic. Other settings in the group are recorded independently.

### Source 1247

**local-incomplete** · [Catalyst 8000V 17.18.05 routing trial 1](../../fixtures/captures/iosxe/c8000v-routing/trial-1/provenance.json)

The IPv6 header returned the parent prompt after 24 earlier prompt matches. No post-change read completed and the cause is unresolved.

### Source 1248

**local-readback** · [Catalyst 8000V 17.18.05 routing trial 2](../../fixtures/captures/iosxe/c8000v-routing/trial-2/provenance.json)

Both reads retained all 31 selected declarations, including distinct path limits, template inheritance and the OSPF export map. Seven recognized spellings differed. No peer, route exchange, default expansion, persistence or forwarding test.

### Source 1257

**documented** · [ASR 900 series 17.x](https://www.cisco.com/c/en/us/td/docs/routers/asr903/software/guide/ce/17x/b-ce-xe-17-1-asr900/m_evc_900.html)

Named EVC registration and association with a service instance. Validate name constraints and release support on the intended port.

### Source 1258

**documented** · [IOS XE 17.x EVC infrastructure](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_ce-ether-vc-infra-xe.html)

Service instance encapsulation and numeric bridge domain on a supported Ethernet interface. Actual tag rewrite and bridging need a packet test.

### Source 1259

**documented** · [IOS XE 17.x EFP policy](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-evc.html)

Input and output service policies are scoped to the service instance. Ingress queuing is excluded. The short police form leaves device defaults unspecified.

### Source 1266

**documented** · [IOS XE 17.x QoS policing](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/qos/b-quality-of-service/m_qos-policing.html)

Single-rate policing via CIR and BC with explicit conform and exceed actions. Input and output port support and hardware granularity vary. Validate the exact Ethernet service attachment separately.

### Source 1267

**local-readback** · [C8000V 17.18.05 EVC trial 1](../../fixtures/captures/iosxe/c8000v-evc/trial-1/selected.cfg)

Two independent reads confirmed the named EVC, service instance 333, VLAN 10, symmetric translation to 300, bridge domain 1 and input service policy name. No forwarding or enforcement check.

### Source 1268

**local-rejection** · [C8000V 17.18.05 EVC trial 1](../../fixtures/captures/iosxe/c8000v-evc/trial-1/provenance.json)

The police 3000 command was rejected under the class. Both readbacks lacked the action. The reason was not retained and this is not a release-wide claim.

### Source 1269

**local-mismatch** · [C8000V 17.18.05 EVC trial 1](../../fixtures/captures/iosxe/c8000v-evc/trial-1/projection.txt)

The match cos 2 prompt was accepted but both exact-text selections were empty for the child. Whitespace or normalization could explain this. Neither classification nor absence of effective configuration is established.

### Source 1270

**local-readback** · [C8000V 17.18.05 EVC trial 2](../../fixtures/captures/iosxe/c8000v-evc/trial-2/provenance.json)

Two reads confirmed twelve exact settings, CoS 2 with alternate spacing and two baseline lines. Explicit CIR 1000000, BC 32000, transmit and drop actions plus the EFP input policy compare as an equivalent model. No packet or enforcement test.

### Source 1271

**local-readback** · [Catalyst 8000V 17.18.5 RIPv2 partner trial 1](../../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/provenance.json)

All 19 selected lines matched after 25 inputs. Two interface enable commands are outside the projection.

### Source 1272

**local-control-plane** · [Catalyst 8000V 17.18.5 RIPv2 partner trial 1](../../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/provenance.json)

The partner observed two RIPv2 advertisements for 203.0.113.0/24 during learning and no RIP on the passive LAN across all five windows. No negative export control or RIPng.

### Source 1273

**local-software-forwarding** · [Catalyst 8000V 17.18.5 RIPv2 partner trial 1](../../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/provenance.json)

The partner saw 49/50 permitted LAN probes during learning, 1/16 during poison, 0/24 after withdrawal and 29/30 on relearn. All 132 connected controls crossed and zero excluded probes crossed. One-way virtual transit only.

### Source 1281

**documented** · [Catalyst 9300 IOS XE 17.9](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/layer_2_3_commands.pdf#page=129)

Per-port BPDU guard has explicit enable and disable forms. Check switch platform, defaults and recovery. No router VM credit.

### Source 1291

**local-readback** · [Catalyst 8000V 17.18.5 Ethernet BFD trial 1](../../fixtures/captures/iosxe/c8000v-bfd/trial-1/provenance.json)

Two reads retained GigabitEthernet1 timers 300/300/3 and no bfd echo, GigabitEthernet2 timers 500/500/5 and no ip redirects on both ports. No BFD client, session or offload check.

### Source 1292

**local-mismatch** · [Catalyst 8000V 17.18.5 Ethernet BFD trial 1](../../fixtures/captures/iosxe/c8000v-bfd/trial-1/provenance.json)

The CLI accepted bfd echo on GigabitEthernet2. Neither subsequent read contained that explicit command. Rosetta preserves the distinction between an omitted state and explicit enablement. No default inferred.

### Source 1298

**local-readback** · [Catalyst 8000V 17.18.5 Ethernet static BFD trial 1](../../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/provenance.json)

All 14 commands accepted. Two projections retained both port addresses, disabled redirects, BFD timer and echo settings, client binding and three routes. Activation commands omitted in both readings.

### Source 1299

**local-control-plane** · [Catalyst 8000V 17.18.5 Ethernet static BFD trial 1](../../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/provenance.json)

Single-hop peer exchanged Up controls, became silent and restarted. The router emitted Down with detection-expired diagnostics during silence. Withdrawal is inferred from Ethernet forwarding, without a routing table snapshot.

### Source 1300

**local-software-forwarding** · [Catalyst 8000V 17.18.5 Ethernet static BFD trial 1](../../fixtures/captures/iosxe/c8000v-bfd-static/trial-1/provenance.json)

All 16 paired requests and replies used the primary path per destination in each stable Up phase. When withdrawn the floating prefix used the backup 16 of 16 times and the protected-only target had zero egress. Both connected controls returned in every round.

### Source 1328

**local-readback** · [Catalyst 8000V 17.18.5 AAA lists trial 1](../../fixtures/captures/iosxe/c8000v-accounting/trial-1/observations.json)

All 19 steps returned to configuration mode without a recognized rejection. Both projections retained 16 exact lines, including activation, login, EXEC, command authorization and selected accounting. No live AAA decision or collector test.

### Source 1329

**local-mismatch** · [Catalyst 8000V 17.18.5 AAA lists trial 1](../../fixtures/captures/iosxe/c8000v-accounting/trial-1/observations.json)

Three command accounting inputs containing group radius had no exact line match in either read. An exact match filter cannot identify rewrites. Review the destinations and verify delivery separately.

### Source 1333

**local-readback** · [Catalyst 8000V 17.18.5 accounting controls](../../fixtures/captures/iosxe/c8000v-audit/trial-1/observations.json)

Matched two TACACS+ command lists and all three EXEC controls in both reads, including EXEC with RADIUS, two-group broadcast and disabled EXEC accounting. No attached user or collector.

### Source 1334

**local-mismatch** · [Catalyst 8000V 17.18.5 accounting controls](../../fixtures/captures/iosxe/c8000v-audit/trial-1/observations.json)

All 18 commands returned to the global prompt. Five command accounting lists with RADIUS and one explicit command accounting none were absent in both selected reads. No alternate global form matched the projection. Do not infer delivery or a cause.

### Source 1335

**local-readback** · [Catalyst 8000V 17.18.5 detached view controls](../../fixtures/captures/iosxe/c8000v-audit/trial-1/observations.json)

Both scoped reads returned all six view lines with the original action and OID spellings, including symbolic and numeric wildcard forms. No users, community, agent access or effective permissions tested.

### Source 1349

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

Both ordinary reads at each stage contained the SSH authentication timeout, first 45 then 60 seconds. Version 2 was visible before any SSH change only with defaults included. No login or key exchange tested.

### Source 1350

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

The console returned line con 0 and exec-timeout 5 30 twice after the edit. Only one earlier read selected 15 30. No VTY or session expiry test.

### Source 1351

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

All four post-configuration reads with defaults included selected ip routing. The ordinary query did not. This does not establish a change in state or packet forwarding.

### Source 1352

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

GigabitEthernet1 showed shutdown at baseline and in both final reads after explicit shutdown. No shutdown line was selected on the two intermediate reads. No positive link-state check.

### Source 1353

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

Both stages returned vrf forwarding Mgmt-vrf and the selected IPv4 address under GigabitEthernet2 twice. This was a synthetic VRF on an ordinary Ethernet interface. No dedicated management port or reachability test.

### Source 1354

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

Both reads per stage on GigabitEthernet1 returned IPv6 RA interval 120 40 and lifetime 600, then 150 50 and 601. No advertisements were measured.

### Source 1355

**local-readback** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

All four scoped reads of GigabitEthernet1 returned vrrp 1 ip 192.0.2.1. No second router, election or failover test.

### Source 1356

**local-mismatch** · [Catalyst 8000V 17.18.05 focused comparison trial 1](../../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json)

The separate access-list display returned ordered LAB6 sequences 10 and 30 four times. The filtered running configuration never selected those lines. Preserve the discrepancy. No ACL binding or traffic test.

### Source 1370

**local-readback** · [Catalyst 8000V 17.18.05 IPv6 filters trial 1](../../fixtures/captures/iosxe/c8000v-acl6/trial-1/provenance.json)

The same two ordered LAB6 entries came back in four full and four filtered configuration reads with the sequence keyword first. The incoming binding matched on GigabitEthernet1. The separate operational view put the sequence last.

### Source 1371

**local-mismatch** · [Catalyst 8000V 17.18.05 IPv6 filters trial 1](../../fixtures/captures/iosxe/c8000v-acl6/trial-1/provenance.json)

The full read immediately after moving the list to GigabitEthernet2 did not select the outbound binding. The command was accepted. Traffic behavior is recorded separately. No line was reconstructed.

### Source 1372

**local-software-forwarding** · [Catalyst 8000V 17.18.05 IPv6 filters trial 1](../../fixtures/captures/iosxe/c8000v-acl6/trial-1/provenance.json)

Fifteen IPv6 UDP packets arrived before attaching the list and fifteen after detaching. On each of the inbound and outbound trials, all six control packets arrived on ports 4999 and 5101. None of nine packets on ports 5000, 5050 and 5100 reached the second Ethernet link. No physical switch tested.

### Source 1373

**local-readback** · [Catalyst 8000V 17.18.05 IPv6 filters trial 2](../../fixtures/captures/iosxe/c8000v-acl6/trial-2/provenance.json)

Full running configuration before and after traffic and separate interface queries confirmed moving LAB6 from ingress on GigabitEthernet1 to egress on GigabitEthernet2 and removing the binding. Both message queries returned the name port-unreachable for numeric ICMPv6 type 1 code 4.

### Source 1374

**local-software-forwarding** · [Catalyst 8000V 17.18.05 IPv6 filters trial 2](../../fixtures/captures/iosxe/c8000v-acl6/trial-2/provenance.json)

The second guest repeated all 60 scored packets. All fifteen crossed before and after binding. Six passed with each binding while none on or between the tested UDP limits reached the destination. This applies only to the tested samples and virtual forwarding path.

### Source 1375

**local-rejection** · [Catalyst 8000V 17.18.05 IPv6 filters trial 2](../../fixtures/captures/iosxe/c8000v-acl6/trial-2/provenance.json)

One unbound IPv6 UDP deny using fragments together with log-input was rejected. Both individual options and other releases require separate checks. Offline device review flags this combination.

### Source 1376

**local-mismatch** · [Catalyst 8000V 17.18.05 IPv6 filters trial 2](../../fixtures/captures/iosxe/c8000v-acl6/trial-2/provenance.json)

The first LAB6 filtered read was empty. Only five EDGE-MSG entries were selected in the full read and ten in the filtered read. Neither included the accepted numeric type 2 without a code after the named rule. No missing statements inferred.

### Source 1377

**local-readback** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

Both reads retained the PARTNER VRF, RD 64512:21 and separate import and export targets under IPv4 and IPv6. The provider BGP headers were rejected. No route exchange or forwarding.

### Source 1378

**local-rejection** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

Both address-family vpnv4 unicast and address-family vpnv6 unicast were rejected with invalid input. Four child commands were skipped. This does not rule out other spellings, packages or releases.

### Source 1379

**local-rejection** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

The CLI marked ip cef incomplete, and rejected global and port mpls ip. The Ethernet address was present twice. No labeled packets were sent.

### Source 1380

**local-rejection** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

The guest rejected mpls label protocol ldp and mpls ldp router-id Loopback102 force. Both reads included the loopback address. No peer was connected.

### Source 1381

**local-rejection** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

The router rejected bmp initial-refresh, bmp server 1 and neighbor bmp-activate in the BGP process. Six subordinate commands were skipped. No collector was attached.

### Source 1382

**local-rejection** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

BGP address-family link-state link-state, OSPF distribute link-state instance-id 33 throttle 6 and IS-IS distribute link-state level-1 were rejected here. The neighbor activation was skipped.

### Source 1383

**local-mismatch** · [Catalyst 8000V 17.18.05 transport trial 1](../../fixtures/captures/iosxe/c8000v-transport/trial-1/provenance.json)

The process and NET appeared twice. The first read omitted is-type level-1 and metric-style wide. Both appeared on the second read only, so neither was credited.

### Source 1384

**local-rejection** · [Catalyst 8000V 17.18.05 security trial 1](../../fixtures/captures/iosxe/c8000v-security/trial-1/provenance.json)

The CLI rejected both security zones, all three inspection class definitions and the inspection policy. Dependent zone pair and Ethernet assignments were skipped. No traffic was tested.

### Source 1385

**local-rejection** · [Catalyst 8000V 17.18.05 security trial 1](../../fixtures/captures/iosxe/c8000v-security/trial-1/provenance.json)

All five section headers for the IKEv2 proposal, policy and profile, the IPsec transform and the IPsec profile returned invalid input. The filtered version check did not identify the active packages. No authentication or tunnel test.

### Source 1393

**local-readback** · [Catalyst 8000V 17.18.05 MOTD](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

The same synthetic message appeared in both reads using the device's caret-C delimiter. No terminal login was attempted.

### Source 1394

**local-readback** · [Catalyst 8000V 17.18.05 operator](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

Both reads matched the synthetic account with privilege 5 and a hashed credential. Only the name and privilege were projected. Login and command authorization were not tested.

### Source 1395

**local-readback** · [Catalyst 8000V 17.18.05 SCP](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

Both reads retained ip scp server enable. No SSH authorization or file transfer was tested.

### Source 1396

**local-readback** · [Catalyst 8000V 17.18.05 DNS server](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

Both reads retained the static host, resolver address and explicit server enable. No query or forwarding test.

### Source 1397

**local-readback** · [Catalyst 8000V 17.18.05 manual applet](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

Both reads retained the named manual applet, event none and its syslog action. The applet was never invoked.

### Source 1398

**local-readback** · [Catalyst 8000V 17.18.05 periodic subscription](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

The subscription, encoding, filter, source, stream, interval and inline receiver appeared twice. No receiver was running. Validity of the XPath and actual delivery were not established.

### Source 1399

**local-rejection** · [Catalyst 8000V 17.18.05 gNxI listener](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

The process command, plaintext server and alternate port each returned invalid input and were absent twice. This result is limited to this image and boot state.

### Source 1400

**local-mismatch** · [Catalyst 8000V 17.18.05 temporary EPC setup](../../fixtures/captures/iosxe/c8000v-management/trial-1/provenance.json)

The interface, IPv4 host filter, buffer and cleanup returned to EXEC without a recognized error. Neither parameter query matched any expected setting. No capture was started or payload inspected.

### Source 1404

**documented** · [IOS XE carrier-grade NAT port blocks](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/xe-3s/nat-xe-3s-book/iadnat-bpa.html)

Bulk allocation, paired address limits and a version 9 collector. Verify forwarding hardware, capacity, pool restrictions and logging independently.

### Source 1411

**documented** · [Catalyst 9300 IOS XE 17.15 phone VLAN](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/layer_2_3_commands.pdf#page=174)

Phone VLAN number or name, priority tag, none, untagged and reset. Verify actual advertisement, voice and data traffic and port security capacity on a Catalyst.

### Source 1412

**documented** · [Catalyst 9300 IOS XE 17.15 Authentication Manager](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/configuration_guide/sec/b_1715_sec_9300_cg/configuring_ieee_802_1x_port_based_authentication.html)

Separate failed authentication, no response, RADIUS loss and recovery. Critical voice authorization has no effect in single-host or multi-host mode. Verify with clients on hardware.

### Source 1413

**caveat** · [Catalyst 4500 IOS XE 3.11.xE switch reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd.pdf#page=64)

Inline retry accepts 0 through 5 in this reference. The Catalyst 9300 guide shows a separate retry line. Test the exact command style against the target release.

### Source 1414

**caveat** · [Catalyst 9300 IOS XE 17.18 policy controls](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/1718-ibns-commands.html)

Interface authentication events do not represent an IBNS subscriber control policy. Check the active policy mode before conversion or deployment.

### Source 1422

**documented** · [Catalyst 8000V package selection](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/configure-licenses-throughput-c8000v.html)

The documented boot selection pairs a Network tier with the matching DNA add-on. Current and next reload states must be distinguished. No guest license was modified.

### Source 1423

**documented** · [Catalyst 9300 IOS XE 17.15 boot options](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/system_management_commands.pdf#page=55)

An optional matching DNA add-on and bare removal differ from the documented 8000V pair. Check the specific device before accepting a base-only selection.

### Source 1424

**documented** · [IOS XE 17 temporary capture parameters](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services.pdf#page=146)

The parameter view can return the setup in command form. A prompt after setup alone cannot establish the interface, direction, filter or buffer.

### Source 1425

**caveat** · [Catalyst switch inactive capture status](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/embedded-packet-capture.html)

The switch guide shows status, interface, direction, filter and buffer separately. Verify the actual 8000V display format before assuming it is identical.

### Source 1426

**local-incomplete** · [Catalyst 8000V 17.18.05 software survey trial 1](../../fixtures/captures/iosxe/c8000v-survey/trial-1/provenance.json)

The first software query group timed out before a complete result. No active tier was determined, and neither temporary capture point was attempted.

### Source 1427

**local-mismatch** · [Catalyst 8000V 17.18.05 inactive points trial 2](../../fixtures/captures/iosxe/c8000v-survey/trial-2/provenance.json)

LAB-CAP was unavailable. Both ROSE2 reads found the incoming interface and IPv4 host pair. Both status views showed an inactive point and circular 5 MB buffer. An unclassified parameter and extra status label leave complete verification open. No packets recorded.

### Source 1428

**local-incomplete** · [Catalyst 8000V 17.18.05 software survey trial 2](../../fixtures/captures/iosxe/c8000v-survey/trial-2/provenance.json)

The filtered boot setting query timed out after the version and usage queries. No software label report was saved. Licensing was unchanged.

### Source 1454

**documented** · [Autonomous IOS XE 17.x Snort IPS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_utd_integ_ids_ips.html)

UTD can select individual data interfaces or all supported routed interfaces. Confirm the service image, data path and fail mode on the exact router.

### Source 1455

**documented** · [ISR Firepower IDS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec_data_fpwr_utd_xe.html)

Advanced sensor handoff and rate settings require an eligible ISR and matching software. Check command spelling, packet delivery and recovery on the intended train.

### Source 1457

**local-rejection** · [Catalyst 8000V 17.18.05 UTD trial 1](../../fixtures/captures/iosxe/c8000v-utd/trial-1/provenance.json)

The standalone guest rejected the standard policy header, the UTD service context and interface enablement. Fifteen filtered reads found no selected UTD setting. The trial used no separate inspection package. No conclusion on other releases or hardware.

### Source 1505

**local-readback** · [Catalyst 8000V 17.18.05 IPv4 address roles](../../fixtures/captures/iosxe/c8000v-secondary/observations.txt)

Both restored selections showed two secondary IPv4 addresses before the primary on GigabitEthernet1 and GigabitEthernet2.17 with VLAN 410. Both enabled reads returned global smart relay. Only one showed the tagged helper. No DHCP packets.

### Source 1506

**local-incomplete** · [Catalyst 8000V 17.18.05 IPv4 address roles](../../fixtures/captures/iosxe/c8000v-secondary/observations.txt)

Seven of fourteen interface selections missed expected lines. Neither selection after partial withdrawal was complete. The offline replay excludes partial reads and keeps the separate route checks.

### Source 1507

**local-control-plane** · [Catalyst 8000V 17.18.05 IPv4 address roles](../../fixtures/captures/iosxe/c8000v-secondary/observations.txt)

Two connected route queries agreed at all seven steps, including withdrawal of one secondary per port, primary replacement, restoration and clearing. No traffic or restart check.

### Source 1538

**documented** · [Autonomous IOS XE 17.x WAN MACsec](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_wan_macsec_MKA_support_enhancements.html)

Physical Ethernet EAPoL mappings, parent tag visibility and subinterface key-chain references. Verify the provider handoff, available ports and inherited settings on the specific router.

### Source 1632

**documented** · [Catalyst 4500 IOS XE 3.11.xE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/command/reference/xe-311-cmd/ch2a_ins.html)

Directional pause controls include desired. Defaults depend on the module and port. Check other Catalyst families separately.

### Source 1634

**documented** · [Catalyst 9400 IOS XE 26.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/26-x/command_reference/b_26x_9400_cr/interface_and_hardware_commands.html)

The combined speed auto-list form and legacy speed auto form select rates to offer. Verify media and module capabilities.

### Source 1646

**documented** · [Catalyst 9300 IOS XE 17.9 protected ports](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/configuration_guide/sec/b_179_sec_9300_cg/configuring_port_based_traffic_control.html)

Protection is local to a single logical switch or stack. A protected port can still exchange traffic with ordinary ports. Verify all EtherChannel members.

### Source 1649

**documented** · [Catalyst 9300 IOS XE 26.x flooding](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/26-x/command_reference/b_26x_9300_cr/interface_and_hardware_commands.html)

Explicit controls for unknown multicast and unicast flooding on switched egress. Test routed and IP multicast cases independently.

### Source 1656

**documented** · [Catalyst 9300 IOS XE 17.15](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/ip_multicast_routing.html)

Add or remove a static router port per VLAN. Check dynamic discovery, group state and forwarding on the target.

### Source 1688

**local-incomplete** · [Catalyst 8000V 17.18.05 software levels trial 1](../../fixtures/captures/iosxe/c8000v-levels/trial-1/provenance.json)

The router reached the privileged prompt. The shared setup timed out before either software query, so the dedicated check now stays in EXEC mode.

### Source 1689

**local-incomplete** · [Catalyst 8000V 17.18.05 software levels trial 2](../../fixtures/captures/iosxe/c8000v-levels/trial-2/provenance.json)

Two version and usage checks on one autonomous guest matched. The summary reported no licenses in use. The reader could not verify the active and next software packages. No settings were saved or licenses changed.

### Source 1703

**local-readback** · [Catalyst 8000V 17.18.5 Ethernet tracking](../../fixtures/captures/iosxe/c8000v-links/trial-1/provenance.json)

Two reads confirmed 33 of 42 settings including the symmetric carrier timer, line and IP routing checks, Boolean lists, inversion, nested dependencies, tracked primary and floating backup. No failover or traffic test.

### Source 1704

**local-rejection** · [Catalyst 8000V 17.18.5 Ethernet tracking](../../fixtures/captures/iosxe/c8000v-links/trial-1/provenance.json)

The second port rejected separate carrier-delay up 5 and carrier-delay down msec 50. The first retained carrier-delay msec 250.

### Source 1705

**local-mismatch** · [Catalyst 8000V 17.18.5 Ethernet tracking](../../fixtures/captures/iosxe/c8000v-links/trial-1/provenance.json)

Three accepted settings did not appear in the filtered output and four member lines appeared only once. Weight, percentage and object 1000 membership remain incomplete.

### Source 1768

**documented** · [Autonomous IOS XE EoGRE](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ir-eogre.html)

Single client VLAN over IPv4 or IPv6 with a literal or interface source. The Ethernet source and status examples are synthetic. Check peer and lease state separately. No GENEVE or GRETAP interoperability is inferred.

### Source 1773

**documented** · [Cisco SD-Routing enterprise security command reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html)

The device example places sslproxy alongside sd-routing. Only Manager-enrolled autonomous IOS XE is in scope. Bundle paths and trustpoint names are references only. No enrolled lab or policy installation verified.

### Source 1774

**local-readback** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 1](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-1/provenance.json)

Eight of 16 commands matched both reads. Local pools, default and timed manual prefixes without IAIDs, infinite lifetimes, timed allocation and Ethernet attachment were retained. No lease was requested.

### Source 1775

**local-rejection** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 1](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-1/provenance.json)

The router rejected the single lifetime infinite form and the ten-digit IAID 4294967295. Both commands are covered by negative parser tests.

### Source 1776

**local-mismatch** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 1](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-1/provenance.json)

Five accepted association ID lines did not match the submitted spelling. Untimed automatic allocation matched only the first read. These checks alone cannot distinguish rewritten output from an incomplete console response.

### Source 1777

**local-readback** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 2](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-2/provenance.json)

Both reads matched 12 commands exactly and 8 with the same eight-digit uppercase hexadecimal IAID. The submitted and saved forms of these 20 commands produce identical structured data. No client traffic was sent.

### Source 1778

**local-rejection** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 2](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-2/provenance.json)

Single infinite lifetime, the ten-digit decimal IAID 4294967295 and the 0x10 spelling were rejected. All three are retained as negative cases.

### Source 1779

**local-mismatch** · [Catalyst 8000V 17.18.5 DHCPv6 delegation trial 2](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-2/provenance.json)

The server attachment on GigabitEthernet1 matched only on the second read. Both reads matched in trial 1. Further interface and client checks are required.

### Source 1790

**documented** · [IOS XE 17.x IS-IS point-to-point Ethernet](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=1253)

Eight native variations were converted offline. The EOS guest exercised the translated Level 2 configuration. Native XE adjacency remains untested.

### Source 1825

**documented** · [Catalyst 4500 IOS XE 3.11.xE fixed 10G fiber](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466)

The guide distinguishes 10G defaults and excludes desired. Its explicit send example uses a Gigabit port. Verify send support on the selected 10G module.

### Source 1826

**documented** · [Catalyst 4500 IOS XE 3.10.xE show flowcontrol](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-10-0E/command/reference/xe-310-cmd/show1.html)

The sample has separate 10G administrative and operational fields with receive on and operation off. Keep both values when comparing peers.

### Source 1837

**local-software-forwarding** · [Catalyst 8000V IOS XE 17.18.05 routed ACL traffic](../../fixtures/captures/iosxe/c8000v-acl-portable/projection.txt)

All 240 packet outcomes matched the expected decisions before and after ACL attachment, removal and reapplication on isolated routed links. Managed cEdge and hardware behavior remain untested.

### Source 1838

**local-incomplete** · [Catalyst 8000V IOS XE 17.18.05 routed ACL first read](../../fixtures/captures/iosxe/c8000v-acl-portable/projection.txt)

The first post-attachment read omitted the IPv6 binding and two ACL entries. The later read contained all three, as did both reads after reapplication. The cause of the initial omission is unknown.

### Source 1846

**documented** · [CSR 1000V and ASR 1000 AppNav-XE](https://www.cisco.com/c/en/us/td/docs/routers/access/4400/appnav/csr-asr/appnav-book/csr_detail_config.html)

Cisco documents autonomous WAAS policies, primary and backup service nodes and Ethernet interception. A compatible image and WAAS peers are required to check redirection. Discovery applies to CSR only.

### Source 1847

**caveat** · [Catalyst 8000V AppQoE scope](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8000v-edge-software/catalyst-8000v-edge-software-ds.html)

The data sheet describes AppQoE in SD-WAN mode. Separate autonomous AppNav-XE commands on earlier CSR and ASR releases cannot establish feature availability on this platform.

### Source 1849

**local-rejection** · [Catalyst 8000V IOS XE 17.18.05 AppNav-XE](../../fixtures/captures/iosxe/c8000v-appnav/provenance.json)

Both groups, class, policy, context and Ethernet interception were rejected. Eight dependent commands were skipped. Both reads returned only the ordinary Ethernet interface. Verify standalone WAAS on a compatible CSR or ASR with service nodes.

### Source 1861

**documented** · [Catalyst 9200 IOS XE 26.x command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/26-x/command_reference/b_26x_9200_cr/layer_2_3_commands.html)

Global PortFast edge BPDU Guard and filter defaults and their no forms. Treat a removed default separately from an explicit interface setting.

### Source 1867

**documented** · [Catalyst 3850 IOS XE 16.9 PortFast](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3850/software/release/16-9/configuration_guide/lyr2/b_169_lyr2_3850_cg.pdf#page=81)

The shorter PortFast default command applies to nontrunking ports. Verify the release before using the edge-qualified form.

### Source 1869

**documented** · [Catalyst 9300 IOS XE 16.10 guard shutdown scope](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/16-10/command_reference/b_1610_9300_cr/interface_and_hardware_commands.html)

The per-VLAN shutdown command is separate from enabling recovery and selecting a shared retry interval. Verify containment on physical VLANs.

### Source 1879

**documented** · [IOS XE Secure CDP](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/command/cdp-cr-book/cdp-cr-a1.html)

A port list takes precedence over a global list. Confirm member support, peer behavior and persistence after role changes or reload on the target image.

### Source 1881

**local-readback** · [Catalyst 8000V 17.18.05 CDP filter definitions trial 1](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-1/projection.psv)

Both named lists and all six requested field names appeared in two reads. The router displayed capability before platform. This confirms the definitions only.

### Source 1882

**local-mismatch** · [Catalyst 8000V 17.18.05 CDP filter bindings trial 1](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-1/projection.psv)

The request omitted explicit CDP activation. Both global and Ethernet filter commands returned errors. Neither binding appeared on either read. This trial did not establish the cause.

### Source 1883

**local-readback** · [Catalyst 8000V 17.18.05 CDP activation trial 2](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-2/projection.psv)

After explicit cdp run on a fresh guest the status described an advertisement interval. Both lists, six members and the global filter binding appeared twice.

### Source 1884

**local-mismatch** · [Catalyst 8000V 17.18.05 CDP port binding trial 2](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-2/projection.psv)

The router accepted the GigabitEthernet1 filter command but its exact line did not match on either scoped read. This trial measured no peer advertisements.

### Source 1885

**local-incomplete** · [Catalyst 8000V 17.18.05 CDP peer trial 3](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-3/provenance.json)

Setup timed out before any CDP commands or observations. The repeat used the original router prompt.

### Source 1886

**local-readback** · [Catalyst 8000V 17.18.05 CDP peer trial 4](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-4/projection.psv)

With both links and CDP explicitly enabled the port binding matched in the override window. The global binding remained when the override was removed. Both were absent after removing the global binding.

### Source 1887

**local-control-plane** · [Catalyst 8000V 17.18.05 CDP peer trial 4](../../fixtures/captures/iosxe/c8000v-cdp-filter/trial-4/projection.psv)

Across 48 CDPv2 advertisements the global list suppressed capability and platform. The override on port one restored both and suppressed software version. Port two kept the default. Removing each binding restored the predicted fields.

### Source 1893

**documented** · [IOS XE 17.x IP split horizon](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irr-cfg-info-prot-0.html)

Autonomous Ethernet port control. Check behavior on the actual tagged handoff and release.

### Source 1902

**local-incomplete** · [Catalyst 8000V 17.18.05 isolated capture attempt 1](../../fixtures/captures/iosxe/c8000v-epc/trial-1/provenance.json)

Both parameter reads matched one inbound filter. Four controls crossed the link while the counter stayed at zero. The console timed out after the three matching packets crossed and before their count or cleanup was preserved.

### Source 1903

**local-operation** · [Catalyst 8000V 17.18.05 isolated capture attempt 2](../../fixtures/captures/iosxe/c8000v-epc/trial-2/provenance.json)

Three separate filters on two isolated Ethernet links. Nine positive and twelve control probes were delivered. Counts at each point were zero after controls, three after matches and stop, then zero after clear. All three removals returned empty inventories. The second reverse view had one extra unclassified parameter. Status text also remains unresolved. No packet data saved.

### Source 1911

**local-incomplete** · [Catalyst 8000V 17.18.5 edge trial 1](../../fixtures/captures/iosxe/c8000v-edge/trial-1/provenance.json)

Extra data after the end marker invalidated this observation. No configuration readback was retained.

### Source 1912

**local-readback** · [Catalyst 8000V 17.18.5 edge trial 2](../../fixtures/captures/iosxe/c8000v-edge/trial-2/provenance.json)

All 24 selected settings matched on replay of the unchanged capture. Separate per-port suppression, interface overload and both TCP and UDP port forwards. The router listed UDP first. No live BGP, translation, port state or event delivery test.

### Source 1913

**local-readback** · [Catalyst 8000V 17.18.5 edge trial 3](../../fixtures/captures/iosxe/c8000v-edge/trial-3/provenance.json)

All 24 selected settings matched before traffic. The filtered output matched trial 2 byte for byte. Fixed endpoint ARP entries were added after the readback.

### Source 1914

**local-software-forwarding** · [Catalyst 8000V 17.18.5 edge trial 3](../../fixtures/captures/iosxe/c8000v-edge/trial-3/provenance.json)

Two concurrent UDP clients shared one public address and received reverse-order replies. TCP and UDP on 8443 reached different hosts on 443 and replied. No marked delivery on UDP 8444 during three seconds. Thirteen routed datagrams matched. Isolated software forwarding only.

### Source 1918

**local-incomplete** · [Catalyst 8000V 17.18.5 Ethernet alerts trial 4](../../fixtures/captures/iosxe/c8000v-edge/trial-4/provenance.json)

A late message stopped the first test after the baseline link changes. No delivery report.

### Source 1919

**local-incomplete** · [Catalyst 8000V 17.18.5 Ethernet alerts trial 5](../../fixtures/captures/iosxe/c8000v-edge/trial-5/link-alerts.json)

Ten changes and ten control probes. Seven events were outside the expected 15-second windows or directions. Suppression remains inconclusive in this run.

### Source 1920

**local-incomplete** · [Catalyst 8000V 17.18.5 Ethernet alerts trial 6](../../fixtures/captures/iosxe/c8000v-edge/trial-6/link-alerts.json)

A baseline linkDown trap arrived in the initial up window. All eight changes after the baseline matched. The run failed the 45-second timing check.

### Source 1921

**local-operation** · [Catalyst 8000V 17.18.5 Ethernet alerts trial 7](../../fixtures/captures/iosxe/c8000v-edge/trial-7/link-alerts.json)

All ten carrier changes and ten receiver probes matched. Six SNMP link traps and twelve syslog messages arrived across baseline, independent suppression, both off and restoration. The first trap took 57.523 seconds in a 120-second baseline. Nine other windows lasted 45 seconds. Isolated virtual Ethernet only.

### Source 1922

**local-readback** · [Catalyst 8000V 17.18.5 shared WAN trial 1](../../fixtures/captures/iosxe/c8000v-vrf-pat/trial-1/provenance.json)

Both named routing tables kept the same private subnet, global next-hop resolution, independent VLAN tags and interface overload. All 29 selected settings matched.

### Source 1923

**local-incomplete** · [Catalyst 8000V 17.18.5 shared WAN trial 1](../../fixtures/captures/iosxe/c8000v-vrf-pat/trial-1/vrf-pat.json)

Only the WAN answered the peer ARP check. No client packet was sent. The default virtual adapter settings did not establish a working trunk in this trial.

### Source 1924

**local-incomplete** · [Catalyst 8000V 17.18.5 shared WAN trial 2](../../fixtures/captures/iosxe/c8000v-vrf-pat/trial-2/provenance.json)

Unexpected console data followed the end marker. The response was discarded before the traffic test. No settings or packets credited.

### Source 1925

**local-readback** · [Catalyst 8000V 17.18.5 shared WAN trial 3](../../fixtures/captures/iosxe/c8000v-vrf-pat/trial-3/provenance.json)

All 29 selected settings matched trial 1 byte for byte. BLUE and GREEN use separate VLANs, the same subnet, a shared source list and a shared global WAN next hop.

### Source 1926

**local-software-forwarding** · [Catalyst 8000V 17.18.5 shared WAN trial 3](../../fixtures/captures/iosxe/c8000v-vrf-pat/trial-3/vrf-pat.json)

Two clients with identical IP and UDP port used separate translations on the global WAN. Reverse-order replies reached the correct MAC on VLANs 20 and 10. A third public port showed no marked delivery during three seconds. No general inter-VRF isolation or hardware test.

### Source 1927

**local-readback** · [Catalyst 8000V 17.18.5 overlapping TCP trial 1](../../fixtures/captures/iosxe/c8000v-vrf-tcp/trial-1/provenance.json)

All 53 selected lines matched. Four VRFs share the inside subnet, a source list and the global WAN gateway. Two rules use the WAN interface and two select separate public pools.

### Source 1928

**local-software-forwarding** · [Catalyst 8000V 17.18.5 overlapping TCP trial 1](../../fixtures/captures/iosxe/c8000v-vrf-tcp/trial-1/vrf-tcp.json)

All 36 TCP segments matched. Two clients shared the WAN IP with distinct ports and two retained port 45000 on different pool addresses. Replies reached the intended VLAN and MAC through connection close. No expiry, failover or hardware test.

### Source 1929

**local-incomplete** · [Catalyst 8000V 17.18.5 UDP idle trial 1](../../fixtures/captures/iosxe/c8000v-vrf-idle/trial-1/provenance.json)

The first read lacked the closing marker for GREEN. All 35 selected lines were discarded and the traffic check did not start.

### Source 1930

**local-readback** · [Catalyst 8000V 17.18.5 UDP idle trial 2](../../fixtures/captures/iosxe/c8000v-vrf-idle/trial-2/provenance.json)

All 36 selected settings matched, including seven translation timers. The two clients share one public interface and the same inside address and port.

### Source 1931

**local-incomplete** · [Catalyst 8000V 17.18.5 UDP idle trial 2](../../fixtures/captures/iosxe/c8000v-vrf-idle/trial-2/vrf-idle.json)

Unexpected UDP traffic after 21 matching packets stopped the run before idle probes. Its origin is unknown. The partial report cannot pass replay.

### Source 1932

**local-readback** · [Catalyst 8000V 17.18.5 UDP idle trial 3](../../fixtures/captures/iosxe/c8000v-vrf-idle/trial-3/provenance.json)

One incomplete response was discarded. The next read matched trial 2 in full, including a 60-second UDP timer.

### Source 1933

**local-software-forwarding** · [Catalyst 8000V 17.18.5 UDP idle trial 3](../../fixtures/captures/iosxe/c8000v-vrf-idle/trial-3/vrf-idle.json)

Two replies to the idle port showed no test delivery after three minutes. Both active controls reached VLAN 20. VLAN 10 reopened on its original public port and received the right reply. Exact expiration time and non-UDP timers remain unmeasured.

### Source 1934

**local-readback** · [Catalyst 8000V 17.18.5 dual WAN trial 1](../../fixtures/captures/iosxe/c8000v-dual-wan/trial-1/provenance.json)

Matched 24 settings across three routed Ethernet ports. The primary disabled SNMP link traps and the backup disabled link logging. Alert delivery was outside this test.

### Source 1935

**local-software-forwarding** · [Catalyst 8000V 17.18.5 dual WAN trial 1](../../fixtures/captures/iosxe/c8000v-dual-wan/trial-1/dual-wan.json)

New UDP flows and controls used primary, backup and restored primary. Existing flows kept their public addresses across exit changes. No reply was sent to the disconnected primary. The backup flow received its reply via the backup after recovery.

### Source 1944

**local-readback** · [Catalyst 8000V 17.18.5 overlapping static NAT trial 1](../../fixtures/captures/iosxe/c8000v-vrf-static/trial-1/running-readback.cfg)

One complete response matched all 27 selected settings after the reader discarded a noisy response. Two inside VRFs mapped the same private server to distinct global addresses.

### Source 1945

**local-software-forwarding** · [Catalyst 8000V 17.18.5 overlapping static NAT trial 1](../../fixtures/captures/iosxe/c8000v-vrf-static/trial-1/vrf-static.json)

Four outside UDP requests reached the correct VLAN. Four replies used their assigned public source addresses. A probe to an unassigned address produced no UDP delivery for three seconds.

### Source 1946

**local-readback** · [Catalyst 8000V 17.18.5 mixed NAT trial 1](../../fixtures/captures/iosxe/c8000v-vrf-mixed/trial-1/running-readback.cfg)

One complete readback matched 31 settings after an incomplete 29-line response. Both customer VRFs have one static server mapping and share the same outbound ACL and interface address.

### Source 1947

**local-software-forwarding** · [Catalyst 8000V 17.18.5 mixed NAT trial 1](../../fixtures/captures/iosxe/c8000v-vrf-mixed/trial-1/vrf-mixed.json)

Fourteen UDP deliveries matched. Separate server addresses and two stable PAT ports kept the overlapping networks distinct. Both probes outside the NAT ACL reached the WAN with the private source unchanged.

### Source 1948

**local-readback** · [Catalyst 8000V 17.18.5 WAN output filter trial 1](../../fixtures/captures/iosxe/c8000v-vrf-filter/trial-1/running-readback.cfg)

The initial configuration returned 35 selected settings. The router confirmed the output binding before removal, while absent and after restoration.

### Source 1949

**local-software-forwarding** · [Catalyst 8000V 17.18.5 WAN output filter trial 1](../../fixtures/captures/iosxe/c8000v-vrf-filter/trial-1/vrf-filter.json)

All 36 translated UDP deliveries matched. Both excluded hosts reached the WAN untranslated only while the output list was detached. Public ports stayed distinct across three rounds.

### Source 1959

**local-readback** · [Catalyst 8000V 17.18.5 input and output filters trial 1](../../fixtures/captures/iosxe/c8000v-edge-filter/trial-1/running-readback.cfg)

All 18 selected settings matched. The inside port suppressed SNMP link traps. The outside port suppressed link logging. Both interface directions were checked each round.

### Source 1960

**local-software-forwarding** · [Catalyst 8000V 17.18.5 input and output filters trial 1](../../fixtures/captures/iosxe/c8000v-edge-filter/trial-1/edge-filter.json)

Of 16 marked UDP probes, 10 reached private port 443 and six were unseen as expected. Removing each list admitted only its own additional client. Restoring both restored the original behavior.

### Source 1977

**local-incomplete** · [Catalyst 8000V 17.18.5 direct BGP filters trial 1](../../fixtures/captures/iosxe/c8000v-bgp-direct-filters/trial-1/projection.psv)

All commands returned without a recognized error. Sixteen of twenty lines matched twice. One VRF setting was unstable and the IPv6 activation and both IPv6 filter attachments were unobserved. No peer connected.

### Source 1978

**local-readback** · [Catalyst 8000V 17.18.5 direct BGP filters trial 2](../../fixtures/captures/iosxe/c8000v-bgp-direct-filters/trial-2/projection.psv)

Two consecutive complete readings returned all 20 selected settings for IPv4 and BLUE VRF IPv6, including four direct attachments. An earlier scan omitted the IPv6 family. Ten route decisions passed offline. No peers or packets were tested.

### Source 1983

**local-readback** · [Catalyst 8000V 17.18.5 static network NAT trial 1](../../fixtures/captures/iosxe/c8000v-nat-subnets/trial-1/projection.psv)

The plain, extendable and stateless network rules matched twice. The compact address and prefix were rejected. No interface bindings or packets were tested.

### Source 1984

**local-readback** · [Catalyst 8000V 17.18.5 Ethernet subnet NAT trial 1](../../fixtures/captures/iosxe/c8000v-subnet-nat/trial-1/filtered.txt)

All ten selected settings returned, including the /26 network rule and independent suppression of traps inside and logging outside. Delivery of link alerts was not tested in this trial.

### Source 1985

**local-software-forwarding** · [Catalyst 8000V 17.18.5 Ethernet subnet NAT trial 1](../../fixtures/captures/iosxe/c8000v-subnet-nat/trial-1/subnet-nat.json)

Twelve TCP segments and ten UDP datagrams matched across two isolated links. Two adjacent private hosts reached the WAN untranslated. Neither adjacent public address delivered the marked request within three seconds.
