# Deployment qualification gaps

**Broad rollout remains unqualified.** Use this report to select tests for a specific deployment. No row certifies every command form, a product family or a release.

[Open checks by platform and feature](gaps.csv) · [Operational examples](operations.md) · [Case IDs](matrix.csv) · [Lab plan legend](README.md) · [Image, scope and source](virtual-evidence.psv) · [Live trial results](../lab/README.md)

Across 211 feature families, we read back at least one setting on a virtual device for 165. We tested packet forwarding in software for 36 families. Each family counts once here, even if several operating systems passed. These checks leave other options, releases and hardware behavior open.

The table counts each platform and feature pair separately. The working set excludes only the N and – plans. It includes unresolved applicability and image exclusions so they stay visible. A virtual limitation leaves physical support open. The unresolved column overlaps the working set.

| Profile | Working set | Unresolved | Missing example | Native only | Typed example | Local readback | Control plane | Software forwarding | Negative history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [ios](platforms/ios.md) | 176 | 21 | 21 | 2 | 153 | 0 | 0 | 0 | 0 |
| [iosxe](platforms/iosxe.md) | 179 | 7 | 8 | 1 | 170 | 81 | 7 | 5 | 41 |
| [iosxe_sdwan](platforms/iosxe_sdwan.md) | 196 | 44 | 49 | 4 | 143 | 0 | 0 | 0 | 0 |
| [nxos](platforms/nxos.md) | 175 | 13 | 14 | 1 | 160 | 0 | 0 | 0 | 0 |
| [iosxr](platforms/iosxr.md) | 173 | 15 | 16 | 1 | 156 | 0 | 0 | 0 | 0 |
| [eos](platforms/eos.md) | 173 | 16 | 18 | 1 | 154 | 122 | 24 | 25 | 65 |
| [sonic](platforms/sonic.md) | 169 | 40 | 46 | 0 | 123 | 122 | 10 | 5 | 19 |
| [vyos](platforms/vyos.md) | 161 | 15 | 17 | 0 | 144 | 122 | 15 | 20 | 14 |
| Total | 1402 | 171 | 189 | 10 | 1203 | 447 | 56 | 55 | 139 |

