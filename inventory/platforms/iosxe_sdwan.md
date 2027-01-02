# Controller-managed IOS XE cEdge

[All platforms](../README.md) · [Release notes and references](../../docs/platforms/iosxe_sdwan.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)

Lab target — [Catalyst 8000V SD-WAN](https://software.cisco.com/download/home/286327102/type) plus managed lab.

Of 212 feature families, **150** have primary examples, **122** have strict offline cases and **0** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.

| Plan | Families | Evidence needed or available |
|---|---:|---|
| P | 2 | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| C | 139 | Controller-managed. Use an onboarded virtual cEdge and compatible Manager and control components. A standalone CLI cannot prove policy delivery. |
| H | 14 | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| ? | 41 | Unresolved applicability or lab path. Do not assume support. |
| - | 16 | Outside this profile's intended role. No equivalent is asserted. |

The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.

The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.

Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.

## System

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Hostname | C | [documented 130](#source-130) | [Path](../schema/search.md#match-iosxe_sdwan-hostname) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3160) | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | C | [documented 149](#source-149) | [Path](../schema/search.md#match-iosxe_sdwan-domain-and-resolver) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3199) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L136) | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | C | [documented 168](#source-168) | [Path](../schema/search.md#match-iosxe_sdwan-banners) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3256) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L325) | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | C | [documented 129](#source-129) | [Path](../schema/search.md#match-iosxe_sdwan-clock) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L332) | Time zone, DST recurrence, UTC offset and local logging |
| NTP | C | [documented 169](#source-169) | [Path](../schema/search.md#match-iosxe_sdwan-ntp) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3423) | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | C | [documented 820](#source-820) | [Path](../schema/search.md#match-iosxe_sdwan-ptp-and-synce) | [Plan 6](../../fixtures/hardware/iosxe_sdwan.json#L930) | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L654) | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | C | [documented 166](#source-166) | [Path](../schema/search.md#match-iosxe_sdwan-console-and-vty) | [Plan 8](../../fixtures/hardware/iosxe_sdwan.json#L336) | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | C | [documented 131](#source-131) | [Path](../schema/search.md#match-iosxe_sdwan-local-users-and-rbac) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L871) | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | C | [documented 103](#source-103) | [Path](../schema/search.md#match-iosxe_sdwan-aaa-method-lists) | [Strict 15](../../fixtures/research/iosxe_sdwan.json#L465) | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | C | [documented 183](#source-183) | [Path](../schema/search.md#match-iosxe_sdwan-radius) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L472) | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | C | [documented 104](#source-104) | [Path](../schema/search.md#match-iosxe_sdwan-tacacs) | [Strict 6](../../fixtures/research/iosxe_sdwan.json#L479) | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | C | — | [Path](../schema/search.md#match-iosxe_sdwan-ssh) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L3371) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L339) | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | C | [documented 125](#source-125) | [Path](../schema/search.md#match-iosxe_sdwan-tls-and-trust) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L500) · [Plan 6](../../fixtures/hardware/iosxe_sdwan.json#L1056) | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | C | [documented 193](#source-193) | [Path](../schema/search.md#match-iosxe_sdwan-file-services) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L591) | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | [documented 136](#source-136) · [caveat 780](#source-780) | [Path](../schema/search.md#match-iosxe_sdwan-redundancy) | [Plan 12](../../fixtures/hardware/iosxe_sdwan.json#L84) | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | C | [documented 558](#source-558) · [documented 1438](#source-1438) | [Path](../schema/search.md#match-iosxe_sdwan-boot-and-upgrade) | [Strict 6](../../fixtures/research/iosxe_sdwan.json#L1928) | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | C | [documented 132](#source-132) · [documented 1440](#source-1440) | [Path](../schema/search.md#match-iosxe_sdwan-configuration-transactions) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L417) | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | C | [documented 128](#source-128) | — | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L399) | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | C | [documented 559](#source-559) · [caveat 584](#source-584) · [documented 743](#source-743) · [documented 1439](#source-1439) | — | [Strict 6](../../fixtures/research/iosxe_sdwan.json#L2040) | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | C | [documented 196](#source-196) | [Path](../schema/search.md#match-iosxe_sdwan-licensing) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L4634) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L766) · [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L408) | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| NETCONF | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L724) | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | P | [caveat 490](#source-490) · [caveat 557](#source-557) · [documented 651](#source-651) · [caveat 1105](#source-1105) | [Path](../schema/search.md#match-iosxe_sdwan-restconf) | — | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | ? | [caveat 635](#source-635) | — | — | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | C | [documented 295](#source-295) | — | — | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | C | [documented 503](#source-503) | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L969) | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Syslog | C | [documented 167](#source-167) | [Path](../schema/search.md#match-iosxe_sdwan-syslog) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3384) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L73) | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | C | [documented 197](#source-197) | [Path](../schema/search.md#match-iosxe_sdwan-snmp) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3230) · [Strict 10](../../fixtures/research/iosxe_sdwan.json#L346) | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | C | — | [Path](../schema/search.md#match-iosxe_sdwan-netflow-and-ipfix) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L696) | Records, exporters, caches, sampling, templates and direction |
| sFlow | ? | [caveat 1034](#source-1034) | — | — | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | H | [caveat 541](#source-541) · [caveat 589](#source-589) | [Path](../schema/search.md#match-iosxe_sdwan-span-and-erspan) | — | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | C | — | — | [Inspect 14](../../fixtures/research/iosxe_sdwan.json#L1151) | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | C | [documented 175](#source-175) | [Path](../schema/search.md#match-iosxe_sdwan-active-probes) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L570) | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | [documented 134](#source-134) | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L514) | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | — | [Path](../schema/search.md#match-iosxe_sdwan-environmental-alarms) | — | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Ethernet identity | C | [documented 138](#source-138) | [Path](../schema/search.md#match-iosxe_sdwan-ethernet-identity) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3510) | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | C | — | [Path](../schema/search.md#match-iosxe_sdwan-administrative-state) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3567) | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | C | [documented 140](#source-140) | [Path](../schema/search.md#match-iosxe_sdwan-frame-size) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3453) | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | [documented 139](#source-139) · [documented 763](#source-763) · [documented 1635](#source-1635) | [Path](../schema/search.md#match-iosxe_sdwan-port-speed-and-duplex) | [Plan 11](../../fixtures/hardware/iosxe_sdwan.json#L48) | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | — | [Path](../schema/search.md#match-iosxe_sdwan-optics-and-phy) | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L1533) | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | [documented 1629](#source-1629) · [caveat 1630](#source-1630) | [Path](../schema/search.md#match-iosxe_sdwan-ethernet-pause) | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L1560) | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | — | — | — | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | — | — | — | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | [documented 144](#source-144) | [Path](../schema/search.md#match-iosxe_sdwan-breakout-and-lanes) | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L93) | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | [documented 610](#source-610) · [caveat 611](#source-611) | [Path](../schema/search.md#match-iosxe_sdwan-poe) | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L624) | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | [documented 650](#source-650) · [documented 743](#source-743) | [Path](../schema/search.md#match-iosxe_sdwan-chassis-and-stacking) | — | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | C | [documented 1702](#source-1702) | [Path](../schema/search.md#match-iosxe_sdwan-link-detection) | [Strict 9](../../fixtures/research/iosxe_sdwan.json#L2208) | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | C | — | [Path](../schema/search.md#match-iosxe_sdwan-loopback) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L640) | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | C | [documented 437](#source-437) | [Path](../schema/search.md#match-iosxe_sdwan-ethernet-wan) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L962) | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L647) | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | C | [caveat 92](#source-92) | [Path](../schema/search.md#match-iosxe_sdwan-802-1q-subinterfaces) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2918) | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | C | [documented 122](#source-122) | [Path](../schema/search.md#match-iosxe_sdwan-qinq-and-evc) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L486) | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | C | [documented 137](#source-137) | [Path](../schema/search.md#match-iosxe_sdwan-port-aggregation) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L521) | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | C | [documented 141](#source-141) | [Path](../schema/search.md#match-iosxe_sdwan-lacp) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L372) | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| VLAN database | C | — | [Path](../schema/search.md#match-iosxe_sdwan-vlan-database) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L390) | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | C | [documented 142](#source-142) | [Path](../schema/search.md#match-iosxe_sdwan-access-vlan) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L381) | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | C | — | [Path](../schema/search.md#match-iosxe_sdwan-trunk-vlans) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L633) | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | C | [documented 143](#source-143) | [Path](../schema/search.md#match-iosxe_sdwan-svi-and-irb) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L157) | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | ? | [caveat 935](#source-935) · [caveat 936](#source-936) | [Path](../schema/search.md#match-iosxe_sdwan-vtp-and-dtp) | — | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | H | [caveat 935](#source-935) · [caveat 936](#source-936) · [documented 1647](#source-1647) | [Path](../schema/search.md#match-iosxe_sdwan-private-vlan) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L2194) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L1614) | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | C | [documented 133](#source-133) | [Path](../schema/search.md#match-iosxe_sdwan-bridging-and-fdb) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L426) | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | C | [documented 164](#source-164) | [Path](../schema/search.md#match-iosxe_sdwan-stp) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L354) | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | C | [documented 165](#source-165) | [Path](../schema/search.md#match-iosxe_sdwan-stp-edge-protection) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L2369) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L363) | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | - | — | — | — | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | ? | [caveat 897](#source-897) · [caveat 936](#source-936) · [caveat 1113](#source-1113) | [Path](../schema/search.md#match-iosxe_sdwan-storm-control) | — | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | C | [documented 157](#source-157) | [Path](../schema/search.md#match-iosxe_sdwan-cdp) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L710) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L435) | Version, timers, holdtime, global and per-interface overrides |
| LLDP | C | — | [Path](../schema/search.md#match-iosxe_sdwan-lldp) | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L3282) · [Strict 6](../../fixtures/research/iosxe_sdwan.json#L353) | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | ? | — | — | — | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | - | — | — | — | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | — | — | — | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | - | — | — | — | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | C | [documented 192](#source-192) · [documented 1647](#source-1647) | [Path](../schema/search.md#match-iosxe_sdwan-port-security) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L584) | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | C | [documented 191](#source-191) | [Path](../schema/search.md#match-iosxe_sdwan-802-1x-and-mab) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4316) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L577) | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | ? | [caveat 1297](#source-1297) | [Path](../schema/search.md#match-iosxe_sdwan-dhcp-snooping) | — | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-arp-inspection-and-ip-source-guard) | — | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | ? | — | — | — | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | — | — | — | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Global IPv4 routing | ? | [caveat 860](#source-860) | [Path](../schema/search.md#match-iosxe_sdwan-global-ipv4-routing) | — | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | C | [documented 185](#source-185) · [documented 859](#source-859) | [Path](../schema/search.md#match-iosxe_sdwan-global-ipv6-unicast-routing) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L6910) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L1200) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L480) | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | C | [documented 147](#source-147) | [Path](../schema/search.md#match-iosxe_sdwan-ipv4-addressing) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3605) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L1536) | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | C | — | [Path](../schema/search.md#match-iosxe_sdwan-ipv6-addressing) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3668) | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | C | [documented 154](#source-154) | [Path](../schema/search.md#match-iosxe_sdwan-neighbor-discovery) | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L1291) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L462) | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | — | — | — | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | C | [documented 205](#source-205) | [Path](../schema/search.md#match-iosxe_sdwan-vrf-and-route-leaking) | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L3710) | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | C | [documented 152](#source-152) | [Path](../schema/search.md#match-iosxe_sdwan-dhcp-server) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4237) · [Strict 4](../../fixtures/research/iosxe_sdwan.json#L528) | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | C | [documented 150](#source-150) | [Path](../schema/search.md#match-iosxe_sdwan-dhcp-relay) | [Vector 6](../../fixtures/typed/iosxe_sdwan.json#L4203) · [Strict 7](../../fixtures/research/iosxe_sdwan.json#L1767) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L115) | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | C | [documented 151](#source-151) | [Path](../schema/search.md#match-iosxe_sdwan-dhcpv6) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L6324) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L899) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L471) | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | C | [documented 153](#source-153) | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L1207) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L444) | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | C | [caveat 98](#source-98) · [documented 102](#source-102) | [Path](../schema/search.md#match-iosxe_sdwan-fhrp-hsrp) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L2984) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L381) | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | C | [documented 99](#source-99) · [documented 148](#source-148) · [documented 1702](#source-1702) | [Path](../schema/search.md#match-iosxe_sdwan-fhrp-vrrp) | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L3104) · [Strict 7](../../fixtures/research/iosxe_sdwan.json#L367) | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | ? | [caveat 98](#source-98) · [caveat 897](#source-897) | [Path](../schema/search.md#match-iosxe_sdwan-fhrp-glbp) | — | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | ? | — | — | — | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | C | — | [Path](../schema/search.md#match-iosxe_sdwan-nat44) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L122) | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | C | [documented 652](#source-652) · [documented 657](#source-657) | [Path](../schema/search.md#match-iosxe_sdwan-nat64-and-nptv6) | [Strict 9](../../fixtures/research/iosxe_sdwan.json#L1067) | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-carrier-grade-nat) | — | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | C | [caveat 513](#source-513) | [Path](../schema/search.md#match-iosxe_sdwan-reverse-path-validation) | [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L1053) | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | C | [documented 155](#source-155) | [Path](../schema/search.md#match-iosxe_sdwan-icmp-and-path-discovery) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L4259) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L1494) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L345) | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Static routes | C | [documented 65](#source-65) · [documented 161](#source-161) | [Path](../schema/search.md#match-iosxe_sdwan-static-routes) | [Vector 9](../../fixtures/typed/iosxe_sdwan.json#L3811) · [Strict 4](../../fixtures/research/iosxe_sdwan.json#L101) | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | C | [documented 146](#source-146) | [Path](../schema/search.md#match-iosxe_sdwan-policy-based-routing) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4291) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L579) | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | C | [documented 156](#source-156) | — | [Strict 8](../../fixtures/research/iosxe_sdwan.json#L1382) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L453) | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | C | — | [Path](../schema/search.md#match-iosxe_sdwan-bfd) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L192) | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | C | [documented 184](#source-184) · [caveat 1894](#source-1894) | [Path](../schema/search.md#match-iosxe_sdwan-rip-and-ripng) | [Vector 9](../../fixtures/typed/iosxe_sdwan.json#L4332) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L451) | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | C | [documented 127](#source-127) | [Path](../schema/search.md#match-iosxe_sdwan-eigrp) | [Strict 7](../../fixtures/research/iosxe_sdwan.json#L437) | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | C | [documented 162](#source-162) | [Path](../schema/search.md#match-iosxe_sdwan-ospfv2) | [Vector 6](../../fixtures/typed/iosxe_sdwan.json#L2390) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L94) | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | C | — | [Path](../schema/search.md#match-iosxe_sdwan-ospfv3) | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L2282) · [Strict 4](../../fixtures/research/iosxe_sdwan.json#L689) | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | C | [documented 171](#source-171) | [Path](../schema/search.md#match-iosxe_sdwan-ospf-areas) | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L423) | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | C | [documented 172](#source-172) | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L430) | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | ? | [caveat 915](#source-915) | [Path](../schema/search.md#match-iosxe_sdwan-is-is) | — | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-igp-fast-reroute) | — | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | C | [documented 120](#source-120) | [Path](../schema/search.md#match-iosxe_sdwan-redistribution) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L6072) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L171) | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | C | [documented 186](#source-186) | [Path](../schema/search.md#match-iosxe_sdwan-prefix-sets) | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L2751) · [Strict 6](../../fixtures/research/iosxe_sdwan.json#L52) | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | C | [documented 158](#source-158) | [Path](../schema/search.md#match-iosxe_sdwan-community-sets) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L535) | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | ? | [caveat 1839](#source-1839) | — | — | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | C | [documented 176](#source-176) | [Path](../schema/search.md#match-iosxe_sdwan-as-path-lists) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L556) | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | C | [documented 187](#source-187) · [documented 991](#source-991) | [Path](../schema/search.md#match-iosxe_sdwan-route-maps) | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L2595) · [Strict 6](../../fixtures/research/iosxe_sdwan.json#L241) | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | — | — | — | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Instance and AS | C | [documented 113](#source-113) | [Path](../schema/search.md#match-iosxe_sdwan-instance-and-as) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L498) | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | C | [documented 112](#source-112) | [Path](../schema/search.md#match-iosxe_sdwan-neighbors) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L3958) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L45) | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | C | [documented 862](#source-862) | [Path](../schema/search.md#match-iosxe_sdwan-templates) | [Vector 6](../../fixtures/typed/iosxe_sdwan.json#L6717) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L864) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L731) | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | C | [documented 111](#source-111) | [Path](../schema/search.md#match-iosxe_sdwan-address-families) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L402) | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | C | [documented 114](#source-114) | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L4056) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L525) | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | C | [documented 115](#source-115) | [Path](../schema/search.md#match-iosxe_sdwan-timers-and-restart) | [Vector 8](../../fixtures/typed/iosxe_sdwan.json#L4030) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L1508) · [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L507) | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | C | [documented 117](#source-117) | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L59) | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | C | [documented 116](#source-116) · [documented 862](#source-862) | [Path](../schema/search.md#match-iosxe_sdwan-prefix-limits) | [Strict 10](../../fixtures/research/iosxe_sdwan.json#L822) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L543) | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | C | [documented 119](#source-119) | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L4137) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L164) | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | C | [documented 118](#source-118) | [Path](../schema/search.md#match-iosxe_sdwan-path-selection) | [Strict 3](../../fixtures/research/iosxe_sdwan.json#L878) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L534) | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | ? | [caveat 514](#source-514) · [caveat 1771](#source-1771) | [Path](../schema/search.md#match-iosxe_sdwan-route-reflection) | — | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-rpki) | — | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | ? | — | — | — | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-flowspec) | — | Match components, address families, validation, actions and TCAM distribution |
| Link state | ? | — | — | — | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| IGMP and MLD | C | [documented 160](#source-160) | [Path](../schema/search.md#match-iosxe_sdwan-igmp-and-mld) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4616) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L549) | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | ? | [caveat 515](#source-515) · [caveat 560](#source-560) · [caveat 897](#source-897) · [caveat 1657](#source-1657) | [Path](../schema/search.md#match-iosxe_sdwan-snooping) | — | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | C | [documented 159](#source-159) | [Path](../schema/search.md#match-iosxe_sdwan-pim) | [Strict 8](../../fixtures/research/iosxe_sdwan.json#L1235) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L489) | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | C | [documented 653](#source-653) | [Path](../schema/search.md#match-iosxe_sdwan-msdp-and-anycast-rp) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L1081) | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | C | [documented 654](#source-654) | [Path](../schema/search.md#match-iosxe_sdwan-vpn-multicast) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L1088) | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| MPLS forwarding | C | [documented 655](#source-655) | [Path](../schema/search.md#match-iosxe_sdwan-mpls-forwarding) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L1095) | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | ? | [caveat 916](#source-916) | [Path](../schema/search.md#match-iosxe_sdwan-ldp) | — | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | ? | [caveat 916](#source-916) | [Path](../schema/search.md#match-iosxe_sdwan-rsvp-te) | — | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | C | [documented 163](#source-163) · [documented 616](#source-616) | [Path](../schema/search.md#match-iosxe_sdwan-l2vpn) | [Plan 7](../../fixtures/hardware/iosxe_sdwan.json#L255) | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | ? | [caveat 916](#source-916) | — | — | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | C | [documented 656](#source-656) | [Path](../schema/search.md#match-iosxe_sdwan-l3vpn) | [Strict 3](../../fixtures/research/iosxe_sdwan.json#L1102) | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | ? | [caveat 916](#source-916) | [Path](../schema/search.md#match-iosxe_sdwan-sr-mpls) | — | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | ? | — | — | — | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-sr-policy-and-pcep) | — | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | [documented 121](#source-121) · [documented 617](#source-617) | [Path](../schema/search.md#match-iosxe_sdwan-ethernet-oam) | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L102) | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| GRE and IP tunnels | C | [documented 145](#source-145) | [Path](../schema/search.md#match-iosxe_sdwan-gre-and-ip-tunnels) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L682) | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-dmvpn-and-nhrp) | — | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-vxlan) | — | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-evpn) | — | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-evpn-multihoming) | — | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | — | — | — | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | C | — | [Path](../schema/search.md#match-iosxe_sdwan-lisp-and-fabric-access) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L913) | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-otv) | — | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | — | — | — | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Standard IPv4 ACLs | C | — | [Path](../schema/search.md#match-iosxe_sdwan-standard-ipv4-acls) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L269) | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | C | [documented 105](#source-105) | [Path](../schema/search.md#match-iosxe_sdwan-extended-ipv4-acls) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L3) · [Strict 3](../../fixtures/research/iosxe_sdwan.json#L283) | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | C | [documented 106](#source-106) · [caveat 1840](#source-1840) | [Path](../schema/search.md#match-iosxe_sdwan-ipv6-acls) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L200) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L304) | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | ? | — | [Path](../schema/search.md#match-iosxe_sdwan-mac-acls) | — | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | C | [documented 194](#source-194) | [Path](../schema/search.md#match-iosxe_sdwan-acl-bindings) | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L148) | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | C | [documented 182](#source-182) | [Path](../schema/search.md#match-iosxe_sdwan-control-plane-policing) | [Plan 6](../../fixtures/hardware/iosxe_sdwan.json#L597) | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | C | [documented 207](#source-207) | [Path](../schema/search.md#match-iosxe_sdwan-firewall) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L626) | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | C | [documented 203](#source-203) | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L4958) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L619) | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | C | [caveat 53](#source-53) · [caveat 779](#source-779) | [Path](../schema/search.md#match-iosxe_sdwan-macsec-policy) | [Strict 3](../../fixtures/research/iosxe_sdwan.json#L2383) · [Plan 7](../../fixtures/hardware/iosxe_sdwan.json#L57) | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | [caveat 53](#source-53) · [caveat 779](#source-779) | — | [Plan 5](../../fixtures/hardware/iosxe_sdwan.json#L66) | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | C | [documented 126](#source-126) | [Path](../schema/search.md#match-iosxe_sdwan-ipsec-and-ike) | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L507) | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L745) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L738) | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | — | — | — | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | — | — | — | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | C | [documented 123](#source-123) | [Path](../schema/search.md#match-iosxe_sdwan-trustsec) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L493) · [Plan 5](../../fixtures/hardware/iosxe_sdwan.json#L1128) | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| BNG and service policies | ? | — | — | — | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Classification | C | [documented 124](#source-124) | [Path](../schema/search.md#match-iosxe_sdwan-classification) | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L129) | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | C | [documented 178](#source-178) | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L570) | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | C | [documented 180](#source-180) | [Path](../schema/search.md#match-iosxe_sdwan-policing) | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4907) · [Plan 5](../../fixtures/hardware/iosxe_sdwan.json#L327) | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | C | [documented 179](#source-179) | [Path](../schema/search.md#match-iosxe_sdwan-shaping-and-scheduling) | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L588) | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | [documented 181](#source-181) | [Path](../schema/search.md#match-iosxe_sdwan-buffers-and-wred) | [Strict 3](../../fixtures/research/iosxe_sdwan.json#L1179) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L111) | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | ? | — | — | — | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | ? | — | — | — | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Mode and onboarding | C | — | [Path](../schema/search.md#match-iosxe_sdwan-mode-and-onboarding) | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L1311) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L3) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L3) | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | C | [documented 199](#source-199) · [documented 1440](#source-1440) · [documented 1441](#source-1441) | — | [Vector 8](../../fixtures/typed/iosxe_sdwan.json#L820) · [Strict 10](../../fixtures/research/iosxe_sdwan.json#L1970) · [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L138) | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | C | [documented 190](#source-190) · [documented 1440](#source-1440) · [documented 1441](#source-1441) | — | [Vector 29](../../fixtures/typed/iosxe_sdwan.json#L1337) · [Strict 24](../../fixtures/research/iosxe_sdwan.json#L10) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L192) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L12) | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | C | — | — | [Strict 1](../../fixtures/research/iosxe_sdwan.json#L661) | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | C | [documented 206](#source-206) | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L24) | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | C | [documented 170](#source-170) | [Path](../schema/search.md#match-iosxe_sdwan-omp) | [Vector 18](../../fixtures/typed/iosxe_sdwan.json#L1158) · [Strict 7](../../fixtures/research/iosxe_sdwan.json#L38) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L773) | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | C | [documented 188](#source-188) | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L1959) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L21) | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | C | [documented 109](#source-109) · [documented 1043](#source-1043) | — | [Vector 5](../../fixtures/typed/iosxe_sdwan.json#L664) · [Strict 1](../../fixtures/research/iosxe_sdwan.json#L1319) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L183) | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | C | [documented 110](#source-110) · [documented 1043](#source-1043) · [caveat 1044](#source-1044) · [documented 1560](#source-1560) · [documented 1561](#source-1561) | — | [Vector 16](../../fixtures/typed/iosxe_sdwan.json#L397) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L30) | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | C | — | — | [Vector 4](../../fixtures/typed/iosxe_sdwan.json#L2507) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L39) | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | C | [documented 173](#source-173) · [documented 1560](#source-1560) · [documented 1561](#source-1561) | — | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L561) | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | C | [documented 174](#source-174) · [documented 1465](#source-1465) · [documented 1466](#source-1466) · [documented 1467](#source-1467) · [documented 1560](#source-1560) · [documented 1561](#source-1561) | — | [Vector 32](../../fixtures/typed/iosxe_sdwan.json#L4928) · [Plan 5](../../fixtures/hardware/iosxe_sdwan.json#L552) | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | C | — | — | [Strict 4](../../fixtures/research/iosxe_sdwan.json#L80) | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | C | [documented 295](#source-295) | — | [Strict 2](../../fixtures/research/iosxe_sdwan.json#L668) | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | C | [documented 177](#source-177) | — | [Vector 7](../../fixtures/typed/iosxe_sdwan.json#L4672) · [Strict 11](../../fixtures/research/iosxe_sdwan.json#L1851) · [Inspect 1](../../fixtures/research/iosxe_sdwan.json#L563) | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | C | — | — | [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L165) | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |
| Application optimization | C | [documented 107](#source-107) · [documented 1606](#source-1606) · [documented 1607](#source-1607) · [caveat 1608](#source-1608) · [documented 1848](#source-1848) | — | [Vector 11](../../fixtures/typed/iosxe_sdwan.json#L4815) · [Strict 8](../../fixtures/research/iosxe_sdwan.json#L2152) · [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L237) | Standalone AppNav-XE WAAS policies, managed WAAS interception, AppQoE service nodes, TCP optimization, data redundancy elimination and clustering |
| Endpoint tracking | C | [documented 202](#source-202) | — | [Vector 8](../../fixtures/typed/iosxe_sdwan.json#L1244) · [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L201) | Named endpoint-tracker IP, DNS or API target, SLA parameters, Boolean lists and state changes. Autonomous object tracking is under Active probes |
| Underlay transport limits | C | [documented 189](#source-189) | — | [Vector 17](../../fixtures/typed/iosxe_sdwan.json#L712) · [Plan 2](../../fixtures/hardware/iosxe_sdwan.json#L156) | Per-tunnel controller limits, port hopping, low-bandwidth and last resort circuit behavior |
| Device identity and location | C | [documented 200](#source-200) | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L1080) · [Strict 5](../../fixtures/research/iosxe_sdwan.json#L1592) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L129) | Organization, site, system IP, overlay identity, geography and controller group assignment |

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
| Device resource behavior | H | [documented 135](#source-135) | — | [Plan 3](../../fixtures/hardware/iosxe_sdwan.json#L120) | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | C | [documented 201](#source-201) · [documented 1438](#source-1438) | — | [Strict 3](../../fixtures/research/iosxe_sdwan.json#L598) | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |
|---|---|---|---|---|---|
| Voice and SIP | C | [documented 204](#source-204) | — | [Vector 3](../../fixtures/typed/iosxe_sdwan.json#L2219) · [Strict 2](../../fixtures/research/iosxe_sdwan.json#L752) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L318) | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | C | [documented 108](#source-108) | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4660) · [Plan 1](../../fixtures/hardware/iosxe_sdwan.json#L246) | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | C | [documented 198](#source-198) | — | [Vector 2](../../fixtures/typed/iosxe_sdwan.json#L4843) · [Plan 9](../../fixtures/hardware/iosxe_sdwan.json#L228) | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | C | [documented 195](#source-195) | — | [Vector 1](../../fixtures/typed/iosxe_sdwan.json#L4872) · [Plan 19](../../fixtures/hardware/iosxe_sdwan.json#L219) | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |

## Image and platform evidence

### Source 53

**caveat** · [Manager template and edge port](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-macsec.html)

Selected MKA commands qualified for templates from 17.12.1a. No assertion of virtual forwarding. Verify port capability and both endpoints in physical isolation.

### Source 65

**documented** · [IOS XE Catalyst SD-WAN command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

Qualified IPv4 routes can specify Null0. Check Manager validation, supported releases and actual deployment separately.

### Source 92

**caveat** · [Catalyst SD-WAN cEdge](https://www.cisco.com/c/en/us/support/docs/routers/xe-sd-wan-routers/218137-configure-basic-parameters-to-form-contr.html)

Allow for tag overhead and verify parent and subinterface MTU, model support and Manager preview on the intended release.

### Source 98

**caveat** · [Catalyst SD-WAN controller-mode cEdge](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrrp.html)

The VRRP chapter claims exclusivity. The HSRP chapter documents later standby commands. Do not infer GLBP eligibility or exclusion across releases.

### Source 99

**documented** · [Catalyst SD-WAN managed VRRP](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Use qualified interface address-family configuration, including timers in milliseconds. Confirm template attachment and peer failover independently.

### Source 102

**documented** · [cEdge Manager CLI 17.7.1a](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-hsrp-commands.html)

Cisco lists standby commands from 17.7.1a. Check template qualification on the exact version, hardware and service VPN. No local controller test.

### Source 103

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html#GUID-3DB1CC8A-4A98-400B-A906-C42F265C7EA2__GUID-340B6529-63E6-40C3-85BD-5FBAC6F6087E)

Command reference for aaa authentication login. Check release history, device role and Manager preview for this form.

### Source 104

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html#GUID-367E159F-3BD9-4BAD-9513-E4023C68E8B5__GUID-3657D628-1483-41C4-9E28-69CC44CD7CB7)

Command reference for aaa group server tacacs+. Check release history, device role and Manager preview for this form.

### Source 105

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html#GUID-BD76E065-8EAC-4B32-AF25-04BA94DD2B11__GUID-C090F885-C012-450B-873B-0AC79FAE4399)

Command reference for ip access-list. Check release history, device role and Manager preview for this form.

### Source 106

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html#GUID-C4986B59-6F03-486D-8E0F-074DC30A642A__GUID-96092145-D444-4BDD-A5AD-40073E385843)

Command reference for ipv6 access-list. Check release history, device role and Manager preview for this form.

### Source 107

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html#ariaid-title21)

Command reference for sdwan appqoe dreopt enable. Check release history, device role and Manager preview for this form.

### Source 108

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html#ariaid-title7)

Command reference for app-hosting appid. Check release history, device role and Manager preview for this form.

### Source 109

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html#ariaid-title5)

Command reference for bfd color. Check release history, device role and Manager preview for this form.

### Source 110

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html#ariaid-title3)

Command reference for bfd app-route. Check release history, device role and Manager preview for this form.

### Source 111

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-247FDCB0-104A-4C4D-922F-BE55A4A32A24__GUID-180A81D4-EBFE-4C9E-B51B-679986772E60)

Command reference for address-family ipv4 (BGP). Check release history, device role and Manager preview for this form.

### Source 112

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-B7F7BB43-44D1-4AAD-921F-9D8B7B89630A__GUID-88C61850-B621-42D3-B7BB-1EF5BAE6B8F9)

Command reference for neighbor remote-as. Check release history, device role and Manager preview for this form.

### Source 113

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-A8900842-ECF3-42D3-B188-921BE0EC060B__GUID-2E1375AB-CC36-477F-993E-4067A5D1D0EC)

Command reference for router bgp. Check release history, device role and Manager preview for this form.

### Source 114

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-159A8006-F0DF-4B82-BB71-C39D2C134205__GUID-1D7C86C3-1990-4FAE-890E-55563777A917)

Command reference for neighbor password. Check release history, device role and Manager preview for this form.

### Source 115

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-E5BF2BA9-6E3D-42E7-B04C-B7AF01E90B15__GUID-A21B605E-51CE-4118-BC3F-4E1C45B56141)

Command reference for bgp graceful-restart. Check release history, device role and Manager preview for this form.

### Source 116

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-F61DDD66-91DE-4EA1-82A7-6C1F9DC86596__GUID-17C66C4E-F09E-4309-916A-CFD590D5477B)

Command reference for neighbor maximum-prefix (BGP). Check release history, device role and Manager preview for this form.

### Source 117

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-7AD0FC29-DFC4-4600-A900-5323F74EE679__GUID-48C607EC-5F66-42E7-A0FD-1877818B65A1)

Command reference for neighbor route-map. Check release history, device role and Manager preview for this form.

### Source 118

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-FF18DB0F-EBAE-4D09-8E49-0770ABB61695__GUID-035DA832-ECFA-4395-84E4-5BDDF0D3BF48)

Command reference for bgp deterministic-med. Check release history, device role and Manager preview for this form.

### Source 119

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#GUID-0EA82AB6-1D5C-4197-8781-303B966218F5__GUID-794A6DAA-9DEA-42A3-9D50-FF56205E7230)

Command reference for network (BGP and multiprotocol BGP). Check release history, device role and Manager preview for this form.

### Source 120

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html#ariaid-title36)

Command reference for redistribute omp (bgp). Check release history, device role and Manager preview for this form.

### Source 121

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html#GUID-E62EDFD7-632F-4A79-A90B-033BA7E7A5B3__GUID-C3F14530-8F75-4B8E-9884-F859264A4E2A)

Command reference for ethernet cfm global. Check release history, device role and Manager preview for this form.

### Source 122

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cfm-commands.html#GUID-55D456C5-68D3-468F-84F1-BB913E9F0122__GUID-040DB5A8-F109-4078-BF92-77255941C13C)

Command reference for ethernet evc. Check release history, device role and Manager preview for this form.

### Source 123

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-cisco-trustsec.html#GUID-C7074D33-756F-460A-92EB-33D8997D8B88__GUID-D11E61C9-7B72-4CC3-A975-55736BCA90EC)

Command reference for cts manual. Check release history, device role and Manager preview for this form.

### Source 124

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-class-map.html#GUID-0B823DE6-954D-40B6-8D18-A5AB1C2683AB__GUID-903DCE5B-5A7A-4FF2-AFAB-A6085016AFA8)

Command reference for class-map. Check release history, device role and Manager preview for this form.

### Source 125

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html#GUID-0447E1FC-0851-4A3F-A727-8CAEEFB84A62__GUID-F0D2B53E-88E1-44F5-9BFC-BBB88534F4AD)

Command reference for crypto pki trustpoint. Check release history, device role and Manager preview for this form.

### Source 126

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-crypto-commands.html#GUID-72D11419-977D-46B3-8C71-DFA5D9961D48__GUID-580D327F-9140-44A3-BFB8-5F994EF280EB)

Command reference for crypto ikev2 policy. Check release history, device role and Manager preview for this form.

### Source 127

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-eigrp-commands.html#GUID-46BAC539-3BC5-4AF7-835C-A3D88A68DF7B__GUID-55278574-9849-48E1-9826-BDC8B773780A)

Command reference for address-family ipv4 vrf autonomous-system. Check release history, device role and Manager preview for this form.

### Source 128

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-event-commands.html#ariaid-title4)

Command reference for event manager applet. Check release history, device role and Manager preview for this form.

### Source 129

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#ariaid-title2)

Command reference for clock. Check release history, device role and Manager preview for this form.

### Source 130

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#GUID-F3349988-EC16-484A-BE81-4C40110E6625__GUID-85E478EE-EAD4-481D-90E1-51E99E83B476)

Command reference for hostname. Check release history, device role and Manager preview for this form.

### Source 131

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#GUID-34B3E43E-0F79-40E8-82B6-A4B5F1AFF1AD__GUID-7FEDA368-893C-4993-A391-77A7DFC46B1A)

Command reference for username. Check release history, device role and Manager preview for this form.

### Source 132

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#ariaid-title3)

Command reference for config-transaction. Check release history, device role and Manager preview for this form.

### Source 133

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#GUID-D9CF178C-CB15-40C9-ADB8-F3054EC2B2F8__GUID-201E2DFF-B504-46C5-BEB3-E909990BC7A1)

Command reference for mac address-table static. Check release history, device role and Manager preview for this form.

### Source 134

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#ariaid-title11)

Command reference for memory free low-watermark processor. Check release history, device role and Manager preview for this form.

### Source 135

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html#ariaid-title12)

Command reference for platform qfp utilization monitor load. Check release history, device role and Manager preview for this form.

### Source 136

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-high-availability.html#ariaid-title3)

Command reference for application redundancy. Check release history, device role and Manager preview for this form.

### Source 137

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title3)

Command reference for channel-group. Check release history, device role and Manager preview for this form.

### Source 138

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-BC7B3D42-ABBE-425E-B7BE-B82A70868155__GUID-7B989142-EE10-4D67-A2FD-9995E0E3EE28)

Command reference for description (interface configuration). Check release history, device role and Manager preview for this form.

### Source 139

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title28)

Command reference for speed. Check release history, device role and Manager preview for this form.

### Source 140

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-D806B011-E8E2-4024-AB3A-4A305A9CBBB4__GUID-46C841D7-0D43-4BF5-8D07-1AA1853A9A02)

Command reference for mtu. Check release history, device role and Manager preview for this form.

### Source 141

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title16)

Command reference for lacp port-priority. Check release history, device role and Manager preview for this form.

### Source 142

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-9825CA29-71D5-4B9E-B747-7CAFF375ABE6__GUID-1CA37238-7275-44F2-9BA8-F274B27F3EF6)

Command reference for switchport access vlan. Check release history, device role and Manager preview for this form.

### Source 143

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title12)

