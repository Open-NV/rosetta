# Deployment qualification gaps

**Broad rollout remains unqualified.** Use this report to select tests for a specific deployment. No row certifies every command form, a product family or a release.

[Open checks by platform and feature](gaps.csv) · [Operational examples](operations.md) · [Case IDs](matrix.csv) · [Lab plan legend](README.md) · [Image, scope and source](virtual-evidence.psv) · [Live trial results](../lab/README.md)

Across 212 feature families, we read back at least one setting on a virtual device for 166. We tested packet forwarding in software for 46 families. Each family counts once here, even if several operating systems passed. These checks leave other options, releases and hardware behavior open.

The table counts each platform and feature pair separately. The working set excludes only the N and – plans. It includes unresolved applicability and image exclusions so they stay visible. A virtual limitation leaves physical support open. The unresolved column overlaps the working set.

| Profile | Working set | Unresolved | Missing example | Native only | Typed example | Local readback | Control plane | Software forwarding | Negative history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 177 | 19 | 19 | 2 | 156 | 0 | 0 | 0 | 0 |
| [iosxe](platforms/iosxe.md) | 180 | 6 | 6 | 1 | 173 | 85 | 8 | 14 | 46 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 196 | 41 | 46 | 4 | 146 | 0 | 0 | 0 | 0 |
| [nxos](platforms/nxos.md) | 175 | 13 | 14 | 1 | 160 | 0 | 0 | 0 | 0 |
| [iosxr](platforms/iosxr.md) | 173 | 12 | 13 | 1 | 159 | 0 | 0 | 0 | 0 |
| [eos](platforms/eos.md) | 173 | 15 | 16 | 1 | 156 | 129 | 31 | 35 | 78 |
| [sonic](platforms/sonic.md) | 169 | 34 | 45 | 0 | 124 | 128 | 28 | 10 | 36 |
| [vyos](platforms/vyos.md) | 161 | 15 | 17 | 0 | 144 | 123 | 24 | 28 | 19 |
| Total | 1404 | 155 | 176 | 10 | 1218 | 465 | 91 | 87 | 179 |

