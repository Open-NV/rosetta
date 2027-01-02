# Arista EOS

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/eos.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [cEOS-lab](https://www.arista.com/en/support/software-download) ARM on Apple Silicon.

Of 212 feature families, **157** have primary examples, **143** have strict offline cases and **129** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| V | 93 | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| P | 49 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| H | 16 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 15 | Unresolved applicability or lab path. Do not assume support. |
| - | 39 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) | [Path](../schema/search.md#match-eos-hostname) | [Vector 3](../../fixtures/typed/eos.json#L1560) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | [local-readback 905](#source-905) · [local-readback 1850](#source-1850) · [local-mismatch 1851](#source-1851) · [documented 1854](#source-1854) | [Path](../schema/search.md#match-eos-domain-and-resolver) | [Vector 2](../../fixtures/typed/eos.json#L1599) · [Strict 5](../../fixtures/research/eos.json#L318) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | [local-readback 1106](#source-1106) | [Path](../schema/search.md#match-eos-banners) | [Vector 2](../../fixtures/typed/eos.json#L1656) · [Strict 12](../../fixtures/research/eos.json#L339) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | [local-readback 905](#source-905) | — | [Strict 1](../../fixtures/research/eos.json#L325) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | [local-readback 51](#source-51) | [Path](../schema/search.md#match-eos-ntp) | [Vector 3](../../fixtures/typed/eos.json#L1784) · [Strict 1](../../fixtures/research/eos.json#L178) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | [caveat 822](#source-822) | — | [Plan 8](../../fixtures/hardware/eos.json#L3) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | V | [local-readback 624](#source-624) | — | [Strict 1](../../fixtures/research/eos.json#L626) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | [local-readback 416](#source-416) | — | [Vector 3](../../fixtures/typed/eos.json#L4710) · [Strict 1](../../fixtures/research/eos.json#L633) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | [local-readback 1217](#source-1217) · [local-readback 1221](#source-1221) | [Path](../schema/search.md#match-eos-local-users-and-rbac) | [Strict 5](../../fixtures/research/eos.json#L640) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | [local-readback 1218](#source-1218) · [local-mismatch 1219](#source-1219) · [local-readback 1222](#source-1222) · [local-mismatch 1223](#source-1223) | [Path](../schema/search.md#match-eos-aaa-method-lists) | [Strict 4](../../fixtures/research/eos.json#L668) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | [local-readback 776](#source-776) | [Path](../schema/search.md#match-eos-radius) | [Strict 4](../../fixtures/research/eos.json#L703) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | [local-readback 776](#source-776) | [Path](../schema/search.md#match-eos-tacacs) | [Strict 4](../../fixtures/research/eos.json#L710) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | [local-rejection 623](#source-623) · [local-readback 624](#source-624) | [Path](../schema/search.md#match-eos-ssh) | [Strict 2](../../fixtures/research/eos.json#L717) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | [local-incomplete 593](#source-593) · [local-incomplete 601](#source-601) | — | [Strict 1](../../fixtures/research/eos.json#L1102) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | [local-rejection 1220](#source-1220) · [local-rejection 1224](#source-1224) · [local-rejection 1387](#source-1387) · [local-readback 1388](#source-1388) · [local-rejection 1389](#source-1389) | — | [Vector 3](../../fixtures/typed/eos.json#L5753) · [Strict 2](../../fixtures/research/eos.json#L1228) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | — | — | [Plan 8](../../fixtures/hardware/eos.json#L111) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | — | — | [Strict 5](../../fixtures/research/eos.json#L1242) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | V | [local-readback 1121](#source-1121) · [local-readback 1122](#source-1122) · [local-readback 1722](#source-1722) | — | [Inspect 1](../../fixtures/research/eos.json#L724) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | [local-readback 1108](#source-1108) | — | [Vector 3](../../fixtures/typed/eos.json#L5807) · [Strict 3](../../fixtures/research/eos.json#L1095) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | [documented 390](#source-390) · [local-incomplete 1576](#source-1576) · [local-readback 1577](#source-1577) · [local-operation 1578](#source-1578) | — | — | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | [documented 1760](#source-1760) · [caveat 1761](#source-1761) · [local-syntax 1762](#source-1762) · [local-incomplete 1763](#source-1763) · [local-mismatch 1765](#source-1765) · [local-operation 1766](#source-1766) | — | [Strict 4](../../fixtures/research/eos.json#L4469) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | V | [local-readback 1097](#source-1097) · [local-rejection 1100](#source-1100) · [local-incomplete 1644](#source-1644) · [local-incomplete 1652](#source-1652) | — | [Strict 7](../../fixtures/research/eos.json#L731) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | V | [local-readback 1097](#source-1097) · [local-readback 1099](#source-1099) · [local-rejection 1100](#source-1100) | — | [Strict 10](../../fixtures/research/eos.json#L738) · [Inspect 1](../../fixtures/research/eos.json#L1046) | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | V | [local-readback 1097](#source-1097) · [local-rejection 1098](#source-1098) · [local-readback 1099](#source-1099) · [local-readback 1386](#source-1386) | — | [Strict 22](../../fixtures/research/eos.json#L549) | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | V | [local-readback 624](#source-624) | — | [Strict 1](../../fixtures/research/eos.json#L542) | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | V | [local-rejection 1098](#source-1098) · [local-readback 1386](#source-1386) | — | [Strict 10](../../fixtures/research/eos.json#L556) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | V | [local-rejection 907](#source-907) · [local-readback 908](#source-908) · [local-mismatch 909](#source-909) · [local-readback 910](#source-910) · [local-mismatch 911](#source-911) · [local-readback 912](#source-912) · [local-readback 1119](#source-1119) · [local-readback 1120](#source-1120) · [local-readback 1910](#source-1910) · [local-operation 1915](#source-1915) | — | [Vector 8](../../fixtures/typed/eos.json#L5149) · [Strict 7](../../fixtures/research/eos.json#L185) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | [local-readback 922](#source-922) · [local-incomplete 1330](#source-1330) · [local-mismatch 1331](#source-1331) · [local-readback 1332](#source-1332) · [local-readback 1910](#source-1910) · [local-operation 1915](#source-1915) | — | [Vector 2](../../fixtures/typed/eos.json#L1630) · [Strict 13](../../fixtures/research/eos.json#L353) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | — | — | [Strict 2](../../fixtures/research/eos.json#L1200) | Records, exporters, caches, sampling, templates and direction |
| sFlow | P | [local-readback 525](#source-525) | [Path](../schema/search.md#match-eos-sflow) | [Vector 3](../../fixtures/typed/eos.json#L4593) · [Strict 1](../../fixtures/research/eos.json#L192) | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | P | [local-incomplete 593](#source-593) · [local-mismatch 596](#source-596) · [local-readback 600](#source-600) | — | [Strict 3](../../fixtures/research/eos.json#L745) | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | — | — | [Plan 1](../../fixtures/hardware/eos.json#L174) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | P | [local-rejection 512](#source-512) · [local-mismatch 521](#source-521) · [local-readback 522](#source-522) · [local-readback 873](#source-873) · [local-rejection 874](#source-874) · [local-readback 875](#source-875) · [local-rejection 876](#source-876) | — | [Strict 2](../../fixtures/research/eos.json#L759) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | [local-rejection 805](#source-805) | — | [Strict 5](../../fixtures/research/eos.json#L1172) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | [local-readback 1780](#source-1780) | — | [Vector 14](../../fixtures/typed/eos.json#L6245) · [Strict 7](../../fixtures/research/eos.json#L1179) · [Plan 1](../../fixtures/hardware/eos.json#L282) | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | V | [local-readback 904](#source-904) | [Path](../schema/search.md#match-eos-ethernet-identity) | [Vector 3](../../fixtures/typed/eos.json#L2185) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | [local-mismatch 313](#source-313) · [local-readback 904](#source-904) | [Path](../schema/search.md#match-eos-administrative-state) | [Vector 2](../../fixtures/typed/eos.json#L2242) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | [documented 1429](#source-1429) · [local-readback 1431](#source-1431) · [local-readback 1433](#source-1433) · [local-mismatch 1434](#source-1434) · [local-software-forwarding 1435](#source-1435) | [Path](../schema/search.md#match-eos-frame-size) | [Vector 7](../../fixtures/typed/eos.json#L2052) · [Strict 7](../../fixtures/research/eos.json#L3909) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [local-rejection 510](#source-510) · [local-readback 518](#source-518) · [local-readback 1637](#source-1637) | [Path](../schema/search.md#match-eos-port-speed-and-duplex) | [Plan 82](../../fixtures/hardware/eos.json#L84) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-eos-optics-and-phy) | [Plan 1](../../fixtures/hardware/eos.json#L48) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | [local-readback 508](#source-508) · [local-readback 1637](#source-1637) · [local-readback 1827](#source-1827) · [local-incomplete 1828](#source-1828) | — | [Plan 2](../../fixtures/hardware/eos.json#L66) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | — | [Path](../schema/search.md#match-eos-breakout-and-lanes) | [Plan 2](../../fixtures/hardware/eos.json#L39) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | — | [Path](../schema/search.md#match-eos-poe) | [Plan 4](../../fixtures/hardware/eos.json#L30) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | — | — | [Plan 7](../../fixtures/hardware/eos.json#L156) | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | [documented 1429](#source-1429) · [documented 1430](#source-1430) · [local-readback 1431](#source-1431) · [local-mismatch 1432](#source-1432) · [local-readback 1433](#source-1433) | — | [Vector 10](../../fixtures/typed/eos.json#L1837) · [Strict 9](../../fixtures/research/eos.json#L1144) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) · [local-readback 380](#source-380) · [local-readback 381](#source-381) · [local-readback 387](#source-387) · [local-readback 498](#source-498) · [local-readback 1794](#source-1794) | — | [Strict 1](../../fixtures/research/eos.json#L766) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | V | [documented 432](#source-432) · [documented 433](#source-433) · [local-readback 477](#source-477) · [local-readback 488](#source-488) · [local-control-plane 489](#source-489) · [local-readback 767](#source-767) · [local-control-plane 768](#source-768) · [local-mismatch 769](#source-769) · [local-readback 770](#source-770) · [local-mismatch 771](#source-771) · [local-readback 772](#source-772) · [local-mismatch 773](#source-773) · [local-readback 884](#source-884) · [local-control-plane 885](#source-885) · [local-readback 1442](#source-1442) · [local-incomplete 1443](#source-1443) · [local-incomplete 1444](#source-1444) · [local-readback 1445](#source-1445) · [local-control-plane 1446](#source-1446) · [local-software-forwarding 1447](#source-1447) · [local-mismatch 1448](#source-1448) · [local-mismatch 1449](#source-1449) · [local-mismatch 1450](#source-1450) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-readback 1529](#source-1529) · [local-control-plane 1530](#source-1530) · [local-software-forwarding 1531](#source-1531) · [local-incomplete 1706](#source-1706) · [local-control-plane 1707](#source-1707) | [Path](../schema/search.md#match-eos-ethernet-wan) | [Strict 2](../../fixtures/research/eos.json#L1396) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | V | [local-readback 88](#source-88) · [local-readback 311](#source-311) · [local-readback 477](#source-477) · [local-readback 661](#source-661) · [local-readback 665](#source-665) · [local-readback 929](#source-929) · [local-readback 932](#source-932) · [local-readback 1445](#source-1445) · [local-software-forwarding 1447](#source-1447) · [local-control-plane 1504](#source-1504) · [local-readback 1514](#source-1514) · [local-control-plane 1515](#source-1515) · [local-readback 1524](#source-1524) · [local-software-forwarding 1526](#source-1526) · [local-readback 1529](#source-1529) · [local-software-forwarding 1531](#source-1531) · [local-software-forwarding 1536](#source-1536) · [local-software-forwarding 1571](#source-1571) · [local-software-forwarding 1575](#source-1575) · [local-readback 1791](#source-1791) · [local-software-forwarding 1835](#source-1835) · [local-software-forwarding 1842](#source-1842) · [local-software-forwarding 1939](#source-1939) · [local-readback 1950](#source-1950) | — | [Strict 2](../../fixtures/research/eos.json#L24) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | V | [documented 96](#source-96) · [local-readback 477](#source-477) · [local-readback 1442](#source-1442) · [local-readback 1445](#source-1445) · [local-control-plane 1446](#source-1446) · [local-software-forwarding 1447](#source-1447) · [local-control-plane 1504](#source-1504) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-readback 1529](#source-1529) · [local-control-plane 1530](#source-1530) · [local-software-forwarding 1531](#source-1531) | [Path](../schema/search.md#match-eos-802-1q-subinterfaces) | [Vector 3](../../fixtures/typed/eos.json#L1440) · [Strict 1](../../fixtures/research/eos.json#L206) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | [local-readback 658](#source-658) · [local-rejection 659](#source-659) · [local-readback 666](#source-666) · [local-software-forwarding 667](#source-667) | — | [Strict 4](../../fixtures/research/eos.json#L1151) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | V | [local-readback 500](#source-500) · [documented 960](#source-960) · [local-readback 961](#source-961) · [local-readback 962](#source-962) · [local-readback 964](#source-964) · [local-control-plane 965](#source-965) · [local-software-forwarding 966](#source-966) · [local-readback 967](#source-967) · [local-control-plane 968](#source-968) · [local-software-forwarding 969](#source-969) · [local-readback 1605](#source-1605) | [Path](../schema/search.md#match-eos-port-aggregation) | [Vector 1](../../fixtures/typed/eos.json#L2770) · [Strict 1](../../fixtures/research/eos.json#L2481) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | [local-readback 904](#source-904) · [documented 960](#source-960) · [local-readback 961](#source-961) · [local-readback 962](#source-962) · [local-incomplete 963](#source-963) · [local-readback 964](#source-964) · [local-control-plane 965](#source-965) · [local-software-forwarding 966](#source-966) · [local-readback 967](#source-967) · [local-control-plane 968](#source-968) · [local-software-forwarding 969](#source-969) · [local-mismatch 1604](#source-1604) · [local-readback 1605](#source-1605) | [Path](../schema/search.md#match-eos-lacp) | [Vector 2](../../fixtures/typed/eos.json#L2726) · [Strict 20](../../fixtures/research/eos.json#L31) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 395](#source-395) · [local-readback 614](#source-614) · [local-readback 658](#source-658) · [local-readback 666](#source-666) · [local-readback 786](#source-786) · [local-incomplete 1345](#source-1345) · [local-readback 1346](#source-1346) · [local-readback 1492](#source-1492) · [local-readback 1494](#source-1494) · [local-readback 1783](#source-1783) · [local-readback 1940](#source-1940) · [local-readback 1942](#source-1942) | [Path](../schema/search.md#match-eos-vlan-database) | [Vector 3](../../fixtures/typed/eos.json#L2422) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | [local-mismatch 392](#source-392) · [local-readback 396](#source-396) · [local-readback 614](#source-614) · [local-readback 1492](#source-1492) · [local-software-forwarding 1493](#source-1493) · [local-readback 1494](#source-1494) · [local-software-forwarding 1496](#source-1496) · [local-readback 1783](#source-1783) · [local-software-forwarding 1784](#source-1784) · [local-readback 1856](#source-1856) · [local-software-forwarding 1865](#source-1865) · [local-readback 1940](#source-1940) · [local-software-forwarding 1941](#source-1941) · [local-readback 1942](#source-1942) · [local-software-forwarding 1943](#source-1943) · [local-readback 1953](#source-1953) · [local-software-forwarding 1955](#source-1955) · [local-readback 1956](#source-1956) · [local-software-forwarding 1958](#source-1958) | [Path](../schema/search.md#match-eos-access-vlan) | [Vector 3](../../fixtures/typed/eos.json#L2441) · [Strict 1](../../fixtures/research/eos.json#L3) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 395](#source-395) · [local-readback 396](#source-396) · [local-readback 500](#source-500) · [local-readback 614](#source-614) · [local-readback 658](#source-658) · [local-readback 666](#source-666) · [local-software-forwarding 667](#source-667) · [local-readback 786](#source-786) · [local-incomplete 1345](#source-1345) · [local-readback 1346](#source-1346) · [local-readback 1348](#source-1348) · [local-readback 1492](#source-1492) · [local-software-forwarding 1493](#source-1493) · [local-readback 1494](#source-1494) · [local-software-forwarding 1496](#source-1496) · [local-readback 1783](#source-1783) · [local-software-forwarding 1784](#source-1784) | [Path](../schema/search.md#match-eos-trunk-vlans) | [Vector 9](../../fixtures/typed/eos.json#L2539) · [Strict 1](../../fixtures/research/eos.json#L10) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 786](#source-786) | — | [Strict 2](../../fixtures/research/eos.json#L17) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | - | — | — | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | P | [local-readback 614](#source-614) · [local-incomplete 1667](#source-1667) · [local-incomplete 1668](#source-1668) · [local-software-forwarding 1669](#source-1669) | — | [Strict 5](../../fixtures/research/eos.json#L773) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | V | [local-mismatch 394](#source-394) · [local-readback 396](#source-396) · [local-readback 868](#source-868) · [local-mismatch 1114](#source-1114) · [local-readback 1115](#source-1115) · [local-software-forwarding 1116](#source-1116) · [local-mismatch 1117](#source-1117) · [local-software-forwarding 1118](#source-1118) · [local-readback 1305](#source-1305) · [local-software-forwarding 1306](#source-1306) · [local-control-plane 1495](#source-1495) · [local-software-forwarding 1496](#source-1496) · [local-readback 1698](#source-1698) · [local-control-plane 1699](#source-1699) · [local-software-forwarding 1700](#source-1700) · [local-readback 1783](#source-1783) · [local-software-forwarding 1784](#source-1784) | — | [Vector 3](../../fixtures/typed/eos.json#L4425) · [Strict 26](../../fixtures/research/eos.json#L962) · [Inspect 1](../../fixtures/research/eos.json#L780) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | V | [local-readback 499](#source-499) · [local-readback 786](#source-786) | [Path](../schema/search.md#match-eos-stp) | [Strict 1](../../fixtures/research/eos.json#L164) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | V | [local-readback 499](#source-499) · [local-readback 1856](#source-1856) · [local-readback 1858](#source-1858) · [caveat 1859](#source-1859) · [local-readback 1863](#source-1863) · [local-control-plane 1864](#source-1864) · [local-software-forwarding 1865](#source-1865) · [local-readback 1871](#source-1871) · [local-software-forwarding 1872](#source-1872) · [local-mismatch 1873](#source-1873) · [local-control-plane 1874](#source-1874) · [local-software-forwarding 1875](#source-1875) · [local-readback 1940](#source-1940) · [local-readback 1942](#source-1942) | [Path](../schema/search.md#match-eos-stp-edge-protection) | [Strict 33](../../fixtures/research/eos.json#L787) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | [local-rejection 523](#source-523) | — | [Strict 2](../../fixtures/research/eos.json#L752) | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | ? | [caveat 389](#source-389) · [caveat 588](#source-588) · [local-rejection 1880](#source-1880) | — | — | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | [local-readback 904](#source-904) · [local-incomplete 1712](#source-1712) · [local-incomplete 1713](#source-1713) · [local-incomplete 1714](#source-1714) · [local-readback 1715](#source-1715) · [local-control-plane 1716](#source-1716) | [Path](../schema/search.md#match-eos-lldp) | [Vector 6](../../fixtures/typed/eos.json#L1682) · [Strict 16](../../fixtures/research/eos.json#L171) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | V | [local-readback 786](#source-786) · [caveat 789](#source-789) | [Path](../schema/search.md#match-eos-multichassis-aggregation) | [Strict 1](../../fixtures/research/eos.json#L38) · [Plan 2](../../fixtures/hardware/eos.json#L183) | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | ? | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | P | [documented 1813](#source-1813) · [local-readback 1815](#source-1815) · [local-control-plane 1816](#source-1816) | — | [Strict 2](../../fixtures/research/eos.json#L4714) · [Plan 2](../../fixtures/hardware/eos.json#L1227) | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | P | [local-mismatch 528](#source-528) · [documented 1459](#source-1459) · [local-readback 1460](#source-1460) · [local-mismatch 1461](#source-1461) · [local-readback 1462](#source-1462) · [local-software-forwarding 1464](#source-1464) | — | [Vector 4](../../fixtures/typed/eos.json#L397) · [Strict 1](../../fixtures/research/eos.json#L157) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | [local-readback 527](#source-527) · [local-mismatch 528](#source-528) · [local-readback 956](#source-956) | — | [Vector 1](../../fixtures/typed/eos.json#L4519) · [Strict 10](../../fixtures/research/eos.json#L801) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | P | [local-mismatch 392](#source-392) · [local-readback 395](#source-395) · [local-mismatch 1341](#source-1341) · [local-readback 1343](#source-1343) · [local-readback 1346](#source-1346) | — | [Strict 8](../../fixtures/research/eos.json#L808) | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | P | [local-rejection 393](#source-393) · [local-incomplete 1342](#source-1342) · [local-readback 1343](#source-1343) · [local-rejection 1344](#source-1344) · [local-rejection 1347](#source-1347) · [local-readback 1348](#source-1348) | — | [Strict 21](../../fixtures/research/eos.json#L1284) · [Inspect 1](../../fixtures/research/eos.json#L815) | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | — | — | [Strict 1](../../fixtures/research/eos.json#L1158) | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | H | [documented 1453](#source-1453) | — | [Vector 6](../../fixtures/typed/eos.json#L6102) · [Plan 5](../../fixtures/hardware/eos.json#L1182) | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | V | [documented 60](#source-60) · [local-rejection 67](#source-67) · [local-readback 88](#source-88) · [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 904](#source-904) · [local-software-forwarding 1536](#source-1536) | — | [Vector 2](../../fixtures/typed/eos.json#L1388) | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | [documented 61](#source-61) · [local-readback 904](#source-904) · [local-readback 912](#source-912) · [local-software-forwarding 1536](#source-1536) · [local-software-forwarding 1571](#source-1571) · [local-software-forwarding 1575](#source-1575) | — | [Vector 2](../../fixtures/typed/eos.json#L1414) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | [local-readback 51](#source-51) · [local-readback 88](#source-88) · [local-mismatch 213](#source-213) · [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 311](#source-311) · [local-readback 381](#source-381) · [local-readback 387](#source-387) · [local-readback 477](#source-477) · [local-readback 498](#source-498) · [local-readback 929](#source-929) · [local-readback 932](#source-932) · [local-readback 1445](#source-1445) · [local-software-forwarding 1447](#source-1447) · [local-readback 1503](#source-1503) · [local-control-plane 1504](#source-1504) · [local-readback 1514](#source-1514) · [local-control-plane 1515](#source-1515) · [local-readback 1524](#source-1524) · [local-software-forwarding 1526](#source-1526) · [local-readback 1529](#source-1529) · [local-software-forwarding 1531](#source-1531) · [local-software-forwarding 1536](#source-1536) · [local-software-forwarding 1939](#source-1939) · [local-readback 1940](#source-1940) · [local-readback 1942](#source-1942) · [local-readback 1950](#source-1950) · [local-readback 1953](#source-1953) · [local-readback 1956](#source-1956) | [Path](../schema/search.md#match-eos-ipv4-addressing) | [Vector 3](../../fixtures/typed/eos.json#L2280) · [Strict 2](../../fixtures/research/eos.json#L2285) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 311](#source-311) · [local-readback 477](#source-477) · [local-readback 760](#source-760) · [local-readback 929](#source-929) · [local-software-forwarding 1536](#source-1536) · [local-software-forwarding 1571](#source-1571) · [local-software-forwarding 1575](#source-1575) | [Path](../schema/search.md#match-eos-ipv6-addressing) | [Vector 2](../../fixtures/typed/eos.json#L2343) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | [local-readback 922](#source-922) · [local-mismatch 1843](#source-1843) | — | [Strict 6](../../fixtures/research/eos.json#L822) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | V | [local-readback 1039](#source-1039) · [local-rejection 1040](#source-1040) · [local-mismatch 1048](#source-1048) | — | [Strict 7](../../fixtures/research/eos.json#L2733) | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 477](#source-477) · [local-readback 929](#source-929) · [local-readback 930](#source-930) · [local-readback 1442](#source-1442) · [local-incomplete 1443](#source-1443) · [local-incomplete 1444](#source-1444) · [local-mismatch 1448](#source-1448) · [local-mismatch 1449](#source-1449) · [local-mismatch 1450](#source-1450) · [local-mismatch 1519](#source-1519) · [local-mismatch 1522](#source-1522) · [local-mismatch 1523](#source-1523) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-readback 1527](#source-1527) · [local-control-plane 1528](#source-1528) · [local-readback 1529](#source-1529) · [local-control-plane 1530](#source-1530) · [local-software-forwarding 1531](#source-1531) · [local-mismatch 1532](#source-1532) · [local-mismatch 1533](#source-1533) · [local-readback 1534](#source-1534) · [local-control-plane 1535](#source-1535) · [local-software-forwarding 1536](#source-1536) | [Path](../schema/search.md#match-eos-vrf-and-route-leaking) | [Vector 2](../../fixtures/typed/eos.json#L2385) · [Strict 1](../../fixtures/research/eos.json#L73) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | P | [local-readback 573](#source-573) | — | [Vector 1](../../fixtures/typed/eos.json#L3690) · [Strict 6](../../fixtures/research/eos.json#L829) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-incomplete 1508](#source-1508) · [local-incomplete 1509](#source-1509) · [local-readback 1510](#source-1510) · [local-software-forwarding 1511](#source-1511) | [Path](../schema/search.md#match-eos-dhcp-relay) | [Vector 1](../../fixtures/typed/eos.json#L3168) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | P | [local-readback 391](#source-391) · [local-mismatch 642](#source-642) · [local-readback 643](#source-643) | [Path](../schema/search.md#match-eos-dhcpv6) | [Strict 7](../../fixtures/research/eos.json#L836) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | P | [documented 579](#source-579) | — | [Strict 1](../../fixtures/research/eos.json#L1088) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | ? | [caveat 918](#source-918) · [local-rejection 1973](#source-1973) | — | — | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | V | [documented 101](#source-101) · [local-mismatch 213](#source-213) · [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-mismatch 719](#source-719) · [local-mismatch 720](#source-720) · [local-readback 721](#source-721) · [local-control-plane 722](#source-722) · [local-software-forwarding 723](#source-723) · [local-readback 871](#source-871) · [local-rejection 872](#source-872) · [local-readback 873](#source-873) · [local-rejection 874](#source-874) · [local-readback 875](#source-875) · [local-rejection 876](#source-876) · [local-mismatch 1904](#source-1904) · [local-control-plane 1905](#source-1905) · [local-software-forwarding 1906](#source-1906) · [local-readback 1907](#source-1907) · [local-control-plane 1908](#source-1908) · [local-software-forwarding 1909](#source-1909) · [local-syntax 1974](#source-1974) | [Path](../schema/search.md#match-eos-fhrp-vrrp) | [Vector 4](../../fixtures/typed/eos.json#L1506) · [Strict 8](../../fixtures/research/eos.json#L115) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | [caveat 918](#source-918) | — | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | V | [local-mismatch 549](#source-549) · [local-readback 551](#source-551) | [Path](../schema/search.md#match-eos-anycast-gateway) | [Vector 2](../../fixtures/typed/eos.json#L3548) · [Strict 1](../../fixtures/research/eos.json#L1137) | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | P | [local-incomplete 382](#source-382) · [local-rejection 388](#source-388) · [local-readback 1950](#source-1950) · [local-mismatch 1951](#source-1951) · [local-mismatch 1952](#source-1952) | — | [Strict 4](../../fixtures/research/eos.json#L843) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | ? | [caveat 798](#source-798) · [caveat 799](#source-799) | — | — | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | — | — | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | P | [local-rejection 511](#source-511) · [local-rejection 520](#source-520) | — | [Vector 6](../../fixtures/typed/eos.json#L5607) · [Strict 1](../../fixtures/research/eos.json#L850) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | [local-readback 532](#source-532) · [local-readback 535](#source-535) · [local-readback 537](#source-537) · [local-readback 539](#source-539) · [local-readback 540](#source-540) · [local-reachability 1709](#source-1709) | — | [Vector 1](../../fixtures/typed/eos.json#L4409) · [Strict 1](../../fixtures/research/eos.json#L1165) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | V | [documented 64](#source-64) · [local-readback 88](#source-88) · [local-readback 1252](#source-1252) · [local-readback 1261](#source-1261) · [documented 1308](#source-1308) · [caveat 1309](#source-1309) · [local-incomplete 1310](#source-1310) · [local-mismatch 1312](#source-1312) · [local-syntax 1313](#source-1313) · [local-readback 1314](#source-1314) · [local-control-plane 1315](#source-1315) · [local-software-forwarding 1316](#source-1316) · [local-readback 1317](#source-1317) · [local-control-plane 1318](#source-1318) · [local-software-forwarding 1319](#source-1319) · [local-incomplete 1320](#source-1320) · [local-readback 1321](#source-1321) · [local-control-plane 1322](#source-1322) · [local-software-forwarding 1323](#source-1323) · [local-mismatch 1518](#source-1518) · [local-mismatch 1519](#source-1519) · [local-readback 1520](#source-1520) · [local-control-plane 1521](#source-1521) · [local-mismatch 1522](#source-1522) · [local-mismatch 1523](#source-1523) · [local-readback 1527](#source-1527) · [local-control-plane 1528](#source-1528) · [local-mismatch 1532](#source-1532) · [local-mismatch 1533](#source-1533) · [local-readback 1534](#source-1534) · [local-control-plane 1535](#source-1535) · [local-software-forwarding 1536](#source-1536) | [Path](../schema/search.md#match-eos-static-routes) | [Vector 6](../../fixtures/typed/eos.json#L2792) · [Strict 6](../../fixtures/research/eos.json#L108) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | P | [local-mismatch 533](#source-533) · [local-mismatch 536](#source-536) · [local-mismatch 538](#source-538) · [local-readback 539](#source-539) · [local-readback 540](#source-540) | [Path](../schema/search.md#match-eos-policy-based-routing) | [Vector 6](../../fixtures/typed/eos.json#L3717) · [Strict 2](../../fixtures/research/eos.json#L857) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | [local-control-plane 1535](#source-1535) · [local-software-forwarding 1537](#source-1537) · [local-incomplete 1747](#source-1747) · [local-readback 1748](#source-1748) | — | [Strict 18](../../fixtures/research/eos.json#L864) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | V | [local-readback 380](#source-380) · [local-readback 387](#source-387) · [caveat 1309](#source-1309) · [local-incomplete 1310](#source-1310) · [local-control-plane 1311](#source-1311) · [local-mismatch 1312](#source-1312) · [local-syntax 1313](#source-1313) · [local-readback 1314](#source-1314) · [local-control-plane 1315](#source-1315) · [local-software-forwarding 1316](#source-1316) · [local-readback 1317](#source-1317) · [local-control-plane 1318](#source-1318) · [local-software-forwarding 1319](#source-1319) · [local-incomplete 1320](#source-1320) · [local-readback 1321](#source-1321) · [local-control-plane 1322](#source-1322) · [local-software-forwarding 1323](#source-1323) | [Path](../schema/search.md#match-eos-bfd) | [Strict 14](../../fixtures/research/eos.json#L871) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | [local-readback 416](#source-416) · [local-rejection 417](#source-417) · [local-readback 419](#source-419) · [local-readback 477](#source-477) · [local-incomplete 486](#source-486) · [local-incomplete 487](#source-487) · [local-readback 488](#source-488) · [local-control-plane 489](#source-489) · [local-rejection 765](#source-765) · [local-readback 766](#source-766) · [local-readback 767](#source-767) · [local-control-plane 768](#source-768) · [local-mismatch 769](#source-769) · [local-readback 770](#source-770) · [local-mismatch 771](#source-771) · [local-readback 772](#source-772) · [local-mismatch 773](#source-773) · [local-readback 884](#source-884) · [local-control-plane 885](#source-885) · [local-incomplete 1249](#source-1249) · [local-incomplete 1250](#source-1250) · [local-mismatch 1251](#source-1251) · [local-readback 1252](#source-1252) · [local-mismatch 1253](#source-1253) · [local-incomplete 1260](#source-1260) · [local-readback 1261](#source-1261) · [local-control-plane 1262](#source-1262) · [local-readback 1442](#source-1442) · [local-incomplete 1443](#source-1443) · [local-incomplete 1444](#source-1444) · [local-readback 1445](#source-1445) · [local-control-plane 1446](#source-1446) · [local-software-forwarding 1447](#source-1447) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-incomplete 1706](#source-1706) · [local-control-plane 1707](#source-1707) · [local-reachability 1709](#source-1709) | — | [Vector 3](../../fixtures/typed/eos.json#L4635) · [Strict 7](../../fixtures/research/eos.json#L1368) · [Inspect 1](../../fixtures/research/eos.json#L878) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | ? | [local-rejection 1973](#source-1973) | — | — | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-incomplete 1747](#source-1747) · [local-readback 1748](#source-1748) · [local-readback 1818](#source-1818) · [local-rejection 1819](#source-1819) · [local-control-plane 1820](#source-1820) · [local-syntax 1974](#source-1974) | [Path](../schema/search.md#match-eos-ospfv2) | [Vector 4](../../fixtures/typed/eos.json#L932) · [Strict 2](../../fixtures/research/eos.json#L101) · [Inspect 1](../../fixtures/research/eos.json#L143) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | [local-incomplete 757](#source-757) · [local-incomplete 758](#source-758) · [local-mismatch 759](#source-759) · [local-readback 760](#source-760) · [local-readback 908](#source-908) · [local-readback 910](#source-910) · [local-readback 912](#source-912) | — | [Vector 5](../../fixtures/typed/eos.json#L827) · [Strict 8](../../fixtures/research/eos.json#L885) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | [local-mismatch 906](#source-906) · [local-readback 908](#source-908) · [local-readback 910](#source-910) · [local-readback 912](#source-912) | [Path](../schema/search.md#match-eos-ospf-areas) | [Strict 2](../../fixtures/research/eos.json#L892) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | [local-readback 905](#source-905) · [local-readback 1818](#source-1818) | — | [Strict 5](../../fixtures/research/eos.json#L136) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | [local-readback 381](#source-381) · [local-readback 387](#source-387) · [local-readback 595](#source-595) · [local-readback 698](#source-698) · [local-readback 740](#source-740) · [local-mismatch 741](#source-741) · [local-readback 742](#source-742) · [local-readback 877](#source-877) · [local-readback 878](#source-878) · [local-control-plane 879](#source-879) · [local-readback 893](#source-893) · [local-incomplete 1282](#source-1282) · [local-incomplete 1283](#source-1283) · [local-mismatch 1284](#source-1284) · [local-mismatch 1285](#source-1285) · [local-mismatch 1286](#source-1286) · [local-readback 1287](#source-1287) · [local-control-plane 1288](#source-1288) · [local-readback 1791](#source-1791) · [local-control-plane 1792](#source-1792) · [local-incomplete 1793](#source-1793) · [local-readback 1794](#source-1794) · [local-control-plane 1795](#source-1795) | [Path](../schema/search.md#match-eos-is-is) | [Vector 3](../../fixtures/typed/eos.json#L5343) · [Strict 7](../../fixtures/research/eos.json#L899) · [Inspect 3](../../fixtures/research/eos.json#L983) | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | [local-readback 698](#source-698) | — | [Strict 4](../../fixtures/research/eos.json#L1704) · [Inspect 1](../../fixtures/research/eos.json#L906) | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | [local-readback 595](#source-595) · [local-incomplete 1249](#source-1249) · [local-incomplete 1250](#source-1250) · [local-mismatch 1251](#source-1251) · [local-readback 1252](#source-1252) · [local-mismatch 1253](#source-1253) · [local-incomplete 1260](#source-1260) · [local-readback 1261](#source-1261) · [local-control-plane 1262](#source-1262) | [Path](../schema/search.md#match-eos-redistribution) | [Vector 2](../../fixtures/typed/eos.json#L3604) · [Strict 7](../../fixtures/research/eos.json#L913) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | [local-rejection 212](#source-212) · [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 352](#source-352) · [local-control-plane 353](#source-353) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-readback 767](#source-767) · [local-control-plane 869](#source-869) · [local-readback 884](#source-884) · [local-readback 1001](#source-1001) · [local-control-plane 1002](#source-1002) · [local-readback 1442](#source-1442) · [local-readback 1445](#source-1445) · [local-control-plane 1446](#source-1446) · [local-software-forwarding 1447](#source-1447) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-readback 1566](#source-1566) · [local-control-plane 1567](#source-1567) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-software-forwarding 1571](#source-1571) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) · [local-software-forwarding 1575](#source-1575) · [local-readback 1916](#source-1916) · [local-control-plane 1917](#source-1917) · [local-readback 1937](#source-1937) · [local-control-plane 1938](#source-1938) · [local-software-forwarding 1939](#source-1939) | [Path](../schema/search.md#match-eos-prefix-sets) | [Vector 7](../../fixtures/typed/eos.json#L1221) · [Strict 4](../../fixtures/research/eos.json#L220) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | [local-rejection 304](#source-304) · [local-readback 307](#source-307) · [local-readback 1028](#source-1028) · [local-control-plane 1029](#source-1029) · [local-readback 1030](#source-1030) · [local-control-plane 1031](#source-1031) · [local-readback 1062](#source-1062) | [Path](../schema/search.md#match-eos-community-sets) | [Strict 1](../../fixtures/research/eos.json#L920) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | V | [documented 1052](#source-1052) · [local-readback 1062](#source-1062) · [local-mismatch 1063](#source-1063) · [local-rejection 1064](#source-1064) · [local-readback 1065](#source-1065) · [local-control-plane 1066](#source-1066) · [local-readback 1067](#source-1067) · [local-control-plane 1068](#source-1068) · [local-readback 1069](#source-1069) · [local-control-plane 1070](#source-1070) · [local-readback 1071](#source-1071) · [local-mismatch 1072](#source-1072) | — | [Vector 5](../../fixtures/typed/eos.json#L5413) · [Strict 11](../../fixtures/research/eos.json#L2782) | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | [local-mismatch 305](#source-305) · [local-readback 307](#source-307) | [Path](../schema/search.md#match-eos-as-path-lists) | [Strict 1](../../fixtures/research/eos.json#L927) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | [local-readback 214](#source-214) · [local-readback 302](#source-302) · [local-readback 307](#source-307) · [local-readback 352](#source-352) · [local-control-plane 353](#source-353) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-control-plane 869](#source-869) · [documented 994](#source-994) · [local-rejection 998](#source-998) · [local-rejection 999](#source-999) · [local-readback 1000](#source-1000) · [local-readback 1001](#source-1001) · [local-control-plane 1002](#source-1002) · [local-readback 1028](#source-1028) · [local-control-plane 1029](#source-1029) · [local-readback 1030](#source-1030) · [local-control-plane 1031](#source-1031) · [local-readback 1062](#source-1062) · [local-readback 1252](#source-1252) · [local-readback 1261](#source-1261) · [local-control-plane 1262](#source-1262) · [local-readback 1442](#source-1442) · [local-readback 1445](#source-1445) · [local-control-plane 1446](#source-1446) · [local-software-forwarding 1447](#source-1447) · [local-readback 1524](#source-1524) · [local-control-plane 1525](#source-1525) · [local-software-forwarding 1526](#source-1526) · [local-readback 1566](#source-1566) · [local-control-plane 1567](#source-1567) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-software-forwarding 1571](#source-1571) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) · [local-software-forwarding 1575](#source-1575) · [local-readback 1916](#source-1916) · [local-control-plane 1917](#source-1917) · [local-incomplete 1936](#source-1936) · [local-readback 1937](#source-1937) · [local-control-plane 1938](#source-1938) · [local-software-forwarding 1939](#source-1939) · [local-syntax 1974](#source-1974) | — | [Vector 9](../../fixtures/typed/eos.json#L1007) · [Strict 12](../../fixtures/research/eos.json#L248) · [Inspect 1](../../fixtures/research/eos.json#L59) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | ? | [caveat 919](#source-919) · [local-rejection 1973](#source-1973) | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | V | [local-rejection 52](#source-52) · [local-readback 88](#source-88) · [local-readback 1562](#source-1562) · [local-readback 1937](#source-1937) | [Path](../schema/search.md#match-eos-instance-and-as) | [Strict 1](../../fixtures/research/eos.json#L374) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | [local-readback 88](#source-88) · [local-control-plane 211](#source-211) · [local-control-plane 353](#source-353) · [local-incomplete 639](#source-639) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-readback 665](#source-665) · [local-control-plane 869](#source-869) · [local-readback 1001](#source-1001) · [local-control-plane 1002](#source-1002) · [local-readback 1027](#source-1027) · [local-readback 1028](#source-1028) · [local-control-plane 1029](#source-1029) · [local-readback 1030](#source-1030) · [local-control-plane 1031](#source-1031) · [local-control-plane 1066](#source-1066) · [local-control-plane 1068](#source-1068) · [local-control-plane 1070](#source-1070) · [local-readback 1562](#source-1562) · [local-control-plane 1563](#source-1563) · [local-incomplete 1568](#source-1568) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-software-forwarding 1571](#source-1571) · [local-incomplete 1572](#source-1572) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) · [local-software-forwarding 1575](#source-1575) · [local-control-plane 1769](#source-1769) · [local-readback 1916](#source-1916) · [local-control-plane 1917](#source-1917) · [local-incomplete 1936](#source-1936) · [local-readback 1937](#source-1937) · [local-control-plane 1938](#source-1938) · [local-software-forwarding 1939](#source-1939) · [local-readback 1953](#source-1953) · [local-control-plane 1954](#source-1954) · [local-readback 1956](#source-1956) · [local-control-plane 1957](#source-1957) | [Path](../schema/search.md#match-eos-neighbors) | [Vector 3](../../fixtures/typed/eos.json#L2888) · [Strict 11](../../fixtures/research/eos.json#L45) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | [local-readback 905](#source-905) · [local-readback 1027](#source-1027) | [Path](../schema/search.md#match-eos-templates) | [Strict 4](../../fixtures/research/eos.json#L122) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | [local-readback 88](#source-88) · [local-control-plane 211](#source-211) · [local-control-plane 353](#source-353) · [local-incomplete 639](#source-639) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-readback 665](#source-665) · [local-readback 1562](#source-1562) · [local-control-plane 1563](#source-1563) · [local-incomplete 1568](#source-1568) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-software-forwarding 1571](#source-1571) · [local-incomplete 1572](#source-1572) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) · [local-software-forwarding 1575](#source-1575) · [local-control-plane 1769](#source-1769) · [local-readback 1937](#source-1937) · [local-control-plane 1938](#source-1938) · [local-software-forwarding 1939](#source-1939) · [local-readback 1953](#source-1953) · [local-control-plane 1954](#source-1954) · [local-readback 1956](#source-1956) · [local-control-plane 1957](#source-1957) | — | [Strict 1](../../fixtures/research/eos.json#L388) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | [local-readback 856](#source-856) | — | [Vector 7](../../fixtures/typed/eos.json#L2986) · [Strict 1](../../fixtures/research/eos.json#L395) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | [local-readback 871](#source-871) · [local-readback 873](#source-873) · [local-readback 1562](#source-1562) | [Path](../schema/search.md#match-eos-timers-and-restart) | [Vector 5](../../fixtures/typed/eos.json#L2960) · [Strict 5](../../fixtures/research/eos.json#L402) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | [local-readback 352](#source-352) · [local-control-plane 353](#source-353) · [local-incomplete 639](#source-639) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-control-plane 869](#source-869) · [local-readback 1001](#source-1001) · [local-control-plane 1002](#source-1002) · [local-readback 1028](#source-1028) · [local-control-plane 1029](#source-1029) · [local-readback 1030](#source-1030) · [local-control-plane 1031](#source-1031) · [local-readback 1065](#source-1065) · [local-control-plane 1066](#source-1066) · [local-readback 1067](#source-1067) · [local-control-plane 1068](#source-1068) · [local-readback 1069](#source-1069) · [local-control-plane 1070](#source-1070) · [local-readback 1566](#source-1566) · [local-control-plane 1567](#source-1567) · [local-incomplete 1568](#source-1568) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-software-forwarding 1571](#source-1571) · [local-incomplete 1572](#source-1572) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) · [local-software-forwarding 1575](#source-1575) · [local-readback 1916](#source-1916) · [local-control-plane 1917](#source-1917) · [local-incomplete 1936](#source-1936) · [local-readback 1937](#source-1937) · [local-control-plane 1938](#source-1938) · [local-software-forwarding 1939](#source-1939) | — | [Vector 1](../../fixtures/typed/eos.json#L3113) · [Strict 2](../../fixtures/research/eos.json#L409) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | [local-readback 905](#source-905) · [local-incomplete 1007](#source-1007) · [local-readback 1008](#source-1008) · [local-readback 1009](#source-1009) · [local-readback 1010](#source-1010) · [local-readback 1011](#source-1011) · [local-readback 1012](#source-1012) · [local-control-plane 1013](#source-1013) · [local-control-plane 1014](#source-1014) · [local-control-plane 1015](#source-1015) · [local-control-plane 1016](#source-1016) · [local-control-plane 1017](#source-1017) · [local-readback 1019](#source-1019) · [local-rejection 1020](#source-1020) · [local-mismatch 1021](#source-1021) · [local-readback 1023](#source-1023) · [local-control-plane 1024](#source-1024) · [local-readback 1025](#source-1025) | [Path](../schema/search.md#match-eos-prefix-limits) | [Strict 20](../../fixtures/research/eos.json#L416) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | [local-readback 88](#source-88) · [local-control-plane 211](#source-211) · [local-control-plane 353](#source-353) · [local-control-plane 640](#source-640) · [local-control-plane 641](#source-641) · [local-control-plane 869](#source-869) · [local-control-plane 1002](#source-1002) · [local-control-plane 1563](#source-1563) · [local-readback 1569](#source-1569) · [local-control-plane 1570](#source-1570) · [local-readback 1573](#source-1573) · [local-control-plane 1574](#source-1574) | — | [Vector 3](../../fixtures/typed/eos.json#L3067) · [Strict 1](../../fixtures/research/eos.json#L423) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | [local-readback 905](#source-905) | — | [Strict 2](../../fixtures/research/eos.json#L430) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | [local-readback 905](#source-905) · [local-control-plane 1769](#source-1769) | [Path](../schema/search.md#match-eos-route-reflection) | [Strict 6](../../fixtures/research/eos.json#L437) | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | V | [local-readback 573](#source-573) | — | [Vector 1](../../fixtures/typed/eos.json#L3666) · [Strict 3](../../fixtures/research/eos.json#L1074) | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | V | [local-mismatch 729](#source-729) · [local-rejection 731](#source-731) · [local-readback 733](#source-733) · [local-readback 734](#source-734) · [local-readback 740](#source-740) · [local-readback 742](#source-742) | — | [Strict 6](../../fixtures/research/eos.json#L1907) · [Inspect 1](../../fixtures/research/eos.json#L1186) | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | [local-mismatch 729](#source-729) · [local-readback 730](#source-730) · [local-rejection 731](#source-731) · [local-rejection 732](#source-732) · [local-readback 733](#source-733) · [local-readback 734](#source-734) · [local-readback 740](#source-740) · [local-readback 742](#source-742) | — | [Strict 4](../../fixtures/research/eos.json#L934) · [Inspect 1](../../fixtures/research/eos.json#L997) | Match components, address families, validation, actions and TCAM distribution |
| Link state | V | [local-mismatch 696](#source-696) · [local-mismatch 697](#source-697) · [local-readback 698](#source-698) | — | [Strict 1](../../fixtures/research/eos.json#L1725) · [Inspect 1](../../fixtures/research/eos.json#L941) | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | V | [local-readback 413](#source-413) | — | [Strict 2](../../fixtures/research/eos.json#L444) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | [local-readback 413](#source-413) | — | [Strict 2](../../fixtures/research/eos.json#L451) | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | [local-readback 413](#source-413) · [local-mismatch 418](#source-418) · [local-readback 419](#source-419) | [Path](../schema/search.md#match-eos-pim) | [Vector 3](../../fixtures/typed/eos.json#L4761) · [Strict 5](../../fixtures/research/eos.json#L458) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | [local-readback 413](#source-413) · [caveat 637](#source-637) | [Path](../schema/search.md#match-eos-msdp-and-anycast-rp) | [Strict 2](../../fixtures/research/eos.json#L465) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | — | — | [Vector 1](../../fixtures/typed/eos.json#L4845) · [Strict 1](../../fixtures/research/eos.json#L1214) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | P | [local-readback 509](#source-509) · [local-readback 930](#source-930) | — | [Strict 1](../../fixtures/research/eos.json#L472) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | [local-readback 509](#source-509) · [local-readback 519](#source-519) | — | [Strict 1](../../fixtures/research/eos.json#L479) | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | P | [local-readback 698](#source-698) | [Path](../schema/search.md#match-eos-rsvp-te) | [Strict 2](../../fixtures/research/eos.json#L486) | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | P | [local-mismatch 660](#source-660) · [local-mismatch 662](#source-662) · [local-readback 663](#source-663) · [local-mismatch 664](#source-664) · [local-readback 665](#source-665) | [Path](../schema/search.md#match-eos-l2vpn) | [Strict 5](../../fixtures/research/eos.json#L493) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | P | [local-mismatch 660](#source-660) · [local-mismatch 662](#source-662) · [local-mismatch 664](#source-664) · [local-readback 665](#source-665) | — | [Strict 2](../../fixtures/research/eos.json#L1193) | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | [local-readback 930](#source-930) | — | [Vector 4](../../fixtures/typed/eos.json#L4205) · [Strict 12](../../fixtures/research/eos.json#L500) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | V | [local-readback 698](#source-698) | — | [Strict 7](../../fixtures/research/eos.json#L1683) · [Inspect 1](../../fixtures/research/eos.json#L507) | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | V | [local-readback 698](#source-698) | — | [Strict 2](../../fixtures/research/eos.json#L948) | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | V | [local-mismatch 696](#source-696) · [local-mismatch 697](#source-697) · [local-readback 698](#source-698) | — | [Strict 7](../../fixtures/research/eos.json#L1081) | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | — | — | [Plan 1](../../fixtures/hardware/eos.json#L75) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | V | [caveat 789](#source-789) · [local-readback 922](#source-922) | — | [Strict 1](../../fixtures/research/eos.json#L535) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | - | — | — | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | V | [local-mismatch 549](#source-549) · [local-readback 551](#source-551) · [caveat 789](#source-789) · [local-readback 1940](#source-1940) · [local-software-forwarding 1941](#source-1941) · [local-readback 1942](#source-1942) · [local-software-forwarding 1943](#source-1943) · [local-readback 1953](#source-1953) · [local-software-forwarding 1955](#source-1955) · [local-readback 1956](#source-1956) · [local-software-forwarding 1958](#source-1958) | [Path](../schema/search.md#match-eos-vxlan) | [Vector 3](../../fixtures/typed/eos.json#L3383) · [Strict 6](../../fixtures/research/eos.json#L80) | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | V | [local-readback 550](#source-550) · [local-readback 551](#source-551) · [local-readback 1953](#source-1953) · [local-control-plane 1954](#source-1954) · [local-software-forwarding 1955](#source-1955) · [local-readback 1956](#source-1956) · [local-control-plane 1957](#source-1957) · [local-software-forwarding 1958](#source-1958) | [Path](../schema/search.md#match-eos-evpn) | [Vector 5](../../fixtures/typed/eos.json#L3202) · [Strict 8](../../fixtures/research/eos.json#L129) | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | P | [local-readback 550](#source-550) · [local-readback 551](#source-551) · [local-mismatch 1604](#source-1604) · [local-readback 1605](#source-1605) | [Path](../schema/search.md#match-eos-evpn-multihoming) | [Vector 7](../../fixtures/typed/eos.json#L3491) · [Strict 4](../../fixtures/research/eos.json#L521) | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | P | [local-incomplete 889](#source-889) · [local-mismatch 891](#source-891) · [local-mismatch 892](#source-892) | — | [Vector 1](../../fixtures/typed/eos.json#L4885) · [Strict 1](../../fixtures/research/eos.json#L1221) | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | ? | — | — | — | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | - | — | — | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | V | [local-readback 923](#source-923) | — | [Strict 2](../../fixtures/research/eos.json#L276) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | [local-readback 216](#source-216) · [local-readback 302](#source-302) · [local-readback 419](#source-419) · [local-readback 624](#source-624) · [local-readback 1830](#source-1830) · [local-software-forwarding 1835](#source-1835) | — | [Vector 4](../../fixtures/typed/eos.json#L3) · [Strict 3](../../fixtures/research/eos.json#L66) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | [local-readback 216](#source-216) · [local-readback 302](#source-302) · [local-mismatch 1367](#source-1367) · [local-mismatch 1368](#source-1368) · [local-readback 1369](#source-1369) · [local-readback 1830](#source-1830) · [local-software-forwarding 1835](#source-1835) · [local-readback 1841](#source-1841) · [local-software-forwarding 1842](#source-1842) · [local-mismatch 1843](#source-1843) | — | [Vector 4](../../fixtures/typed/eos.json#L200) · [Strict 5](../../fixtures/research/eos.json#L150) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | [local-readback 526](#source-526) | — | [Vector 2](../../fixtures/typed/eos.json#L4535) · [Strict 1](../../fixtures/research/eos.json#L563) | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | [local-rejection 215](#source-215) · [local-rejection 217](#source-217) · [local-rejection 303](#source-303) · [local-rejection 308](#source-308) · [local-readback 311](#source-311) · [local-rejection 312](#source-312) · [local-readback 526](#source-526) · [local-readback 624](#source-624) · [local-readback 1830](#source-1830) · [local-software-forwarding 1835](#source-1835) · [local-readback 1841](#source-1841) · [local-software-forwarding 1842](#source-1842) | [Path](../schema/search.md#match-eos-acl-bindings) | [Vector 4](../../fixtures/typed/eos.json#L148) · [Inspect 1](../../fixtures/research/eos.json#L570) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | [local-incomplete 851](#source-851) · [local-incomplete 852](#source-852) · [local-incomplete 853](#source-853) · [local-incomplete 854](#source-854) · [local-rejection 855](#source-855) | — | [Vector 1](../../fixtures/typed/eos.json#L4827) · [Strict 6](../../fixtures/research/eos.json#L2131) · [Inspect 1](../../fixtures/research/eos.json#L577) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | ? | — | — | — | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | - | — | — | — | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | [documented 1458](#source-1458) · [local-readback 1460](#source-1460) · [local-mismatch 1461](#source-1461) · [local-readback 1462](#source-1462) · [local-rejection 1463](#source-1463) · [documented 1558](#source-1558) · [local-readback 1559](#source-1559) · [documented 1690](#source-1690) · [local-incomplete 1693](#source-1693) · [local-incomplete 1694](#source-1694) · [local-rejection 1696](#source-1696) · [local-readback 1697](#source-1697) · [documented 1760](#source-1760) · [local-rejection 1764](#source-1764) · [local-mismatch 1765](#source-1765) · [local-operation 1766](#source-1766) · [local-readback 1767](#source-1767) · [local-readback 1888](#source-1888) | [Path](../schema/search.md#match-eos-macsec-policy) | [Vector 24](../../fixtures/typed/eos.json#L515) · [Strict 32](../../fixtures/research/eos.json#L4014) · [Inspect 2](../../fixtures/research/eos.json#L87) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | [documented 1263](#source-1263) · [documented 1691](#source-1691) · [local-rejection 1692](#source-1692) · [local-rejection 1695](#source-1695) · [local-mismatch 1889](#source-1889) | — | [Vector 2](../../fixtures/typed/eos.json#L5279) · [Strict 11](../../fixtures/research/eos.json#L3321) · [Plan 3](../../fixtures/hardware/eos.json#L57) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | P | — | — | [Strict 2](../../fixtures/research/eos.json#L955) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | - | — | — | — | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | ? | — | — | — | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | ? | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | P | [local-incomplete 420](#source-420) · [local-rejection 421](#source-421) · [local-rejection 423](#source-423) · [local-rejection 426](#source-426) | [Path](../schema/search.md#match-eos-classification) | [Strict 1](../../fixtures/research/eos.json#L584) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | [local-readback 416](#source-416) · [local-incomplete 420](#source-420) · [local-incomplete 422](#source-422) · [local-incomplete 424](#source-424) · [local-readback 425](#source-425) | — | [Strict 2](../../fixtures/research/eos.json#L199) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | — | [Path](../schema/search.md#match-eos-policing) | [Strict 1](../../fixtures/research/eos.json#L598) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | [local-readback 416](#source-416) | [Path](../schema/search.md#match-eos-shaping-and-scheduling) | [Strict 1](../../fixtures/research/eos.json#L605) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | [local-mismatch 714](#source-714) · [local-rejection 715](#source-715) · [local-rejection 716](#source-716) | [Path](../schema/search.md#match-eos-buffers-and-wred) | [Strict 7](../../fixtures/research/eos.json#L612) · [Plan 1](../../fixtures/hardware/eos.json#L138) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | [documented 1813](#source-1813) · [local-readback 1814](#source-1814) · [local-readback 1815](#source-1815) · [local-control-plane 1816](#source-1816) · [local-mismatch 1817](#source-1817) · [local-readback 1827](#source-1827) · [local-incomplete 1828](#source-1828) · [local-mismatch 1829](#source-1829) | [Path](../schema/search.md#match-eos-lossless-ethernet) | [Strict 14](../../fixtures/research/eos.json#L619) · [Plan 2](../../fixtures/hardware/eos.json#L12) | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | [caveat 814](#source-814) | — | [Plan 4](../../fixtures/hardware/eos.json#L21) | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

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
| EOS extensions | V | [local-rejection 1109](#source-1109) · [local-rejection 1110](#source-1110) · [local-readback 1390](#source-1390) · [local-rejection 1391](#source-1391) · [local-readback 1392](#source-1392) | — | [Vector 2](../../fixtures/typed/eos.json#L5002) · [Strict 11](../../fixtures/research/eos.json#L1382) | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | — | — | — | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | — | — | — | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | — | — | — | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | — | — | — | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |
| SONiC counter polling | - | — | — | — | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Device resource behavior | H | [caveat 814](#source-814) | — | [Plan 1](../../fixtures/hardware/eos.json#L147) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | [local-software-forwarding 966](#source-966) · [local-software-forwarding 969](#source-969) · [local-incomplete 1568](#source-1568) · [local-readback 1569](#source-1569) · [local-incomplete 1572](#source-1572) · [local-readback 1573](#source-1573) · [local-software-forwarding 1575](#source-1575) | — | [Plan 1](../../fixtures/hardware/eos.json#L165) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | - | — | — | — | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | P | — | — | [Vector 2](../../fixtures/typed/eos.json#L4964) · [Strict 1](../../fixtures/research/eos.json#L1235) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | - | — | — | — | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | — | — | — | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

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

### Source 211

**local-control-plane** · [cEOSarm-lab 4.35.8M with isolated IPv4 peer](../../fixtures/captures/eos/peer/readback.json)

Default VRF IPv4 eBGP OPEN and KEEPALIVE, UPDATE in each direction, best path selection and peer withdrawal with the local route still selected. No data forwarding or convergence timing.

### Source 212

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 1](../../fixtures/captures/eos/campaign/trial-1.json)

A global inline IPv6 sequence was rejected. The subsequent list-mode test passed in trial 3.

### Source 213

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 1](../../fixtures/captures/eos/campaign/trial-1.json)

Overlapping SVI networks were present in this trial. Two addresses and the virtual address were absent from the selected readback. Distinct subnets returned all three in trial 2.

### Source 214

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 3](../../fixtures/captures/eos/campaign/trial-3.json)

Eight accepted fragments and scoped readbacks. Includes IPv6 prefix-list mode, per-VRF routing and passive OSPF. No route leaking, adjacency, DHCP exchange or VRRP failover tested.

### Source 215

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 3](../../fixtures/captures/eos/campaign/trial-3.json)

The inbound IPv4 ip access-group command was rejected on Vlan110. The following IPv6 binding was skipped. Filter enforcement remains untested.

### Source 216

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 4](../../fixtures/captures/eos/campaign/trial-4.json)

