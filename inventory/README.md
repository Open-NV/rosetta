# Rosetta feature and lab inventory

212 feature families across 8 operating profiles. Each cell is a **test plan**. Only T and X report an external virtual test result or explicit limitation. N records an explicit platform limitation. Local captures and offline translation results have separate evidence.

The physical data-link scope is Ethernet, including WAN handoffs. Management consoles are a separate access path. The variation column is a set of cases to investigate across the row. A cell does not imply that every variation exists on that platform. Version, hardware, role, license, interface type and dependencies must be recorded before qualifying a feature.

[Qualification gaps](qualification.md) · [Research notes and next checks](research-notes.psv) · [Every configuration variation](case-review.md) · [Fragment dependencies](unresolved-references.csv) · [Operational examples](operations.md) · [Per-feature test cases](matrix.csv) · [Hardware and controller cases](hardware.md) · [Image evidence and limitations](virtual-evidence.psv) · [Source register](features.psv) · [Offline fixture coverage](coverage.md) · [Release-specific schema index](schema/README.md) · [Schema search by feature](schema/search.md) · [Lab status](../lab/README.md)

| Code | Interpretation |
|---|---|
| **T** | Cisco reports a passing CML test for a subset. See the image-specific references below. |
| **V** | Virtual candidate. Check acceptance, persistence and software behavior on the named image. Peer tests require a test harness. |
| **P** | Partial. Try syntax and readback if available. A peer, particular build, hardware or service is needed for the rest. |
| **C** | Controller-managed. Use an onboarded virtual cEdge and compatible Manager and control components. A standalone CLI cannot prove policy delivery. |
| **H** | Physical platform needed for the behavior under test. Preserve candidate text and verify it against the hardware guide. |
| **N** | The cited platform source expressly limits support. Check the exact vendor distribution and release. |
| **X** | Documented limitation of the selected virtual image. This says nothing about all physical SKUs. |
| **?** | Unresolved applicability or lab path. Do not assume support. |
| **-** | Outside this profile's intended role. No equivalent is asserted. |

## Platform and image references