Missing, native only and typed example partition the working set. The CSV indexes [SONiC PAC setup commands](../docs/sonic-pac.md), [SONiC host files](../docs/sonic-host.md), [IOS XR ZTP host files](../docs/iosxr-host.md), [EOS USB ZTP inputs](../docs/eos-host.md), [VyOS cloud-init](../docs/vyos-cloud.md) and operational commands separately. These do not close a native configuration gap. A typed example requires a primary vector, a strict research fragment or a hardware/controller fragment with a typed round trip. The [platform pages](README.md#platform-and-image-references) count hardware/controller cases separately as plans. [Native only](../docs/audit.md#what-to-do-if-the-file-is-unsupported) includes separate checks for operations, transactions and Controller policies as well as deliberate rejections. Some cases in a family can remain unsupported even when one is typed.

A `local-operation` observation records a diagnostic command with a measured result. Check the linked evidence for the exact operation. A one-time command can work even when there is no corresponding saved setting. These observations leave the primary example, configuration readback and forwarding counts unchanged.

- [sonic · ICMP and path discovery](platforms/sonic.md) · [source rows 753 756 861 1365 1366 1406 1407](virtual-evidence.psv)
- [vyos · Packet capture](platforms/vyos.md) · [source rows 1225 1231 1236 1364](virtual-evidence.psv)

Each unresolved row has a [proposed acceptance check](qualification-targets.psv) and a platform-specific prerequisite in the CSV and explorer. A single-image test checks configuration. A peer test may use a host, protocol implementation or external service alongside one guest. A physical test targets behavior a software image cannot establish. For managed XE, every path also requires a matching Controller and enrolled device. These proposals leave applicability unresolved.

The supplemental_files column identifies [DHCP address selection examples](../docs/dhcp-address-selection.md), [managed C8000V upgrade plans](../fixtures/supplements/iosxe-sdwan-upgrade.json), [C-NIM storm control candidates](../docs/managed-cnim-storm-control.md), [C-NIM DHCP snooping candidates](../docs/managed-cnim-snooping.md), [IOS XE Ethernet over GRE examples](../docs/iosxe-eogre.md), [SM-X local SPAN examples](../fixtures/supplements/iosxe-smx-span.json), [Cisco EPC procedure models](../docs/cisco-ethernet-capture.md), [VyOS packet capture procedures](../docs/vyos-monitor-traffic.md), [VyOS filter and port controls](../docs/vyos-ethernet-protection-limits.md) and [SONiC proposal rejection cases](../fixtures/proposals/sonic/vlan-stacking/README.md). These supplements receive no primary configuration credit. The remaining supplemental CSV columns point to [MACsec policy variants](../docs/macsec-variants.md), [standalone Controller policy files](../docs/controller-policy.md), [Manager preview examples](../fixtures/manager/), [Cyber Vision profiles and bindings](../docs/cybervision.md), vendor-specific SONiC CLI examples under [distribution fixtures](../fixtures/distribution/) and FRR files for [RIP](../docs/frr-rip.md), [OSPFv3, IS-IS and PBR](../docs/frr-split.md) or [experimental IS-IS SR-MPLS](../lab/sonic/segment/). Distribution examples remain separate from upstream SONiC CONFIG_DB evidence, readbacks and support claims. These files include negative cases. Their presence alone gives no readback credit. The [RIP partners](../lab/sonic/rip/partner/), [OSPFv3 and IS-IS endpoints](../lab/sonic/split/interior/) and [PBR transit test](../lab/sonic/split/pbr/) used the packaged daemons directly. Their readbacks and route checks leave native SONiC integration open. The local-reachability filter records endpoint replies separately from transit forwarding. It adds no forwarding credit. Use the linked tests to check the expected outcome.

Local columns overlap each other and the example counts. A local syntax check exercises the packaged CLI parser only and leaves native device support open. An incomplete lab attempt records a reached step or timeout and contributes no readback. A local commit alone leaves readback open. Software forwarding covers measured traffic on a virtual link and leaves hardware validation open. A configuration readback may be limited to a database row. A control-plane check may cover just one peer and family. Negative history retains mismatches and rejections even after later trials succeed. Evidence lines point to the original records. A readback from one example and a typed result from another cannot be combined into an end-to-end claim.

## Schema matches with unresolved applicability

29 unresolved pairs have a [pinned search result](schema/feature-paths.csv). A related path can refer to a different function or an unavailable shared feature. The original lab plans and evidence grades remain unchanged. See [coverage limits](../docs/non-native-coverage.md) for examples.

| Platform | Feature and source | Matched path | Next check |
|---|---|---|---|
| iosxe_sdwan | [Ethernet pause](schema/search.md#match-iosxe_sdwan-ethernet-pause) | `native/interface/Ethernet/flowcontrol/send` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Link detection](schema/search.md#match-iosxe_sdwan-link-detection) | `native/track/tracked-object/carrier-delay` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [VTP and DTP](schema/search.md#match-iosxe_sdwan-vtp-and-dtp) | `native/vtp/file` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
| iosxe_sdwan | [Private VLAN](schema/search.md#match-iosxe_sdwan-private-vlan) | `native/interface/Vlan/private-vlan/mapping` | Verify qualified CLI, Manager preview and the onboarded device on the same release. |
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
| iosxr | [LISP and fabric access](schema/search.md#match-iosxr-lisp-and-fabric-access) | `router/bgp/as/address-families/address-family/redistribute/lisp/metric` | Check endpoint configuration independently of BGP redistribution. |
| vyos | [PTP and SyncE](schema/search.md#match-vyos-ptp-and-synce) | `service/ntp/ptp/port` | Check the clock role and physical synchronization separately from NTP transport. |

## Before using a target configuration

1. Identify model, line card, release, license, controller version and role. Review every relevant unknown, exclusion and recorded failure.
2. Run [the private audit](../docs/audit.md) on sanitized representative full configurations. Compare the complete result, defaults, references, command order and any rejected stanzas. Stop if the intended configuration would lose data.
3. Check a supported lab image or device with a known recovery path. Save redacted input, preview, warnings, running and saved configuration, actual state after restart, negative cases and rollback evidence.
4. Test the intended behavior with peers and traffic. Include failure, scale and recovery. For [MACsec](../docs/macsec.md), verify key rollover, fail-closed behavior and counters on both physical ports without recording key material.
5. Require an independent review and a deployment-specific canary with explicit abort thresholds before wider use. This offline project does not authorize or carry out a rollout.

Regenerate with `make inventory`. CI checks the exact generated files. Gaps represent missing evidence in these collections. A manual review must resolve deployment qualification for the chosen targets.