One prefix permit rule returned inside each named ACL. The subsequent SVI attachment failed.

### Source 217

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 4](../../fixtures/captures/eos/campaign/trial-4.json)

The alternative ipv4 access-group spelling was also rejected on Vlan110. No operational filter test.

### Source 302

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

Nine cases matched selected running lines. ACL definitions were checked separately. No forwarding, policy enforcement or route leaking tested.

### Source 303

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The guest independently rejected inbound IPv4 and IPv6 ACL bindings on Vlan110. This does not establish a general EOS limitation.

### Source 304

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The named standard form was rejected. Subsequent community route-map steps were skipped.

### Source 305

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 5](../../fixtures/captures/eos/campaign/trial-5.json)

The AS-path route-map reference matched, but the list definition did not match the exact expected line. No route advertisement was attempted.

### Source 307

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 6](../../fixtures/captures/eos/campaign/trial-6.json)

A named community without the legacy standard word and an AS-path list with explicit any origin matched their expected lines and unattached route maps. No live peer or filter behavior tested.

### Source 308

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 6](../../fixtures/captures/eos/campaign/trial-6.json)

IPv4 and IPv6 SVI ACL bindings were independently rejected again. Both ACL definitions matched.

### Source 311

**local-readback** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

Ethernet2 returned no switchport and both addresses. Independent inbound IPv4 and IPv6 ACL bindings matched on this routed interface. No traffic enforcement test.

