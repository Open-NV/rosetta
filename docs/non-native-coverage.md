# Non-native coverage review

This review consolidates gaps whose available evidence is operational, host-side, product-scoped, or inconclusive. “Unknown” means the cited material did not establish portable native configuration. A specific release or platform may support the feature.

See the [operations index](../inventory/operations.md) for bounded diagnostic examples and their source files.

## Operational commands

| Platform | Inventory feature | Example and scope | Source |
| --- | --- | --- | --- |
| IOS XR | Boot and upgrade | `show install request` reports the install workflow on NCS 5500 IOS XR 7.11.x. It does not start an upgrade or establish boot variables. | [Cisco NCS 5500 system setup guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/system-setup/711x/configuration/guide/b-system-setup-cg-ncs5500-711x/workflow-additional-tasks.html) |
| IOS XR | Zero-touch provisioning | `show ztp information` is a read-only workflow check in the NCS 540 IOS XR 26.x guide. | [Cisco NCS 540 ZTP over LAG](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-setup/26xx/b-system-setup-cg-26xx-ncs540/ztp-over-lag.html) |
| SONiC | Boot and upgrade | `show boot` is implemented by upstream `sonic-utilities` as a call to `sonic-installer list`. | [sonic-utilities show command](https://github.com/sonic-net/sonic-utilities/blob/master/show/main.py) |
| SONiC | ICMP and path discovery | `ping 192.0.2.1` and `traceroute 192.0.2.1` are operational probes. The HLD also describes VRF-scoped Linux probes. | [SONiC VRF HLD](https://github.com/sonic-net/SONiC/blob/master/doc/vrf/sonic-vrf-hld.md) |
| EOS | Licensing | `show license` is a read-only license status query. License import depends on product and entitlement. | [Arista vEOS Router license management](https://www.arista.com/en/cg-veos-router/veos-router-license-management) |
| VyOS | Packet capture | `monitor traffic interface eth0` is an interactive diagnostic that continues until interrupted. It is not persistent capture configuration. | [VyOS CLI reference](https://docs.vyos.io/en/rolling/cli.html) |

## Host-side or deployment inputs

| Platform | Inventory feature | Evidence and boundary | Source |
| --- | --- | --- | --- |
| SONiC | Policy-based routing | sonic-net FRR documents PBR as FRR configuration translated into Linux policy rules and routes. The example in the research file is host/FRR CLI, not SONiC ConfigDB. Integration depends on the image. | [sonic-net FRR PBR](https://github.com/sonic-net/sonic-frr/blob/master/doc/user/pbr.rst) |
| SONiC | Event automation | Upstream ZTP is a boot-time system service that consumes provisioning data. This does not establish a general event-triggered ConfigDB feature. | [SONiC ZTP design](https://github.com/sonic-net/SONiC/blob/master/doc/ztp/ztp.md) |
| EOS | Zero-touch provisioning | EOS 4.37.1F describes boot-time provisioning with external DHCP and file services when the required startup files are absent. This is a bootstrap workflow rather than a safe setting for a configured lab instance. | [Arista initial switch access](https://www.arista.com/en/um-eos/eos-initial-switch-access) |
| VyOS | Zero-touch provisioning | Rolling cloud-init documentation describes first-boot user-data and seed media supplied by the cloud or hypervisor. Those are deployment inputs, not router ZTP settings. | [VyOS cloud-init](https://docs.vyos.io/en/rolling/automation/cloud-init.html) |
| NX-OS | DHCP server | Nexus 9000 NX-OS 10.7(x) documentation places the DHCP server process in Guest Shell or host-mode Docker. The native example is therefore empty. | [Cisco NX-OS DHCP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-dhcp.html) |

## Distribution-specific examples

The [Dell Enterprise SONiC CLI fixtures](sonic-distribution.md) cover IPv4 snooping, stateful DHCPv6 snooping and a PTP boundary clock on documented platforms. They provide separate evidence for that distribution. Upstream CONFIG_DB syntax and SyncE behavior remain open.

## Unknown or release-dependent coverage

| Platform | Inventory feature | What the source establishes | Source |
| --- | --- | --- | --- |
| SONiC | PTP and SyncE | The design index is not a release-specific portable ConfigDB example. Hardware, ASIC, PHY, and image support need qualification. | [SONiC design specs](https://github.com/sonic-net/SONiC/wiki/Design-Specs) |
| SONiC | Local users and RBAC | General SONiC/Linux context is documented, but this review did not verify a portable ConfigDB user/RBAC object. | [SONiC FAQ](https://github.com/sonic-net/SONiC/wiki/FAQ) |
| SONiC | File services | Application extensions can package services. The extension design does not provide a standard file-service ConfigDB schema. | [SONiC application extension HLD](https://github.com/sonic-net/SONiC/blob/master/doc/sonic-application-extension/sonic-application-extention-hld.md) |
| SONiC | Licensing | SONiC FAQ notes ASIC-vendor differences for SAI licensing. There is no universal SONiC license configuration example in the cited source. | [SONiC FAQ](https://github.com/sonic-net/SONiC/wiki/FAQ) |
| SONiC | NETCONF | A separate `sonic-netconf-server` repository exists. Its presence does not prove a default service or uniform image integration. | [sonic-netconf-server](https://github.com/sonic-net/sonic-netconf-server) |
| SONiC | NetFlow and IPFIX | The upstream IPFIX references concern internal telemetry or an open feature-extractor proposal; neither establishes a released, persistent community CONFIG_DB exporter. Do not transfer Dell distribution or host/FRR evidence to community SONiC. | [sonic-buildimage issue 27372](https://github.com/sonic-net/sonic-buildimage/issues/27372), [SONiC feature-extractor proposal](https://github.com/sonic-net/SONiC/issues/2447), [ConfigDB manual](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) |
| SONiC | DHCP snooping | The cited upstream issue tracks this feature; it does not document a released community ConfigDB schema. Vendor distribution examples are not treated as community syntax. | [SONiC DHCP snooping issue](https://github.com/sonic-net/SONiC/issues/2446) |
| SONiC | ARP inspection and IP source guard | The upstream YANG subgroup inventory does not provide the feature-specific native example needed here. | [SONiC YANG subgroup](https://github.com/sonic-net/SONiC/wiki/SONiC-YANG-Subgroup) |
| SONiC | Reverse path validation | No portable ConfigDB path was confirmed from the reviewed upstream model inventory. Linux or FRR behavior alone would not prove ASIC programming or persistent SONiC configuration. | [SONiC YANG subgroup](https://github.com/sonic-net/SONiC/wiki/SONiC-YANG-Subgroup) |
| SONiC | OSPFv3 | The [pinned VS run](../lab/sonic/split/interior/) started the packaged daemon directly, reached Full and verified IPv6 loopback reachability. Native startup, persistence and CONFIG_DB integration remain open. | [sonic-net FRR OSPFv3](https://github.com/sonic-net/sonic-frr/blob/master/doc/user/ospf6d.rst) |
| SONiC | IS-IS | The [pinned VS run](../lab/sonic/split/interior/) verified a directly started level 2 adjacency and IPv4 and IPv6 route recovery. The roadmap does not establish a native CONFIG_DB schema or service ownership. | [SONiC roadmap](https://github.com/sonic-net/SONiC/wiki/Sonic-Roadmap-Planning/fc180762166e75535836afd9e36e1ea0765a0051) |
| SONiC | Snooping | No community ConfigDB schema was confirmed for multicast IGMP snooping. | [SONiC YANG subgroup](https://github.com/sonic-net/SONiC/wiki/SONiC-YANG-Subgroup) |
| SONiC | SR-MPLS | The [packaged FRR dry run](../lab/sonic/segment/) accepted four experimental IS-IS SR fragments. The roadmap and parser results leave community CONFIG_DB ownership and forwarding unresolved. | [SONiC roadmap](https://github.com/sonic-net/SONiC/wiki/Sonic-Roadmap-Planning/fc180762166e75535836afd9e36e1ea0765a0051) |
| SONiC | Ethernet OAM | A platform and release-specific source is needed to establish hardware support and native configuration. | [SONiC YANG subgroup](https://github.com/sonic-net/SONiC/wiki/SONiC-YANG-Subgroup) |
| SONiC | GENEVE and GRETAP | No portable community ConfigDB path was confirmed. Linux tunnel capability would be host-level evidence only. | [SONiC YANG subgroup](https://github.com/sonic-net/SONiC/wiki/SONiC-YANG-Subgroup) |
| NX-OS | IGP fast reroute | The Nexus 9000 NX-OS 10.7(x) OSPF guide covers SPF tuning and BFD failure detection. It does not establish IGP LFA support or a product-wide exclusion. | [Cisco NX-OS OSPF guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) |
| NX-OS | FlowSpec | The reviewed Nexus 9000 NX-OS 10.7(x) BGP chapter did not provide FlowSpec syntax. That does not prove a product-wide exclusion. | [Cisco NX-OS BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) |
| EOS | CDP | Arista documents CDP/LLDP discovery packets in the scoped VM Tracer workflow. That does not establish generic CDP configuration. | [Arista VM Tracer](https://www.arista.com/en/um-eos/eos-vm-tracer) |
| EOS | NAT64 and NPTv6 | EOS 4.31.0F documents per-interface RFC 8781 PREF64 advertisement, which communicates a NAT64 prefix but does not establish translation. The current 4.37.1F IP NAT chapter likewise does not establish NAT64 or NPTv6 configuration. Keep this row open; IPv4 NAT and PREF64 are not substitutes. | [EOS 4.31.0F PREF64 TOI](https://www.arista.com/en/support/toi/eos-4-31-0f), [EOS 4.37.1F Data Plane Security](https://www.arista.com/en/um-eos/eos-data-plane-security) |
| VyOS | MSDP and anycast RP | The PIM guide documents static RP configuration. It does not establish MSDP or Anycast-RP syntax exposed by VyOS. | [VyOS PIM](https://docs.vyos.io/en/rolling/configuration/protocols/pim.html) |
| VyOS | NETCONF | Rolling automation documentation describes the HTTPS REST API and SSH/CLI automation, not a NETCONF server or configuration surface. REST API evidence does not resolve NETCONF; no product-wide exclusion is inferred. | [VyOS API](https://docs.vyos.io/en/rolling/automation/vyos-api.html), [VyOS automation collections](https://docs.vyos.io/en/rolling/automation/ansible-collections/index.html) |
| VyOS | Ethernet OAM | The reviewed rolling Ethernet and tunnel references do not establish CFM/Y.1731 MEP, CCM, or performance-measurement configuration. Generic Linux capability is not evidence of a VyOS-native OAM surface. | [VyOS Ethernet](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html), [VyOS tunnels](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) |

## Feature-definition mismatch

The IOS XR `ssh server v2` example counts toward SSH. The remote-access VPN row remains open. The [ASR 9000 BNG subscriber guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/bng/configuration/guide/b-bng-cg-asr9000-25xx/establishing-subscriber-sessions.html) describes subscriber tunneling outside this project’s Ethernet scope. Neither function proves that an XR device can terminate employee VPN clients and implement address pools and split routing. See the [Cisco IOS XR SSH server guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/secure-shell-fundamentals-and-configuration/configure-an-ssh-server.html)

## Switched LAN ports on a Catalyst edge router

The [Cisco module guide](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html) describes storm control on physical switch ports. The [module data sheet](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8300-series-edge-platforms/catalyst-8000-series-gigabit-ethernet-lan-wan-modules-ds.html) lists C-NIM-8T with Catalyst 8200/8300 and C-NIM-4X with 8300 from IOS XE 17.11.1. It identifies Manager 20.11 for those modules and 20.12 for C-NIM-8M. Verify the exact hardware and port mode.

The [autonomous XE hardware examples](../fixtures/hardware/iosxe.json) cover broadcast, multicast and unicast levels on three C-NIM-8T switched ports. Their thresholds are synthetic. Confirm the effective port rate and recovery action on an isolated module. A C8000V lacks that hardware. The managed profile continues to reject these autonomous inputs. For a managed router, first obtain the exact template or qualified command, check the rendered preview and verify the installed settings. Storm control, VLAN gateway behavior and IGMP snooping on that module remain open in the managed matrix.

## Scoped unsupported finding

| Platform | Inventory feature | Scope | Source |
| --- | --- | --- | --- |
| VyOS | VPLS | VyOS 1.5.x excludes MPLS L2VPN services. MPLS VPLS belongs to this service family. Check EVPN and local bridging separately. | [VyOS MPLS limitations](https://docs.vyos.io/en/1.5/configuration/protocols/mpls.html) and [RFC 4664](https://www.rfc-editor.org/rfc/rfc4664.html#section-3.1.2) |
| VyOS | PTP and SyncE | VyOS 1.5.x excludes standalone IEEE 1588. NTP over PTP carries NTP packets. The combined row stays unresolved pending evidence for SyncE. | [VyOS NTP](https://docs.vyos.io/en/1.5/configuration/service/ntp.html) |
| IOS XR | RESTCONF | NCS 5500 on 25.1.x–25.4.x lists RESTCONF as a future capability. | [Cisco NCS 5500 security guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/25xx/configuration/guide/b-system-security-cg-ncs5500-25xx.pdf#page=72) |
| IOS XR | RESTCONF | NCS 560 on 25.1.x–25.4.x lists RESTCONF as a future capability. | [Cisco NCS 560 security guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/system-security/25xx/b-system-security-cg-25xx-ncs560.pdf#page=85) |
| IOS XR | RESTCONF | NCS 540 on 24.1.x–24.4.x lists RESTCONF as a future capability. | [Cisco NCS 540 security guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-security/24xx/b-system-security-cg-24xx-ncs540/configuring-aaa-services.html) |

The inventory limitation applies to those releases. Re-evaluate other XR images before qualifying an inbound RESTCONF service. NETCONF, gNMI and outbound HTTPS bootstrap operations need their own tests.

The pinned [XR 24.2.1 RESTCONF YANG module](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xr/2421/Cisco-IOS-XR-man-restconf-cfg.yang) defines an agent presence flag and request limits. The [schema-only examples](../fixtures/schema/iosxr/) use [RFC 7951 section 6.9](https://www.rfc-editor.org/rfc/rfc7951.html#section-6.9) for the empty leaf. Each example represents a fragment. Omission of an enable leaf makes no claim about the state of a running device. The aggregate XR row retains a partial investigation plan to keep the vendor model discoverable alongside the three release limitations. No CLI, endpoint, deployment or native parser coverage is credited.

For exact offline replay, obtain the linked module at the pinned Git commit. Run the verifier from the checkout with Rosetta's Python environment. The verifier requires the source filename and checks its SHA-256 digest before loading it. It checks all four round trips and rejects six malformed or out-of-range values. It makes no network requests.

```sh
python tools/verify_xr_agent_schema.py /path/to/Cisco-IOS-XR-man-restconf-cfg.yang
```

## Similar commands that need separate qualification

- On the Catalyst 9500, the [IOS XE 17.17 external connectivity guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-17/configuration_guide/vxlan/b_1717_bgp_evpn_vxlan_9500_cg/configuring_evpn_vxlan_external_connectivity.html) covers the border VTEP handoff to an external network. Cisco also describes [multi-fabric EVPN multisite in NDFC](https://www.cisco.com/c/en/us/td/docs/dcn/ndfc/1212/configuration/fabric-controller/cisco-ndfc-fabric-controller-configuration-guide-1212/lan-fabrics.pdf#page=154). Before classifying IOS XE DC interconnect support, identify a matching Catalyst role, native configuration and release with the required split-horizon and VNI behavior. A controller diagram alone leaves those checks open.
- On Nexus 9000, the [NX-OS 9.3 command reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/command/reference/config/b_N9K_Config_Commands_93x/b_N9K_Config_Commands_93x_chapter_0110.html) places `fast-reroute` under traffic engineering and MPLS tunnel contexts. For IGP repair, look for an OSPF or IS-IS local repair command, the protected adjacency and an installed alternate. Test the failover separately.
- For managed IOS XE, the [schema leads](../inventory/qualification.md#schema-matches-with-unresolved-applicability) come from a shared native model. Require a supported Manager workflow, rendered preview and actual readback at the same release. Inspect the associated feature and device template as well as the device CLI.

## Interpreting unresolved coverage

An unknown cell stays in the [qualification backlog](../inventory/gaps.csv). The linked source in the evidence ledger identifies what was checked. Missing commands in one release, schema or container cannot establish a product-wide exclusion.

The [NCS 5500 IOS XR 26.x security guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/26xx/configuration/guide/b-system-security-cg-ncs5500-26xx.pdf#page=72) continues to describe RESTCONF as future work on that platform. Check device-side service support independently from the XR YANG schema. [Management IPsec](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/26xx/configuration/guide/b-system-security-cg-ncs5500-26xx/ipsec-management-traffic.html) addresses traffic to and from the router. A current remote-client VPN service still needs an identified platform, release and client configuration. No historical access-router profile is assumed.

For the managed XE profile, [controller-mode provisioning](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) requires its own onboarding trial. Use PnP or the documented bootstrap workflow. DHCP-based AutoInstall and classic ZTP can cause a mode change. A Manager API response cannot qualify the device RESTCONF endpoint. Cisco documents [Unified SRST 12.8 in controller mode](https://www.cisco.com/c/en/us/td/docs/voice_ip_comm/cusrst/requirements/guide/Unified_SRST_Platform_Protocol_Compatibility_Matrix.html) on eligible voice platforms. Keep that narrow test separate from general-purpose writes. Physical module inventory remains a chassis test. Switch stacking commands require a documented target.

For community SONiC, compare the [pinned table index](../inventory/schema/sonic.csv) with the target build before planning packet tests. The [IP tunnel model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tunnel.yang) is limited to IP-in-IP. The [EVPN design](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md) discusses tunnel status, which leaves CFM endpoints, loss and delay measurement unverified. [Multicast snooping](https://github.com/sonic-net/SONiC/issues/2528) and [DHCP snooping](https://github.com/sonic-net/SONiC/issues/2446) have separate upstream work. Keep vendor-specific examples under their named distribution. An [SCP file transfer](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md), [SDK licensing dependency](https://github.com/sonic-net/SONiC/wiki/FAQ) or [separately built NETCONF service](https://github.com/sonic-net/sonic-netconf-server) needs its own operational or packaging check before it can support a native configuration claim.