Command reference for interface vlan. Check release history, device role and Manager preview for this form.

### Source 144

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title9)

Command reference for hw-module subslot breakout. Check release history, device role and Manager preview for this form.

### Source 145

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-6A497068-5C16-4902-A673-948EB8E17F1A__GUID-5AE0DD0F-0ED4-4A99-8FD4-392590DCEAB0)

Command reference for tunnel mode. Check release history, device role and Manager preview for this form.

### Source 146

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-0F7F0DDD-B1A0-42A9-B661-52C4392606E0__GUID-40D1EA7E-DB02-4C18-9321-16050C760B42)

Command reference for ip policy route-map. Check release history, device role and Manager preview for this form.

### Source 147

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#GUID-81BCCDD5-5964-494E-B47C-E0F625125B0E__GUID-E30C5E70-E652-4485-A200-9314A478DC14)

Command reference for ip address. Check release history, device role and Manager preview for this form.

### Source 148

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html#ariaid-title40)

Command reference for vrrp address-family. Check release history, device role and Manager preview for this form.

### Source 149

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-6A2D4E93-B995-4FA1-BA10-E7CA3C7EE977__GUID-F36005E6-EC24-4EA1-BEC3-D18FC05348D8)

Command reference for ip name-server. Check release history, device role and Manager preview for this form.