| Profile inventory | Target | Candidate lab |
|---|---|---|
| [IOS](platforms/ios.md) | Classic IOS 15.x router and switch | [IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/) and [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/) separately |
| [XE](platforms/iosxe.md) | Autonomous IOS XE 17.x | [Catalyst 8000V](https://developer.cisco.com/docs/modeling-labs/cat-8000v/) for routing. Check Catalyst hardware for switching |
| [XE SD-WAN](platforms/iosxe_sdwan.md) | Controller-managed IOS XE cEdge | [Catalyst 8000V SD-WAN](https://software.cisco.com/download/home/286327102/type) plus managed lab |
| [NX-OS](platforms/nxos.md) | Nexus NX-OS | [Nexus 9000v](https://developer.cisco.com/docs/modeling-labs/nx-os-9000/), CML 9500v test subset |
| [XR](platforms/iosxr.md) | IOS XR | [IOS XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed XRd |
| [EOS](platforms/eos.md) | Arista EOS | [cEOS-lab](https://www.arista.com/en/support/software-download) ARM on Apple Silicon |
| [SONiC](platforms/sonic.md) | Community SONiC | [SONiC VS](https://github.com/sonic-net/sonic-buildimage/blob/master/platform/vs/README.vsdocker.md) CONFIG_DB and software paths |
| [VyOS](platforms/vyos.md) | VyOS rolling | [Signed rolling ISO](https://vyos.io/vyos-rolling-release) in an isolated VM |

Cisco’s image pages report a CML test subset. Image versions and test cases vary between releases. IOSv is the routed target, IOSvL2 is the switching target. X covers IOSv BFD, VPLS, OTV and AVC, IOSvL2 SPAN and private VLANs, the CML NX-OS DHCP server case and [9300v Lite IPsec](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/features-supported.html). Port mirroring and threat inspection group additional variants whose availability remains unresolved. Catalyst 8000V subinterfaces depend on the virtual NIC. CML reference images are [licensed for use in CML](https://developer.cisco.com/docs/modeling-labs/vm-images-for-cml-labs/) unless separately licensed.

A one-guest run can prove that a particular build accepted and retained a command. The [EOS IPv4 peer trial](../fixtures/captures/eos/peer/) also demonstrates a specific BGP session, route exchange and withdrawal. Multi-chassis failover and forwarding at scale need separate evidence. Use a separate authorized environment for multi-node tests.

## System

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Hostname | V | V | C | V | V | V | V | V | Short name, FQDN, case, escaped labels, replace and default |
| Domain and resolver | V | V | C | V | V | V | V | V | Domain suffix, search order, VRF, v4/v6, source interface |
| Banners | V | V | C | V | V | V | P | V | Login, MOTD, exec, arbitrary delimiters, empty lines and Unicode |
| Clock | V | V | C | V | V | V | V | V | Time zone, DST recurrence, UTC offset and local logging |
| NTP | V | V | C | V | V | V | V | V | Server, peer, prefer, polling, version, source VRF and authentication |
| PTP and SyncE | H | H | C | H | H | H | H | ? | Boundary and transparent clocks, profiles, timestamping, DPLL lock |
| Management VRF | P | V | C | V | V | V | V | V | Out-of-band address, IPv6, gateway, source selection and leakage |
| Console and VTY | V | V | C | V | V | V | P | P | Line ranges, timeout, access-class, transport and terminal settings |
| Local users and RBAC | V | V | C | V | V | V | P | V | Privilege, groups, command roles, password references and SSH keys |
| AAA method lists | V | V | C | V | V | V | P | P | Login, exec, commands, accounting, named/default and fallback |
| RADIUS | V | V | C | V | V | V | V | V | Servers, groups, ports, retransmit, source, VRF and failover |
| TACACS+ | V | V | C | V | V | V | V | P | Endpoints, VRFs, ordered groups, deadtime and command authorization |
| SSH | V | V | C | V | V | V | V | V | Version, client source interface and VRF, source filtering, authentication and idle timeouts, host key references and algorithms |
| TLS and trust | P | P | C | P | P | P | P | P | Trustpoint, enrollment, CA chain, expiry and rotation without key material |
| File services | V | V | C | V | V | V | ? | P | SCP, SFTP and TFTP source, VRF and permissions |
| Redundancy | H | H | H | H | H | H | H | - | Standby supervisor, SSO, NSF, BGP NSR, switchover, redundant power feeds and managed application HA |
| Boot and upgrade | P | P | C | P | P | P | P | P | Image variables, install/boot modes, rollback, ISSU, warm restart, automatic firmware upgrades and line-card reloads |
| Configuration transactions | P | V | C | V | V | V | V | V | Archive, checkpoint, rollback, commit confirmed and persistence |
| Event automation | V | V | C | V | P | V | P | V | Applet, scheduler, event trigger, on-box script and restricted runtime |
| Zero-touch provisioning | P | P | C | P | P | P | P | P | DHCP options, identity, bootstrap, template assignment, image drift |
| Licensing | P | P | C | P | P | P | ? | - | Entitlements, evaluation tags, feature gates and offline registration |

## API

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NETCONF | P | T | C | V | V | V | P | ? | Capabilities, candidate, edit-config, locks, error handling and rollback |
| RESTCONF | ? | T | P | V | P | V | P | - | Data paths, media types, PATCH, DELETE and errors |
| gNMI and OpenConfig | ? | V | ? | V | V | V | V | ? | Capabilities, origin, Get/Set, replace/update/delete, ON_CHANGE |
| Vendor APIs | - | P | C | V | V | V | V | V | NX-API CLI/DME, eAPI JSON-RPC, VyOS HTTPS, CONFIG_DB and management framework |
| Telemetry | ? | V | C | V | V | V | V | P | Dial-in/out, subscriptions, sensor paths, encoding, TLS, sample intervals |

## Visibility

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Syslog | V | V | C | V | V | V | V | V | Buffer, severity, facility, remote transport, VRF, timestamps, rate limit and per-interface link event logging |
| SNMP | V | V | C | V | V | V | V | V | v2c/v3, views, groups, contexts, trap targets, informs, source and per-interface link traps |
| NetFlow and IPFIX | P | P | C | P | P | P | ? | V | Records, exporters, caches, sampling, templates and direction |
| sFlow | H | ? | ? | P | P | P | P | V | Collectors, polling, agent ID, ingress/egress and sample rates |
| SPAN and ERSPAN | X | P | H | P | P | P | P | P | Local, remote, tunnel session ID, filtering, truncation and replication |
| Packet capture | P | V | C | P | P | P | P | V | Embedded capture, direction, circular buffer, ACL and export |
| Active probes | V | V | C | P | V | P | P | P | IP SLA, track objects, UDP jitter, ICMP, HTTP and thresholds |
| Counters and thresholds | P | P | P | P | P | P | P | P | Counter width, refresh, clear, link transitions, rates and storms |
| Environmental alarms | H | H | H | H | H | H | H | ? | Power budget, sensors, fan thresholds and failure notifications |

## Interfaces

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Ethernet identity | V | V | C | V | V | V | V | V | Aliases, slot/port/lane, description, subinterface naming and ranges |
| Administrative state | V | V | C | V | V | V | V | V | Shutdown, no shutdown, disable, absence, inherited defaults |
| Frame size | P | P | C | P | P | P | P | V | System MTU, L2/L3 MTU, jumbo, MSS, DF and encapsulation overhead |
| Port speed and duplex | H | H | H | H | H | H | H | H | Autonegotiation, advertise sets, forced mode and partner mismatch |
| Optics and PHY | H | H | H | H | H | H | H | H | Media type, DOM, laser controls, FEC, polarity and signal loss |
| Ethernet pause | H | H | H | H | H | H | N | H | Transmit and receive control, advertisement, peer response and pause counters |
| NIC offload | ? | ? | ? | ? | ? | ? | ? | P | Checksum, segmentation, merging, switchdev, driver capability and packet captures |
| Hardware flow offload | ? | ? | ? | ? | ? | ? | ? | H | Flow table attachment, NIC acceleration, eligibility, hardware counts and software fallback |
| Breakout and lanes | H | H | H | H | H | H | H | ? | Profile selection, child interfaces, naming, reload and dependency order |
| PoE | H | H | H | H | ? | H | ? | - | Inline power, class, policing, negotiation and fault recovery |
| Chassis and stacking | H | H | H | H | H | H | H | - | Stack member IDs, priorities, virtual chassis, SVL and dual-active detection, VDC, slot power, processor power profiles, feed redundancy and module provisioning |
| Link detection | P | P | C | P | P | P | P | P | Carrier delay, debounce, dampening, UDLD, errdisable, recovery and Ethernet line-protocol tracking. Managed XE covers individual and grouped link tracking |
| Loopback | V | V | C | T | V | V | V | V | Numbered, host routes, secondary addresses, VRF, source use |
| Ethernet WAN | V | V | C | P | P | V | P | V | Routed and tagged handoffs, /31 and /127 endpoints, service VRFs, MTU, edge policy and link protection |
| Routed Ethernet | T | V | C | T | V | V | V | V | No switchport, unnumbered, v4/v6, VRF, secondary address |
| 802.1Q subinterfaces | T | T | C | V | V | V | V | V | Native, tagged, VLAN ID, TPID, parent MTU and VRF |
| QinQ and EVC | P | P | C | P | P | P | ? | V | Inner/outer tags, service instance, match ranges, rewrite, bridge domain |
| Port aggregation | T | P | C | T | V | V | V | V | Static bundle, min-links, fallback, member inheritance, hashing |
| LACP | V | P | C | V | V | V | V | V | Active and passive, member timers, system and port priorities, minimum links and review interval, maximum active members, standby, suspension and fallback |

## Switching

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| VLAN database | V | P | C | V | P | V | V | V | Single, list, range, name, suspension and reserved IDs |
| Access VLAN | V | P | C | V | P | V | V | V | Untagged PVID, voice VLAN by ID or name, phone tagging, auxiliary, access fallback and default VLAN |
| Trunk VLANs | V | P | C | V | P | V | V | V | Native, allowed all/none, add/remove/except, disjoint ranges and tagging |
| SVI and IRB | T | P | C | T | P | V | V | V | Autostate, bridge virtual interface, VLAN interface, anycast and VRF |
| VTP and DTP | V | P | ? | P | ? | - | - | - | Version, domain, pruning, server/client/transparent and negotiation |
| Private VLAN | X | P | H | P | P | P | ? | P | Local protected ports, isolated bridge members, XR attachment split horizon, isolated and community VLANs, promiscuous ports, associations and trunk mapping |
| Bridging and FDB | P | P | C | V | V | V | V | V | Bridge groups, STP domains, global and scoped MAC aging, per-port and VLAN learning, static unicast forwarding and discard, unknown unicast and multicast flood blocking |
| STP | T | P | C | T | P | V | P | V | Root priority, cost, IEEE STP, RSTP, MST regions, PVST and rapid PVST |
| STP edge protection | V | P | C | V | P | V | P | P | PortFast/edge, BPDU guard/filter, root/loop guard and recovery |
| Cisco REP | H | H | - | - | - | - | - | - | Ethernet ring segment IDs, edge roles, link timers, topology change notices, administrative VLANs, alternate ports and preemption |
| Storm control | P | P | ? | P | P | P | P | ? | Broadcast/multicast thresholds, pps/bps, traps and shutdown action |
| CDP | T | T | C | T | V | ? | P | P | Version, timers, holdtime, global and per-interface overrides |
| LLDP | V | V | C | V | V | V | V | V | Transmit/receive, timers, optional TLVs, management addresses and MED |
| Multichassis aggregation | H | P | ? | T | P | V | P | ? | vPC domain, peer link, keepalive, MLAG, ICCP, mLACP, isolation timers and peer consistency checks |
| Fabric extenders | H | ? | - | H | H | ? | - | - | FEX IDs, pinning, parent fabric, host ports, dual homing and XR nV satellite links |
| TRILL and FabricPath | - | - | - | H | - | - | - | - | Switch IDs, IS-IS fabric, edge ports and multi-destination trees |
| Storage Ethernet | ? | ? | - | H | ? | P | ? | - | iSCSI application priorities, FCoE, VSAN membership, vFC, FIP snooping and zoning |
| Port security | T | P | C | T | P | P | P | ? | Learned MAC limits, secure MAC, aging, violation actions and recovery |
| 802.1X and MAB | P | P | C | P | H | P | P | P | Authenticator, MAC authentication, host mode, order, priority, WebAuth fallback, reauthentication, guest and restricted VLANs, critical data and voice, server recovery, violations, CoA and fallback ACL |
| DHCP snooping | T | P | ? | P | P | P | P | ? | Trust, rate limits, Option 82, bindings and persistence |
| ARP inspection and IP source guard | V | P | ? | P | P | P | ? | ? | Trust, ARP ACL, validation modes, static/dynamic bindings and logging |
| IPv6 first-hop security | P | P | ? | P | H | P | P | P | RA guard, inbound router advertisement filters, DHCPv6 guard, ND inspection, source guard and device tracking |
| DirectFlow | - | - | - | - | - | H | - | - | Arista forwarding ASIC rules, ingress matches, priority, timeout, output, mirroring, rewrite, discard and hardware counters |

## IP

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Global IPv4 routing | V | V | ? | ? | ? | V | ? | P | Enable, disable, omission, default VRF, route retention and hardware prerequisites |
| Global IPv6 unicast routing | V | V | C | ? | ? | V | ? | P | Independent activation, route removal, resource template and router advertisements |
| IPv4 addressing | V | V | C | V | V | V | V | V | Mask and CIDR, secondary, DHCP, /31, /32 and clear versus omission |
| IPv6 addressing | V | V | C | V | V | V | V | V | Link-local, global, /127, /128, EUI-64, SLAAC and DAD |
| Neighbor discovery | V | V | C | V | V | V | V | V | Static ARP/ND, proxy ARP, timeouts, RA intervals, solicited and unsolicited RA controls, flags and prefix lifetimes |
| PREF64 router advertisements | ? | H | ? | ? | ? | V | ? | V | RFC 8781 lengths, lifetime, same-link replacement or coexistence and client reception |
| VRF and route leaking | V | V | C | V | V | V | V | V | RD, import/export RTs, address families, shared services, default VRF |
| DHCP server | T | T | C | X | P | P | P | V | Pools, exclusions, leases, relay classes, reservations, options and conflicts |
| DHCP relay | V | V | C | V | V | V | V | V | Multiple helpers, VRF select, giaddr, Option 82 and source address |
| DHCPv6 | V | V | C | P | P | P | V | V | Stateful/stateless server, relay, prefix delegation, IAID and DUID |
| DNS proxy and forwarding | V | V | C | ? | ? | P | ? | V | Listen addresses, conditional forwarding, cache and static mappings |
| FHRP HSRP | T | T | C | T | V | ? | ? | - | v1/v2, group ID, authentication, preempt, timers, virtual MAC and tracking |
| FHRP VRRP | P | V | C | V | V | V | P | V | v2/v3, VRID, owner, sync group, authentication and preemption |
| FHRP GLBP | P | P | ? | P | ? | ? | - | - | Weighting, forwarder preempt, load balancing, timers and tracking |
| Anycast gateway | ? | P | ? | V | V | V | P | P | VARP, distributed gateway, virtual MAC, local route and peer synchronization |
| NAT44 | T | T | C | P | P | P | P | V | Static, dynamic pool, PAT, route map, inside/outside, hairpin and overload |
| NAT64 and NPTv6 | P | P | C | ? | P | ? | ? | V | Stateful/stateless translation, prefix, DNS64 and route interactions |
| Carrier-grade NAT | ? | H | ? | ? | H | ? | ? | P | Paired-address pooling, port blocks, deterministic mappings, HA, session logging and scale |
| Reverse path validation | V | V | C | P | V | P | ? | V | Strict/loose, default exception, VRF and asymmetric path tests |
| ICMP and path discovery | V | V | C | V | V | V | V | V | Redirects, unreachables, rate limits, fragmentation and PMTUD. SONiC CONFIG_DB examples cover MTU and TTL exception rates only. |

## Routing

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Static routes | V | V | C | V | V | V | V | V | v4/v6, default, recursive, discard, distance, tag, name, numeric and BFD tracking, floating routes and VRF |
| Policy-based routing | V | V | C | P | P | P | P | V | Source, destination, marks, next-hop groups, tracking and local traffic |
| ECMP and hashing | P | P | C | P | P | P | P | P | Max paths, unequal cost, resilient groups, hash seed, tunnels and L4 keys |
| BFD | X | V | C | P | V | V | P | V | Single/multihop, echo, timers, demand mode, bundle members, per-family destinations, profiles, protocol binding, tracked static route withdrawal and recovery |
| RIP and RIPng | V | V | C | P | V | V | P | V | Versions, default origination, authentication, passive interfaces, partner prefix filters, directional route maps and policies by process and port, offsets, timers and, on managed IOS XE cEdge only, RIPng service VPNs and summaries. SONiC VS tests use the packaged FRR processes directly |
| EIGRP | V | V | C | V | P | ? | P | - | Classic/named, AS, stub, variance, metrics, passive, summary and authentication. SONiC VS tests start the packaged FRR processes directly |
| OSPFv2 | T | T | C | V | V | V | V | V | Process, router ID, network wildcard, interface mode, area ID and passive defaults |
| OSPFv3 | V | V | C | V | V | V | P | V | IPv4 and IPv6 families, instances, areas, link cost, network type, timers, priority, inheritance, passive, MTU, BFD and IPsec authentication |
| OSPF areas | V | V | C | V | V | V | P | V | Stub/NSSA, no-summary, translation, virtual links, range cost and filters |
| OSPF convergence | V | V | C | V | V | V | P | V | Network type, MTU ignore, dead/hello, SPF/LSA pacing, cost, priority and BFD |
| IS-IS | V | V | ? | V | V | V | P | V | NET, levels, topology, circuit type, wide metrics, authentication and overload |
| IGP fast reroute | P | P | ? | ? | P | P | P | P | LFA, remote LFA, TI-LFA, repair paths and link/node protection. SONiC VS runs standalone FRR for classic IS-IS LFA |
| Redistribution | V | V | C | V | V | V | V | V | Connected/static/IGP/BGP, tags, default metric, filters and feedback prevention |
| Prefix sets | V | V | C | V | V | V | V | V | Numbered/named, sequence, IPv4/v6, exact/ge/le, ranges and implicit deny |
| Community sets | V | V | C | V | V | V | V | V | Standard, expanded, extended, regex, exact and additive |
| BGP large communities | ? | V | ? | V | V | V | P | V | RFC 8092 triples, lists, regex, exact matching, add, replace, selective delete, clear and peer export |
| AS path lists | V | V | C | V | V | V | V | V | Regex, AS sets, dotted notation, private AS and ordering |
| Route maps | V | V | C | V | - | V | V | V | Sequence, match groups, set actions, next and numbered continuation, call, permit and deny |
| Routing Policy Language | - | - | - | - | V | ? | ? | - | Parameter sets, nested apply, pass/drop/done, elseif and end-policy |

## BGP

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Instance and AS | V | V | C | V | V | V | V | V | 16/32-bit, asdot, local AS, router ID, VRF, confederation and defaults |
| Neighbors | V | V | C | V | V | V | V | V | iBGP/eBGP, numbered/unnumbered, dynamic ranges, passive and transport family |
| Templates | V | V | C | V | V | V | V | V | Peer groups, session/policy templates, inheritance order and overrides |
| Address families | V | V | C | V | V | V | P | V | IPv4/v6 unicast, multicast, VPNv4/v6, labeled unicast, activation and teardown |
| Session protection | V | V | C | V | V | V | V | V | TTL security, multihop, password reference, update source and allowed AS |
| Timers and restart | V | V | C | V | V | V | V | V | Keepalive/hold, BFD, graceful restart, LLGR, stale timers and shutdown |
| Policy attachment | V | V | C | V | V | V | V | V | In/out, prefix/AS filters, community transmission, soft reconfiguration and refresh |
| Prefix limits | V | V | C | V | V | V | V | V | Threshold, warning only, teardown, restart, IPv4/v6 per AF and peer |
| Origination | V | V | C | V | V | V | V | V | Network mask, aggregate, summary-only, suppress and unsuppress, default originate |
| Path selection | V | V | C | V | V | V | V | V | Local preference, weight, MED, AS prepend, next-hop self/unchanged, multipath |
| Route reflection | V | V | ? | V | V | V | V | V | Client, cluster ID, advertise additional paths, route server and next hop |
| RPKI | P | P | ? | P | V | V | ? | V | Validator endpoints, polling, source VRF, failure modes and origin validation policy |
| BGP monitoring | P | V | ? | P | V | V | V | V | BMP targets, pre/post policy, initial dump, VRF and timestamps |
| FlowSpec | P | P | ? | ? | P | P | P | P | Match components, address families, validation, actions and TCAM distribution |
| Link state | ? | V | ? | P | V | V | P | P | BGP-LS, topology export, traffic engineering attributes and policy |

## Multicast

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| IGMP and MLD | V | V | C | V | V | V | P | V | Version, source filters, joins, querier, timers, last member and groups |
| Snooping | P | P | ? | P | P | P | ? | P | VLAN overrides, static router ports, fast leave, querier and flooding |
| PIM | V | V | C | V | V | V | P | V | Sparse, dense, SSM, Bidir, RP mapping, BSR, Auto-RP, register and RPF |
| MSDP and anycast RP | V | V | C | V | V | V | ? | ? | Peers, mesh groups, SA filtering, RP fallback and source address |
| VPN multicast | P | P | C | P | P | P | ? | N | MDT, mVPN, ingress replication, P-tunnels and selective forwarding |

## Transport

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| MPLS forwarding | V | P | C | P | V | P | P | V | Label range, MTU, TTL, explicit/implicit null and forwarding state |
| LDP | V | V | ? | P | V | V | ? | V | Router ID, discovery, sessions, targeted peers, sync, label policy and timers |
| RSVP-TE | V | P | ? | H | V | P | ? | N | Affinity, FRR, tunnel paths, bandwidth, preemption, admission and priorities |
| L2VPN | V | P | C | P | T | P | ? | N | xconnect, pseudowire class, control word, redundancy and VPWS |
| VPLS | X | P | ? | H | V | P | ? | N | VFI, autodiscovery, split horizon, mesh and bridge-domain signaling |
| L3VPN | V | V | C | P | T | V | P | P | VRF label policy, RD/RT, MP-BGP, CE routing and VPN import/export |
| SR-MPLS | ? | P | ? | P | V | V | P | V | SRGB, local block, prefix/adjacency SID, IGP, mapping and MSD |
| SRv6 | ? | P | ? | P | V | V | P | V | Locator, micro-SID, endpoint behaviors, encapsulation, VPN service and MTU |
| SR policy and PCEP | ? | P | ? | P | V | V | ? | P | Color, binding SID, preference, segment lists, dynamic path and failover |
| Ethernet OAM | H | H | H | H | H | H | ? | ? | CFM maintenance levels, MEP, CCM, Y.1731 delay, loss and faults |

## Overlay

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| GRE and IP tunnels | V | V | C | P | V | V | P | V | Source/destination, key, keepalives, DF, tunnel VRF, IPv6 and PMTUD |
| DMVPN and NHRP | P | V | ? | ? | - | - | - | P | Hub/spoke, NHS, redirect, shortcut, multicast mapping and tunnel protection |
| VXLAN | H | P | ? | V | P | V | V | V | VTEP/NVE, source loopback, UDP port, VLAN/VNI, VRF/VNI, replication and flood lists. Classic IOS covers Catalyst 6500 campus LISP border and control-plane roles only |
| EVPN | ? | P | ? | V | V | V | P | V | Type 2/3/5, route targets, MAC mobility, symmetric/asymmetric IRB, E-Tree leaf scope and suppression |
| EVPN multihoming | ? | P | ? | P | V | P | P | P | ESI, DF election, aliasing, mass withdrawal and split horizon |
| DC interconnect | ? | P | ? | P | P | P | ? | ? | Multisite, border gateway, split horizon, VNI translation and storm control |
| LISP and fabric access | P | P | C | H | P | ? | - | - | EID, RLOC, map resolver/server, instance IDs and policy groups |
| OTV | X | P | ? | P | - | - | - | - | Join interface, internal VLAN, adjacency server and AED election |
| GENEVE and GRETAP | ? | ? | ? | H | ? | ? | ? | V | Encapsulation, bridge membership, UDP, learning, MTU and mappings. NX-OS covers only the GENEVE hardware setting at global and analytics scope. |

## Security

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Standard IPv4 ACLs | V | V | C | V | V | V | V | V | Numbered, named, wildcard, host, remark, sequence and ordered actions |
| Extended IPv4 ACLs | V | V | C | V | V | V | V | V | Protocols, object groups, ranges, fragments, flags, logging and time windows |
| IPv6 ACLs | V | V | C | V | V | V | V | V | Prefix, extension headers, ND/ICMPv6, ports, fragments and direction |
| MAC ACLs | P | P | ? | P | P | P | P | P | EtherType, VLAN, masks, port/VLAN ACLs, statistics and hardware resources |
| ACL bindings | P | P | C | P | P | P | P | V | Routed, bridged, management, control plane, ingress/egress and detach order |
| Control-plane policing | P | P | C | P | P | P | P | P | Class maps, system policies, ACL match, exception rates and punt paths |
| Firewall | P | V | C | ? | H | ? | ? | V | Zones, pairs, state, inspect, default actions, groups, logs, session timeouts, CGN TCP sequence checks and return filters |
| Threat and content policy | X | P | C | - | - | - | - | P | IDS/IPS, URL filtering, app classification, update feeds and inspection |
| MACsec policy | P | P | C | P | P | P | P | V | MKA, pre-shared key references, EAPoL mapping, cipher suite, SCI, confidentiality, tag visibility and replay |
| MACsec forwarding | H | H | H | H | H | H | H | P | Endpoint key rollover, peer fallback, encrypted packet counters, replay drops, line rate and separate tagged frame transit |
| IPsec and IKE | V | V | C | X | P | P | ? | V | v1/v2, proposals, selectors, profiles, certificate refs, VTI, NAT-T, DPD, rekey and OSPFv3 transport protection where applicable |
| Remote access | P | P | C | - | ? | - | - | V | IKEv2, TLS VPNs, user pools, split routing, accounting and policy |
| WireGuard | - | - | - | - | - | - | ? | V | Key references, endpoint, addresses, allowed IPs, MTU and persistent keepalive |
| OpenVPN and SSTP | - | - | - | - | - | - | - | V | Client/server, pool, PKI references, transport and tunnel options |
| TrustSec | H | H | C | H | H | ? | - | - | SGT classification, exchange, inline tagging, SGACL and counters |

## Access

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| BNG and service policies | P | P | ? | ? | P | ? | - | P | Dynamic templates, IPoE, DHCP sessions, subscriber QoS and accounting |

## QoS

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Classification | P | P | C | P | P | P | P | V | Class maps, match-any/all, ACL, DSCP, CoS, precedence, traffic class and metadata |
| Marking and trust | P | P | C | P | P | P | P | V | DSCP rewrite, CoS, MPLS EXP, maps, trust boundary and tunnel propagation |
| Policing | P | P | C | P | P | P | P | V | Single/two rate, burst, units, color actions, counters and service hierarchy |
| Shaping and scheduling | P | P | C | P | P | P | P | V | Hierarchy, weighted queues, priority, WFQ, rates, attachment and fairness |
| Buffers and WRED | H | H | H | H | H | H | H | P | Pool allocation, headroom, thresholds, ECN, color profiles and microbursts |
| Lossless Ethernet | H | H | ? | H | H | H | P | ? | PFC, watchdog actions and timers, link-wide pause, DCBX, ETS, RoCEv2 congestion and packet loss |
| TCAM and hardware profiles | H | H | ? | H | H | H | H | - | Region carving, ACL slices, scale templates, NPU limits, reload and exhaustion |

## SD-WAN

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Mode and onboarding | - | - | C | - | - | - | - | - | Controller mode, bootstrap, identity, system IP, site, organization and certificates |
| Controller connections | - | - | C | - | - | - | - | - | Manager, Controller, Validator, preferences, affinity and control connection state |
| Transport VPN | - | - | C | - | - | - | - | - | VPN 0 underlay, tunnels, colors, encapsulation, NAT, allow-service and restrict |
| Management VPN | - | - | C | - | - | - | - | - | VPN 512, management VRF, DNS, default route, SSH source and reachability |
| Service VPNs | - | - | C | - | - | - | - | - | Tenant VRFs, VLAN/subinterface, default route, NAT, DHCP and import/export |
| OMP | - | - | C | - | - | - | - | - | vRoutes, TLOCs, services, preferences, path limits, graceful restart and redistribution |
| TLOC extension | - | - | C | - | - | - | - | - | Physical and virtual extension, loopback transport, redundancy and path selection |
| Overlay BFD | - | - | C | - | - | - | - | - | Color timers, app route probes, loss, jitter, latency and tunnel failure |
| Application-aware routing | - | - | C | - | - | - | - | - | SLA classes, app lists, preferred colors, fallback, loss and restoration |
| Central control policy | - | - | C | - | - | - | - | - | Site/TLOC/prefix/VPN lists, sequence, direction, default action and activation |
| Central data policy | - | - | C | - | - | - | - | - | Service chaining, DIA, next-hop, DSCP, cflowd, topology and policy counters |
| Localized policy | - | - | C | - | - | - | - | - | Route policy, local ACL, QoS, object references and attachment |
| Device and feature templates | - | - | C | - | - | - | - | - | Variables, defaults, CLI add-on, preview, attach, rollback and drift |
| Configuration groups | - | - | C | - | - | - | - | - | Feature profiles, variable precedence, associated devices and deploy validation |
| Cloud and security integration | - | - | C | - | - | - | - | - | SIG, cloud on-ramp, tunnel services, tracker failover and entitlement |
| Redundancy and topology | - | - | C | - | - | - | - | - | Hub/spoke, regional, multitenant, service insertion, site failover and isolation |
| Application optimization | - | P | C | - | - | - | - | - | Standalone AppNav-XE WAAS policies, managed WAAS interception, AppQoE service nodes, TCP optimization, data redundancy elimination and clustering |
| Endpoint tracking | - | - | C | - | - | - | - | - | Named endpoint-tracker IP, DNS or API target, SLA parameters, Boolean lists and state changes. Autonomous object tracking is under Active probes |
| Underlay transport limits | - | - | C | - | - | - | - | - | Per-tunnel controller limits, port hopping, low-bandwidth and last resort circuit behavior |
| Device identity and location | - | - | C | - | - | - | - | - | Organization, site, system IP, overlay identity, geography and controller group assignment |

## Platform

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NX-OS feature activation | - | - | - | V | - | - | - | - | Feature dependencies, licensing, feature-set, VDC scope and removal ordering |
| IOS XR hierarchy | - | - | - | - | V | - | - | - | Admin versus XR, interface preconfigure, bundles, groups, inherit and commit model |
| EOS extensions | - | - | - | - | - | V | - | - | Daemon config, aliases, extensions, management API transport and config sessions |
| SONiC persistence | - | - | - | - | - | - | V | - | CONFIG_DB saved versus running, incremental patch, defaults, FRR split versus unified |
| SONiC ASIC namespaces | - | - | - | - | - | - | H | - | Front-end/back-end ASIC, VOQ, fabric, per-namespace config and synchronization |
| VyOS configuration tree | - | - | - | - | - | - | - | V | Set/delete, show commands, config.boot, groups, commit-confirm and rollback |
| VyOS VPP | - | - | - | - | - | - | - | P | Dataplane selection, NIC binding, XDP, cross-connect, interface mapping and isolation |
| SONiC counter polling | - | - | - | - | - | - | P | - | Flex counter groups, enable state, startup delay, polling interval, bulk size and ASIC support |

## Scale

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Device resource behavior | H | H | H | H | H | H | H | P | TCAM, FIB, MAC and neighbor limits, policy scale, latency, churn and exhaustion |
| Failure and upgrade behavior | P | P | C | P | P | P | P | P | Boot order, concurrent management, failover, restart, rollback and route convergence |

## Services

| Feature | IOS | XE | XE SD-WAN | NX-OS | XR | EOS | SONiC | VyOS | Variations to check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Voice and SIP | P | P | C | - | - | - | - | - | Dial peers, codec ordering, SIP registration, media binding and survivability |
| Application hosting | H | P | C | P | P | P | P | P | Resource allocation, virtual NICs, start policy and application attachment |
| TLS inspection | ? | P | C | - | - | - | - | ? | Trustpoint references, profile selection, exceptions and verification of consent. Autonomous XE partial coverage requires Manager-enrolled SD-Routing |
| Service insertion | - | P | C | - | - | - | - | - | Autonomous XE UTD traffic selection, redirect and failure action. Managed XE service chains, transport pairs, learning and health checks |