### Source 312

**local-rejection** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

Each of the same IPv4 and IPv6 bindings returned unavailable_command three times on Vlan110.

### Source 313

**local-mismatch** · [cEOSarm-lab 4.35.8M campaign trial 7](../../fixtures/captures/eos/campaign/trial-7.json)

The CLI accepted no shutdown on Ethernet2 but omitted it from filtered readback. No operational state check.

### Source 352

**local-readback** · [cEOSarm-lab 4.35.8M BGP policy](../../fixtures/captures/eos/policy/verified-lines.txt)

Exact submitted policy lines matched in running configuration. Saved as a sorted projection without hierarchy.

### Source 353

**local-control-plane** · [cEOSarm-lab 4.35.8M isolated policy peer](../../fixtures/captures/eos/policy/readback.json)

Two independent IPv4 prefix sets. One permitted and one excluded route each way. Both local routes selected before and after peer withdrawal. No traffic or convergence timing.

### Source 380

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Loopback30 retained its BFD timers and multiplier. No activation, peer or failure test.

### Source 381

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Eight matching interface and process statements including passive Loopback31 and the IPv4 unicast family. No adjacency or route check.

### Source 382

**local-incomplete** · [cEOSarm-lab 4.35.8M routing features trial 1](../../fixtures/captures/eos/routing-features/trial-1.json)

Unexpected CLI prompt at the profile command. Only ACL lines were observed. Overload was never sent. No evidence of rejection or operation.

### Source 387

**local-readback** · [cEOSarm-lab 4.35.8M routing features trial 2](../../fixtures/captures/eos/routing-features/trial-2.json)

A fresh guest repeated the timer and passive interface readbacks. No peer, failure or adjacency claim.

### Source 388

**local-rejection** · [cEOSarm-lab 4.35.8M routing features trial 2](../../fixtures/captures/eos/routing-features/trial-2.json)

The profile command was unavailable at the global prompt. The ACL appeared in the readback. The overload child was skipped.

### Source 389