### Source 150

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-60654FF3-337B-4DF9-B1F2-DFECDCF0C33D__GUID-B15705A1-3B75-4568-B15C-3162D3A52AA5)

Command reference for ip helper-address. Check release history, device role and Manager preview for this form.

### Source 151

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-72D11419-977D-46B3-8C71-DFA5D9961D48__GUID-580D327F-9140-44A3-BFB8-5F994EF280EB)

Command reference for ipv6 dhcp relay destination. Check release history, device role and Manager preview for this form.

### Source 152

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E89D0701-3F0B-418E-BAD8-B526CA67C103__GUID-690044EC-027E-4751-9604-A2684D2D48AE)

Command reference for network (DHCP). Check release history, device role and Manager preview for this form.

### Source 153

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-251A00C8-D9EC-4E07-8365-A92E7C5215AE__GUID-A2F4017C-5108-44F7-80BE-EDC6B0CCC19E)

Command reference for ip dns server. Check release history, device role and Manager preview for this form.

### Source 154

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#ariaid-title72)

Command reference for ipv6 nd prefix. Check release history, device role and Manager preview for this form.

### Source 155

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-8369086B-6343-4BE3-8330-6754D14BCB5D__GUID-8812D25E-9069-4085-854A-72FA564A2546)

Command reference for ip icmp rate-limit unreachable. Check release history, device role and Manager preview for this form.