Missing, native only and typed example partition the working set. The CSV indexes [SONiC PAC setup commands](../docs/sonic-pac.md), [SONiC host files](../docs/sonic-host.md), [IOS XR ZTP host files](../docs/iosxr-host.md), [EOS flash and USB ZTP inputs](../docs/eos-host.md), [VyOS cloud-init](../docs/vyos-cloud.md) and operational commands separately. These do not close a native configuration gap. A typed example requires a primary vector, a strict research fragment or a hardware/controller fragment with a typed round trip. The [platform pages](README.md#platform-and-image-references) count hardware/controller cases separately as plans. [Native only](../docs/audit.md#what-to-do-if-the-file-is-unsupported) includes separate checks for operations, transactions and Controller policies as well as deliberate rejections. Some cases in a family can remain unsupported even when one is typed.

A `local-operation` observation records a diagnostic command with a measured result. Check the linked evidence for the exact operation. A one-time command can work even when there is no corresponding saved setting. These observations leave the primary example, configuration readback and forwarding counts unchanged.

- [iosxe · Syslog](platforms/iosxe.md) · [source rows 1140 1181 1911 1912 1918 1919 1920 1921 1934 1959 1984](virtual-evidence.psv)
- [iosxe · SNMP](platforms/iosxe.md) · [source rows 1335 1911 1912 1918 1919 1920 1921 1934 1959 1984](virtual-evidence.psv)
- [iosxe · Packet capture](platforms/iosxe.md) · [source rows 1087 1400 1424 1425 1427 1902 1903](virtual-evidence.psv)
- [eos · Zero-touch provisioning](platforms/eos.md) · [source rows 390 1576 1577 1578](virtual-evidence.psv)
- [eos · Licensing](platforms/eos.md) · [source rows 1760 1761 1762 1763 1765 1766](virtual-evidence.psv)
- [eos · Syslog](platforms/eos.md) · [source rows 907 908 909 910 911 912 1119 1120 1910 1915](virtual-evidence.psv)
- [eos · SNMP](platforms/eos.md) · [source rows 922 1330 1331 1332 1910 1915](virtual-evidence.psv)
- [eos · MACsec policy](platforms/eos.md) · [source rows 1458 1460 1461 1462 1463 1558 1559 1690 1693 1694 1696 1697 1760 1764 1765 1766 1767 1888](virtual-evidence.psv)
- [sonic · ICMP and path discovery](platforms/sonic.md) · [source rows 753 756 861 1365 1366 1406 1407 1684 1686 1710 1721 1797](virtual-evidence.psv)
- [vyos · Packet capture](platforms/vyos.md) · [source rows 1225 1231 1236 1364 1772](virtual-evidence.psv)

Each unresolved row has a [proposed acceptance check](qualification-targets.psv) and a platform-specific prerequisite in the CSV and explorer. A single-image test checks configuration. A peer test may use a host, protocol implementation or external service alongside one guest. A physical test targets behavior a software image cannot establish. For managed XE, every path also requires a matching Controller and enrolled device. These proposals leave applicability unresolved.

The supplemental_files column identifies [IPv4 VRRP translations](../docs/openconfig-vrrp.md), [DHCP address selection examples](../docs/dhcp-address-selection.md), [managed C8000V upgrade plans](../fixtures/supplements/iosxe-sdwan-upgrade.json), [C-NIM storm control candidates](../docs/managed-cnim-storm-control.md), [C-NIM DHCP snooping candidates](../docs/managed-cnim-snooping.md), [EOS VM Tracer port settings](../docs/cdp-filters.md#what-the-arista-image-did), [IOS XE Ethernet over GRE examples](../docs/iosxe-eogre.md), [SM-X local SPAN examples](../fixtures/supplements/iosxe-smx-span.json), [Cisco EPC procedure models](../docs/cisco-ethernet-capture.md), [VyOS packet capture procedures](../docs/vyos-monitor-traffic.md), [VyOS filter and port controls](../docs/vyos-ethernet-protection-limits.md) and [SONiC proposal rejection cases](../fixtures/proposals/sonic/vlan-stacking/README.md). These supplements receive no primary configuration credit. The remaining supplemental CSV columns point to [MACsec policy variants](../docs/macsec-variants.md), [standalone Controller policy files](../docs/controller-policy.md), [Manager preview examples](../fixtures/manager/), [Cyber Vision profiles and bindings](../docs/cybervision.md), vendor-specific SONiC CLI examples under [distribution fixtures](../fixtures/distribution/) and FRR files for [RIP](../docs/frr-rip.md), [OSPFv3, IS-IS and PBR](../docs/frr-split.md), [FlowSpec, BGP-LS and an RPKI rejection](../lab/sonic/split/bgp/), [IS-IS local repair](../lab/sonic/split/lfa/) or [experimental IS-IS SR-MPLS](../lab/sonic/segment/). Distribution examples remain separate from upstream SONiC CONFIG_DB evidence, readbacks and support claims. These files include negative cases. Their presence alone gives no readback credit. The [RIP partners](../lab/sonic/rip/partner/), [OSPFv3 and IS-IS endpoints](../lab/sonic/split/interior/) and [PBR transit test](../lab/sonic/split/pbr/) used the packaged daemons directly. Their readbacks and route checks leave native SONiC integration open. The local-reachability filter records endpoint replies separately from transit forwarding. It adds no forwarding credit. Use the linked tests to check the expected outcome.

Local columns overlap each other and the example counts. A local syntax check exercises the packaged CLI parser only and leaves native device support open. An incomplete lab attempt records a reached step or timeout and contributes no readback. A local commit alone leaves readback open. Software forwarding covers measured traffic on a virtual link and leaves hardware validation open. A configuration readback may be limited to a database row. A control-plane check may cover just one peer and family. Negative history retains mismatches and rejections even after later trials succeed. Evidence lines point to the original records. A readback from one example and a typed result from another cannot be combined into an end-to-end claim.

## Examples outside normal device configuration

The Native only column includes commands that have their own checks and examples that record a limitation. Follow a feature link for the evidence.

| Platform | Feature | Kind | What we know |
|---|---|---|---|
| eos | [Configuration transactions](../docs/eos-session.md) | Separate workflow | Virtual EOS showed how a stale session can erase another edit. We also tested timed rollback and confirmation. |
| ios | [OTV](hardware.md#ios-lab-iosv-otv-unsupported-command) | Negative example | The IOSv lab image excludes OTV. The IOS XE examples apply to a different system. |
| ios | [Packet capture](../docs/cisco-ethernet-capture.md) | Separate workflow | Rosetta reads the capture setup. The target router still needs to run it. |
| iosxe | [Packet capture](../docs/capture-plan.md) | Separate workflow | The 8000V counted nine matches and excluded twelve controls. One extra parameter remains unidentified. |
| iosxe_sdwan | [Central data policy](../docs/controller-policy.md) | Separate workflow | Rosetta checks the Controller policy separately. We still need to verify its effect on the edge. |
| iosxe_sdwan | [Configuration transactions](../tests/opennv/test_sdwan_session.py) | Separate workflow | Rosetta tracks pending and committed changes. Manager and device results still need comparison. |
| iosxe_sdwan | [Packet capture](../tests/opennv/test_capture_plan.py) | Separate workflow | Rosetta checks inline filters, service ports, ACLs and class maps. An onboarded router still needs to run them. |
| iosxe_sdwan | [Reverse path validation](../docs/managed-urpf.md) | Negative example | This example reproduces a reported issue. We need an approved command and proof the edge keeps it. |
| iosxr | [Configuration transactions](../tests/opennv/test_session.py) | Separate workflow | Rosetta tracks an explicit commit. The router still needs to confirm what changed. |
| nxos | [Configuration transactions](../docs/change-marker.md#nx-os-checkpoint-creation) | Separate workflow | Rosetta reads a checkpoint command and rejects the invalid name. Actual rollback remains unverified. |

## SONiC distribution examples

Rosetta also checks 147 examples from specific SONiC distributions. A distribution can have a CLI command even when the community switch has no matching CONFIG_DB setting. These examples are counted separately from the primary table. See the [distribution guide](../docs/sonic-distribution.md) and [offline replay instructions](../docs/snippet-replay.md).

| Distribution | Feature | Examples and assumptions |
|---|---|---:|
| AsterNOS | ARP inspection and IP source guard | [18](../fixtures/distribution/sonic-asternos-source-guard.json) |
| AsterNOS | IPv6 first-hop security | [21](../fixtures/distribution/sonic-asternos-raguard.json) |
| AsterNOS | QinQ and EVC | [14](../fixtures/distribution/sonic-asternos-qinq.json) |
| AsterNOS | RIP and RIPng | [5](../fixtures/distribution/sonic-asternos-rip.json) |
| AsterNOS | Reverse path validation | [3](../fixtures/distribution/sonic-asternos.json) |
| Dell Enterprise SONiC | DHCP snooping | [2](../fixtures/distribution/sonic-dell.json) |
| Dell Enterprise SONiC | OSPFv3 | [21](../fixtures/distribution/sonic-dell-ospfv3.json) |
| Dell Enterprise SONiC | PTP and SyncE | [2](../fixtures/distribution/sonic-dell.json) |
| Dell Enterprise SONiC | PoE | [13](../fixtures/distribution/sonic-dell-poe.json) |
| Micas | DHCP snooping | [16](../fixtures/distribution/sonic-micas.json) |
| Supermicro | Snooping | [32](../fixtures/distribution/sonic-supermicro.json) |

## Schema matches with unresolved applicability

25 unresolved pairs have a [pinned search result](schema/feature-paths.csv). A related path can refer to a different function or an unavailable shared feature. The original lab plans and evidence grades remain unchanged. See [coverage limits](../docs/non-native-coverage.md) for examples.

| Platform | Feature and source | Matched path | Next check |
|---|---|---|---|
| iosxe_sdwan | [VTP and DTP](schema/search.md#match-iosxe_sdwan-vtp-and-dtp) | `native/vtp/file` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Storm control](schema/search.md#match-iosxe_sdwan-storm-control) | `native/interface/SM/storm-control/action/trap` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [DHCP snooping](schema/search.md#match-iosxe_sdwan-dhcp-snooping) | `native/ip/dhcp/snooping` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [ARP inspection and IP source guard](schema/search.md#match-iosxe_sdwan-arp-inspection-and-ip-source-guard) | `native/ip/arp/inspection/vlan` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Global IPv4 routing](schema/search.md#match-iosxe_sdwan-global-ipv4-routing) | `native/ip/routing/protocol/purge/interface` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [FHRP GLBP](schema/search.md#match-iosxe_sdwan-fhrp-glbp) | `native/interface/Vlan/glbp/range/name` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Carrier-grade NAT](schema/search.md#match-iosxe_sdwan-carrier-grade-nat) | `native/ip/nat/settings/mode/cgn` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [IS-IS](schema/search.md#match-iosxe_sdwan-is-is) | `native/router/isis/vrf` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [IGP fast reroute](schema/search.md#match-iosxe_sdwan-igp-fast-reroute) | `native/router/ospf/fast-reroute/keep-all-paths` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Route reflection](schema/search.md#match-iosxe_sdwan-route-reflection) | `native/router/bgp/bgp/cluster-id` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [RPKI](schema/search.md#match-iosxe_sdwan-rpki) | `native/route-map/route-map-seq/match/rpki/valid` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [FlowSpec](schema/search.md#match-iosxe_sdwan-flowspec) | `native/route-map/route-map-seq/match/ip/flowspec/src-pfx/access-list` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Snooping](schema/search.md#match-iosxe_sdwan-snooping) | `native/ip/igmp/snooping/l2-entry-limit` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [LDP](schema/search.md#match-iosxe_sdwan-ldp) | `native/mpls/ldp/enable2/nsr` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [RSVP-TE](schema/search.md#match-iosxe_sdwan-rsvp-te) | `native/ip/rsvp/authentication/type` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [SR-MPLS](schema/search.md#match-iosxe_sdwan-sr-mpls) | `native/segment-routing/mpls/shutdown` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [SR policy and PCEP](schema/search.md#match-iosxe_sdwan-sr-policy-and-pcep) | `native/segment-routing/traffic-eng/policy/name` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [DMVPN and NHRP](schema/search.md#match-iosxe_sdwan-dmvpn-and-nhrp) | `native/nhrp/G-Ach/type` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [VXLAN](schema/search.md#match-iosxe_sdwan-vxlan) | `native/vxlan/gpe-tunnel-udp-port` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [EVPN](schema/search.md#match-iosxe_sdwan-evpn) | `native/l2vpn/evpn_cont/evpn/replication-type/p2mp` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [EVPN multihoming](schema/search.md#match-iosxe_sdwan-evpn-multihoming) | `native/interface/HundredGigE/evpn/ethernet-segment/es-value` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [OTV](schema/search.md#match-iosxe_sdwan-otv) | `native/otv/site-identifier` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [MAC ACLs](schema/search.md#match-iosxe_sdwan-mac-acls) | `native/mac/access-list/extended/id` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxr | [VTP and DTP](schema/search.md#match-iosxr-vtp-and-dtp) | `interfaces/interface/l2transport/l2protocol/vtp/experimental/mpls-experimental-bits` | Distinguish transport marking from a local domain or trunk negotiation. |
| vyos | [PTP and SyncE](schema/search.md#match-vyos-ptp-and-synce) | `service/ntp/ptp/port` | Check the clock role and physical synchronization separately from NTP transport. |

## Before using a target configuration

1. Identify model, line card, release, license, controller version and role. Review every relevant unknown, exclusion and recorded failure.
2. Run [the private audit](../docs/audit.md) on sanitized representative full configurations. Compare the complete result, defaults, references, command order and any rejected stanzas. Stop if the intended configuration would lose data.
3. Check a supported lab image or device with a known recovery path. Save redacted input, preview, warnings, running and saved configuration, actual state after restart, negative cases and rollback evidence.
4. Test the intended behavior with peers and traffic. Include failure, scale and recovery. For [MACsec](../docs/macsec.md), verify key rollover, fail-closed behavior and counters on both physical ports without recording key material.
5. Require an independent review and a deployment-specific canary with explicit abort thresholds before wider use. This offline project does not authorize or carry out a rollout.

Regenerate with `make inventory`. CI checks the exact generated files. Gaps represent missing evidence in these collections. A manual review must resolve deployment qualification for the chosen targets.