**caveat** · [Arista 7050S interoperability trial](https://www.arista.com/assets/data/pdf/JointPapers/Aruba_AristaInteroperability.pdf#page=6)

Forwarding CDP between Cisco endpoints was tested. Configuring an EOS CDP agent, hold time or timers remains unresolved.

### Source 390

**documented** · [EOS initial switch access](https://www.arista.com/en/um-eos/eos-initial-switch-access)

ZTP depends on startup file state and DHCP-provided provisioning information. Reproduce in a disposable first-boot environment before relying on provisioning.

### Source 391

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

All five interface lines matched including the relay server and explicit source. No packet test.

### Source 392

**local-mismatch** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

All three global snooping commands and the access VLAN appeared. Explicit switchport mode access did not match. No binding test.

### Source 393

**local-rejection** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

The DAI VLAN and client IP source guard commands independently returned unavailable. The DAI case did not reach port trust or rate controls.

### Source 394

**local-mismatch** · [cEOSarm-lab 4.35.8M switching trial 1](../../fixtures/captures/eos/switching-features/trial-1.json)

The static command was accepted. The exact interface spelling and explicit mode did not match the selected lines. No frame forwarding claim.

### Source 395

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 2](../../fixtures/captures/eos/switching-features/trial-2.json)

Nine selected lines matched for VLAN 221 with Option 82 and an explicit trunk. No DHCP exchange or binding test.

### Source 396

**local-readback** · [cEOSarm-lab 4.35.8M switching trial 2](../../fixtures/captures/eos/switching-features/trial-2.json)

Both static MAC entries matched with compact interface names. The selected scope contains explicit trunk mode on Ethernet3 and the access VLAN on Ethernet4. Effective port state is unverified.

### Source 413

**local-readback** · [cEOSarm-lab 4.35.8M multicast trial 1](../../fixtures/captures/eos/multicast/trial-1.json)

Six scoped readbacks matched 23 lines including IPv4 multicast, PIM interface and RP configuration, IGMPv2 timer, VLAN querier and disabled MSDP peer. No neighbors, election or forwarding tested.

### Source 416

**local-readback** · [cEOSarm-lab 4.35.8M services trial 1](../../fixtures/captures/eos/services/trial-1.json)

RIP network, explicit enable and timers, Ethernet1 trust and shaping rate, and both idle timeouts matched. No routing exchange, ASIC shaping or login test.

### Source 417

**local-rejection** · [cEOSarm-lab 4.35.8M services trial 1](../../fixtures/captures/eos/services/trial-1.json)

RIP passive-interface default was rejected. Retained as negative regression input.

### Source 418

**local-mismatch** · [cEOSarm-lab 4.35.8M services trial 1](../../fixtures/captures/eos/services/trial-1.json)

The flat scoped RP command was accepted but the same flat text was absent from the readback. No loss of configuration inferred.

### Source 419

**local-readback** · [cEOSarm-lab 4.35.8M compatibility trial 1](../../fixtures/captures/eos/compat/trial-1.json)

EOS returned the canonical RIP /24, hierarchical PIM group scopes and two lines for the standalone synthetic ACL. The ACL was not applied to an interface.

### Source 420

**local-incomplete** · [cEOSarm-lab 4.35.8M compatibility trial 1](../../fixtures/captures/eos/compat/trial-1.json)

Map and policy prompts did not match the initial runner. The child commands were not attempted.

### Source 421

**local-rejection** · [cEOSarm-lab 4.35.8M compatibility trial 2](../../fixtures/captures/eos/compat/trial-2.json)

The class-map prompt matched. The ACL match was unavailable on three attempts. No classification behavior tested.

### Source 422

**local-incomplete** · [cEOSarm-lab 4.35.8M compatibility trial 2](../../fixtures/captures/eos/compat/trial-2.json)

An unexpected policy prompt prevented the class and DSCP commands.

### Source 423

**local-rejection** · [cEOSarm-lab 4.35.8M compatibility trial 3](../../fixtures/captures/eos/compat/trial-3.json)

The guest again reported the ACL match unavailable after three attempts.

### Source 424

**local-incomplete** · [cEOSarm-lab 4.35.8M compatibility trial 3](../../fixtures/captures/eos/compat/trial-3.json)

The policy header and class appeared. The class prompt differed and the runner did not send the DSCP action.

### Source 425

**local-readback** · [cEOSarm-lab 4.35.8M compatibility trial 4](../../fixtures/captures/eos/compat/trial-4.json)

The policy, class and DSCP 18 action matched. The ACL classifier was unavailable, and no policy was attached. This is definition-only evidence.

### Source 426

**local-rejection** · [cEOSarm-lab 4.35.8M compatibility trial 4](../../fixtures/captures/eos/compat/trial-4.json)

The ACL definition succeeded but its use in the QoS class was unavailable. No policy attachment or packet test.

### Source 432

**documented** · [Ethernet handoff guidance](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Synthetic untagged point-to-point handoff for EOS 4.x on a routed-capable Ethernet port. The /31 is an RFC 3021 point-to-point prefix. Confirm the physical port and peer addressing on the target platform.

### Source 433

**documented** · [Ethernet handoff guidance](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Synthetic single-tag routed handoff for EOS 4.x. Arista documents that the parent Ethernet interface must be routed and administratively up. Confirm subinterface support and VLAN 410 availability on the specific SKU. The /31 is a point-to-point handoff.

### Source 477

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet WAN trial 1](../../fixtures/captures/eos/wan/trial-1.json)

Routed /31, VLAN 410 with /31 and /127 in PARTNER, VRF-specific routing and RIP network matched. No route exchange, leaking, MTU or tag forwarding checked.

### Source 486

**local-incomplete** · [cEOSarm-lab 4.35.8M RIPv2 trial 1](../../fixtures/captures/eos/rip/trial-1.json)

All selected configuration lines matched. Peer event channel closed before route validation.

### Source 487

**local-incomplete** · [cEOSarm-lab 4.35.8M RIPv2 trial 2](../../fixtures/captures/eos/rip/trial-2.json)

The checker expected lowercase rip and stopped when the route type was RIP. No full exchange verdict.

### Source 488

**local-readback** · [cEOSarm-lab 4.35.8M RIPv2 trial 3](../../fixtures/captures/eos/rip/trial-3.json)

Ethernet1, Loopback101, both networks, timers and explicit RIP enablement matched.

### Source 489

**local-control-plane** · [cEOSarm-lab 4.35.8M RIPv2 trial 3](../../fixtures/captures/eos/rip/exchange.json)

One isolated IPv4 Ethernet peer in the default VRF. Learned a /24 via the expected peer, observed return /32 advertisement and removed the learned route after withdrawal. No data forwarding or RIPng exchanged.

### Source 498

**local-readback** · [cEOSarm-lab 4.35.8M spanning tree trial 1](../../fixtures/captures/eos/stp/trial-1.json)

Loopback 10 retained its description and IPv4 host prefix under the canonical Loopback10 name.

### Source 499

**local-readback** · [cEOSarm-lab 4.35.8M spanning tree trial 1](../../fixtures/captures/eos/stp/trial-1.json)

Successive RSTP mode and MST instance 0 priority checks, then explicit PortFast edge and BPDU Guard on Ethernet1. No topology, BPDU or convergence test.

### Source 500

**local-readback** · [cEOSarm-lab 4.35.8M spanning tree trial 1](../../fixtures/captures/eos/stp/trial-1.json)

A port-channel with no members retained its description, trunk mode and VLAN allow list. LACP and forwarding remain open.

### Source 508

**local-readback** · [cEOSarm-lab 4.35.8M link trial 1](../../fixtures/captures/eos/link/trial-1.json)

Ethernet2 retained separate administrative receive and send settings. A physical partner and actual pause counters remain required.

### Source 509

**local-readback** · [cEOSarm-lab 4.35.8M link trial 1](../../fixtures/captures/eos/link/trial-1.json)

Global MPLS and an LDP targeted neighbor matched the running configuration in their respective scopes. No adjacency or labeled traffic was tested.

### Source 510

**local-rejection** · [cEOSarm-lab 4.35.8M link trial 1](../../fixtures/captures/eos/link/trial-1.json)

The isolated Ethernet1 port rejected speed 1000full as invalid input. No physical speed conclusion.

### Source 511

**local-rejection** · [cEOSarm-lab 4.35.8M link trial 1](../../fixtures/captures/eos/link/trial-1.json)

The loose IPv4 uRPF command was unavailable on the test SVI. The routing and address setup matched.

### Source 512

**local-rejection** · [cEOSarm-lab 4.35.8M link trial 1](../../fixtures/captures/eos/link/trial-1.json)

The guest rejected the LINK-LAB line-protocol tracking declaration as invalid input. No client or failure event was present.

### Source 518

**local-readback** · [cEOSarm-lab 4.35.8M link trial 2](../../fixtures/captures/eos/link/trial-2.json)

Ethernet1 retained speed 100full. The earlier rejection of 1000full remains specific to that command. No physical negotiation test.

### Source 519

**local-readback** · [cEOSarm-lab 4.35.8M link trial 2](../../fixtures/captures/eos/link/trial-2.json)

An explicit no shutdown and a targeted peer matched under mpls ldp. No session or label exchange was tested.

### Source 520

**local-rejection** · [cEOSarm-lab 4.35.8M link trial 2](../../fixtures/captures/eos/link/trial-2.json)

Strict IPv4 uRPF was unavailable on the routed Ethernet3 handoff. The interface mode and /31 were retained.

### Source 521

**local-mismatch** · [cEOSarm-lab 4.35.8M link trial 2](../../fixtures/captures/eos/link/trial-2.json)

The short named tracking object was accepted but the spaced interface name did not match the selected readback.

### Source 522

**local-readback** · [cEOSarm-lab 4.35.8M link trial 3](../../fixtures/captures/eos/link/trial-3.json)

Repeating the short named tracking declaration produced the compact Ethernet3 spelling. No tracking client, link event or probe traffic was exercised.

### Source 523

**local-rejection** · [cEOSarm-lab 4.35.8M link trial 3](../../fixtures/captures/eos/link/trial-3.json)

Broadcast and unknown-unicast 1000 pps commands were unavailable on Ethernet3. No effective policing rate was measured.

### Source 525

**local-readback** · [cEOSarm-lab 4.35.8M access trial 1](../../fixtures/captures/eos/access/trial-1.json)

The destination, 30-second polling interval, 4096 sample rate and run setting matched. The isolated guest had no external collector.

### Source 526

**local-readback** · [cEOSarm-lab 4.35.8M access trial 1](../../fixtures/captures/eos/access/trial-1.json)

The ordered permit rule and MAC ACL ingress binding were present for Ethernet1. No forwarding or TCAM evidence.

### Source 527

**local-readback** · [cEOSarm-lab 4.35.8M access trial 1](../../fixtures/captures/eos/access/trial-1.json)

Global dot1x system-auth-control matched. No MAB or endpoint authentication test.

### Source 528

**local-mismatch** · [cEOSarm-lab 4.35.8M access trial 1](../../fixtures/captures/eos/access/trial-1.json)

The security limit and authenticator settings were present on Ethernet2 and Ethernet3. Neither port returned the explicit switchport mode access line. Mode defaults and enforcement remain unverified.

### Source 532

**local-readback** · [cEOSarm-lab 4.35.8M PBR trial 1](../../fixtures/captures/eos/pbr/trial-1.json)

The global redirect disablement matched. This does not test path discovery or actual ICMP traffic.

### Source 533

**local-mismatch** · [cEOSarm-lab 4.35.8M PBR trial 1](../../fixtures/captures/eos/pbr/trial-1.json)

Both ACLs and class headers appeared in the readback. The expected interactive prompts at the two class-map headers did not match and no policy action or binding was attempted.

### Source 535

**local-readback** · [cEOSarm-lab 4.35.8M PBR trial 2](../../fixtures/captures/eos/pbr/trial-2.json)

The global redirect setting matched for the second time. No ICMP traffic was generated.

### Source 536

**local-mismatch** · [cEOSarm-lab 4.35.8M PBR trial 2](../../fixtures/captures/eos/pbr/trial-2.json)

All commands reached the expected CLI levels. The ACLs, policy headers and Ethernet bindings matched. The projected class matches, class references and next hops did not match for either family.

### Source 537

**local-readback** · [cEOSarm-lab 4.35.8M PBR trial 3](../../fixtures/captures/eos/pbr/trial-3.json)

The redirect setting matched. No ICMP traffic was generated.

### Source 538

**local-mismatch** · [cEOSarm-lab 4.35.8M PBR trial 3](../../fixtures/captures/eos/pbr/trial-3.json)

An independent repeat with the original unnumbered readback plan confirmed the six missing projections. A restricted diagnostic identified sequence numbers on the class and match lines.

### Source 539

**local-readback** · [cEOSarm-lab 4.35.8M PBR trial 4](../../fixtures/captures/eos/pbr/trial-4.json)

Both policies matched with automatically assigned sequence 10, including the nested next hops, ingress service policies and ACLs. Global redirect disablement matched. No traffic test.

### Source 540

**local-readback** · [cEOSarm-lab 4.35.8M PBR trial 5](../../fixtures/captures/eos/pbr/trial-5.json)

Both policies retained explicit match number 20 and class number 30. The global redirect setting and all selected IPv4 and IPv6 policy lines matched. No traffic test.

### Source 549

**local-mismatch** · [cEOSarm-lab 4.35.8M fabric trial 1](../../fixtures/captures/eos/fabric/trial-1.json)

The two separate VLAN headers and dotted virtual MAC were absent in the selected output. All remaining allowlisted paths matched.

### Source 550

**local-readback** · [cEOSarm-lab 4.35.8M fabric trial 1](../../fixtures/captures/eos/fabric/trial-1.json)

EVPN activation, VLAN MAC-VRF, Ethernet segment identifier and import route target matched. No active peer, election or forwarding test.

### Source 551

**local-readback** · [cEOSarm-lab 4.35.8M fabric trial 2](../../fixtures/captures/eos/fabric/trial-2.json)

Six matching cases including combined VLANs, colon-form virtual MAC, two VNI mappings, static flood VTEP, BGP MAC-VRF and Ethernet ESI. No peer, election or traffic test.

### Source 573

**local-readback** · [cEOSarm-lab 4.35.8M DHCP and RPKI trial 1](../../fixtures/captures/eos/servers/trial-1.json)

Four scoped readbacks matched. The guest returned DHCP defaults, both subnet ranges, gateway and DNS overrides and a named BGP cache host. No lease, cache connectivity or route-validation behavior tested.

### Source 579

**documented** · [EOS DNS proxy control](https://www.arista.com/en/support/advisories-notices/security-advisory/12135-security-advisory-61)

Arista documents the domain proxy control. The offline example disables it. Recheck exact image support, resolver behavior and permitted clients in isolation.

### Source 588

**caveat** · [EOS VM Tracer for VMware](https://www.arista.com/en/um-eos/eos-vm-tracer)

Discovery packets on a VM Tracer interface concern the ESX workflow. Neither this nor frame pass-through establishes a configurable general-purpose CDP agent.

### Source 593

**local-incomplete** · [cEOSarm-lab 4.35.8M mirror-security trial 1](../../fixtures/captures/eos/mirror-security/trial-1.json)

Local SPAN commands returned prompts. The client certificate command and return to EXEC timed out before any readback. The IS-IS case was skipped.

### Source 595

**local-readback** · [cEOSarm-lab 4.35.8M mirror-routing trial 1](../../fixtures/captures/eos/mirror-security/routing-trial-1.json)

Nine statements matched including a loopback, prefix list, route map, IS-IS NET, connected redistribution and IPv4 unicast. No neighbor or route advertisement was tested.

### Source 596

**local-mismatch** · [cEOSarm-lab 4.35.8M mirror-routing trial 1](../../fixtures/captures/eos/mirror-security/routing-trial-1.json)

Both SPAN inputs returned the expected prompt. Neither requested line with a space before the port number matched the allowlist. Session behavior remains unverified.

### Source 600

**local-readback** · [cEOSarm-lab 4.35.8M compact SPAN trial 1](../../fixtures/captures/eos/mirror-security/span-trial-1.json)

The same two local mirror commands as mirror-routing trial 1 matched source Ethernet1 rx and destination Ethernet2 in a fresh guest. The input aliases project to the same model. Traffic replication, ERSPAN and ASIC limits remain open.

### Source 601

**local-incomplete** · [cEOSarm-lab 4.35.8M HTTPS disabled trial 1](../../fixtures/captures/eos/mirror-security/https-disabled-trial-1.json)

Shutdown returned its expected prompt. The client certificate command timed out. The runner sent nothing further and the guest was removed. No readback or effective state is credited.

### Source 614

**local-readback** · [cEOSarm-lab 4.35.8M private VLAN trial 1](../../fixtures/captures/eos/pvlan/trial-1.json)

All six cases matched 18 scoped CLI lines. Isolated and community secondaries, an access binding, an isolated secondary trunk and promiscuous egress translation survived combined replay. No traffic or hardware isolation was measured.

### Source 623

**local-rejection** · [cEOSarm-lab 4.35.8M management trial 1](../../fixtures/captures/eos/management/trial-1.json)

The CLI rejected the combined total and per-host limit command. Five other cases matched. The two limits were retested independently in a new guest.

### Source 624

**local-readback** · [cEOSarm-lab 4.35.8M management trial 2](../../fixtures/captures/eos/management/trial-2.json)

Seven cases matched the named IPv4 ACL and SSH binding, separate total and per-host limits, VRF, global HTTPS port and VRF administrative setting. No remote login, API connection, trust or limit enforcement tested.

### Source 637

**caveat** · [EOS MSDP restrictions](https://www.arista.com/en/um-eos/eos-multicast-source-discovery-protocol-msdp)

Select either MSDP-based anycast or PIM-SM Anycast-RP. The EOS guide excludes enabling RFC 4610 PIM-SM Anycast-RP and MSDP together on one system.

### Source 639

**local-incomplete** · [cEOSarm-lab 4.35.8M IPv6 policy trial 1](../../fixtures/captures/eos/ipv6-v1/trial-1.json)

The synthetic configuration matched. Peer readiness failed before BGP exchange. The same candidate and matched lines are retained with trial 2.

### Source 640

**local-control-plane** · [cEOSarm-lab 4.35.8M IPv6 policy trial 2](../../fixtures/captures/eos/ipv6-v1/readback.json)

IPv6 transport and unicast exchange with one permitted and one filtered prefix each way. Explicit withdrawals observed. This version lacked an immediate pre-removal export checkpoint.

### Source 641

**local-control-plane** · [cEOSarm-lab 4.35.8M IPv6 policy trial 3](../../fixtures/captures/eos/ipv6/readback.json)

One IPv6 eBGP peer. Bidirectional filtering, selected routes, retained permitted export after inbound withdrawal, then exact MP_UNREACH for the export. No packet forwarding claim.

### Source 642

**local-mismatch** · [cEOSarm-lab 4.35.8M DHCPv6 trial 1](../../fixtures/captures/eos/dhcpv6/trial-1.json)

The subnet matched. The DNS command with an explicit family in the subnet context did not reach the expected prompt, and its line was absent. Removal was never attempted.

### Source 643

**local-readback** · [cEOSarm-lab 4.35.8M DHCPv6 trial 2](../../fixtures/captures/eos/dhcpv6/trial-2.json)

Matched one and two global IPv6 DNS addresses and two DNS addresses under an IPv6 subnet with implicit family. No client, lease or router advertisement assertions.

### Source 658

**local-readback** · [cEOSarm-lab 4.35.8M carrier trial 1](../../fixtures/captures/eos/carrier/trial-1.json)

Service VLAN 301, dot1q tunnel customer port and provider trunk stored.

### Source 659

**local-rejection** · [cEOSarm-lab 4.35.8M carrier trial 1](../../fixtures/captures/eos/carrier/trial-1.json)

Priority-tag transmit and provider TPID 0x9100 reported unavailable in this guest. Verify on the target port and release.

### Source 660

**local-mismatch** · [cEOSarm-lab 4.35.8M carrier trial 1](../../fixtures/captures/eos/carrier/trial-1.json)

The expected singular pseudowire hierarchy did not match. Patch and BGP VPLS prompts did not match the harness.

### Source 661

**local-readback** · [cEOSarm-lab 4.35.8M carrier trial 2](../../fixtures/captures/eos/carrier/trial-2.json)

IP routing and routed Ethernet3 stored.

### Source 662

**local-mismatch** · [cEOSarm-lab 4.35.8M carrier trial 2](../../fixtures/captures/eos/carrier/trial-2.json)

Same LDP hierarchy and prompt mismatches after adding the routed attachment.

### Source 663

**local-readback** · [cEOSarm-lab 4.35.8M carrier trial 3](../../fixtures/captures/eos/carrier/trial-3.json)

Plural LDP pseudowires hierarchy matched the named endpoint.

### Source 664

**local-mismatch** · [cEOSarm-lab 4.35.8M carrier trial 3](../../fixtures/captures/eos/carrier/trial-3.json)

Patch and VPLS prompt handling remained incomplete.

### Source 665

**local-readback** · [cEOSarm-lab 4.35.8M carrier trial 4](../../fixtures/captures/eos/carrier/trial-4.json)

Routed port, named LDP endpoint, numbered tagged patch and BGP VPLS peer activation stored. No remote PE or active pseudowire proof.

### Source 666

**local-readback** · [cEOSarm-lab 4.35.8M QinQ trial 1](../../fixtures/captures/eos/qinq/trial-1.json)

Service VLAN 301 and customer and provider interfaces before isolated frame checks.

### Source 667

**local-software-forwarding** · [cEOSarm-lab 4.35.8M QinQ trial 1](../../fixtures/captures/eos/qinq/trial-1.json)

18 of 18 permitted frames matched in both directions across the two isolated ports. Zero of three wrong outer tags reached the customer side. Untagged and customer VLANs 110 and 210 only.

### Source 696

**local-mismatch** · [cEOSarm 4.35.8M segment routing trial 1](../../fixtures/captures/eos/segment/trial-1.json)

The harness did not recognize the policy and link-state prompts. No rejection inferred.

### Source 697

**local-mismatch** · [cEOSarm 4.35.8M segment routing trial 2](../../fixtures/captures/eos/segment/trial-2.json)

The harness did not recognize the two policy prompts and the link-state prompt. No rejection inferred.

### Source 698

**local-readback** · [cEOSarm 4.35.8M segment routing trial 3](../../fixtures/captures/eos/segment/trial-3.json)

Twelve cases matched including TI-LFA, node and prefix SIDs, RSVP activation, SRv6 local address, static label stacks and peer activation. No PCEP session, adjacency, reservation, forwarding or repair measured.

### Source 714

**local-mismatch** · [cEOSarm 4.35.8M queue trial 1](../../fixtures/captures/eos/queues/trial-1.json)

The expected prompt was absent for transmit queues 3 and 4. Only the parent Ethernet1 header matched. Neither latency threshold was sent.

### Source 715

**local-rejection** · [cEOSarm 4.35.8M queue trial 2](../../fixtures/captures/eos/queues/trial-2.json)

Each queue selector returned unavailable at the original interface prompt. Neither ECN threshold was attempted.

### Source 716

**local-rejection** · [cEOSarm 4.35.8M queue trial 3](../../fixtures/captures/eos/queues/trial-3.json)

Six attempts per transmit queue returned unavailable. The 33 ms and 450 microsecond commands could not run on this image. No ASIC or marking result.

### Source 719

**local-mismatch** · [cEOSarm-lab 4.35.8M VRRP trial 1](../../fixtures/captures/eos/vrrp/trial-1.json)

Packet counts matched but the original parser could not identify the local role. No role credit.

### Source 720

**local-mismatch** · [cEOSarm-lab 4.35.8M VRRP trial 2](../../fixtures/captures/eos/vrrp/trial-2.json)

A second role check missed the extra column before the ID and the absence of the disabled group. Preserved as inconclusive.

### Source 721

**local-readback** · [cEOSarm-lab 4.35.8M VRRP trial 3](../../fixtures/captures/eos/vrrp/trial-3.json)

Nine scoped lines, ten with disabled, then nine after restoration. No persistence or peer election check.

### Source 722

**local-control-plane** · [cEOSarm-lab 4.35.8M VRRP trial 3](../../fixtures/captures/eos/vrrp/trial-3.json)

The local Ethernet1 VRRPv2 group 42 at priority 120 showed Master, no group row when disabled, then Master. One router only.

### Source 723

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VRRP trial 3](../../fixtures/captures/eos/vrrp/trial-3.json)

Two routed echo replies through the VIP, zero while disabled and two after restoration. Both direct controls returned two replies per phase on isolated software ports.

### Source 729

**local-mismatch** · [cEOSarm-lab 4.35.8M FlowSpec trial 1](../../fixtures/captures/eos/flowspec/trial-1.json)

Five cases failed to reach expected prompts. These are inconclusive. Dual-stack Ethernet interface activation matched separately.

### Source 730

**local-readback** · [cEOSarm-lab 4.35.8M FlowSpec trial 2](../../fixtures/captures/eos/flowspec/trial-2.json)

IPv4 and IPv6 peer activation and dual-stack activation on a routed Ethernet port matched. No rules were exchanged or installed.

### Source 731

**local-rejection** · [cEOSarm-lab 4.35.8M FlowSpec trial 2](../../fixtures/captures/eos/flowspec/trial-2.json)

Both FlowSpec families rejected the documented 60 second counter command. Bare monitoring bgp was incomplete.

### Source 732

**local-rejection** · [cEOSarm-lab 4.35.8M FlowSpec trial 3](../../fixtures/captures/eos/flowspec/trial-3.json)

The alternative unicast IPv4 and IPv6 family contexts also rejected the poll command. No counter support inferred.

### Source 733

**local-readback** · [cEOSarm-lab 4.35.8M FlowSpec trial 3](../../fixtures/captures/eos/flowspec/trial-3.json)

Both peer families, Ethernet activation and explicit monitoring bgp rib bestpaths matched. No collector session.

### Source 734

**local-readback** · [cEOSarm-lab 4.35.8M FlowSpec trial 4](../../fixtures/captures/eos/flowspec/trial-4.json)

Eight cases matched including a passive station, address, keepalive and best-path export. No rule, enforcement, BGP adjacency or station connection was tested.

### Source 740

**local-readback** · [cEOSarm-lab 4.35.8M FlowSpec trial 5](../../fixtures/captures/eos/flowspec/trial-5.json)

Thirteen cases matched including the NET, both unicast families, the 90 second overload timer, and interface metric and passive settings on Ethernet1.

### Source 741

**local-mismatch** · [cEOSarm-lab 4.35.8M FlowSpec trial 5](../../fixtures/captures/eos/flowspec/trial-5.json)

The process accepted passive ethernet 2. The same statement did not appear under the process. The next trial checked the interface hierarchy.

### Source 742

**local-readback** · [cEOSarm-lab 4.35.8M FlowSpec trial 6](../../fixtures/captures/eos/flowspec/trial-6.json)

All sixteen cases matched including isis passive directly on Ethernet2, active and passive BMP stations, and the additional paths export setting. No peer or collector session was verified.

### Source 757

**local-incomplete** · [cEOSarm-lab 4.35.8M OSPFv3 trial 1](../../fixtures/captures/eos/ospfv3/trial-1.json)

The process prompt differed from the expected spelling and prevented entry of the router ID. Four groups of interface commands also lacked exact readback.

### Source 758

**local-incomplete** · [cEOSarm-lab 4.35.8M OSPFv3 trial 2](../../fixtures/captures/eos/ospfv3/trial-2.json)

The repeat showed the same prompt mismatch. The area and explicit IPv6 retransmission interval were present on the selected Ethernet port.

### Source 759

**local-mismatch** · [cEOSarm-lab 4.35.8M OSPFv3 trial 3](../../fixtures/captures/eos/ospfv3/trial-3.json)

The process and router ID matched. Cost, priority, hello and dead intervals, transmit delay and point-to-point mode lacked exact readback under the documented ospfv3 prefix.

### Source 760

**local-readback** · [cEOSarm-lab 4.35.8M OSPFv3 trial 4](../../fixtures/captures/eos/ospfv3/trial-4.json)

Eight separate checks matched. Six controls used the ipv6 ospf form, with ospfv3 ipv6 for retransmission. No adjacency, persistence or traffic test.

### Source 765

**local-rejection** · [cEOSarm-lab 4.35.8M RIP filters trial 1](../../fixtures/captures/eos/rip-filters/trial-1.json)

The direct Ethernet1 argument matched on import. The alternative explicit intf keyword was rejected on export.

### Source 766

**local-readback** · [cEOSarm-lab 4.35.8M RIP filters trial 2](../../fixtures/captures/eos/rip-filters/trial-2.json)

All nine individual projections matched on the isolated guest. Global and interface route maps were retained with Ethernet1 specified directly. The test port was shut.

### Source 767

**local-readback** · [cEOSarm-lab 4.35.8M RIPv2 global maps A](../../fixtures/captures/eos/rip-filters/partner-a.json)

Six configuration groups matched in a single final snapshot. Both loopback hosts, global import and export bindings and all three networks were present.

### Source 768

**local-control-plane** · [cEOSarm-lab 4.35.8M RIPv2 global maps A](../../fixtures/captures/eos/rip-filters/exchange-a.json)

Only the first partner /25 was selected. Two observed updates at least five seconds apart carried the permitted /32. Both test prefixes were absent after withdrawal.

### Source 769

**local-mismatch** · [cEOSarm-lab 4.35.8M RIPv2 interface trials B and C](../../fixtures/captures/eos/rip-filters/stopped-attempts.json)

Three isolated attempts ended at an unexpected prefix. Both global and scoped bindings were present on B. C used only interface bindings. These checks stopped before a complete exchange.

### Source 770

**local-readback** · [cEOSarm-lab 4.35.8M RIPv2 conflicting maps B](../../fixtures/captures/eos/rip-filters/window-b-config.json)

All eight groups matched, including four distinct prefix lists and route maps and the global and Ethernet1 bindings. Verify behavior separately.

### Source 771

**local-mismatch** · [cEOSarm-lab 4.35.8M RIPv2 conflicting maps B](../../fixtures/captures/eos/rip-filters/window-b-samples.json)

Global policy prefixes appeared in all five import samples and both observed exports. The expected Ethernet1 overrides did not determine the observed route sets. Both partner routes were absent after withdrawal.

### Source 772

**local-readback** · [cEOSarm-lab 4.35.8M RIPv2 interface-only maps C](../../fixtures/captures/eos/rip-filters/window-c-config.json)

All six groups matched, including the Ethernet1 input and output route maps without global bindings.

### Source 773

**local-mismatch** · [cEOSarm-lab 4.35.8M RIPv2 interface-only maps C](../../fixtures/captures/eos/rip-filters/window-c-samples.json)

Both partner /25s appeared in all five import samples and both host routes in both observed advertisements. This violates the intended one-prefix policy. Both partner routes were absent after withdrawal.

### Source 776

**local-readback** · [cEOSarm-lab 4.35.8M AAA endpoint order](../../fixtures/captures/eos/aaa/trial-1.json)

All six scoped reads matched. Two TACACS+ hosts shared an address with distinct TCP ports. Ordered group references selected the configured TCP and UDP ports. No login or accounting policy was exercised.

### Source 786

**local-readback** · [cEOSarm-lab 4.35.8M MLAG control settings](../../fixtures/captures/eos/mlag/trial-1.json)

Five scoped reads matched 16 lines. VLAN and port-channel trunk group, SVI no autostate, single VLAN STP exclusion, control peer, heartbeat and reload delay. No second switch, forwarding, reload or dual-primary check.

### Source 789

**caveat** · [EOS IPv4 configuration guide](https://www.arista.com/en/um-eos/eos-ipv4)

The GRE tunnel section excludes MLAG and VXLAN coexistence. Verify the target release and platform before combining services.

### Source 798

**caveat** · [EOS 4.24.0F MAP-T border relay](https://www.arista.com/en/support/toi/eos-4-24-0f)

Arista describes stateless translation on Tofino for MAP-T. Verify target ASIC, profile and license. General stateful NAT64 and NPTv6 remain unresolved.

### Source 799

**caveat** · [EOS 4.31.0F PREF64](https://www.arista.com/en/support/toi/eos-4-31-0f)

The IPv6 router advertisement option communicates the NAT64 prefix. Advertising the prefix does not establish translation on that device.

### Source 805

**local-rejection** · [cEOSarm-lab 4.35.8M routed IP counters](../../fixtures/captures/eos/counters/trial-1.json)

Both configured ingress and egress Layer 3 IP counter commands were unavailable on this image. Neither counter line appeared. Use supported ASICs for packet accounting.

### Source 814

**caveat** · [EOS Strata capacity logging](https://www.arista.com/en/um-eos/eos-system-event-logging)

Per-slice warning controls require actual ASIC table labels. A zero threshold suppresses warnings. Verify the logging path separately from capacity.

### Source 822

**caveat** · [EOS 4.37.0F synchronous Ethernet](https://www.arista.com/en/um-eos/eos-ethernet-ports)

Network option and Ethernet input priorities require a consistent reference topology. Verify source selection, clock lock and failover on supported timing hardware.

### Source 851

**local-incomplete** · [cEOSarm 4.35.8M CoPP trial 1](../../fixtures/captures/eos/copp/trial-1.json)

The CoPP policy header was accepted. All three class selections returned an unexpected prompt and no rates were sent.

### Source 852

**local-incomplete** · [cEOSarm 4.35.8M CoPP trial 2](../../fixtures/captures/eos/copp/trial-2.json)

ARP, LLDP and BPDU class selections left the CLI at the policy prompt. No minimum or maximum command was attempted.

### Source 853

**local-incomplete** · [cEOSarm 4.35.8M CoPP trial 3](../../fixtures/captures/eos/copp/trial-3.json)

The prompt still did not change. Bounded diagnostics recorded platform and not supported for each class. The original three prompt mismatches are retained.

### Source 854

**local-incomplete** · [cEOSarm 4.35.8M CoPP trial 4](../../fixtures/captures/eos/copp/trial-4.json)

The policy header did not reach its expected prompt on this fresh boot. The runner skipped class selection and the two rate commands for every case.

### Source 855

**local-rejection** · [cEOSarm 4.35.8M CoPP trial 5](../../fixtures/captures/eos/copp/trial-5.json)

All three class selections returned an explicit unsupported platform response at the policy prompt. Bandwidth and shape commands were never sent. No observation of ASIC behavior.

### Source 856

**local-readback** · [cEOSarm 4.35.8M BGP TTL](../../fixtures/captures/eos/gtsm/trial-1.json)

Three global IPv4 peers retained explicit maximum hop counts of 2, 0 and 254. No BGP adjacency, received TTL check or persistence test.

### Source 868

**local-readback** · [cEOSarm 4.35.8M dynamic MAC aging and discard](../../fixtures/captures/eos/mac-aging/trial-1.json)

Global aging at 120, 0, 10 and 1000000 seconds plus a static unicast drop on VLAN 240. No timed expiry, frame delivery, drop counter or persistence check.

### Source 869

**local-control-plane** · [cEOSarm 4.35.8M route-map continuation](../../fixtures/captures/eos/policy-continue/readback.json)

An inbound jump skipped a matching deny. Implicit outbound continuation evaluated the next clause. Exactly one prefix passed each way and the accepted inbound prefix was withdrawn. No traffic or set-order test.

### Source 871

**local-readback** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 1](../../fixtures/captures/eos/gateway/trial-1.json)

Matched explicit and abbreviated priority, secondary IPv4, interval, preemption off, BGP timers and graceful restart. No peer or switchover.

### Source 872

**local-rejection** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 1](../../fixtures/captures/eos/gateway/trial-1.json)

The interface rejected a shutdown action referencing LAB-PEER-DOWN. Later trials compare object spellings.

### Source 873

**local-readback** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 2](../../fixtures/captures/eos/gateway/trial-2.json)

Matched E3 tracking declaration, shutdown and decrement bindings. Global BGP timer pairs 3600/7200, 0/0 and 1/3 read back without neighbors.

### Source 874

**local-rejection** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 2](../../fixtures/captures/eos/gateway/trial-2.json)

The LAB-PEER-DOWN declaration and both shutdown and decrement references were rejected.

### Source 875

**local-readback** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 3](../../fixtures/captures/eos/gateway/trial-3.json)

Four alphanumeric object names including the 13-character LAB1PEER2DOWN worked in references before declaration and in subsequent declarations.

### Source 876

**local-rejection** · [cEOSarm-lab 4.35.8M VRRP tracking and BGP trial 3](../../fixtures/captures/eos/gateway/trial-3.json)

Four names containing a hyphen, period or underscore failed both as references and declarations. Compare L-3, L.3 and L_3 with accepted L33.

### Source 877

**local-readback** · [cEOSarm-lab 4.35.8M IS-IS peer trial 1](../../fixtures/captures/eos/isis/trial-1.json)

Level 2 NET, IPv4 address family, Ethernet1 activation, metric 45 and point-to-point network type matched. Text neighbor projection failed before the peer exchange.

### Source 878

**local-readback** · [cEOSarm-lab 4.35.8M IS-IS peer trial 2](../../fixtures/captures/eos/isis/trial-2.json)

Level 2 NET, IPv4 address family, Ethernet1 activation, metric 45 and point-to-point network type matched. The second trial used structured neighbor state.

### Source 879

**local-control-plane** · [cEOSarm-lab 4.35.8M IS-IS peer trial 2](../../fixtures/captures/eos/isis/neighbor-2.json)

The disconnected Level 2 peer saw the extended three-way handshake. EOS reported Ethernet1 up through early silence, then removed the neighbor after the nine-second hold. Carrier was up at both endpoints of the interval. No LSP or SPF claim.

### Source 884

**local-readback** · [cEOSarm-lab 4.35.8M RIPv2 global maps D](../../fixtures/captures/eos/rip-filters/partner-d.json)

All six groups matched together, including the reversed global inbound and outbound maps. Two connected local routes remained available.

### Source 885

**local-control-plane** · [cEOSarm-lab 4.35.8M RIPv2 global maps D](../../fixtures/captures/eos/rip-filters/exchange-d.json)

Of two offered routes only 203.0.113.128/25 was learned. Two updates at least five seconds apart advertised only 198.51.100.2/32. Withdrawal restored the baseline. No forwarding or RIPng test.

### Source 889

**local-incomplete** · [cEOSarm-lab 4.35.8M EVPN interconnect trial 1](../../fixtures/captures/eos/interconnect/trial-1.json)

LAB-DCI VRF matched. The expected BGP prompt was absent. No domain, RD, route target, session or forwarding result. This does not establish a platform exclusion.

### Source 891

**local-mismatch** · [cEOSarm-lab 4.35.8M EVPN interconnect trial 2](../../fixtures/captures/eos/interconnect/trial-2.json)

After enabling global routing the CLI accepted every command. The VRF, peer group, domain IDs, RDs and two VRF-wide targets matched. The IPv4 scope and four family-specific targets did not match. No forwarding tested.

### Source 892

**local-mismatch** · [cEOSarm-lab 4.35.8M EVPN interconnect trial 3](../../fixtures/captures/eos/interconnect/trial-3.json)

Distinct IPv4 local target. Again all commands were accepted and 13 of 18 paths matched. Only two VRF-level route-target lines were counted. Verify exact release and domain behavior externally.

### Source 893

**local-readback** · [cEOSarm-lab 4.35.8M IS-IS multi-topology trial 1](../../fixtures/captures/eos/isis-mt/trial-1.json)

All five groups and 32 selected paths matched. Three dual-stack Ethernet ports retained distinct IPv4 and IPv6 costs with IPv4-only, IPv6-only and default topology selection. No neighbor or SPF test.

### Source 904

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet policy trial 1](../../fixtures/captures/eos/ethernet-policy/trial-1.json)

Both routing switches, an Ethernet description and shutdown, independent LLDP transmit and receive suppression, and active and passive members in different port channels matched. No peer or link negotiation.

### Source 905

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet policy trial 1](../../fixtures/captures/eos/ethernet-policy/trial-1.json)

OSPF passive default and exception, iBGP group, IPv4 and IPv6 reflector clients, absolute and warning-only prefix limits, weight, resolver priority and timezone matched. No sessions, convergence timing or DNS resolution.

### Source 906

**local-mismatch** · [cEOSarm-lab 4.35.8M Ethernet policy trial 1](../../fixtures/captures/eos/ethernet-policy/trial-1.json)

The stub and summary were accepted. Decimal OSPFv3 area identifiers did not match the selected lines. Trial 2 observed their dotted equivalents.

### Source 907

**local-rejection** · [cEOSarm-lab 4.35.8M Ethernet policy trial 1](../../fixtures/captures/eos/ethernet-policy/trial-1.json)

The CLI rejected severity before buffer size. Trial 2 tried size first.

### Source 908

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet policy trial 2](../../fixtures/captures/eos/ethernet-policy/trial-2.json)

A decimal stub area and a distinct summary area returned dotted IDs. Size before severity matched for logging. No ABR, neighbor or message delivery test.

### Source 909

**local-mismatch** · [cEOSarm-lab 4.35.8M Ethernet policy trial 2](../../fixtures/captures/eos/ethernet-policy/trial-2.json)

The CLI accepted independent size and severity updates after an explicit pair. Neither partial line matched in isolation. Trial 3 checked retained settings.

### Source 910

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet policy trial 3](../../fixtures/captures/eos/ethernet-policy/trial-3.json)