### Source 156

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#ariaid-title14)

Command reference for ip cef load-sharing algorithm. Check release history, device role and Manager preview for this form.

### Source 157

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E006FAC8-417E-4C3F-B732-4D47B0447750__GUID-2AC4FCC6-9952-4639-84BD-995BBAFE96BF)

Command reference for cdp run. Check release history, device role and Manager preview for this form.

### Source 158

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#ariaid-title16)

Command reference for ip community-list. Check release history, device role and Manager preview for this form.

### Source 159

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-13AFEEB5-ABA4-412E-BBDC-AFF06A9A4F79__GUID-683803AC-E2F9-49F5-93FD-FCF0C0F5F5BF)

Command reference for ip pim rp-address. Check release history, device role and Manager preview for this form.

### Source 160

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-E09089F4-4E9C-4AE3-AAF7-A4823D98D3FA__GUID-B8145A74-9697-4458-BAC1-CED2817A5A67)

Command reference for ip igmp ssm-map query dns. Check release history, device role and Manager preview for this form.

### Source 161

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html#GUID-3A354B69-7714-45FC-A25B-5EE6F27FBE11__GUID-C47B4303-8D70-4853-8F5C-0C6F31EC24E4)

Command reference for ipv6 route. Check release history, device role and Manager preview for this form.