Dotted area input matched. The collector, combined logging settings and two incremental updates matched, including the retained value of the other field.

### Source 911

**local-mismatch** · [cEOSarm-lab 4.35.8M Ethernet policy trial 3](../../fixtures/captures/eos/ethernet-policy/trial-3.json)

All-facility informational logging was accepted. Its exact line was absent from selected readback. No assumption about expansion or defaults.

### Source 912

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet policy trial 4](../../fixtures/captures/eos/ethernet-policy/trial-4.json)

All seven checks matched on a fresh guest. Dotted stub and summary area IDs, collector address, size alone, explicit severity and replacement. No delivery or routing-protocol neighbor test.

### Source 918

**caveat** · [EOS VRRP and VARP](https://www.arista.com/en/um-eos/eos-vrrp-and-varp)

VRRP and virtual ARP exercise different protocols. Verify native HSRP or GLBP participation separately from interoperability or forwarding their frames.

### Source 919

**caveat** · [EOS ACLs and route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps)

An EOS route map can express policy conditions and actions. Route-map support alone leaves named RPL policies, set types and call semantics unresolved.

### Source 922

**local-readback** · [cEOSarm-lab 4.35.8M interface and SNMP trial 1](../../fixtures/captures/eos/access-edge/trial-1.json)

The ND reachable-time setting, GRE interface with loopback source, and SNMP contact and location matched. The tunnel had no routed peer. No IPv6 adjacency, GRE packets, credentials, traps or manager reachability were tested.

### Source 923

**local-readback** · [cEOSarm-lab 4.35.8M standard IPv4 ACL trial 1](../../fixtures/captures/eos/standard-acl/trial-1.json)

The named standard ACL, source-prefix permit and deny-any sequence matched. The list was unbound. No service, packet filtering, counters or TCAM programming were tested.

### Source 929

**local-readback** · [cEOSarm-lab 4.35.8M routed VRF trial 1](../../fixtures/captures/eos/routed-vrf/trial-1.json)

All eight selected lines matched. Ethernet1 retained routed mode, its VRF and /31 and /127 addresses. No gateway reachability, route leaking or tenant isolation was tested.

### Source 930

**local-readback** · [cEOSarm-lab 4.35.8M BGP MPLS VPN trial 1](../../fixtures/captures/eos/routed-vrf/trial-1.json)

All nine selected lines matched, including global MPLS enablement and the BGP VRF with its RD and both VPN-IPv4 targets. No labels, PE peer, route exchange or forwarding were tested.

### Source 932

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet DHCP client trial 1](../../fixtures/captures/eos/dhcp-client/trial-1.json)

All four selected lines on Ethernet1 matched exactly, including routed mode and the IPv4 DHCP request. There was no server or uplink. Neither a lease, a learned route nor forwarding was established.

### Source 956

**local-readback** · [cEOSarm-lab 4.35.8M wired authentication](../../fixtures/captures/eos/wired-auth/trial-1.json)

Six separate port configurations retained all selected lines, including MAC authentication, host modes and local or server-directed reauthentication. No RADIUS peer, supplicant, session or admission test. The earlier explicit switchport mode mismatch remains open.

### Source 960