### Source 162

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-ospf-commands.html#GUID-23595733-D4D3-437C-B357-7B9400D1E88D__GUID-30A8EC45-A741-4CB0-808D-3BAB9435CF2E)

Command reference for ip ospf area. Check release history, device role and Manager preview for this form.

### Source 163

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html#GUID-D5A80D1A-47C7-478D-BD66-D1DEDE352854__GUID-8E553461-78A9-4DDD-91DE-C9727F9B9E92)

Command reference for l2vpn sdwan instance. Check release history, device role and Manager preview for this form.

### Source 164

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html#GUID-DA8B2839-A076-4B01-BF92-734DE4946BFB__GUID-F163A053-9CCE-4EA5-A971-E04718DB15A8)

Command reference for spanning-tree mode. Check release history, device role and Manager preview for this form.

### Source 165

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html#GUID-E25161C5-E68D-4053-B5F5-AE02CF4A1C49__GUID-65B889F0-680D-416F-B2D6-358AE1886541)

Command reference for spanning-tree bpduguard. Check release history, device role and Manager preview for this form.

### Source 166

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-line-commands.html#GUID-76805E6F-9E89-4457-A9DC-5944C8FE5419__GUID-BE3C93A9-CB51-43B8-8805-7E5D62918CC2)

Command reference for exec-timeout. Check release history, device role and Manager preview for this form.

### Source 167

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-logging-commands.html#GUID-340500CB-E8C2-4B71-8499-4F24BE129833__GUID-EA06B730-6E2A-40DB-8182-47891AA37EBC)

Command reference for logging host. Check release history, device role and Manager preview for this form.

### Source 168

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-logging-commands.html#GUID-FF0B6890-85B8-4B6A-90DD-1B7140C5D22F__GUID-E873F084-20CB-47E3-8FF6-3840EFCECB3E)

Command reference for banner login. Check release history, device role and Manager preview for this form.