**documented** · [EOS 4.37.1F Ethernet aggregation](https://www.arista.com/en/um-eos/eos-port-channels-and-lacp)

Member priorities and timer, minimum active links and review interval, static and individual fallback. Confirm port capacity on the target platform.

### Source 961

**local-readback** · [cEOSarm 4.35.8M LACP discovery](../../fixtures/captures/eos/lacp/trial-1.json)

The routed port-channel and two Ethernet members matched the selected priority, active mode and fast timer lines. The far routed Ethernet port matched. Discovery only.

### Source 962

**local-readback** · [cEOSarm 4.35.8M LACP trial 2](../../fixtures/captures/eos/lacp/trial-2.json)

The routed port-channel, both active Ethernet members and far Ethernet link matched before exercising member loss.

### Source 963

**local-incomplete** · [cEOSarm 4.35.8M LACP trial 2 interruption](../../fixtures/captures/eos/lacp/incomplete-2.json)

The worker stopped at total loss because it expected a different aggregate line status. Four checkpoints were saved. Recovery was unobserved.

### Source 964

**local-readback** · [cEOSarm 4.35.8M LACP trial 3](../../fixtures/captures/eos/lacp/trial-3.json)

The fresh guest retained the four selected command groups for the bundle, two members and far link before the six-stage test.

### Source 965

**local-control-plane** · [cEOSarm 4.35.8M LACP trial 3 negotiation](../../fixtures/captures/eos/lacp/failover-3.json)

EOS and a Linux 802.3ad bond agreed on both selected members, each survivor, total loss and restoration. The aggregate reported lowerLayerDown on total loss.

### Source 966

**local-software-forwarding** · [cEOSarm 4.35.8M LACP trial 3 transit](../../fixtures/captures/eos/lacp/failover-3.json)

Three replies in each direction at each of five operational checkpoints. With both members down there were zero of three transit replies while all three far gateway probes succeeded. No outage timing or physical throughput measurement.

### Source 967

**local-readback** · [cEOSarm 4.35.8M LACP threshold trial 1](../../fixtures/captures/eos/lacp/minimum-1.json)

The device retained minimum links two and global review interval zero together with both active members and the separate routed link.

### Source 968

**local-control-plane** · [cEOSarm 4.35.8M LACP threshold trial 1 state](../../fixtures/captures/eos/lacp/threshold-1.json)

With minimum two and review interval zero the bundle went down on losing one member. Both members collected and distributed before loss and after restoration.

### Source 969

**local-software-forwarding** · [cEOSarm 4.35.8M LACP threshold trial 1 transit](../../fixtures/captures/eos/lacp/threshold-1.json)

Far-to-bond replies were three, zero and three across baseline, loss and recovery. The far gateway returned all nine replies. The two settings were changed together.

### Source 994

**documented** · [EOS ACLs and route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps)

The reference presents positive amounts and sign operators. The local cEOS trials below distinguish literal tokenization and test absolute zero as well.

### Source 998

**local-rejection** · [cEOSarm 4.35.8M metric spelling trial 1](../../fixtures/captures/eos/route-metric/trial-1.json)

The CLI reported the separate plus token in set metric + 10 as ambiguous after accepting and preserving absolute 75. The minus command in this case was skipped.

### Source 999

**local-rejection** · [cEOSarm 4.35.8M metric spelling trial 2](../../fixtures/captures/eos/route-metric/trial-2.json)

An independent clause with set metric - 10 returned an ambiguous command response. This observation applies to the separate minus token.

### Source 1000

**local-readback** · [cEOSarm 4.35.8M metric spelling trial 2](../../fixtures/captures/eos/route-metric/trial-2.json)

Five independent permit clauses preserved +10, -10, 1, 4294967295 and 0. No sign arithmetic or export check in this trial.

### Source 1001

**local-readback** · [cEOSarm 4.35.8M export metric after continuation](../../fixtures/captures/eos/policy-med/med.cfg)

The scoped readback matched the prefix rules, two route maps, exporter MED 75 under sequence 30, attachment directions and local and peer AS numbers.

### Source 1002

**local-control-plane** · [cEOSarm 4.35.8M export metric after continuation](../../fixtures/captures/eos/policy-med/exchange.json)

Only 198.51.100.0/25 reached the isolated eBGP peer with MED 75 after continuation. The denied prefix remained absent. Inbound selection and withdrawal passed. No forwarding measurement.

### Source 1007

**local-incomplete** · [cEOSarm 4.35.8M limit setup percent 1](../../fixtures/captures/eos/prefix-limits/percent-1/trial.json)

Baseline hostname change returned an unexpected prompt. The trial stopped before applying any prefix limit or starting a peer. Percent trial 2 is independent.

### Source 1008

**local-readback** · [cEOSarm 4.35.8M peer cap hard-1](../../fixtures/captures/eos/prefix-limits/hard-1/trial.json)

The exact global BGP neighbor line neighbor 192.0.2.102 maximum-routes 3 returned in the isolated router process with the expected AF activation and local control prefix.

### Source 1009

**local-readback** · [cEOSarm 4.35.8M peer cap count-1](../../fixtures/captures/eos/prefix-limits/count-1/trial.json)

The exact global BGP neighbor line neighbor 192.0.2.102 maximum-routes 3 warning-limit 2 returned in the isolated router process with the expected AF activation and local control prefix.

### Source 1010

**local-readback** · [cEOSarm 4.35.8M peer cap percent-2](../../fixtures/captures/eos/prefix-limits/percent-2/trial.json)

The exact global BGP neighbor line neighbor 192.0.2.102 maximum-routes 3 warning-limit 50 percent returned in the isolated router process with the expected AF activation and local control prefix.

### Source 1011

**local-readback** · [cEOSarm 4.35.8M peer cap warning-1](../../fixtures/captures/eos/prefix-limits/warning-1/trial.json)

The exact global BGP neighbor line neighbor 192.0.2.102 maximum-routes 3 warning-only returned in the isolated router process with the expected AF activation and local control prefix.

### Source 1012

**local-readback** · [cEOSarm 4.35.8M peer cap unlimited-1](../../fixtures/captures/eos/prefix-limits/unlimited-1/trial.json)

The exact global BGP neighbor line neighbor 192.0.2.102 maximum-routes 0 returned in the isolated router process with the expected AF activation and local control prefix.

### Source 1013

**local-control-plane** · [cEOSarm 4.35.8M hard cap](../../fixtures/captures/eos/prefix-limits/hard-1/exchange.json)

Three selected prefixes survived a duplicate advertisement. The fourth triggered a maximum-prefix Cease and loss of all peer paths while the local control route remained.

### Source 1014

**local-control-plane** · [cEOSarm 4.35.8M warning at count](../../fixtures/captures/eos/prefix-limits/count-1/exchange.json)

A warning count of two produced an early warning log code. The fourth distinct prefix triggered a maximum-prefix Cease and removal of all learned paths. Log timing was not measured.

### Source 1015

**local-control-plane** · [cEOSarm 4.35.8M percentage trial 2](../../fixtures/captures/eos/prefix-limits/percent-2/exchange.json)

The 50 percent form produced an early warning code in the two-route sample. The fourth distinct prefix triggered a maximum-prefix Cease. No convergence timing claim.

### Source 1016

**local-control-plane** · [cEOSarm 4.35.8M warning-only](../../fixtures/captures/eos/prefix-limits/warning-1/exchange.json)

The fourth IPv4 route was absent, the first three remained selected and the peer warning was observed. The same session accepted withdrawal, drain, re-advertisement and final withdrawal.

### Source 1017

**local-control-plane** · [cEOSarm 4.35.8M zero ceiling](../../fixtures/captures/eos/prefix-limits/unlimited-1/exchange.json)

All four routes were selected, then withdrawals and re-advertisement succeeded on one session. This is a control at four routes and provides no scale or forwarding evidence.

### Source 1019

**local-readback** · [cEOSarm 4.35.8M cap boundaries trial 1](../../fixtures/captures/eos/prefix-boundaries/trial-1.json)

Ten exact per-neighbor checks included upper count, percentage endpoints 1 and 100, IPv6 transport, internal peers and a combined numeric warning with warning-only. No routes sent.

### Source 1020

**local-rejection** · [cEOSarm 4.35.8M cap boundaries trial 1](../../fixtures/captures/eos/prefix-boundaries/trial-1.json)

The percentage warning value zero was rejected on this build. Other percentage settings were checked on independent peers.

### Source 1021

**local-mismatch** · [cEOSarm 4.35.8M cap boundaries trial 1](../../fixtures/captures/eos/prefix-boundaries/trial-1.json)

The command with an absolute warning count of zero was accepted. The full spelling was absent from this exact-line readback. This differs from the percentage rejection.

### Source 1023

**local-readback** · [cEOSarm 4.35.8M combined limit and warning](../../fixtures/captures/eos/prefix-limits/combined-1/observed.cfg)

The configured warning count and warning-only flag appeared together under neighbor 192.0.2.102 in the isolated BGP process.

### Source 1024

**local-control-plane** · [cEOSarm 4.35.8M combined limit and warning](../../fixtures/captures/eos/prefix-limits/combined-1/exchange.json)

Both early and overflow warning codes appeared. Three routes remained selected after the fourth announcement. Withdrawal, drain and re-advertisement used the same session. No forwarding or trigger timing claim.

### Source 1025

**local-readback** · [cEOSarm 4.35.8M cap boundaries trial 2](../../fixtures/captures/eos/prefix-boundaries/trial-2.json)

Eight selected forms matched. Two zero counts returned without warning-limit, with warning-only preserved where set. Both corresponding controls, a count of one, and combined count or percent forms matched. No peers.

### Source 1027

**local-readback** · [cEOSarm 4.35.8M community selection](../../fixtures/captures/eos/community-selection/trial-1.json)

Twelve scopes matched. Direct peers retained the bare command, each standard, extended and large selection, three pairings and an explicit triple. Three groups retained their selectors and membership. IPv4 and IPv6 group activation lines matched. No export behavior inferred.

### Source 1028

**local-readback** · [cEOSarm 4.35.8M standard export control](../../fixtures/captures/eos/policy-standard/communities.cfg)

The peer selector, inbound and outbound maps, MED and additive community matched their intended parents. Selection on a direct eBGP peer is independent of group inheritance.

### Source 1029

**local-control-plane** · [cEOSarm 4.35.8M standard export control](../../fixtures/captures/eos/policy-standard/exchange.json)

The IPv4 eBGP peer received only 198.51.100.0/25 carrying MED 75 and one standard community 64512:120. The alternate prefix was never observed. Inbound acceptance and withdrawal were also checked.

### Source 1030

**local-readback** · [cEOSarm 4.35.8M extended selector control](../../fixtures/captures/eos/policy-extended/communities.cfg)

The same additive standard tag and MED matched at the final outbound permit. Only the neighbor send-community selector changed to extended.

### Source 1031

**local-control-plane** · [cEOSarm 4.35.8M extended selector control](../../fixtures/captures/eos/policy-extended/exchange.json)

Only 198.51.100.0/25 with MED 75 arrived. Standard community 64512:120 was absent. No extended or large community was originated, so their successful transmission remains untested.

### Source 1039

**local-readback** · [cEOSarm 4.35.8M isolated SVI](../../fixtures/captures/eos/pref64/trial-1.json)

Seven settings matched including the well-known prefix and all six RFC 8781 lengths. No packet or translation test.

### Source 1040

**local-rejection** · [cEOSarm 4.35.8M unassigned length](../../fixtures/captures/eos/pref64/trial-1.json)

The /72 input returned invalid input. Only the interface remained in the selected readback.

### Source 1048

**local-mismatch** · [cEOSarm 4.35.8M same-interface order reversal](../../fixtures/captures/eos/pref64-multi/trial-1.json)

Both commands were accepted. Only the last prefix remained on each of two fresh SVIs when the well-known and network-specific prefixes were applied in opposite orders.

### Source 1052

**documented** · [EOS BGP command reference](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp)

Large-community list, mutation and send selectors are distinct. Check release-specific match spelling and wire attributes.

### Source 1062

**local-readback** · [cEOSarm 4.35.8M large-community policy](../../fixtures/captures/eos/largecomm/trial-1.json)

Seven exact selections covered additive values, list operations, matches and a neighbor send selector.

### Source 1063

**local-mismatch** · [cEOSarm 4.35.8M dotted administrators](../../fixtures/captures/eos/largecomm/trial-1.json)

The CLI accepted three values. The literal line containing two dotted administrators did not appear in the scoped output.

### Source 1064

**local-rejection** · [cEOSarm 4.35.8M large-community overflow](../../fixtures/captures/eos/largecomm/trial-1.json)

The CLI rejected 4294967296 in the first field as invalid input.

### Source 1065

**local-readback** · [cEOSarm 4.35.8M large-community replace](../../fixtures/captures/eos/largecomm/peer/replace/verified-lines.txt)

Verified the fixed origin and outbound policy commands, selector and peer settings in the selected running lines.

### Source 1066

**local-control-plane** · [cEOSarm 4.35.8M large-community replace](../../fixtures/captures/eos/largecomm/peer/replace/wire.json)

Replacement sent two new triples without the original. The isolated peer received just the permitted /25. Inbound withdrawal was also verified.

### Source 1067

**local-readback** · [cEOSarm 4.35.8M large-community additive](../../fixtures/captures/eos/largecomm/peer/additive/verified-lines.txt)

Verified the fixed origin and outbound policy commands, selector and peer settings in the selected running lines.

### Source 1068

**local-control-plane** · [cEOSarm 4.35.8M large-community additive](../../fixtures/captures/eos/largecomm/peer/additive/wire.json)

Addition retained the seed alongside both new triples. The isolated peer received just the permitted /25. Inbound withdrawal was also verified.

### Source 1069

**local-readback** · [cEOSarm 4.35.8M large-community disabled](../../fixtures/captures/eos/largecomm/peer/disabled/verified-lines.txt)

Verified the fixed origin and outbound policy commands, selector and peer settings in the selected running lines.

### Source 1070

**local-control-plane** · [cEOSarm 4.35.8M large-community disabled](../../fixtures/captures/eos/largecomm/peer/disabled/wire.json)

The standard selector suppressed large communities without suppressing the route. The isolated peer received just the permitted /25. Inbound withdrawal was also verified.

### Source 1071

**local-readback** · [cEOSarm 4.35.8M decimal control](../../fixtures/captures/eos/largecomm-decimal/trial-1.json)

The dotted administrator 10.10 returned as 655370. The mixed values entered as decimals or dotted administrators matched ascending decimal output in separate maps. An ascending input also matched.

### Source 1072

**local-mismatch** · [cEOSarm 4.35.8M submission order controls](../../fixtures/captures/eos/largecomm-decimal/trial-1.json)

Both mixed-order inputs were accepted. Neither matched the decimal values in submission order. The sorted alternatives were independent checks.

### Source 1097

**local-readback** · [cEOSarm 4.35.8M scoped transports](../../fixtures/captures/eos/apis/provenance.json)

Two reads per phase confirmed named transports, VRFs, changed ports and restoration. A second gRPC transport appeared alongside the original. Status changed between reads. RESTCONF reported disabled. No client requests.

### Source 1098

**local-rejection** · [cEOSarm 4.35.8M API-level gNMI resume](../../fixtures/captures/eos/apis/provenance.json)

API-level no shutdown returned a diagnostic and was absent from readback. Child scope was checked separately. No generalization to other versions.

### Source 1099

**local-readback** · [cEOSarm 4.35.8M transport controls](../../fixtures/captures/eos/bindings/provenance.json)

Both transports retained the standard ACL and later an undefined SSL profile reference. Both then reported disabled. Named gRPC shutdown stopped the reported server and transport-level no shutdown restored the prior lines. No TLS, client or ACL behavior checks.

### Source 1100

**local-rejection** · [cEOSarm 4.35.8M second SSH and HTTPS transports](../../fixtures/captures/eos/bindings/provenance.json)

Secondary transport names returned diagnostics before their port commands. Neither appeared under its service during two reads. This does not establish a limit for every release or topology.

### Source 1106

**local-readback** · [cEOSarm 4.35.8M banner editor](../../fixtures/captures/eos/banners/observations.json)

Two reads per phase matched through initial entry, independent replacements, restoration and staged deletion. Empty lines, indentation and command-like text remained data. No login or persistence check.

### Source 1108

**local-readback** · [cEOSarm 4.35.8M interface event handler](../../fixtures/captures/eos/declarations/observations.json)

A link status handler was stored with trigger Ethernet1. Both reads matched the delay change from 60 to 15 seconds, restoration and removal. No intentional link change or action execution check.

### Source 1109

**local-rejection** · [cEOSarm 4.35.8M package repository spellings](../../fixtures/captures/eos/declarations/repositories.json)

The global primary example and five nested spellings each returned Invalid input. No matching declaration on either read after any attempt. No package actions.

### Source 1110

**local-rejection** · [cEOSarm 4.35.8M package declaration](../../fixtures/captures/eos/declarations/observations.json)

One global and two nested spellings returned diagnostics. No package declaration appeared on either read. This observation is limited to these inputs and this build.

### Source 1114

**local-mismatch** · [cEOSarm 4.35.8M static MAC trial 1](../../fixtures/captures/eos/fdb/trial-1.json)

Initial flood control failed on both samples. The selector missed compact VLAN and port forms. Retain the observed additive behavior but exclude this trial from positive forwarding evidence.

### Source 1115

**local-readback** · [cEOSarm 4.35.8M static MAC trial 2](../../fixtures/captures/eos/fdb/trial-2.json)

Two reads per state include compressed Ethernet lists, a port-channel range and separate Ethernet and port-channel lines for one group. No active port-channel members.

### Source 1116

**local-software-forwarding** · [cEOSarm 4.35.8M static MAC trial 2](../../fixtures/captures/eos/fdb/trial-2.json)

Single-switch Ethernet delivery, unicast drop, additive multicast and removal. Four frames per target twice per state. The different-VLAN receiver got zero. No bundle throughput or ASIC claim.

### Source 1117

**local-mismatch** · [cEOSarm 4.35.8M static MAC trial 3](../../fixtures/captures/eos/fdb/trial-3.json)

Two mapped group addresses were absent from selected running configuration and multicast table. Experimental Ethernet frames flooded despite requested restrictions. This does not test actual IPv4 or IPv6 packets.

### Source 1118

**local-software-forwarding** · [cEOSarm 4.35.8M static MAC trial 3](../../fixtures/captures/eos/fdb/trial-3.json)

An ordinary group changed from Et3 and Et5 to all three, then back to two after removal and reinsertion. Two independent snapshots and receiver counts per state. The unknown-group control still flooded in VLAN 314.

### Source 1119

**local-readback** · [cEOSarm 4.35.8M link event trial 2](../../fixtures/captures/eos/fdb/trial-2.json)

Positive and negative Ethernet7 link-status overrides and global disable read back twice. Global enable was implicit. No collector or link-failure test.

### Source 1120

**local-readback** · [cEOSarm 4.35.8M link event trial 3](../../fixtures/captures/eos/fdb/trial-3.json)

Explicit reset removed global and Ethernet7 controls on successive changes. Confirmed by two reads each. Delivery and physical failure behavior were outside the trial.

### Source 1121

**local-readback** · [cEOSarm 4.35.8M named session trial 1](../../fixtures/captures/eos/transactions/trial-1.json)

Staged descriptions stayed invisible until commit. Abort left no change. Committing the older session removed a later Ethernet7 edit. Both interfaces were read twice at all eight checkpoints.

### Source 1122

**local-readback** · [cEOSarm 4.35.8M named session trial 2](../../fixtures/captures/eos/transactions/trial-2.json)

A second guest reproduced loss of the intervening description after named commit. One CLI connection issued sequential edits. No parallel writers, persistence or timed rollback checks.

### Source 1217

**local-readback** · [cEOSarm 4.35.8M custom role trial 1](../../fixtures/captures/eos/management-declarations/trial-1/provenance.json)

Three rules then a fourth at sequence 15 appeared in order on both reads. Removal restored the empty selection. No role assignment or authorization check.

### Source 1218

**local-readback** · [cEOSarm 4.35.8M console login trial 1](../../fixtures/captures/eos/management-declarations/trial-1/provenance.json)

The console local declaration appeared on both reads and was absent after cleanup. No login test.

### Source 1219

**local-mismatch** · [cEOSarm 4.35.8M default login trial 1](../../fixtures/captures/eos/management-declarations/trial-1/provenance.json)

The explicit default local declaration returned a prompt but was absent on both reads. No conclusion about effective authentication.

### Source 1220

**local-rejection** · [cEOSarm 4.35.8M NFS crash path trial 1](../../fixtures/captures/eos/management-declarations/trial-1/provenance.json)

File management mode opened. The explicit crash directory /exports/crash returned a diagnostic. Both reads lacked the requested line. No mount or file access test.

### Source 1221

**local-readback** · [cEOSarm 4.35.8M custom role trial 2](../../fixtures/captures/eos/management-declarations/trial-2/provenance.json)

Three rules then a fourth at sequence 15 appeared in order on both reads. Removal restored the empty selection. No role assignment or authorization check.

### Source 1222

**local-readback** · [cEOSarm 4.35.8M console login trial 2](../../fixtures/captures/eos/management-declarations/trial-2/provenance.json)

The console local declaration appeared on both reads and was absent after cleanup. No login test.

### Source 1223

**local-mismatch** · [cEOSarm 4.35.8M default login trial 2](../../fixtures/captures/eos/management-declarations/trial-2/provenance.json)

The explicit default local declaration returned a prompt but was absent on both reads. No conclusion about effective authentication.

### Source 1224

**local-rejection** · [cEOSarm 4.35.8M NFS crash path trial 2](../../fixtures/captures/eos/management-declarations/trial-2/provenance.json)

File management mode opened. The explicit crash directory /exports/crash returned a diagnostic. Both reads lacked the requested line. No mount or file access test.

### Source 1249

**local-incomplete** · [cEOSarm-lab 4.35.8M static RIP trial 1](../../fixtures/captures/eos/rip-static/trial-1/provenance.json)

The routing setup command was rejected. Neither static redistribution candidate ran. The setup diagnostic was not retained.

### Source 1250

**local-incomplete** · [cEOSarm-lab 4.35.8M static RIP trial 2](../../fixtures/captures/eos/rip-static/trial-2/provenance.json)

The global ip routing command remained unavailable after six retries. This run lacked the TUN device used by the regular routing harness. No candidate command ran.

### Source 1251

**local-mismatch** · [cEOSarm-lab 4.35.8M static RIP trial 3](../../fixtures/captures/eos/rip-static/trial-3/provenance.json)

All 11 selected lines were present for the /24. One extra setting was counted but not identified, so the /25 was skipped. Cleanup was confirmed.

### Source 1252

**local-readback** · [cEOSarm-lab 4.35.8M static RIP trial 4](../../fixtures/captures/eos/rip-static/trial-4/provenance.json)

Each of two disabled Ethernet RIPv2 candidates retained all 11 planned lines. Both also showed shutdown under router rip. Cleanup was verified between cases. No export or traffic check.

### Source 1253

**local-mismatch** · [cEOSarm-lab 4.35.8M static RIP trial 4](../../fixtures/captures/eos/rip-static/trial-4/observations.json)

The projections differ from both candidate models because of the additional RIP process shutdown. Explicitly including that command in the expected model produces a match.

### Source 1260

**local-incomplete** · [cEOSarm-lab 4.35.8M static export trial 1](../../fixtures/captures/eos/rip-export/trial-1/provenance.json)

The 17 selected lines matched but the strict route-type check stopped the test before any peer window. No conclusion about route installation or export.

### Source 1261

**local-readback** · [cEOSarm-lab 4.35.8M static export trial 2](../../fixtures/captures/eos/rip-export/trial-2/provenance.json)

The scoped projection matched all 17 required lines. Both IPv4 views included all three static prefixes. Only the excluded static remained after the two removals.

### Source 1262

**local-control-plane** · [cEOSarm-lab 4.35.8M static export trial 2](../../fixtures/captures/eos/rip-export/trial-2/static-redistribution-export.json)

No responses during shutdown, eight during active export and four after removal. The peer saw the permitted /24 and /25 reachable and then poisoned at metric 16. The third installed static never appeared as reachable. No forwarding test.

### Source 1263

**documented** · [EOS 4.37.1F physical Ethernet](https://www.arista.com/en/um-eos/eos-layer-2-protocol-forwarding)

Layer 2 protocol transit across Ethernet ports and subinterfaces requires a compatible TCAM profile. Verify each tagged and untagged selector on hardware. Companion combinations beyond the manual example are assumptions. Endpoint encryption is separate.

### Source 1282

**local-incomplete** · [cEOSarm-lab 4.35.8M IS-IS passive trial 1](../../fixtures/captures/eos/isis/passive/trial-1/provenance.json)

The active baseline passed. Interface passive expiry was incomplete and returned a generic failure code.

### Source 1283

**local-incomplete** · [cEOSarm-lab 4.35.8M IS-IS passive trial 2](../../fixtures/captures/eos/isis/passive/trial-2/provenance.json)

The peer reported Down while entering passive mode. The original observer did not distinguish the transition from the quiet period.

### Source 1284

**local-mismatch** · [cEOSarm-lab 4.35.8M IS-IS passive trial 3](../../fixtures/captures/eos/isis/passive/trial-3/provenance.json)

Both passive checks and interface recovery passed. The process recovery readback differed from the expected active baseline, so no final recovery credit.

### Source 1285

**local-mismatch** · [cEOSarm-lab 4.35.8M IS-IS passive trial 4](../../fixtures/captures/eos/isis/passive/trial-4/provenance.json)

The router-mode reset left a baseline interface setting missing. The interface reset and both measured passive windows passed.

### Source 1286

**local-mismatch** · [cEOSarm-lab 4.35.8M IS-IS passive trial 5](../../fixtures/captures/eos/isis/passive/trial-5/provenance.json)

Both selected Ethernet1 reads after no passive ethernet 1 lacked isis enable EOS-ISIS-LAB. Address, metric and network type remained. Do not assume interface activation survives this reset.

### Source 1287

**local-readback** · [cEOSarm-lab 4.35.8M IS-IS passive trial 6](../../fixtures/captures/eos/isis/passive/trial-6/provenance.json)

Interface and process passive both appeared as isis passive under Ethernet1. Clearing under Ethernet1 each time preserved activation, metric and point-to-point type.

### Source 1288

**local-control-plane** · [cEOSarm-lab 4.35.8M IS-IS passive trial 6](../../fixtures/captures/eos/isis/passive/trial-6/provenance.json)

Both 20-second passive windows suppressed hellos despite peer transmissions. Both interface resets recovered the Level 2 adjacency with stable Up samples over 11 seconds. No routing or forwarding claim.

### Source 1305

**local-readback** · [cEOSarm 4.35.8M static MAC port transitions](../../fixtures/captures/eos/fdb/context/trial-1/provenance.json)

Two matching readbacks per stage for a static unicast entry on an access port, removal, move to a trunk and removal. MAC table destinations matched the selected configuration.

### Source 1306

**local-software-forwarding** · [cEOSarm 4.35.8M static MAC port transitions](../../fixtures/captures/eos/fdb/context/trial-1/provenance.json)

Private Ethernet2 ingress. Two samples per stage. The pinned target reached only Ethernet3 untagged or Ethernet4 tagged VLAN 100. Both removals restored the flood set. No leakage to Ethernet5 in VLAN 101.

### Source 1308

**documented** · [EOS IPv4 static route administrative distance](https://www.arista.com/en/um-eos/eos-ipv4)

The command reference lists values 1 through 255, with an omitted value defaulting to 1. A higher distance is a backup only when the lower-distance path is ineligible. Confirm installation and forwarding on each target.

### Source 1309

**caveat** · [Arista community direct Ethernet static BFD](https://arista.my.site.com/AristaCommunity/s/topic/0TO2I000000DaZjWAK/bfd)

The interface command creates a peer. The command alone does not establish withdrawal of matching static routes. Check route-specific configuration and forwarding on the intended release.

### Source 1310

**local-incomplete** · [cEOSarm 4.35.8M static BFD trial 1](../../fixtures/captures/eos/bfd/static/trial-1/provenance.json)

Sixteen commands and a scoped initial read were recorded. The peer stopped before sending because the guest interpreter could not load the dataclass with slots.

### Source 1311

**local-control-plane** · [cEOSarm 4.35.8M static BFD session trial 2](../../fixtures/captures/eos/bfd/static/trial-2/observations.json)

Two reads in each steady phase showed Down, Up, Down, Up. Received BFD packets showed expiry on interruption. Both directly connected controls continued to return packets.

### Source 1312

**local-mismatch** · [cEOSarm 4.35.8M static route failure trial 2](../../fixtures/captures/eos/bfd/static/trial-2/provenance.json)

During 16 stable down rounds after expiry, all probes for both remote destinations still used the primary MAC. The session alone did not protect either route. The first route display projection could not classify its next-hop text.

### Source 1313

**local-syntax** · [cEOSarm 4.35.8M IPv4 BFD CLI help](../../fixtures/captures/eos/bfd/options/trial-1/observations.json)

The route help listed track after the IPv4 next hop and bfd after track. Completion evidence alone cannot establish behavior.

### Source 1314

**local-readback** · [cEOSarm 4.35.8M static BFD trial 3](../../fixtures/captures/eos/bfd/static/trial-3/observations.json)

Both primary routes retained track bfd and the fallback retained distance 200. Eight reads retained the same interface timers, static neighbor and route lines.

### Source 1315

**local-control-plane** · [cEOSarm 4.35.8M tracked route states trial 3](../../fixtures/captures/eos/bfd/static/trial-3/provenance.json)

With both connected links up, peer Down removed the single-path prefix and selected the distance 200 route for the other prefix. Up restored both primary paths at distance 1.

### Source 1316

**local-software-forwarding** · [cEOSarm 4.35.8M tracked route packets trial 3](../../fixtures/captures/eos/bfd/static/trial-3/observations.json)

All 16 stable probes after expiry returned over the backup for the floating destination and none left for the single destination. Recovery returned all 16 per destination via the primary. Both gateways shared one Ethernet segment.

### Source 1317

**local-readback** · [cEOSarm 4.35.8M automatic BFD client trial 4](../../fixtures/captures/eos/bfd/static/trial-4/observations.json)

The two tracked routes and interface timers remained present without a manually configured static BFD neighbor. No explicit neighbor appeared on any repeated configuration read.

### Source 1318

**local-control-plane** · [cEOSarm 4.35.8M automatic peer states trial 4](../../fixtures/captures/eos/bfd/static/trial-4/provenance.json)

A session formed from route tracking alone. Both connected prefixes stayed present during expiry. The tracked single path disappeared, the floating destination switched to distance 200 and both recovered.

### Source 1319

**local-software-forwarding** · [cEOSarm 4.35.8M automatic peer packets trial 4](../../fixtures/captures/eos/bfd/static/trial-4/observations.json)

With timers but no manual neighbor, all 16 floating probes returned via the backup after expiry. No single-path probe left. All 16 per destination returned over the primary after recovery.

### Source 1320

**local-incomplete** · [cEOSarm 4.35.8M explicit distance trial 5](../../fixtures/captures/eos/bfd/static/trial-5/provenance.json)

Both primary routes accepted distance 25 before track bfd. The routing table showed distance 25 and the forwarding counters passed. All projections had two unrecognized route lines. This trial cannot confirm the running configuration spelling.

### Source 1321

**local-readback** · [cEOSarm 4.35.8M tracked distance trial 6](../../fixtures/captures/eos/bfd/static/trial-6/observations.json)

The two primary routes accepted 25 track bfd and returned track bfd 25. Eight repeated reads agreed without unclassified route lines. The backup retained distance 200.

### Source 1322

**local-control-plane** · [cEOSarm 4.35.8M distance selection trial 6](../../fixtures/captures/eos/bfd/static/trial-6/provenance.json)

Down selected only the untracked distance 200 path. Both primary routes at distance 25 appeared after negotiation, disappeared at expiry and returned after recovery.

### Source 1323

**local-software-forwarding** · [cEOSarm 4.35.8M distance packets trial 6](../../fixtures/captures/eos/bfd/static/trial-6/observations.json)

All 16 floating requests returned through the backup and no single-path request exited after expiry. Both destinations returned all 16 probes via the primary after recovery.

### Source 1330

**local-incomplete** · [cEOSarm-lab 4.35.8M detached views trial 1](../../fixtures/captures/eos/snmp-views/trial-1/provenance.json)

First read stopped on an unrecognized entry for the test view. No scoped readback was retained.

### Source 1331

**local-mismatch** · [cEOSarm-lab 4.35.8M detached views trial 2](../../fixtures/captures/eos/snmp-views/trial-2/observations.json)

The input used include and exclude. The filter recognized the longer included and excluded tokens but could not attribute the subtrees. Both removal reads were empty.

### Source 1332

**local-readback** · [cEOSarm-lab 4.35.8M detached views trial 3](../../fixtures/captures/eos/snmp-views/trial-3/observations.json)

Eight isolated phases with two stable reads per phase. Both action spellings were accepted and the guest returned included and excluded. Symbolic and numeric subtree spelling survived. Both views were removed. No effective MIB access tested.

### Source 1341

**local-mismatch** · [cEOSarm-lab 4.35.8M source guard trial 1](../../fixtures/captures/eos/source-guard/trial-1/observations.json)

Bridging replaced the plain snooping line in two stable reads. The probe stopped before binding tests.

### Source 1342

**local-incomplete** · [cEOSarm-lab 4.35.8M source guard trial 2](../../fixtures/captures/eos/source-guard/trial-2/observations.json)

The selector stopped at the static binding step after matching the snooping transition. No binding verdict.

### Source 1343

**local-readback** · [cEOSarm-lab 4.35.8M source guard trial 3](../../fixtures/captures/eos/source-guard/trial-3/observations.json)

Global snooping, Option 82, VLAN scope, bridging and one static IPv4 source binding matched twice with reverse changes. The binding MAC returned in colon form. No enforcement claim.

### Source 1344

**local-rejection** · [cEOSarm-lab 4.35.8M source guard trial 3](../../fixtures/captures/eos/source-guard/trial-3/observations.json)

The DAI VLAN, Ethernet1 source guard and DAI trust commands each returned unavailable with stable prior configuration.

### Source 1345

**local-incomplete** · [cEOSarm-lab 4.35.8M source guard trial 4](../../fixtures/captures/eos/source-guard/trial-4/observations.json)

Trunk mode and allowed VLANs were visible. The individual VLAN declarations were missing from the selected lines. No exemption or range test ran.

### Source 1346

**local-readback** · [cEOSarm-lab 4.35.8M source guard trial 5](../../fixtures/captures/eos/source-guard/trial-5/observations.json)

Direct bridging with Option 82, snooping VLANs 231-232,239 and an explicit tagged trunk matched twice. The VLAN database used a single grouped declaration.

### Source 1347

**local-rejection** · [cEOSarm-lab 4.35.8M source guard trial 5](../../fixtures/captures/eos/source-guard/trial-5/observations.json)

Guard was unavailable on the trunk. The global and interface VLAN exemption commands returned unavailable. A static binding using 231-232,239 returned invalid input.

### Source 1348

**local-readback** · [cEOSarm-lab 4.35.8M source guard trial 6](../../fixtures/captures/eos/source-guard/trial-6/observations.json)

After the combined range returned invalid input, one static binding per VLAN succeeded. The last two reads contained all three VLANs in order 231, 239, 232. No enforcement claim.

### Source 1367

**local-mismatch** · [cEOSarm-lab 4.35.8M ICMPv6 trial 1](../../fixtures/captures/eos/icmp6/trial-1/observations.json)

The six unbound lists were accepted. Exact numeric text was absent for three lists. The UDP range and explicit router control and packet-too-big names matched. No binding or traffic test.

### Source 1368

**local-mismatch** · [cEOSarm-lab 4.35.8M ICMPv6 trial 2](../../fixtures/captures/eos/icmp6/trial-2/observations.json)

Using the same commands, five lists matched. Two abbreviated neighbor message names were missing from the selected output. The router solicitation and advertisement names matched.

### Source 1369

**local-readback** · [cEOSarm-lab 4.35.8M ICMPv6 trial 3](../../fixtures/captures/eos/icmp6/trial-3/observations.json)

All six selected lists matched in order. Eight numeric selectors returned named messages, including neighbor-solicitation and neighbor-advertisement. Explicit type 2 code 0 remained numeric. Unbound, no hardware or traffic test.

### Source 1386

**local-readback** · [cEOSarm 4.35.8M local description stream](../../fixtures/captures/eos/telemetry/provenance.json)

Two reads per step confirmed the port, native provider and description change and restoration. One OpenConfig config/description ON_CHANGE stream returned all three values. The state path failed the sync check and periodic samples did not meet the deadline. Local client only.

### Source 1387

**local-rejection** · [cEOSarm 4.35.8M bare NFS crash target](../../fixtures/captures/eos/telemetry/provenance.json)

The documented nfs crash: example without a directory returned a diagnostic in file management mode. Both reads lacked the target. No file transfers.

### Source 1388

**local-readback** · [cEOSarm 4.35.8M flash declaration](../../fixtures/captures/eos/hierarchy/provenance.json)

The short nfs flash: form entered a submode and appeared on both reads. No destination was supplied. No mount or file transfer checked.

### Source 1389

**local-rejection** · [cEOSarm 4.35.8M file and flash targets](../../fixtures/captures/eos/hierarchy/provenance.json)

Both file: forms and the inline flash: directory produced diagnostics without a retained target. The subsequent bare flash: command was evaluated separately.

### Source 1390

**local-readback** · [cEOSarm 4.35.8M named repository submode](../../fixtures/captures/eos/hierarchy/provenance.json)

Two reads confirmed the named repository under management package. Its description and HTTPS URL persisted as separate child commands. No connection to the endpoint or installation was attempted.

### Source 1391

**local-rejection** · [cEOSarm 4.35.8M combined type and repository URL](../../fixtures/captures/eos/hierarchy/provenance.json)

Combining type and URL on one submode line returned diagnostics for both variants. The existing standalone URL remained unchanged. No package operations.

### Source 1392

**local-readback** · [cEOSarm 4.35.8M nested repository changes](../../fixtures/captures/eos/repo-update/provenance.json)

Two reads per change retained type yum separately from the URL and label. The alternate HTTPS port and multiword label were visible until restored. No package retrieval or activation.

### Source 1429

**documented** · [Arista EOS data transfer manual](https://www.arista.com/en/um-eos/eos-data-transfer)

Layer 3 MTU range 68 through 9214, link tracking minimums, flap thresholds and recovery timers. Layer 2 frame size is distinct.

### Source 1430

**documented** · [Arista EOS Ethernet ports manual](https://www.arista.com/en/um-eos/eos-ethernet-ports)

A single link debounce delay applies in both directions. Two values specify up then down in milliseconds.

### Source 1431

**local-readback** · [cEOSarm 4.35.8M Ethernet limits trial 1](../../fixtures/captures/eos/ethernet-limits/trial-1.json)

All five requested IP MTUs including 9216 appeared on routed ports. Separate link delays, flap threshold, recovery cause, interval, group threshold and members matched. No physical fault was induced.

### Source 1432

**local-mismatch** · [cEOSarm 4.35.8M Ethernet limits trial 1](../../fixtures/captures/eos/ethernet-limits/trial-1.json)

A single 10000 ms delay was accepted but absent in that spelling. A separate guest returned both values explicitly.

### Source 1433

**local-readback** · [cEOSarm 4.35.8M routed MTU trial 1](../../fixtures/captures/eos/mtu-path/trial-1/observations.json)

Four reads retained 9216 on ingress and each requested egress MTU. Ethernet1 reported a single 10000 ms link debounce as two equal delays.

### Source 1434

**local-mismatch** · [cEOSarm 4.35.8M routed MTU trial 1](../../fixtures/captures/eos/mtu-path/trial-1/observations.json)

Configured 9216 returned as 9216 in running config but the operational IP MTU was 9214. Larger DF probes returned ICMP fragmentation needed with 9214.

### Source 1435

**local-software-forwarding** · [cEOSarm 4.35.8M routed MTU trial 1](../../fixtures/captures/eos/mtu-path/trial-1/observations.json)

Two detached Ethernet ports. 108 IPv4 DF probes across initial, reduced, jumbo and restored settings. All 72 at or below the effective MTU crossed with TTL reduced by one. The other 36 returned matching MTU feedback.

### Source 1442

**local-readback** · [cEOSarm 4.35.8M tagged RIPv2 VRF trial 1](../../fixtures/captures/eos/rip-tagged/trial-1.json)

25 scoped settings matched in PARTNER. Ethernet2.17 used VLAN 410. No route leaking or RIPng was exercised.

### Source 1443

**local-incomplete** · [cEOSarm 4.35.8M tagged RIPv2 VRF trial 1](../../fixtures/captures/eos/rip-tagged/trial-1.json)

Neither isolated Ethernet endpoint completed ARP at baseline. No route exchange was attempted.

### Source 1444

**local-incomplete** · [cEOSarm 4.35.8M tagged RIPv2 VRF trial 2](../../fixtures/captures/eos/rip-tagged/trial-2.json)

The two connected routes were absent on eight polls with routing enabled in PARTNER and eight more after enabling global routing. Neither endpoint completed ARP.

### Source 1445

**local-readback** · [cEOSarm 4.35.8M tagged RIPv2 default trial 3](../../fixtures/captures/eos/rip-tagged/trial-3.json)

22 settings matched the default table control. A separate inbound filter on Ethernet2.17 was accepted and read back after traffic stopped. Its behavior remains unverified.

### Source 1446

**local-control-plane** · [cEOSarm 4.35.8M tagged RIPv2 default trial 3](../../fixtures/captures/eos/rip-tagged/trial-3.json)

Process-wide filters accepted only the permitted /24 on VLAN 410. Advertisements and withdrawals on VLAN 17 did not change the seven observed selections. Five expected advertisements reached the peer.

### Source 1447

**local-software-forwarding** · [cEOSarm 4.35.8M tagged RIPv2 default trial 3](../../fixtures/captures/eos/rip-tagged/trial-3.json)

The two isolated endpoints observed 70 of 70 connected and reverse probes, all 15 probes with the permitted route selected and none of the 55 probes to excluded or absent routes. Default VRF and global maps only.

### Source 1448

**local-mismatch** · [cEOSarm 4.35.8M tagged RIPv2 VRF trial 4](../../fixtures/captures/eos/rip-tagged/trial-4.json)

Global routing enabled first. PARTNER reached routing before binding. Both interfaces were up in PARTNER but reported IPv4 forwarding disabled. No connected route appeared in eight samples. No leaking or RIP exchange tested.

### Source 1449

**local-mismatch** · [cEOSarm 4.35.8M VRF transition trial 5](../../fixtures/captures/eos/rip-tagged/trial-5.json)

After moving two working ports to PARTNER all ten connected probes arrived but both connected routes stayed in default for all six checks. The configuration and routes agreed before and after rollback. No RIP or route leaking configured.

### Source 1450

**local-mismatch** · [cEOSarm 4.35.8M VRF transition trial 6](../../fixtures/captures/eos/rip-tagged/trial-6.json)

All 15 checks over 49 seconds still found both connected routes in default. The membership list also kept both ports in default despite the saved PARTNER bindings. The isolated guest reported a routing agent restart delay. No RIP or route leaking configured.

### Source 1453

**documented** · [Arista EOS 4.37.1F DirectFlow](https://www.arista.com/en/um-eos/eos-directflow)

Persistent rules program the forwarding ASIC. Verify the actual switch, TCAM profile, match conditions, action interactions and counters. A virtual syntax check cannot establish packet behavior.

### Source 1458

**documented** · [EOS 4.37.1F VLAN MACsec and MKA](https://www.arista.com/en/um-eos/eos-data-plane-security)

Physical and single-tag bindings, profile replay options, rekey period and fallback CAK markers. Verify the exact license and hardware before use.

### Source 1459

**documented** · [EOS 4.37.1F switchport security](https://www.arista.com/en/um-eos/eos-data-transfer)

Protect mode, logging, secure address limits and interface status. Check actual learned addresses before evaluating the limit.

### Source 1460

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet security trial 1](../../fixtures/captures/eos/ethernet-security/trial-1/provenance.json)

Ethernet4 returned a keyless physical profile binding and changed cipher, priority, rekey period and receive window. Ethernet2 returned the protect action with logging and two different limits. Both features were removed.

### Source 1461

**local-mismatch** · [cEOSarm-lab 4.35.8M Ethernet security trial 1](../../fixtures/captures/eos/ethernet-security/trial-1/provenance.json)

Running configuration omitted the requested 128-bit XPN cipher and standalone port-security enable. One address was already counted at the start. Only one additional source passed at limit two. Keep this trial separate from the clean repeat.

### Source 1462

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet security trial 2](../../fixtures/captures/eos/ethernet-security/trial-2/provenance.json)

A dedicated profile query confirmed 128-bit then 256-bit XPN, both rekey periods, priorities and receive windows. The compact protect command enabled Ethernet2. Two reads agreed through changes and cleanup.

### Source 1463

**local-rejection** · [cEOSarm-lab 4.35.8M Ethernet security trial 2](../../fixtures/captures/eos/ethernet-security/trial-2/provenance.json)

The routed parent and VLAN 20 encapsulation were present. Both attachment and removal of the MACsec profile were unavailable on Ethernet4.10. No keys or MACsec traffic were used.

### Source 1464

**local-software-forwarding** · [cEOSarm-lab 4.35.8M Ethernet security trial 2](../../fixtures/captures/eos/ethernet-security/trial-2/provenance.json)

Zero initial addresses. The third source delivered zero of four frames at limit two and all four at limit three and after removal. The first two sources and the repeated first source passed every time. The violation counter stayed at zero. Hardware behavior is unverified.

### Source 1492

**local-readback** · [cEOSarm-lab 4.35.8M VLAN changes](../../fixtures/captures/eos/vlan-path/observations.json)

Two reads in each phase returned the assigned VLANs, native VLANs and allowed sets. The four access ports omitted explicit mode. Both administrative and operational status reported static access.

### Source 1493

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VLAN changes](../../fixtures/captures/eos/vlan-path/observations.json)

On six private Ethernet ports all 256 synthetic broadcasts reached exactly the expected receivers with the expected tags or were blocked. Swapping VLANs 221 and 223, changing the native VLAN and restoring the original trunk changed delivery as expected. No hardware, restart or convergence test.

### Source 1494

**local-readback** · [cEOSarm-lab 4.35.8M VLAN restart](../../fixtures/captures/eos/vlan-restart/observations.json)

The running and startup VLAN sections matched after saving, differed after unsaved allowed and native VLAN changes, and matched again after restarting the same isolated guest without replaying the commands.

### Source 1495

**local-control-plane** · [cEOSarm-lab 4.35.8M VLAN restart](../../fixtures/captures/eos/vlan-restart/observations.json)

The dynamic table showed eight expected MAC and VLAN entries after each traffic round. Removing 221 from Ethernet6 cleared the associated uplink entry. No test addresses appeared after restart until traffic resumed.

### Source 1496

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VLAN restart](../../fixtures/captures/eos/vlan-restart/observations.json)

Of 192 measured unicasts, 48 were blocked and 144 delivered on the expected ports with the expected tags. The switch flooded unknown destinations and selected a single port for learned addresses. Restart restored the saved paths. No hardware or downtime measurement.

### Source 1503

**local-readback** · [cEOSarm-lab 4.35.8M IPv4 address roles](../../fixtures/captures/eos/secondary/observations.json)

Across six stages the primary and secondary IPv4 assignments matched on Ethernet3 and Ethernet2.17. The switch reordered secondary addresses on the tagged port. We checked only scoped address lines.

### Source 1504

**local-control-plane** · [cEOSarm-lab 4.35.8M IPv4 address roles](../../fixtures/captures/eos/secondary/observations.json)

Connected networks followed both address sets through additions, partial removal, primary replacement, restoration and clearing. Two route queries agreed at every stage. No forwarding or restart measurement.

### Source 1508

**local-incomplete** · [cEOSarm-lab 4.35.8M DHCP smart relay attempt 1](../../fixtures/captures/eos/smart-relay/attempt-1/observations.json)

The first baseline configuration selection returned. The observer exited without a traffic report. No conclusion on gateway selection.

### Source 1509

**local-incomplete** · [cEOSarm-lab 4.35.8M DHCP smart relay attempt 2](../../fixtures/captures/eos/smart-relay/attempt-2/observations.json)

The baseline configuration was read once. The observer stopped during its route preflight before sending a request. No traffic result.

### Source 1510

**local-readback** · [cEOSarm-lab 4.35.8M DHCP smart relay attempt 3](../../fixtures/captures/eos/smart-relay/observations.json)

Two configuration selections agreed in six states. Global enable, port disable, inheritance, port enable and final reset were visible with the primary and secondary addresses and helper on Ethernet2. No recognized operational status line.

### Source 1511

**local-software-forwarding** · [cEOSarm-lab 4.35.8M DHCP smart relay attempt 3](../../fixtures/captures/eos/smart-relay/observations.json)

All 35 DHCPDISCOVER requests reached the helper link once. In each enabled state the gateway field used the primary three times, the secondary three times and the primary once. The baseline and disabled port used the primary seven times each. No offers, leases or reboot.

### Source 1514

**local-readback** · [cEOSarm-lab 4.35.8M translated DHCP client](../../fixtures/captures/eos/client-lease/observations.json)

The translated VyOS request produced no switchport and ip address dhcp on Ethernet2. Two configuration reads agreed in each of five states, including both removals.

### Source 1515

**local-control-plane** · [cEOSarm-lab 4.35.8M translated DHCP client](../../fixtures/captures/eos/client-lease/observations.json)

Two complete DHCP exchanges assigned 192.0.2.10/24 then 192.0.2.20/24. The connected route appeared each time and disappeared after each local removal. No renewal, server release, packet forwarding or reboot measured.

### Source 1518

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 1](../../fixtures/captures/eos/static-paths/trial-1/observations.json)

All six translated commands returned. Only the IPv4 next hop with a configured private peer appeared in the default table. Neither named VRF path appeared.

### Source 1519

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 2](../../fixtures/captures/eos/static-paths/trial-2/observations.json)

With all six peer addresses present, the default table gained two IPv4 and two IPv6 paths. Both named VRF paths remained absent.

### Source 1520

**local-readback** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 3](../../fixtures/captures/eos/static-paths/trial-3/observations.json)

Two running configuration checks agreed at every stage including removal of one path, full removal, restoration and independent clearing of the named VRF routes.

### Source 1521

**local-control-plane** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 3](../../fixtures/captures/eos/static-paths/trial-3/observations.json)

Two reads of the default routing table agreed at seven stages for both families. The path counts followed 0, 2, 1, 0, 2, 2, 0. Traffic delivery remains untested.

### Source 1522

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 3](../../fixtures/captures/eos/static-paths/trial-3/membership.json)