### Source 169

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ntp-commands.html#GUID-255145EB-D656-43F0-B361-D9CBCC794112__GUID-91333A64-9F2A-4B3C-BE87-1E02A0144614)

Command reference for ntp server. Check release history, device role and Manager preview for this form.

### Source 170

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-omp-commands.html#GUID-D9E9A3D1-CD18-4E03-9D06-6462E2429D14__GUID-F9F2D2A5-125D-44D8-A8B0-46DA5E7187A9)

Command reference for omp. Check release history, device role and Manager preview for this form.

### Source 171

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html#GUID-B0DED865-17B5-44A1-A3F3-DFABC8762349__GUID-E9408DB7-2C16-4D40-BEA7-C41AB2974A64)

Command reference for area range. Check release history, device role and Manager preview for this form.

### Source 172

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html#GUID-6852EA2E-E840-43B2-A6D3-47A962CE9F13__GUID-BBDD4066-47B1-4FAD-AF56-6B9CEB6CE5A5)

Command reference for timers throttle spf. Check release history, device role and Manager preview for this form.

### Source 173

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#ariaid-title3)

Command reference for action (centralized policy). Check release history, device role and Manager preview for this form.

### Source 174

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#ariaid-title4)

Command reference for action (localized policy). Check release history, device role and Manager preview for this form.

### Source 175

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#GUID-53D709C9-1CD3-4851-9739-5A937E77C7CC__GUID-201763CC-1903-4A08-8988-F4BC5E1B5DB2)

Command reference for ip sla. Check release history, device role and Manager preview for this form.

### Source 176

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#GUID-7E43CD5E-0DF7-4CA8-99A4-A7C8D5B1261E__GUID-AAFC79B2-8D65-4D2C-BC6E-1307CD1635FE)

Command reference for match as-path. Check release history, device role and Manager preview for this form.

### Source 177

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html#ariaid-title58)

Command reference for sig. Check release history, device role and Manager preview for this form.

### Source 178

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=683)

Command reference for set cos. Check release history, device role and Manager preview for this form.

### Source 179

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html#GUID-4B6BC3C0-77AB-478A-BEDC-948A0581A453__GUID-3A692C31-2074-4F23-8B0E-15421F9CEF70)

Command reference for shape (policy-map class). Check release history, device role and Manager preview for this form.

### Source 180

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html#GUID-E2CBC6C1-DC9A-4323-822C-02CD59627A0D__GUID-8275D73A-B329-4FF5-9702-184EAEA56CA1)

Command reference for police (percent). Check release history, device role and Manager preview for this form.

### Source 181

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html#GUID-D1401EC9-36C4-4B4A-BFFB-577A9BB30E77__GUID-F061D054-8CA8-4037-8904-B083614F4F7F)

Command reference for random-detect. Check release history, device role and Manager preview for this form.

### Source 182

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-qos-policy.html#ariaid-title7)

Command reference for control-plane. Check release history, device role and Manager preview for this form.

### Source 183

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-radius-commands.html#GUID-BD427052-8423-4E01-99EA-BB2C0AD3A3D4__GUID-89D38C01-134C-4319-B6E0-0CFA18A112D3)

Command reference for radius-server deadtime. Check release history, device role and Manager preview for this form.

### Source 184

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html#GUID-9CC2FD07-F5AC-40AB-A311-89B47331C1EC__GUID-44DFF9C7-399D-4975-8749-478D8F3285E5)

Check router rip separately from RIPng. The managed IPv6 process and link commands use the sdwan instance from 17.8.1a. Verify service VPNs, release and Manager preview.

### Source 185

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html#GUID-9D3225BC-8A84-40E4-A8B4-6D156F79A67C__GUID-0182FC1A-E3FA-41E2-8505-53F7CAF9258D)

Command reference for ipv6 unicast-routing. Check release history, device role and Manager preview for this form.

### Source 186

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html#GUID-A6921976-6D32-407A-AC43-A9B9B7D9D091__GUID-BCAC0278-7EE0-4DA0-ADDF-702AE81E56F3)

Command reference for ipv6 prefix-list. Check release history, device role and Manager preview for this form.

### Source 187

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html#GUID-7E43CD5E-0DF7-4CA8-99A4-A7C8D5B1261E__GUID-AAFC79B2-8D65-4D2C-BC6E-1307CD1635FE)

Command reference for match ip address. Check release history, device role and Manager preview for this form.

### Source 188

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html#ariaid-title20)

Command reference for tloc-extension. Check release history, device role and Manager preview for this form.

### Source 189

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html#ariaid-title15)

Command reference for last-resort-circuit. Check release history, device role and Manager preview for this form.

### Source 190

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html#ariaid-title21)

Command reference for tunnel-interface. Check release history, device role and Manager preview for this form.

### Source 191

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-E89ABE77-BFD2-4CA6-AA6E-0C39BD4A7E9D__GUID-5496A985-B051-49AA-B7AA-E959827C7589)

Command reference for dot1x system-auth-control. Check release history, device role and Manager preview for this form.

### Source 192

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-3DA52081-AA0F-4994-9670-9C6976FBF5AB__GUID-7C32FC9E-F37D-40FF-88C3-D9DE673A8AC1)

Command reference for switchport port-security. Check release history, device role and Manager preview for this form.

### Source 193

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-813D5C5A-C265-4248-A45F-CE4AC5D086BC__GUID-A1B5A33B-5CB3-4CEC-904B-AABA0F07B5EB)

Command reference for ip scp server enable. Check release history, device role and Manager preview for this form.

### Source 194

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-security-commands.html#GUID-D9FE7E44-7831-4C64-ACB8-840811A0C993__GUID-D32571CD-CAC1-4A20-8596-5D7CD9E9EA8E)

Command reference for ip access-group. Check release history, device role and Manager preview for this form.

### Source 195

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html#ariaid-title2)

Command reference for service-chain. Check release history, device role and Manager preview for this form.

### Source 196

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-smart-licensing.html#ariaid-title2)

Command reference for license smart transport. Check release history, device role and Manager preview for this form.

### Source 197

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-snmp-commands.html#GUID-66F17B33-BA52-468D-8CF0-7061D071A768__GUID-B503B45B-6AD6-4ADF-8997-17C549245FF6)

Command reference for snmp ifmib ifindex persist. Check release history, device role and Manager preview for this form.

### Source 198

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html#ariaid-title2)

Command reference for sslproxy. Check release history, device role and Manager preview for this form.

### Source 199

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title5)

Command reference for controller-group-list (system). Check release history, device role and Manager preview for this form.

### Source 200

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title15)

Command reference for site-id (system). Check release history, device role and Manager preview for this form.

### Source 201

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html#ariaid-title22)

Command reference for upgrade-confirm (system). Check release history, device role and Manager preview for this form.

### Source 202

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html#ariaid-title6)

Command reference for endpoint-tracker. Check release history, device role and Manager preview for this form.

### Source 203

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-utd-commands.html#ariaid-title7)

Command reference for threat-inspection profile. Check release history, device role and Manager preview for this form.

### Source 204

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-voice-commands.html#ariaid-title42)

Command reference for voice service voip. Check release history, device role and Manager preview for this form.

### Source 205

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrf-commands.html#GUID-33E02ED5-476C-4788-9A14-79E2F86FAD34__route-replicate-vrf-address-family)

Command reference for route-replicate (VRF address family). Check release history, device role and Manager preview for this form.

### Source 206

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-vrf-commands.html#GUID-84644B1D-93FD-475F-A006-DE787B6BF0BC__GUID-86A034D8-75E6-41A3-9FC5-F329BEDFCCA4)

Command reference for vrf definition. Check release history, device role and Manager preview for this form.

### Source 207