Ethernet3 was connected and configured in VrfRED. A separate sample showed no IPv4 or IPv6 member in that VRF. Neither named route appeared during the trial. The cause remains open.

### Source 1523

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 4](../../fixtures/captures/eos/static-paths/trial-4/health.json)

The named paths remained absent. During the trial the named network stack had read-only IPv4 and IPv6 settings and the guest reported four Ira terminations.

### Source 1524

**local-readback** · [cEOSarm-lab 4.35.8M tagged RIPv2 VRF trial 7](../../fixtures/captures/eos/rip-tagged/trial-7/observations.json)

Both ports reported forwarding in PARTNER. The process-wide policies matched. A separate interface filter was accepted and read back only after the traffic test.

### Source 1525

**local-control-plane** · [cEOSarm-lab 4.35.8M tagged RIPv2 VRF trial 7](../../fixtures/captures/eos/rip-tagged/trial-7/observations.json)

All seven route selections matched in PARTNER. Only the permitted prefix was learned on VLAN 410. Updates on VLAN 17 had no effect. The peer observed five LAN advertisements. No test prefix appeared in the default table.

### Source 1526

**local-software-forwarding** · [cEOSarm-lab 4.35.8M tagged RIPv2 VRF trial 7](../../fixtures/captures/eos/rip-tagged/trial-7/observations.json)

With process-wide policy in PARTNER, 70 of 70 connected and reverse probes arrived. The permitted destination received 15 of 15 with the route active and zero of 20 while absent. The excluded destination received zero of 35. No inter-VRF forwarding was tested.

### Source 1527

**local-readback** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 6](../../fixtures/captures/eos/static-paths/trial-6/observations.json)

All six translated commands matched. Configuration reads agreed twice per stage across seven independent additions and withdrawals in two tables.

### Source 1528

**local-control-plane** · [cEOSarm-lab 4.35.8M overlapping static prefixes trial 6](../../fixtures/captures/eos/static-paths/trial-6/observations.json)

IPv4 and IPv6 next hops followed all seven changes independently. Both named gateways answered, and Ethernet3 appeared only in VrfRED. No traffic to the overlapping destinations was measured.

### Source 1529

**local-readback** · [cEOSarm-lab 4.35.8M VRF transition trial 8](../../fixtures/captures/eos/rip-tagged/trial-8/observations.json)

Two ports matched before, during and after a move from default to PARTNER and back. Commands and readbacks matched the prior failing run.

### Source 1530

**local-control-plane** · [cEOSarm-lab 4.35.8M VRF transition trial 8](../../fixtures/captures/eos/rip-tagged/trial-8/observations.json)

Membership and both connected routes appeared exclusively in the intended table at each step. All three saved comparisons matched both interfaces. RIP was absent.

### Source 1531

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VRF transition trial 8](../../fixtures/captures/eos/rip-tagged/trial-8/observations.json)

Five probes in each direction arrived in each of three stages. Both ports moved together. No inter-VRF traffic or uninterrupted forwarding during the change was tested.

### Source 1532

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping traffic trial 1](../../fixtures/captures/eos/static-traffic/trial-1/observations.json)

Neither default-table gateway received the opening direct probes. Six later stages matched. The first stage cannot establish isolation.

### Source 1533

**local-mismatch** · [cEOSarm-lab 4.35.8M overlapping traffic trial 2](../../fixtures/captures/eos/static-traffic/trial-2/observations.json)

Pings from the switch reached all six gateway addresses. The eight opening direct probes from the default ingress again failed. The other six stages matched.

### Source 1534

**local-readback** · [cEOSarm-lab 4.35.8M overlapping traffic trial 4](../../fixtures/captures/eos/static-traffic/trial-4/observations.json)

Six translated static paths were checked through seven changes. Interface membership and two reads of the selected configuration and routes agreed for each stage.

### Source 1535

**local-control-plane** · [cEOSarm-lab 4.35.8M overlapping traffic trial 4](../../fixtures/captures/eos/static-traffic/trial-4/observations.json)

When both default next hops were present the switch installed both paths for IPv4 and IPv6. Removing the first left the second selected without altering the named table. No hash settings were changed.

### Source 1536

**local-software-forwarding** · [cEOSarm-lab 4.35.8M overlapping traffic trial 4](../../fixtures/captures/eos/static-traffic/trial-4/observations.json)

With routing enabled, all 256 probes with a route reached the intended next hop. None of 192 without a route appeared on any test link. All 84 direct controls arrived. Same ingress addresses on two separate networks. No deliberate route leaking or restart tested.

### Source 1537

**local-software-forwarding** · [cEOSarm-lab 4.35.8M overlapping traffic trial 4](../../fixtures/captures/eos/static-traffic/trial-4/observations.json)

With two active default paths, 16 UDP flows per family split 9 and 7 in this guest. With only the second path all 16 used it. This tests equal-cost delivery and withdrawal only. Distribution, hashing options and hardware behavior can vary.

### Source 1558

**documented** · [EOS 4.37.1F MACsec profile](https://www.arista.com/en/um-eos/eos-data-plane-security)

SCI inclusion is directional. Unprotected traffic after MKA failure requires permission at both ends. Arista excludes the 7500E-6CFPX-LC from this fallback feature.

### Source 1559

**local-readback** · [cEOSarm-lab 4.35.8M detached MACsec profile](../../fixtures/captures/eos/macsec-profile/provenance.json)

Repeated running configuration reads confirmed SCI, permission for unprotected traffic, both together, independent removal, reset and profile deletion. No ports, keys, traffic or restart tested.

### Source 1562

**local-readback** · [cEOSarm-lab 4.35.8M OpenConfig BGP](../../fixtures/captures/eos/openconfig-bgp/provenance.json)

The complete BGP section retained the IOS XE session translated through OpenConfig, including the description, keepalive 20, hold time 60 and IPv4 unicast activation. No expiry or restart check.

### Source 1563

**local-control-plane** · [cEOSarm-lab 4.35.8M OpenConfig BGP](../../fixtures/captures/eos/openconfig-bgp/exchange.json)

The translated peer exchanged routes both ways. EOS selected 203.0.113.0/24 through the peer and removed that path on withdrawal. The separate lab setup supplied 198.51.100.0/24. No traffic test.

### Source 1566

**local-readback** · [cEOSarm-lab 4.35.8M translated IPv4 route filters](../../fixtures/captures/eos/openconfig-filters/provenance.json)

Three IOS XE prefix lists, the ordered inbound deny and permit statements, the outbound permit and both IPv4 unicast neighbor bindings survived conversion through OpenConfig. Compared scoped EOS configuration after adding the separate lab routes.

### Source 1567

**local-control-plane** · [cEOSarm-lab 4.35.8M translated IPv4 route filters](../../fixtures/captures/eos/openconfig-filters/exchange.json)

Of two inbound /25 routes only the lower one was selected. Both outbound candidates were selected locally and only the permitted /25 reached the peer. After withdrawal the learned route was absent and both local routes remained. No packet forwarding or restart check.

### Source 1568

**local-incomplete** · [cEOSarm-lab 4.35.8M IPv6 filters trial 1](../../fixtures/captures/eos/ipv6-filter-restart/trial-1/provenance.json)

The initial BGP exchange completed. No UDP probes arrived, including the directly connected control. The first prompt after restart lacked the expected hostname and the check stopped before examining the restored configuration.

### Source 1569

**local-readback** · [cEOSarm-lab 4.35.8M IPv6 filters trial 2](../../fixtures/captures/eos/ipv6-filter-restart/trial-2/provenance.json)

After restart the running and startup queries both matched the saved hostname, filters and network statements. The interactive prompt differed from the expected hostname. The test stopped before the second exchange.

### Source 1570

**local-control-plane** · [cEOSarm-lab 4.35.8M IPv6 filters trial 2](../../fixtures/captures/eos/ipv6-filter-restart/trial-2/before/readback.json)

Before restart EOS selected only the allowed partner route and exported just one of two local routes. Each peer observed the expected withdrawal.

### Source 1571

**local-software-forwarding** · [cEOSarm-lab 4.35.8M IPv6 filters trial 2](../../fixtures/captures/eos/ipv6-filter-restart/trial-2/progress.json)

Before restart eight of eight probes reached the allowed BGP destination and none reached it after withdrawal. All 16 connected control packets arrived and none reached the denied destination. The isolated sender computed UDP checksums in software.

### Source 1572

**local-incomplete** · [cEOSarm-lab 4.35.8M IPv6 filters trial 3](../../fixtures/captures/eos/ipv6-filter-restart/trial-3/provenance.json)

The initial exchange and packet checks passed. The running configuration query timed out on the second boot. No restored settings or traffic were confirmed in this trial.

### Source 1573

**local-readback** · [cEOSarm-lab 4.35.8M IPv6 filters trial 4](../../fixtures/captures/eos/ipv6-filter-restart/trial-4/provenance.json)

The startup and running configurations retained the ordered IPv6 filters across a restart of the same virtual switch. The saved advertisement returned after its unsaved removal. No hardware restart or upgrade.

### Source 1574

**local-control-plane** · [cEOSarm-lab 4.35.8M IPv6 filters trial 4](../../fixtures/captures/eos/ipv6-filter-restart/trial-4/restored/readback.json)

In each session EOS selected only the permitted peer route. The peer received exactly the permitted local advertisement and its explicit withdrawal. Both sessions negotiated IPv6 unicast.

### Source 1575

**local-software-forwarding** · [cEOSarm-lab 4.35.8M IPv6 filters trial 4](../../fixtures/captures/eos/ipv6-filter-restart/trial-4/progress.json)

Two virtual Ethernet ports. Eight of eight packets reached the permitted BGP destination before and after restart. None reached it after either withdrawal. No blocked packets arrived and all 32 connected control packets arrived. Sender checksum offload disabled. No continuity or hardware claim.

### Source 1576

**local-incomplete** · [cEOSarm-lab 4.35.8M factory ZTP trial](../../fixtures/captures/eos/ztp-boot/trial-1/provenance.json)

The factory flash file had DISABLE=True and the switch reported Disabled. The temporary DHCP log was unavailable. No packet count or later boot result.

### Source 1577

**local-readback** · [cEOSarm-lab 4.35.8M ZTP flash files](../../fixtures/captures/eos/ztp-boot/trial-2/boots.json)

The guest retained both explicit flash values across separate boots. The mode matched the flags. With neither file the mode was Enabled. The final startup file supplied the synthetic hostname. Separate flash files only, outside the running configuration grammar.

### Source 1578

**local-operation** · [cEOSarm-lab 4.35.8M ZTP management port](../../fixtures/captures/eos/ztp-boot/trial-2/provenance.json)

All four status samples returned a script timeout of 900. Each bounded management capture saw zero IPv4 DHCP Discover messages. The cEOS launch skipped the startup barrier. No server, file transfer, enrollment or USB was tested.

### Source 1604

**local-mismatch** · [cEOSarm-lab 4.35.8M Ethernet segment trial 1](../../fixtures/captures/eos/esi/trial-1/report.json)

The LACP system ID entered from the segment prompt did not stay in that mode or appear as a nested command. Five other cases matched.

### Source 1605

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet segment trial 2](../../fixtures/captures/eos/esi/trial-2/report.json)

Eight cases matched. Both LACP system IDs appeared at port-channel scope. Static and automatic IDs, single-active mode, preference 10000 with no preemption and replacements at 0 and 65535 were retained. No peer election or traffic test.

### Source 1637

**local-readback** · [cEOSarm-lab 4.35.8M link trial 4](../../fixtures/captures/eos/link/trial-4.json)

Four ports retained fixed and advertised 100 Mbps full-duplex forms and both symmetric pause choices. No link partner, physical negotiation or traffic test.

### Source 1644

**local-incomplete** · [cEOSarm 4.35.8M NETCONF loopback trial](../../fixtures/captures/eos/netconf-read/observations.json)

SSH host-key scanning on loopback port 830 succeeded. The probe received no server hello in 25 seconds and sent no get-config request. Authentication, subsystem readiness and API data remain unverified.

### Source 1652

**local-incomplete** · [cEOSarm 4.35.8M NETCONF SSH confirmation](../../fixtures/captures/eos/netconf-read/ssh-trial-2.json)

The lab reached SSH authentication and subsystem acceptance on loopback. The server hello did not arrive in 25 or 95 seconds. Neither trial sent a get-config request. No conclusion about data access or support on another release.

### Source 1667

**local-incomplete** · [cEOSarm-lab 4.35.8M private VLAN traffic trial 0](../../fixtures/captures/eos/pvlan/forwarding-0.json)

The initial same-VLAN traffic check failed and the guest did not finish restoring its settings. No forwarding conclusion.

### Source 1668

**local-incomplete** · [cEOSarm-lab 4.35.8M private VLAN traffic trial 1](../../fixtures/captures/eos/pvlan/forwarding-1.json)

The initial traffic check passed. Isolated hosts received no frames from each other and the primary port path remained open. Restoration stopped before a final traffic check.

### Source 1669

**local-software-forwarding** · [cEOSarm-lab 4.35.8M private VLAN traffic trial 2](../../fixtures/captures/eos/pvlan/forwarding-2.json)

All 32 marked broadcasts arrived before isolation. Between the two isolated ports none of 16 arrived. All 16 on the tested path to and from the primary port arrived. Removing the test settings restored all 32 deliveries. Unicast, community and physical forwarding remain open.

### Source 1690

**documented** · [Arista EOS 4.37.1F Data Plane Security](https://www.arista.com/en/um-eos/eos-data-plane-security)

The command reference lists explicit tx and receive selectors while the example uses a bare address. Verify the target release, switch-wide scope, key server retirement and physical EAPoL delivery.

### Source 1691

**documented** · [Arista EOS 4.37.1F L2 protocol profiles](https://www.arista.com/en/um-eos/eos-layer-2-protocol-forwarding)

The interface detail table shows independent tagged and untagged actions. Correlate each port and profile with packet delivery, the ASIC and the active TCAM profile.

### Source 1692

**local-rejection** · [cEOSarm-lab 4.35.8M MACsec WAN trial 1](../../fixtures/captures/eos/macsec-wan/trial-1/provenance.json)

The l2-protocol parent was unavailable. Both detail queries were rejected. No selector or port binding was attempted.

### Source 1693

**local-incomplete** · [cEOSarm-lab 4.35.8M MACsec WAN trial 2](../../fixtures/captures/eos/macsec-wan/trial-2/provenance.json)

The reader stopped on an unexpected address format. Recheck compact addressing with a restricted projection before relying on it.

### Source 1694

**local-incomplete** · [cEOSarm-lab 4.35.8M MACsec WAN trial 3](../../fixtures/captures/eos/macsec-wan/trial-3/provenance.json)

The reader stopped when the prompt changed during a profile-level address request. Check the resulting configuration scope separately.

### Source 1695

**local-rejection** · [cEOSarm-lab 4.35.8M MACsec WAN trial 4](../../fixtures/captures/eos/macsec-wan/trial-4/provenance.json)

The global l2-protocol parent remained unavailable after the separate MAC security trials. No tagged or untagged traffic result is implied.

### Source 1696

**local-rejection** · [cEOSarm-lab 4.35.8M MACsec WAN trial 4](../../fixtures/captures/eos/macsec-wan/trial-4/observations.json)

The switch rejected explicit EAPoL tx, rx physical only and their combination in the global MAC security context. It also rejected the two separate forms at the profile prompt.

### Source 1697

**local-readback** · [cEOSarm-lab 4.35.8M MACsec WAN trial 4](../../fixtures/captures/eos/macsec-wan/trial-4/observations.json)

Two reads per phase retained or removed immediate retirement, showed global EAPoL destinations in colon notation and returned Ethernet flow control encryption and FIPS restrictions. No active key, protected traffic or FIPS certification was tested.

### Source 1698

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet learning](../../fixtures/captures/eos/learning/observations.json)

Two reads matched per phase. Ethernet and VLAN exclusions appeared independently and together. Port-Channel21 was empty. Restoring learning removed the override.

### Source 1699

**local-control-plane** · [cEOSarm-lab 4.35.8M Ethernet learning](../../fixtures/captures/eos/learning/observations.json)

Ten of sixteen fresh lab sources appeared on their expected dynamic MAC table ports. The other six remained absent during port or VLAN suppression.

### Source 1700

**local-software-forwarding** · [cEOSarm-lab 4.35.8M Ethernet learning](../../fixtures/captures/eos/learning/observations.json)

After 64 training broadcasts, 40 replies reached one port and 24 reached all three monitored ports on the same VLAN. None reached the other VLAN. Restoring learning restored directed replies. No hardware claim.

### Source 1706

**local-incomplete** · [cEOSarm 4.35.8M to SONiC VS FRR extranet trial 1](../../fixtures/captures/extranet/trial-1/provenance.json)

First two-guest trial timed out. Only FRR learned its partner route. The original test link discarded checksum state.

### Source 1707

**local-control-plane** · [cEOSarm 4.35.8M to SONiC VS FRR extranet trials 2 and 3](../../fixtures/captures/extranet/trial-3/provenance.json)

With a live FRR peer, EOS advertised only its approved loopback and installed the approved partner subnet. Both learned routes aged out on a silent link and returned after reconnection.

### Source 1709

**local-reachability** · [cEOSarm 4.35.8M to SONiC VS FRR extranet trial 2](../../fixtures/captures/extranet/trial-2/provenance.json)

Three loopback replies before the outage and three after recovery even though timers differed and the FRR passive LAN had no inbound deny filter.

### Source 1712

**local-incomplete** · [cEOSarm-lab 4.35.8M LLDP trial 1](../../fixtures/captures/eos/lldp/trial-1/observations.json)

Configuration comparison stopped the initial trial before the first packet check.

### Source 1713

**local-incomplete** · [cEOSarm-lab 4.35.8M LLDP trial 2](../../fixtures/captures/eos/lldp/trial-2/observations.json)

The image printed all three timers but omitted the explicit global enable. The original comparison expected that command.

### Source 1714

**local-incomplete** · [cEOSarm-lab 4.35.8M LLDP trial 3](../../fixtures/captures/eos/lldp/trial-3/observations.json)

No frames appeared at the switch-side outgoing socket. This did not establish what arrived at a peer.

### Source 1715

**local-readback** · [cEOSarm-lab 4.35.8M LLDP trial 4](../../fixtures/captures/eos/lldp/trial-4/observations.json)

All four states preserved a 5 second interval, 37 second lifetime and 3 second restart delay. The image printed only the negative direction overrides.

### Source 1716

**local-control-plane** · [cEOSarm-lab 4.35.8M LLDP trial 4](../../fixtures/captures/eos/lldp/trial-4/observations.json)

The isolated peer saw 3, 0, 2 and 3 advertisements across four windows. Each advertised 37 seconds. EOS learned fresh neighbors in all phases except when receive was disabled. No hardware or expiry test.

### Source 1722

**local-readback** · [cEOSarm 4.35.8M timed session trial 1](../../fixtures/captures/eos/timed-session/trial-1/provenance.json)

Ethernet6 reverted after a 30-second timer expired. A second change confirmed by name stayed in place after the deadline. Both Ethernet7 reads matched at each step and cleanup restored the initial descriptions.

### Source 1747

**local-incomplete** · [cEOSarm 4.35.8M OSPFv2 command selection](../../fixtures/captures/ospf-paths/provenance.json)

The first readback selector stopped at an unexpected setting. The second run timed out reading the initial configuration. Neither trial verified a path limit.

### Source 1748

**local-readback** · [cEOSarm 4.35.8M OSPFv2 paths in two VRFs](../../fixtures/captures/ospf-paths/eos-3.json)

In the default table and LAB27, two reads per step matched eight explicit values from 1 through 128, reset and cleanup. These are configured ceilings. The trial did not install 128 paths or measure an ASIC.

### Source 1760

**documented** · [Arista EOS 4.37.1F MACsec licensing](https://www.arista.com/en/um-eos/eos-data-plane-security)

JSON-backed license import and update are actions. The two in-configuration removals are specific to the compatibility form under mac security. Confirm product, entitlement, impact and recovery on the real switch.

### Source 1761

**caveat** · [Arista vEOS and CloudEOS Router license management](https://www.arista.com/en/cg-veos-router/veos-router-license-management)

Router license files and show commands are release-specific. A command or file name alone does not establish an entitlement. No registration, import or update was performed.

### Source 1762

**local-syntax** · [cEOSarm 4.35.8M license command help](../../fixtures/captures/eos/licensing/help.json)

Two samples showed import and update in EXEC and global configuration. The MAC security mode separately offered license under no and default. No license material or activation action was used.

### Source 1763

**local-incomplete** · [cEOSarm 4.35.8M license command help](../../fixtures/captures/eos/licensing/help.json)

No recognized argument keywords followed license import. The probe did not establish usable local file syntax, installation or entitlement.

### Source 1764

**local-rejection** · [cEOSarm 4.35.8M management security entropy](../../fixtures/captures/eos/licensing/help.json)

The hardware entropy request returned a diagnostic. Two configuration reads omitted the setting. This does not determine support on physical switches.

### Source 1765

**local-mismatch** · [cEOSarm 4.35.8M MACsec status trial 1](../../fixtures/captures/eos/licensing/status-1.json)

With a saved unbound profile, successive status reads changed from disabled to enabled. Both active profiles and secured interfaces stayed at zero. The original scorer also rejected lower-case status labels.

### Source 1766

**local-operation** · [cEOSarm 4.35.8M MACsec status repeat](../../fixtures/captures/eos/licensing/status-2.json)

The switch reported disabled in seven startup samples and two baseline samples. The status changed to enabled with the detached profile and remained enabled after removal. Zero active profiles and zero secured interfaces throughout. No entitlement or protected traffic inference.

### Source 1767

**local-readback** · [cEOSarm 4.35.8M MACsec detached profile repeat](../../fixtures/captures/eos/licensing/status-2.json)

Two reads each of the initial configuration, detached LAB profile with priority 32 and removal matched. No port was attached.

### Source 1769

**local-control-plane** · [cEOSarm-lab 4.35.8M two iBGP clients](../../fixtures/captures/eos/bgp-reflector/provenance.json)

The IOS XE to OpenConfig to EOS conversion matched the running BGP configuration. Both peers received the other peer's IPv4 prefix and its withdrawal. Originator ID, cluster list, next hop, AS path and local preference were checked. No data traffic or persistence test.

### Source 1780

**local-readback** · [cEOSarm-lab 4.35.8M cooling policy](../../fixtures/captures/eos/environment/trial-1/provenance.json)

In one isolated guest, both reads matched after each of 18 changes. Each of three nondefault settings was cleared by its explicit normal action, no form and default form. No sensor, power or fan behavior was measured.

### Source 1783

**local-readback** · [cEOSarm-lab 4.35.8M translated static MAC entries](../../fixtures/captures/eos/fdb/openconfig/provenance.json)

On one private virtual switch, independent port status filled in omitted modes. Two reads at each of five steps restored the original IOS XE access or NX-OS trunk configuration, or the baseline after removal. Cisco inputs were translated offline.

### Source 1784

**local-software-forwarding** · [cEOSarm-lab 4.35.8M translated static MAC entries](../../fixtures/captures/eos/fdb/openconfig/observations.json)

Across 80 synthetic frames the pinned destination reached only Ethernet3 untagged or Ethernet4 tagged with VLAN 100. The control flooded within VLAN 100. No traffic reached VLAN 101. Removing either entry restored flooding. No restart, silicon or throughput test.

### Source 1791

**local-readback** · [cEOSarm-lab 4.35.8M translated IOS XE IS-IS](../../fixtures/captures/eos/isis/portable/translation.json)

A fixed EOS lab plan matched the translated IOS XE process and routed interface. The two selected blocks restored the IOS XE input after separating the lab prerequisite ip routing. The Cisco source was synthetic.

### Source 1792

**local-control-plane** · [cEOSarm-lab 4.35.8M translated IOS XE IS-IS](../../fixtures/captures/eos/isis/portable/neighbor.json)

Level 2 adjacency reached Up on Ethernet1, remained Up shortly after peer silence and expired after the nine-second hold time while virtual carrier stayed up. No link-state database, route or traffic test.

### Source 1793

**local-incomplete** · [cEOSarm 4.35.8M IS-IS loopback withdrawal, early check](../../fixtures/captures/extranet/isis/early.json)

EOS kept the passive loopback setting after removal from IS-IS. The parser rejected it and an early route sample during rollback still showed cost 75. Retained as a negative case.

### Source 1794

**local-readback** · [cEOSarm 4.35.8M IS-IS to SONiC VS FRR](../../fixtures/captures/extranet/isis/withdrawn.cfg)

Six selected running configurations include an explicitly passive loopback and the passive command left after disabling IS-IS on it. Replayed as EOS input and output.

### Source 1795

**local-control-plane** · [cEOSarm 4.35.8M IS-IS to SONiC VS FRR](../../fixtures/captures/extranet/isis/observations.json)

EOS learned a Level 2 host route through Ethernet1 with cost 55, changed to 75 and returned to 55. Its neighbor remained Up when a local loopback left IS-IS.

### Source 1813

**documented** · [Arista EOS 4.37.1F DCBX storage applications](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)

Arista documents the iSCSI shortcut, individual transport ports, EtherTypes, ETS and DCBX modes. The selector table does not configure storage forwarding, VSANs, vFC interfaces, FIP snooping or zoning.

### Source 1814

**local-readback** · [cEOSarm-lab 4.35.8M DCBX final readback](../../fixtures/captures/eos/dcbx/campaign.json)

Ten commands accepted. Eight remained visible after all edits, including both ETS settings. Later port assignments and a mode change replaced the other two settings. See the separate measurements after each change.

### Source 1815

**local-readback** · [cEOSarm-lab 4.35.8M DCBX step readback](../../fixtures/captures/eos/dcbx/observations.json)

Ethernet1 returned IEEE and CEE modes, the iSCSI shorthand, the split application ports and the two FCoE-related EtherType selectors. Mode none disappeared from the selected settings and clearing the table removed the priorities.

### Source 1816

**local-control-plane** · [cEOSarm-lab 4.35.8M DCBX peer advertisements](../../fixtures/captures/eos/dcbx/observations.json)

The private link carried 16 LLDP advertisements in seven windows. The iSCSI shortcut announced both ports at priority 5. Later frames separated 860 at priority 3 and 3260 at 4. CEE presence and removal were observed. No storage traffic or peer negotiation tested.

### Source 1817

**local-mismatch** · [cEOSarm-lab 4.35.8M DCBX pause advertisement](../../fixtures/captures/eos/dcbx/observations.json)

The two priority flow control commands produced no CLI rejection. The expected settings were absent in the selected readback and the IEEE PFC enable bitmap remained zero. Verify on a compatible physical port with a peer.

### Source 1818

**local-readback** · [cEOSarm-lab 4.35.8M translated Ethernet OSPFv2](../../fixtures/captures/eos/ospf/portable.json)

Translated IOS XE port. Two reads at each step confirmed cost changes, area removal and restoration, the default LSA limit, an override and reset. No overload induced.

### Source 1819

**local-rejection** · [cEOSarm-lab 4.35.8M unqualified removal](../../fixtures/captures/eos/ospf/portable.json)

The image reported no ip ospf area as incomplete. Adding the area ID removed membership and kept the cost and network type.

### Source 1820

**local-control-plane** · [cEOSarm-lab 4.35.8M Ethernet peer](../../fixtures/captures/eos/ospf/portable.json)

The peer observed the translated backbone Hello, 22 seconds without matching multicast during removal and a matching Hello after restoration. No adjacency or forwarding claim.

### Source 1827

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet pause directions](../../fixtures/captures/eos/link/pause.json)

All five steps matched the running configuration and both administrative fields. Includes translated Cisco IOS and IOS XE symmetric settings, two native asymmetric cases and restoration.

### Source 1828

**local-incomplete** · [cEOSarm-lab 4.35.8M Ethernet pause counters](../../fixtures/captures/eos/link/pause.json)

All nine zero-quanta resume frames arrived at the guest Ethernet veth. EOS still showed zero pause counters and unknown operation. No queue pressure, positive pause duration or physical port test.

### Source 1829

**local-mismatch** · [cEOSarm-lab 4.35.8M PFC priority 5](../../fixtures/captures/eos/link/priority.json)

The test description appeared in all eight Ethernet1 readings. Neither PFC setting appeared in either order. EOS warned about hardware support or forwarding agent startup. Verify on hardware.

### Source 1830

**local-readback** · [cEOSarm-lab 4.35.8M dual-stack Ethernet ACLs](../../fixtures/captures/eos/link/acl.json)

The IOS to OpenConfig to EOS candidate returned both named lists and Ethernet1 IPv4 ingress and IPv6 egress bindings. The lab supplied no switchport separately. EOS displayed 30 of 33 numeric service ports as names. No packet test.

### Source 1835

**local-software-forwarding** · [cEOSarm-lab 4.35.8M routed ACL traffic](../../fixtures/captures/eos/link/acl-traffic/observations.json)

All 420 packet outcomes matched the configured ACL decisions across attach, detach, reapply and rule-order changes on isolated routed links. Full sessions and physical hardware remain untested.

### Source 1841

**local-readback** · [cEOSarm-lab 4.35.8M ICMPv6 rule aliases](../../fixtures/captures/eos/link/acl-icmp/observations.json)

The egress list preserved message types, explicit code zero, port unreachable code 4, rule order and binding across changes. EOS returned several numbers as names.

### Source 1842

**local-software-forwarding** · [cEOSarm-lab 4.35.8M ICMPv6 transit traffic](../../fixtures/captures/eos/link/acl-icmp/observations.json)

All 168 routed ICMPv6 and UDP outcomes matched expectations. The receiver saw 123 packets. The other 45 were expected drops. Seven fresh destinations each received all three permitted UDP packets.

### Source 1843

**local-mismatch** · [cEOSarm-lab 4.35.8M switch-originated IPv6 solicitation](../../fixtures/captures/eos/link/acl-icmp/observations.json)

A switch-generated neighbor solicitation still reached the new peer when the port egress ACL explicitly denied it. Transit packet decisions alone cannot establish what the switch will send locally. The test did not isolate advertisements.

### Source 1850

**local-readback** · [cEOSarm-lab 4.35.8M DNS suffix precedence](../../fixtures/captures/eos/dns-order/observations.json)

Two reads per phase preserved the suffix order. Removing and adding the first entry moved it to the end. The source setting was retained without an active loopback. All selected settings cleared. No name resolution or restart test.

### Source 1851

**local-mismatch** · [cEOSarm-lab 4.35.8M static host addresses](../../fixtures/captures/eos/dns-order/provenance.json)

Static IPv4 and IPv6 address lists returned in the opposite order on both reads in all three phases with host entries. Keep this difference visible until actual answer selection is verified.

### Source 1854

**documented** · [EOS DNS client configuration](https://www.arista.com/en/um-eos/eos-switch-administration-commands)

The switch administration reference distinguishes search suffixes from default domains and lookup-source selection. Address order in host overrides needs readback verification.

### Source 1856

**local-readback** · [cEOSarm-lab 4.35.8M access-port guard changes](../../fixtures/captures/eos/stp-guard/observations.json)

Two reads at each of seven stages preserved PortFast, BPDU overrides, root guard, loop guard and removals. Status confirmed access mode on VLAN 53. No BPDU or recovery test.

### Source 1858

**local-readback** · [cEOSarm-lab 4.35.8M filter and guard inheritance](../../fixtures/captures/eos/stp-filter/observations.json)

Both reads retained explicit BPDU filter disablement and guard none. Resetting each removed its line. No frame injection or global default test.

### Source 1859

**caveat** · [EOS spanning tree protocol reference](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol)

The filter section describes disablement as removing the command. cEOS 4.35.8M retained explicit disablement. Require target readback before interpreting omission.

### Source 1863

**local-readback** · [cEOSarm-lab 4.35.8M edge policy](../../fixtures/captures/eos/stp-live/observations.json)

Eight before and after reads on Ethernet2. Global guard and filtering were individually enabled and removed. The guard exception was present only during its own trial.

### Source 1864

**local-control-plane** · [cEOSarm-lab 4.35.8M edge policy](../../fixtures/captures/eos/stp-live/observations.json)

The isolated Linux bridge sent two BPDUs per encounter. The port reported errdisabled with an explicit or inherited guard and connected with the local exception. Two manual resets restored connectivity.

### Source 1865

**local-software-forwarding** · [cEOSarm-lab 4.35.8M edge policy](../../fixtures/captures/eos/stp-live/observations.json)

The translated port received 0 of 4 broadcasts during each guarded encounter and 4 of 4 with the exception or after manual recovery. The other VLAN 53 port received all 32 and VLAN 54 received none. No automated recovery, filter response or hardware test.

### Source 1871

**local-readback** · [cEOSarm-lab 4.35.8M BPDU Guard timers](../../fixtures/captures/eos/stp-recovery/observations.json)

Per-cause timers 30 and 86400 were accepted and retained. The switch rejected 29 and 86401. A 30 second override appeared with recovery disabled and a shared 90 second timer.

### Source 1872

**local-software-forwarding** · [cEOSarm-lab 4.35.8M automatic guard recovery](../../fixtures/captures/eos/stp-recovery/observations.json)

After peer removal, both enabled 30 second retries restored all four test frames. With the cause disabled the test port was still blocked at 43.2 seconds. Times start before peer creation.

### Source 1873

**local-mismatch** · [cEOSarm-lab 4.35.8M BPDU filter first trial](../../fixtures/captures/eos/stp-recovery/provenance.json)

An explicit port filter did not prevent the guard shutdown as initially predicted. A new isolated guest confirmed the shutdown reason and the guard-disabled control.

### Source 1874

**local-control-plane** · [cEOSarm-lab 4.35.8M BPDU Guard and explicit port filter](../../fixtures/captures/eos/stp-precedence/observations.json)

A fresh switch named bpduguard on both shutdowns with the port filter enabled. Disabling just the guard kept the link connected while the peer sent two BPDUs.

### Source 1875

**local-software-forwarding** · [cEOSarm-lab 4.35.8M filtered edge delivery](../../fixtures/captures/eos/stp-precedence/observations.json)

With the interface filter held on, the guarded port received zero, four and zero of four broadcasts as the guard was enabled, disabled and restored. The same-VLAN control received all frames. The other VLAN received none.

### Source 1880

**local-rejection** · [cEOSarm-lab 4.35.8M VM Tracer interface command](../../fixtures/captures/eos/vmtracer/observations.json)

The isolated switch rejected vmtracer vmware-esx on Ethernet1 without a VMware session. The peer counted three then two LLDP frames in two 12-second windows. No CDP appeared. Generic CDP remains unconfirmed.

### Source 1888

**local-readback** · [cEOSarm-lab 4.35.8M Ethernet2 keyless profile](../../fixtures/captures/eos/macsec-attachment/observations.json)

Both reads matched at all six stages, including two attachments from the standalone and managed XE examples, removal and cleanup. No Cisco guest, Manager or peer keys were involved.

### Source 1889

**local-mismatch** · [cEOSarm-lab 4.35.8M keyless delivery](../../fixtures/captures/eos/macsec-attachment/observations.json)

With a profile attached and zero secured interfaces, all eight unchanged Ethernet frames reached the test port across two trials. The independent VLAN controls matched. No encrypted traffic was established.

### Source 1904

**local-mismatch** · [cEOSarm-lab 4.35.8M VRRP pair trial 1](../../fixtures/captures/eos/vrrp-pair/trial-1.json)

Both group 42 instances reported Master. The lab link rejected the 54-byte VRRPv2 frames. No election or traffic credit.

### Source 1905

**local-control-plane** · [cEOSarm-lab 4.35.8M VRRP pair trial 2](../../fixtures/captures/eos/vrrp-pair/trial-2.json)

Two isolated switches exchanged VRRPv2 advertisements. The priority 110 peer took over on administrative withdrawal and yielded when the priority 120 peer returned.

### Source 1906

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VRRP pair trial 2](../../fixtures/captures/eos/vrrp-pair/trial-2.json)

Two independent clients used their own router or the virtual address. Only the elected router forwarded via the virtual address. Both physical paths passed throughout.

### Source 1907

**local-readback** · [cEOSarm-lab 4.35.8M VRRP pair trial 3](../../fixtures/captures/eos/vrrp-pair/trial-3.json)

Both Ethernet port blocks and ip routing were present through all five phases on both switches. Group shutdown and restoration matched each change.

### Source 1908

**local-control-plane** · [cEOSarm-lab 4.35.8M VRRP pair trial 3](../../fixtures/captures/eos/vrrp-pair/trial-3.json)

Five stable role combinations before and after the probes. Master advertisements crossed the isolated Ethernet link. Neither disabled group advertised.

### Source 1909

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VRRP pair trial 3](../../fixtures/captures/eos/vrrp-pair/trial-3.json)

A shared client learned the virtual MAC once. With that entry pinned, two replies came via the elected gateway in each active phase and zero while both groups were disabled. No convergence timing or hardware test.

### Source 1910

**local-readback** · [cEOSarm-lab 4.35.8M separate link notifications](../../fixtures/captures/eos/interface-events/trial-1.json)

Ethernet1 returned both link suppression commands. Ethernet2 returned the requested SNMP setting and Ethernet3 the requested logging setting. The filtered read checked selected commands only. No receiver or event delivery was measured.

### Source 1915

**local-operation** · [cEOSarm-lab 4.35.8M Ethernet alert delivery](../../fixtures/captures/eos/interface-events/delivery-1.json)

Four Ethernet ports went down and up before, during and after separate overrides. Loopback receivers observed 20 link traps and 20 line protocol messages. The unchanged port kept both. Five seconds per transition, no remote collector or physical link.

### Source 1916

**local-readback** · [cEOSarm 4.35.8M isolated peer preference trial 3](../../fixtures/captures/eos/policy-preference/preference.cfg)

The peer AS and distinct import and export maps matched the intended policy. Only the inbound statement set local preference 150. The earlier incomplete fragment still lacks a peer AS.

### Source 1917

**local-control-plane** · [cEOSarm 4.35.8M isolated peer preference trial 3](../../fixtures/captures/eos/policy-preference/exchange.json)

The allowed inbound /25 had local preference 150 in two samples. Its sibling was absent. The peer received only the allowed export. Withdrawal removed the peer path and retained both local routes. One eBGP peer, no competing path or forwarding test.

### Source 1936

**local-incomplete** · [cEOSarm-lab 4.35.8M competing BGP paths trial 1](../../fixtures/captures/eos/policy-competing/trial-1/provenance.json)

The translated policy matched. The text reader rejected a standalone selection marker before traffic testing. A separate query on this switch returned the installed backup BGP path with preference 120.

### Source 1937

**local-readback** · [cEOSarm-lab 4.35.8M competing BGP paths trial 2](../../fixtures/captures/eos/policy-competing/trial-2/observed.cfg)

IOS XE through OpenConfig to EOS preserved the router ID, both neighbor AS numbers, two inbound local preferences and both outbound filters.

### Source 1938

**local-control-plane** · [cEOSarm-lab 4.35.8M competing BGP paths trial 2](../../fixtures/captures/eos/policy-competing/trial-2/exchange.json)

Five BGP and routing table checks before and after traffic. The primary at preference 200 beat the shorter path at 120. Withdrawal and restoration changed the selected route. Neither neighbor received a transit prefix.

### Source 1939

**local-software-forwarding** · [cEOSarm-lab 4.35.8M competing BGP paths trial 2](../../fixtures/captures/eos/policy-competing/trial-2/exchange.json)

Twelve UDP probes crossed the expected provider links. Fifteen probes to the blocked prefix never reached either peer. Three further probes to the permitted prefix saw no delivery after both peers withdrew.

### Source 1940

**local-readback** · [cEOSarm-lab 4.35.8M VXLAN tenants trial 1](../../fixtures/captures/eos/vxlan-tenants/trial-1/observed.cfg)

Two VLANs, access ports, loopback, tunnel source, UDP port and one remote endpoint per VLAN matched before and after traffic.

### Source 1941

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VXLAN tenants trial 1](../../fixtures/captures/eos/vxlan-tenants/trial-1/exchange.json)

Six broadcasts, six inbound frames and six returns reached only their expected links. Six frames for an unmapped VNI produced no deliveries.

### Source 1942

**local-readback** · [cEOSarm-lab 4.35.8M VXLAN tenants trial 2](../../fixtures/captures/eos/vxlan-tenants/trial-2/observed.cfg)

The translated Nexus VLANs, tunnel source and two peers per VLAN matched before and after traffic alongside the lab Ethernet ports. EOS suppressed the default no shutdown.

### Source 1943

**local-software-forwarding** · [cEOSarm-lab 4.35.8M VXLAN tenants trial 2](../../fixtures/captures/eos/vxlan-tenants/trial-2/exchange.json)

With repeated host MAC addresses on both networks, six broadcasts produced twelve copies. Six inbound frames and six replies reached only the intended endpoints. No unmatched VNI delivery or reply to the extra flood peer appeared.

### Source 1950

**local-readback** · [cEOSarm-lab 4.35.8M static NAT trial 1](../../fixtures/captures/eos/nat-static/trial-1/readback.json)

The virtual switch accepted and returned four separate Ethernet rules for source and destination addresses, TCP destination forwarding and UDP source port translation. This trial did not send traffic.

### Source 1951

**local-mismatch** · [cEOSarm-lab 4.35.8M static NAT traffic trial 1](../../fixtures/captures/eos/nat-static/traffic-1/observations.json)

Both interface rules were present. The peer saw none of 12 marked UDP probes with the rules active, including controls. All 12 arrived before configuration and after removal.

### Source 1952

**local-mismatch** · [cEOSarm-lab 4.35.8M static NAT traffic trial 2](../../fixtures/captures/eos/nat-static/traffic-2/observations.json)

A fresh guest repeated the failure with both rules, the source rule alone and the destination rule alone. All 48 probes without the rules arrived. No translated packet was observed.

### Source 1953

**local-readback** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 1](../../fixtures/captures/eos/evpn-tenants/trial-1/observed.cfg)

The switch returned 38 selected settings before and after traffic across two VLANs. Import and export values differ.

### Source 1954

**local-control-plane** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 1](../../fixtures/captures/eos/evpn-tenants/trial-1/exchange.json)

One iBGP peer negotiated the EVPN family. Both VLANs advertised the same client MAC with their own RD, VNI and export target.

### Source 1955

**local-software-forwarding** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 1](../../fixtures/captures/eos/evpn-tenants/trial-1/exchange.json)

Fifteen VXLAN frames arrived in six rounds. A withdrawal affected only its VLAN. Relearning through a new endpoint kept the VNI.

### Source 1956

**local-readback** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 2](../../fixtures/captures/eos/evpn-tenants/trial-2/observed.cfg)

The switch returned 40 selected settings before and after traffic across two VLANs. One VLAN has an extra import and the other has an extra export.

### Source 1957

**local-control-plane** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 2](../../fixtures/captures/eos/evpn-tenants/trial-2/exchange.json)

One iBGP peer negotiated the EVPN family. Both VLANs advertised the same client MAC with their own RD, VNI and export target set.

### Source 1958

**local-software-forwarding** · [cEOSarm-lab 4.35.8M dynamic EVPN trial 2](../../fixtures/captures/eos/evpn-tenants/trial-2/exchange.json)

Eighteen deliveries matched. Only the additional import produced a tunnel path. Export-only routes produced no marked deliveries.

### Source 1973

**local-rejection** · [cEOSarm-lab 4.35.8M routing command check](../../fixtures/captures/eos/applicability/observations.json)

The switch rejected the HSRP standby address, standby version 2, numeric router eigrp and route-policy entry commands. Dependent commands were skipped. Other syntax and releases remain open.

### Source 1974

**local-syntax** · [cEOSarm-lab 4.35.8M routing command check](../../fixtures/captures/eos/applicability/observations.json)

The same CLI session accepted a VRRP virtual IPv4 address, OSPF process and router ID, and route-map with local preference. No neighbors or traffic were tested.