**documented** · [cEdge qualified CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-zone-based-firewall-commands.html#GUID-4D174448-FE96-4F77-885D-4173E5244C64__GUID-4EA90724-2FCF-4ADE-B471-B762A87154F0)

Command reference for zone security. Check release history, device role and Manager preview for this form.

### Source 295

**documented** · [Catalyst SD-WAN Manager API 26.1](https://developer.cisco.com/docs/sdwan/get-config-group-device-configuration-preview/)

Configuration group preview response fields. Synthetic envelope regression tests are offline. No controller or cEdge was attached.

### Source 437

**documented** · [Ethernet handoff guidance](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

Cisco IOS XE Catalyst SD-WAN Release 17.x cEdge only. This uses the explicitly documented sdwan tunnel-interface hierarchy on physical GigabitEthernet1 to declare an Ethernet WAN transport TLOC with biz-internet color and IPsec encapsulation. It omits the separate physical underlay IP assignment, which must be configured using the platform-supported VPN 0 interface method. This does not apply to autonomous IOS XE or vEdge. Verify model, VPN 0, transport reachability, and manager compatibility.

### Source 490

**caveat** · [Catalyst SD-WAN qualified CLI 17.2.1v](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

The qualified ip http commands configure HTTPS and local authentication. Router-side RESTCONF availability still needs cEdge-specific evidence.

### Source 503

**documented** · [Catalyst SD-WAN Cloud OnRamp for SaaS](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/cloudonramp/ios-xe-17/cloud-onramp-book-xe/cor-saas.html)

Policy application visibility with CXP and SaaS probes. Requires a supported release, cloud integration and Manager review. Generic sensor subscriptions remain open.

### Source 513

**caveat** · [Catalyst SD-WAN qualified IP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ip-commands.html)

No matching qualified uRPF command established. Confirm model, controller version and generated configuration before using autonomous syntax.

### Source 514

**caveat** · [Catalyst SD-WAN qualified BGP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

BGP route-reflector-client is unverified for this profile. Controller OMP route distribution does not demonstrate a cEdge BGP reflector.

### Source 515

**caveat** · [Catalyst SD-WAN multicast overview](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide/multicast-overlay/multicast-overlay-routing-for-sd-wan.html)

IGMP multicast participation and platform-specific flooding caveats do not demonstrate a general switch snooping configuration template.

### Source 541

**caveat** · [Catalyst SD-WAN Cyber Vision integration](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/integrations/integrations-guide.pdf#page=8)

The Manager generates monitoring sessions on supported IR hardware. L2 and L3 monitoring together requires IR8340 in this guide. No generic cEdge CLI or ERSPAN capability is inferred.

### Source 557

**caveat** · [C8500 IOS XE 26.2.x release notes](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8500/release-notes/releasenotes-c8500-edge-26-2-x.pdf)

The platform guide requires explicit HTTPS enablement for RESTCONF. It does not qualify restconf in an attached Manager template. Verify managed mode, access controls, preview and rollback independently.

### Source 558

**documented** · [Catalyst SD-WAN Manager maintenance](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/maintain.html)

Manager selects, distributes and activates an image. A maintenance workflow and post-reboot verification are required. No persistent device stanza is inferred.

### Source 559

**documented** · [Catalyst SD-WAN onboarding](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/hardware-and-software-installation.html)

Generic bootstrap is a Manager-generated artifact. Enrollment, device identity and trust verification still require a controller lab. Keep bootstrap contents private.

### Source 560

**caveat** · [Catalyst SD-WAN multicast overlay](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide/multicast-overlay/multicast-overlay-routing-for-sd-wan.html)

IGMP routing on a service VPN does not establish Ethernet snooping. Check the exact integrated switch, VLAN, release and configuration template.

### Source 584

**caveat** · [Controller-mode onboarding 17.2.1r and later](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html)

Use PnP or bootstrap on managed edges. Classic AutoInstall and DHCP-based ZTP are excluded here and can trigger a switch to autonomous mode.

### Source 589

**caveat** · [Manager 20.18 SD-WAN Other Cyber Vision payload](https://developer.cisco.com/docs/sdwan/20-18/get-cybervision-profile-feature-for-other-configuration-feature-profile-sdwan-5303/)

Offline profile examples preserve both monitoringSourceInterfaces and the different multipleErspanSourceInterfaces sample. Validate Manager response shape, preview and actual hardware session separately.

### Source 610

**documented** · [Cisco IOS XE Catalyst SD-WAN 17.4.1a qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html)

Physical cEdge power sourcing port only. Auto, auto with a maximum and never are documented. Check Manager rendering and the actual switch module budget.

### Source 611

**caveat** · [Cisco Catalyst SD-WAN bridging guide 17.x](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/bridging/ios-xe-17/bridging-book-xe.pdf#page=24)

ISR 1100 flex ports do not support PoE. Confirm the lower-numbered port, optional power module and available budget on the exact unit.

### Source 616

**documented** · [Catalyst SD-WAN 17.18.1a](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html)

Control packets in multipoint and point-to-point services. Manager preview, attachment and remote forwarding require an onboarded lab.

### Source 617

**documented** · [cEdge 17.4.1a and vManage 20.4.1](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/ethernet-cfm-support-cedge.html)

Down MEPs on qualified GigabitEthernet ports. Validate CFM activation, EVC, VLAN and defect alarms in a Manager lab with a remote endpoint.

### Source 635

**caveat** · [Catalyst SD-WAN Manager and cEdge management channel](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/system-overview.html)

The system overview describes controller communication and NETCONF access restrictions. Verify gNMI capability, origin and supported OpenConfig paths on an onboarded cEdge independently.

### Source 650

**documented** · [ASR 1006-X RP3 in controller mode](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/device-info.html)

17.5.1a through 17.12.x with the specified RP3, ESP and module inventory. Hardware inspection and Manager onboarding only. No stacking, dual RP or hot swap claim.

### Source 651

**documented** · [Unified SRST 12.8 on managed IOS XE](https://www.cisco.com/c/en/us/td/docs/voice_ip_comm/cusrst/requirements/guide/Unified_SRST_Platform_Protocol_Compatibility_Matrix.html)

Controller-mode SRST YANG configuration and monitoring from 17.2.1r on eligible voice platforms. Check schema and permissions separately. No device-wide write claim.

### Source 652

**documented** · [Managed IOS XE NAT64](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/nat/nat-book-xe-sdwan/configure-nat64.html)

Service-side pool translation or DIA overload on eligible releases. Verify DNS64, direction, route scope and controller delivery. No generic NPTv6 claim.

### Source 653

**documented** · [Managed IOS XE 17.11.1a with control components 20.11.1](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-source-discovery-protocol-ref/support-for-msdp.html)

MSDP and OMP source-active interworking via a CLI template with external same-site MSDP peers. No anycast RP result.

### Source 654

**documented** · [Managed IOS XE 17.11.1a configuration groups](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/multicast-overlay/configure-multicast-overlay-routing.html)

IPv4 service-VPN multicast with a replicator, PIM, IGMP and OMP. No provider multicast VPN or P-tunnel assertion.

### Source 655

**documented** · [Managed IOS XE 17.6.1a and Manager 20.6.1](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/csc.html)

CSC-CE label allocation and BGP forwarding on an eligible global VRF carrier port. Requires BGP and an upstream provider peer.

### Source 656

**documented** · [Managed IOS XE 17.2.1r service VPN Option B](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/vManage-Help/xe-17-vedge-20/b-vmanage-help/m-help-configuration.html)

BGP MPLS service-side VPNs and IPv4 eBGP route targets with a global VRF MPLS interface. Check the target platform, license and Manager compatibility.

### Source 657

**documented** · [Managed IOS XE 17.7.1a NAT66](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-NAT-commands.html)

DIA source-prefix translation on eligible WAN links. Scope is the Cisco NAT66 feature. No general NPTv6 interoperability claim.

### Source 743

**documented** · [Catalyst SD-WAN privileged EXEC diagnostics](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html)

Onboarding certificate validity, local control properties and chassis inventory can be inspected separately. No Manager claim, template attachment, hardware stacking or failover is established by those commands.

### Source 763

**documented** · [IOS XE Catalyst SD-WAN 26.2.1 RJ45](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Ordered combined settings preserve omitted values. Compare the Manager preview with show running-config yang. Normal display can use separate commands. SFP and SFP+ ports are excluded.

### Source 779

**caveat** · [Managed service-side MACsec](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-macsec-in-cisco-sd-wan.html)

CLI template preview is separate from validation of eligible ports, EAPoL transparency, provider tag handling, license and protected packets. Physical or independently qualified link evidence required.

### Source 780

**caveat** · [Firewall HA pair](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-cisco-catalyst-sd-wan-firewall-high-availability.html)

Controller release, interconnect, matching service-side interface identifiers and state synchronization require a supported HA pair. A single C8000V cannot exercise peer failover.

### Source 820

**documented** · [Catalyst SD-WAN qualified CLI](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=934)

The ordinary clock example uses domain 0 and a port sync interval. Check Manager preview, port binding, timestamp support and lock. SyncE remains unresolved for this profile.

### Source 859

**documented** · [Catalyst SD-WAN 17.8.1a](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html)

The qualified CLI documents both global forms. Check for an omitted default after Manager preview and device synchronization.

### Source 860

**caveat** · [Catalyst SD-WAN global forwarding](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/bridging/ios-xe-17/bridging-book-xe/m-bridging-xe-sd-wan.html)

An SVI or global IPv6 setting does not establish an IPv4 switch. Check the target Manager release separately.

### Source 862

**documented** · [Catalyst SD-WAN 17.2.1v qualified BGP CLI templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

The maximum-prefix command accepts a named group in address-family mode. Verify group definition, membership, inherited options and actual address family on the target.

### Source 897

**caveat** · [Catalyst 8000 LAN/WAN module family](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8300-series-edge-platforms/catalyst-8000-series-gigabit-ethernet-lan-wan-modules-ds.html)

The module data sheet lists per-port storm control, IGMP snooping and VLAN gateway features. Manager support for the module does not establish template availability or equivalent commands on a virtual cEdge.

### Source 915

**caveat** · [Catalyst SD-WAN 26.x OMP guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/routing/routing-configuration-guide.pdf#page=30)

An OMP advertisement option exists for IS-IS routes. Qualify local process configuration, Ethernet circuits and adjacency separately on the enrolled edge.

### Source 916

**caveat** · [Catalyst SD-WAN underlay and overlay](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/solution/cisco-catalyst-sd-wan-solution-overview/solution.html)

MPLS transport service on a WAN handoff does not demonstrate operation of a provider label distribution or signaling protocol on the edge. Check native role and release before testing.

### Source 935

**caveat** · [Catalyst 8300 C-NIM-4X switching](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8300-series-edge-platforms/catalyst-8000-series-gigabit-ethernet-lan-wan-modules-ds.html)

The data sheet identifies SD-WAN module support from 20.11, VTP client, server and transparent modes, and protected ports. Neither DTP nor full primary/secondary private VLAN support follows from these entries. Verify the managed workflow and physical ports.

### Source 936

**caveat** · [Catalyst SD-WAN qualified LAN switching CLI](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html)

This chapter qualifies specific spanning-tree commands. Its scope leaves these other commands unresolved. Check Manager preview and device readback for the selected NIM, release and port mode.

### Source 991

**documented** · [Catalyst SD-WAN qualified route-map CLI](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html)

Scalar set metric example. Managed delivery and the customer service VPN need a Controller and enrolled cEdge.

### Source 1034

**caveat** · [Catalyst SD-WAN Manager Monitor and Maintain](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book/m-network.html)

Cisco documents a Cflowd template and a collector using IPFIX. Verify sFlow agent support and management ownership separately before targeting a cEdge.

### Source 1043

**documented** · [Catalyst SD-WAN IOS XE 17.x BFD measurements](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bfd-commands.html)

Ordinary multiplier and polling, transport color liveness and dampening use separate settings. Check Manager ownership, release and live peer behavior.

### Source 1044

**caveat** · [Catalyst SD-WAN IOS XE 17.x enhanced measurements](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/m-enhanced-application-aware-routing.html)

Confirm peer support, Manager version, CLI template, enhanced intervals and release-specific local queue accounting before rollout.

### Source 1105

**caveat** · [Catalyst SD-WAN Manager 26.x CLI templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html)

Device templates require qualified CLI. Verify an explicit listener command for the exact managed image and test a read-only request to the enrolled router before claiming device access.

### Source 1113

**caveat** · [Catalyst 8300 C-NIM-8T hardware guide](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

The module guide describes storm control on switched ports. Offline candidates require independent Manager preview and physical validation on the intended release and module.

### Source 1297

**caveat** · [Catalyst 8300 C-NIM-8T switch module](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

The module guide describes global DHCP snooping and physical port trust. Confirm release-specific Manager qualification, preview, readback and physical forwarding before deployment.

### Source 1438

**documented** · [Managed IOS XE qualified system commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-system-commands.html)

The system confirmation window is 5 to 60 minutes. Explicit removal and reboot diagnostic collection are distinct settings. No upgrade, timing or automatic reversion was observed.

### Source 1439

**documented** · [Managed IOS XE 17.x minimum bootstrap procedure](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/hardware-and-software-installation.html)

Ethernet bootstrap configuration for onboarding. The guide requires a trusted controller root and excludes policy and module-specific settings from the bootstrap file. No file was installed or saved.

### Source 1440

**documented** · [Cisco cEdge onboarding order on 17.6.3](https://www.cisco.com/c/en/us/support/docs/routers/xe-sd-wan-routers/218137-configure-basic-parameters-to-form-contr.html)

Compare an earlier WAN commit with a separate tunnel and transport stage, then the system identity and explicit Validator port. No device contact.

### Source 1441

**documented** · [Managed IOS XE 17.10.1a dual-stack control](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/ipv6-in-dual-stack.html)

Separate IPv6 tunnel enablement from the control connection family. Test reachability, family selection and fall back on the selected releases.

### Source 1465

**documented** · [Catalyst SD-WAN Ethernet access lists](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html)

Cisco qualifies the IPv4 access-list command with in and out directions on an SD-WAN interface starting in 17.2.1v. Verify the attachment on the managed router.

### Source 1466

**documented** · [Catalyst SD-WAN IPv6 CLI add-on](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/ipv6-functionality.html)

Cisco shows a nested IPv6 access list with header, traffic class, address and port matches, named prefix lists and an inbound Ethernet attachment. Confirm list names in the effective configuration.

### Source 1467

**documented** · [Catalyst SD-WAN 26.x local filters](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide.pdf#page=118)

See pages 118–120 for compact IPv6 rules, actions and interface examples. Check the default action and actual traffic on the target release.

### Source 1560

**documented** · [Catalyst SD-WAN 17.9.1a policy tagging](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/policy-config-tagging.html)

The Controller owns the tags and their member lists. Confirm enrolled release support, assigned IDs, distribution and policy counters. The guide limits tags to 255 with up to 64 objects per tag.

### Source 1561

**documented** · [Catalyst SD-WAN 26.x Controller tag templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide/c-policy-configuration-tagging/c-configure-packet-tagging-using-the-cli.html)

Directional prefix and application references use separate match forms. Local IPv4 and IPv6 ACLs reference source or destination tags. No Manager or forwarding observation.

### Source 1606

**documented** · [Catalyst SD-WAN 17.x AppQoE service roles](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=36)

Integrated and external service nodes, controller groups, service contexts and virtual port groups. Verify exact device roles, service VPN and Manager template support before applying the examples.

### Source 1607

**documented** · [IOS XE 17.14.1a and Manager 20.14.1 AppQoE IPv6](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=37)

An IPv6 cluster control plane requires external service nodes. The controller must use the addresses on their service-facing interfaces. Test both data families and failure recovery separately.

### Source 1608

**caveat** · [AppQoE 17.x service group names in the controller example](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=46)

The IPv4 example defines Test-ACgroup and Test-SNGroup but the context refers to ACG-APPQOE and SNG-APPQOE. Check both references. Our synthetic examples use consistent names.

### Source 1629

**documented** · [IOS XE Catalyst SD-WAN qualified interface commands 17.2.1v](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

Gigabit Ethernet negotiation advertises flow control with speed and duplex. The command and both documented negative forms set negotiation. They do not independently force send or receive pause.

### Source 1630

**caveat** · [Cisco managed Gigabit Ethernet with a physical link partner](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The advertised capabilities and traffic response require physical ports. Check the Manager template and actual status. Separate directional flowcontrol commands remain unqualified on this profile.

### Source 1635

**documented** · [Catalyst SD-WAN IOS XE 26.2.1](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html)

The qualified interface command distinguishes fixed rates from advertised lists. Verify Manager preview and the space-separated spelling for multiple speeds on the actual RJ45 port.

### Source 1647

**documented** · [Managed Catalyst 8300 SM-X port protection](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-configure-port-security.html)

The managed guide shows optional switchport protection after enabling port security on listed SM-X modules. Only the enable and sticky commands are explicitly called validated for 20.3.1. Verify Manager preview, hardware and release. This is local port isolation only.

### Source 1657

**caveat** · [C8300 C-NIM-8T IGMP snooping](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)

Module documentation refers to the Catalyst switch guide. Supplemental samples exercise standalone syntax only. Confirm Manager availability and actual switch behavior on the selected pair of releases.

### Source 1702

**documented** · [Catalyst SD-WAN VRRP interface tracking](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/vrrp-interface-tracking.html)

Cisco describes Boolean and threshold lists with up to 16 members for service-side VRRP. Validate the uplink type, release, Manager delivery and gateway election on a managed pair.

### Source 1771

**caveat** · [Catalyst SD-WAN qualified troubleshooting reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html)

One VPNv4 neighbor policy display contains the client flag. It does not establish a configurable default unicast reflector on a Manager-controlled router. Verify CLI qualification, template preview, applied configuration and reflected paths on the same release.

### Source 1839

**caveat** · [Catalyst SD-WAN qualified BGP commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)

Cisco describes send-community both as standard and extended communities. Large communities still need a qualified command or Manager workflow and an onboarded edge.

### Source 1840

**caveat** · [Catalyst SD-WAN qualified IPv6 ACLs](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html)

The guide qualifies IPv6 lists in 17.4.1a and shows a permit ipv6 rule. Confirm ICMPv6 type and code selectors on a matching Manager and edge release before enabling portable translation.

### Source 1848

**documented** · [Catalyst SD-WAN 17.2.1v AppNav commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appnav-commands.html)

Controller addresses with a VRF, service node group, WAAS context and explicit transport tunnel interception. Check the policy, Manager preview, VPN 0 and peer state on an onboarded edge.

### Source 1894

**caveat** · [Qualified Catalyst SD-WAN RIP options](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-rip-commands.html)

No qualification established here for an explicit split horizon or poison reverse control. Check Manager template support before carrying these settings over from standalone XE.
