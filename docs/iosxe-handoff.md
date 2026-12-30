# Autonomous IOS XE Ethernet handoff

The [candidate configuration](../fixtures/devices/iosxe-handoff/candidate.cfg) combines management settings, dual-stack Ethernet, first-hop redundancy, multicast, routing and a multipoint GRE hub. It is a synthetic parser input. It contains unfiltered route export, a PBR attachment, active protocol settings and an unprotected tunnel. Keep the lab isolated.

## What to compare

- The [expected model](../fixtures/devices/iosxe-handoff/model.json) preserves the scope of 54 settings under 13 distinct headers or at global level. The two passive defaults belong to different protocols. The interface policy references a route map and an ACL, while the two transport filters remain unattached.
- The [fixed probe](../lab/c8000v/handoff.psv) records an identifier, parent, command and optional expected spelling. An empty final field requests the submitted spelling. The IPv6 ACL comparison expects uppercase hexadecimal digits. The serial reader compares selected lines within a parent. It cannot establish their order or the absence of other lines.
- The [offline changes](../fixtures/devices/iosxe-handoff/changes.json) identify one replacement per row where applicable. An empty string means to test removal only. [Regression tests](../tests/opennv/test_iosxe_handoff_device.py) check 45 changed values and remove each of the 54 settings independently. Ten removals leave incomplete sections. These must yield `unavailable`. The remaining 44 omissions must compare as `different`.
- Comparing the complete candidate to the expected CLI spelling gives equivalent models. Nine review items remain. The test checks them independently of whether the model can round-trip.

## Configuration choices

Rows reference the [typed examples](../fixtures/typed/iosxe.json) and [documentation examples](../fixtures/research/iosxe.json). Several settings are adapted to use the guest's two private Ethernet ports. The IDs identify related fragments, including fragments used only in part.

| Probe IDs | Related examples | Choice in this plan |
|---|---|---|
| `resolver`, `host` | `resolver-0`, `iosxe-dns-forwarding` | One name server and a static host entry. No lookup result is requested. |
| `clock`, `ntp`, `syslog` | `iosxe-system-clock-ntp`, `ntp-prefer`, `log-errors` | Use LAB with a positive two-hour and thirty-minute offset, a preferred synthetic server and error-level logging. |
| `ssh`, `discovery` | `ssh-version`, `discovery-global` | Version and discovery toggles only. No user, key or line configuration. |
| `routing4`, `routing6`, `icmp` | `routing4-1`, `routing6-1`, `icmp-general` | Check explicit routing commands and ICMP rate limiting. Defaults may be suppressed on readback. |
| `archive-path`, `archive-count` | `iosxe-archive-bootflash-periodic` | Leave out the periodic timer and never initiate an archive or restore. |
| `std4`, `ext4`, `ext6` | `iosxe-acl-standard-sequenced-wildcard`, `acl4-transport-1`, `acl6-transport-1` | Keep one standard permit, resequenced to 10, and two independent UDP denies. This original run did not test enforcement. See the [later traffic test](#ipv6-filtering-on-two-ethernet-ports). |
| `pbr-acl`, `pbr-match`, `pbr-next`, `pbr-binding` | `pbr-ipv4-direct`, `pbr-binding-ipv4` | Add the PARTNERS selector, match it in RELAY, select a next hop and attach the policy on GigabitEthernet1. |
| `loopback`, `port4`, `port6` | `iosxe-autonomous-dmvpn-mgre-spoke`, `address-24`, `address-64` | Use a separate /32 for Loopback0 and documentation addresses on the Ethernet port. |
| `multicast`, `rp`, `pim`, `igmp-version`, `igmp-interval` | `pim-static-rp-10`, `iosxe-pim-rp`, `iosxe-igmp-version` | A global RP and interface-scoped PIM sparse mode and IGMPv3 on GigabitEthernet1. |
| `msdp-peer`, `msdp-id` | `iosxe-msdp-peer` | Use Loopback0 for the configured peer and originator. |
| `nd-interval`, `nd-life`, `helper`, `vrrp`, `redirect` | `iosxe-nd-advertisement-window`, `iosxe-dhcp-relay`, `vrrp-1`, `icmp-interface-redirects-off-unreachables-omitted` | Use a routed Ethernet interface for the advertisement window, helper, virtual IPv4 gateway and ICMP redirect suppression. |
| `dhcp6` | `iosxe-address-client-v6-rapid` | Use GigabitEthernet2 for rapid commit and leave it isolated. |
| `eigrp-network`, `eigrp-passive` | `iosxe-eigrp-classic-passive` | AS 64512 with no active exception. |
| `ospf-id`, `ospf-backbone`, `ospf-branch`, `ospf-stub`, `ospf-passive`, `ospf-spf` | `iosxe-ospf-multiple-area-membership`, `iosxe-ospf-stub-and-nssa`, `ospf-passive-exception`, `ospf-spf-throttle-handoff` | Use process 10, area 0, a stub area with summary suppression, passive default and explicit SPF scheduling. |
| `bfd`, `redistribution`, `link-state` | `iosxe-bfd-ospf`, `redistribute-unfiltered-static`, `iosxe-link-state-implicit` | Use OSPF process 10, no static route or route map for export and no collector. |
| `isis-net`, `isis-metric` | `iosxe-isis` | NET and wide metrics only. No interface participates. |
| `hub-ip`, `hub-source`, `hub-mode`, `hub-network`, `hub-map`, `hub-redirect` | `iosxe-dmvpn-mgre-hub-ethernet` | Tunnel210 uses GigabitEthernet1 as the source. No IPsec, spoke registration or peer traffic. |

## Review boundaries

[IOS XE SPF scheduling](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iro-short-path-0.html) controls how recalculation responds to repeated changes. The [command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-xe-3se-3850-cr-book.pdf#page=133) supplies the 1–600000 millisecond bounds. Rosetta additionally requires start ≤ hold ≤ maximum in this subset. This ordering is a modeling assumption. Omission preserves the absence of a configured value. Verify the running timers and convergence on each release.

[Route export](redistribution.md) requires separate policy review. The unfiltered form retains an explicit marker. Removing a route map from the JSON cannot silently produce this export.

The negative LLDP variant uses `no lldp run` as documented for [classic IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960cx_3650cx/software/release/15-2_6_e/configuration_guide/b_1526e_consolidated_3560cx_2960cx_cg.pdf#page=117), [autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/application-services/b-application-services/m_ce-lldp-multivend.html) and [EOS](https://www.arista.com/en/um-eos/eos-link-layer-discovery-protocol). The model distinguishes a negative setting from an omitted setting. The guest plan requests only the positive form.

## Lab follow-up

Confirm [virtual Ethernet numbering](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/map-network-interfaces-to-vm-network-interfaces/map-network-interfaces-to-vm-interfaces.html) first. In a dedicated topology, test name resolution, NTP synchronization, logging delivery, SSH negotiation, discovery, leases, relay paths, VRRP transition and return, and route policy decisions with both permitted and disallowed sources. Verify multicast joins and forwarding, MSDP source advertisements, adjacencies, BFD transitions, route export and withdrawal, and NHRP registration with a compatible peer. Repeat after rollback and reload. Review IPsec and filtering separately before using any real WAN.

See the Cisco references for [time settings](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_bsm-time-calendar-set.html), [ACL definitions](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-create-ip-apply-0.html), [multicast and MSDP](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_msdp_im_pim_sim.html), [EIGRP](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_ire-enhanced-igrp.html) and [DMVPN](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-conn-dmvpn-dmvpn-0.html).

## Investigating a missing line

The [documented alternatives](../fixtures/devices/iosxe-handoff/documented-variants.json) are offline changes. None of the following variations were submitted to a guest in this experiment.

- Cisco's [IGMP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-multicast/b-ip-multicast/m_imc_customizing_igmp-0.html) includes a `distributed` multicast-routing form. Treat this as a different configuration. Check availability and forwarding support on the intended product.
- The [OSPF link-state export example](cisco-link-state.md) sets an explicit instance ID and throttle interval. A successful parse cannot establish that a given image includes the command.
- Cisco's [DMVPN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/security-vpn/security-vpn/m_sec-conn-dmvpn-dmvpn-0.html) notes a change to the default for dynamic multicast mapping with IOS XE Denali 16.3. This is a possible explanation for an omitted positive line. The [command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i4.html) documents the negative form. Rosetta keeps the enabled, explicitly disabled and unspecified states distinct for classic IOS and autonomous XE. Never issue a negative command merely to test whether a default was suppressed on a working device.

## Offline capture replay

The stored projection contains only fixed command IDs, recognized prompt outcomes and presence bits. `accepted` means the expected prompt returned without a recognized error. It carries no readback credit on its own. The first launcher did not classify two diagnostic prefixes, `% Command rejected` and `% Invalid command`. The next launcher includes both. The saved projections cannot identify unrecognized diagnostics retrospectively.

To reconstruct selected lines from the first capture, run these commands in the repository root.

```sh
base=fixtures/captures/iosxe/c8000v-handoff
python -m lab.c8000v.handoff_report "$base/trial-1/projection.txt" --selected
```

The reconstructed text contains only repeated selections from a clean baseline in plan order. The original CLI order, other configuration, service state and operational defaults are unknown. A partial projection may also omit required dependencies. Never use reconstructed text as a replacement configuration.

## Catalyst 8000V 17.18.05 results

**29 of 54 settings matched under their intended parents on all four post-change reads.** The [comparison](../fixtures/captures/iosxe/c8000v-handoff/comparison.json) groups results by probe ID, and the [settings index](../fixtures/captures/iosxe/c8000v-handoff/settings.json) maps IDs to the feature inventory. Each guest used a snapshot of the same verified disk with no external network. The second guest started after the first was removed.

| Guest | Matched twice | Matched once | Absent both times | Rejected |
|---|---:|---:|---:|---:|
| [First](../fixtures/captures/iosxe/c8000v-handoff/trial-1/provenance.json) | 29 | 12 | 11 | 2 |
| [Repeat](../fixtures/captures/iosxe/c8000v-handoff/trial-2/provenance.json) | 36 | 6 | 10 | 2 |

The first guest waited 15 seconds after the last change. The second waited 60 seconds, then another 10 seconds between reads. The second launcher discarded a frame with trailing data before the first complete read. Both complete reads on that guest contained 53 selected lines including anchors. Six settings still differed between reads. Matching line counts cannot establish that the same settings were observed. The measurements cannot distinguish a console issue from a device-side change.

Both guests rejected `ip multicast-routing` and OSPF `distribute link-state` in this plan. These results apply to the tested mode, image and dependencies only. The explicit IPv4 routing and SSH commands, for example, returned a prompt but were absent from both reads on both guests. Keep such misses separate from a CLI rejection.

The [first reconstruction](../fixtures/captures/iosxe/c8000v-handoff/trial-1/selected.cfg) and [second reconstruction](../fixtures/captures/iosxe/c8000v-handoff/trial-2/selected.cfg) both round-trip. In the second, `ip policy route-map RELAY` appeared twice but the two route-map settings appeared only once each. Rosetta correctly reports an unresolved policy reference in the partial reconstruction. The probe cannot establish that the policy was absent from the guest.

Run the comparison from the repository root.

```sh
base=fixtures/captures/iosxe/c8000v-handoff
python -m lab.c8000v.handoff_report "$base/trial-1/projection.txt" --compare "$base/trial-2/projection.txt"
```

The comparison uses outcome categories. A setting marked `changed` in both trials may have appeared on different reads. Inspect the presence bits in the [first](../fixtures/captures/iosxe/c8000v-handoff/trial-1/projection.txt) and [second](../fixtures/captures/iosxe/c8000v-handoff/trial-2/projection.txt) records to check direction.

## Focused comparison on standalone IOS XE

The [third guest](../fixtures/captures/iosxe/c8000v-probe/trial-1/provenance.json) answered a smaller question. When the full configuration omitted an expected line, could we see it by asking the router about that setting directly?

The [commands](../lab/c8000v/probe.psv) ran in one disposable Catalyst 8000V 17.18.05 guest. We sampled the initial configuration, applied settings, read them twice, changed five settings and read twice more. All 21 commands returned to the expected prompt without a recognized error. That alone does not establish that they took effect.

| Setting | What the router returned | What remains open |
|---|---|---|
| SSH | The ordinary configuration showed a 45-second authentication timeout twice, then 60 seconds twice. The view including defaults showed SSH version 2 even before the change. | We cannot attribute version 2 to the command. No keys, login or session expiry tested. |
| IPv4 routing | The view including defaults contained `ip routing` on all four later reads. The ordinary view never showed it. | No proof of a transition or of packet forwarding. |
| Ethernet port | GigabitEthernet1 showed `shutdown` initially and twice at the end. Neither intermediate read selected that line. | Missing text alone cannot establish link state. |
| IPv6 router advertisements | Interval and lifetime changed from `120 40` and 600 to `150 50` and 601 on GigabitEthernet1. Both reads agreed at each stage. | No advertisements captured. |
| VRRP | All four interface reads contained group 1 and virtual address 192.0.2.1. | No election or failover test. |
| Management VRF | GigabitEthernet2 returned the Mgmt-vrf binding and 198.51.100.10/24 in both stages. | This is an ordinary virtual Ethernet port. Dedicated management hardware and reachability need separate checks. |
| Console | IOS XE shortened `line console 0` to `line con 0`. Only one read showed 15 minutes 30 seconds. Both final reads showed 5 minutes 30 seconds. Rosetta now reads either header on standalone IOS XE. | No remote terminal or timer expiry test. |
| IPv6 access list | The [access-list display](../fixtures/captures/iosxe/c8000v-probe/trial-1/acl-display.txt) returned the two rules in order on all four checks. The filtered running configuration never returned a matching pair. | The [two-port follow-up](#ipv6-filtering-on-two-ethernet-ports) identified a different sequence spelling and tested both attachments. |

Read the [initial selections](../fixtures/captures/iosxe/c8000v-probe/trial-1/apply.cfg) and [later selections](../fixtures/captures/iosxe/c8000v-probe/trial-1/change.cfg) as fragments. Each retains ordinary configuration lines seen twice in its own stage. The [complete set of selected observations](../fixtures/captures/iosxe/c8000v-probe/trial-1/projection.txt) keeps each query separate. An `ok` query reached the expected prompt without a detected error. It can still be missing lines.

Cisco's [IOS XE 17.x SSH guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-secure-shell-v2-0.html) explains the authentication timeout. The [17.18.1 IP model](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-ip.yang#L4854-L4869) defines 1 through 120 seconds and lists defaults of 120 seconds and version 2. Rosetta preserves an explicit timeout and leaves omitted values unspecified. The 1- and 120-second configuration examples were tested offline. The guest showed 120 as its initial default.

Run the [offline comparison](../tests/opennv/test_c8000v_probe_observations.py) without Docker.

```sh
python -m pytest -q tests/opennv/test_c8000v_probe_observations.py
```

## IPv6 filtering on two Ethernet ports

On two separate Catalyst 8000V guests running autonomous IOS XE 17.18.05,
the router forwarded every control packet and blocked every packet in the
tested range while the filter was attached. Removing the filter restored
forwarding. The [first guest](../fixtures/captures/iosxe/c8000v-acl6/trial-1/provenance.json)
and [second guest](../fixtures/captures/iosxe/c8000v-acl6/trial-2/provenance.json)
produced the same counts.

The [commands](../lab/c8000v/acl6.psv) deny UDP to one destination host
on ports 5000 through 5100 and permit the rest of IPv6. The test sends
three packets to each of five ports per stage. Each cell below gives the
number received by the second endpoint in **one** run.

| State | 4999 | 5000 | 5050 | 5100 | 5101 |
| --- | ---: | ---: | ---: | ---: | ---: |
| No binding | 3 | 3 | 3 | 3 | 3 |
| Inbound on GigabitEthernet1 | 3 | 0 | 0 | 0 | 3 |
| Outbound on GigabitEthernet2 | 3 | 0 | 0 | 0 | 3 |
| Binding removed | 3 | 3 | 3 | 3 | 3 |

The [two endpoints](../lab/c8000v/acl6_peer.py) use private Ethernet links
inside the disconnected container. They check the addresses, UDP ports,
checksum, per-stage marker and the drop in hop limit from 64 to 63.
Readiness probes are excluded. Each trial scores 60 packets. Both
positive controls must work in each stage, and duplicates fail the check.
This covers one direction of traffic, two ways of attaching the same list,
and three ports within its range. Physical forwarding, other destinations,
fragmented traffic and persistence through a reboot remain untested.

### Why the earlier check missed the rules

The router accepted a trailing sequence number and placed it first in the
[running configuration](../fixtures/captures/iosxe/c8000v-acl6/trial-2/policy.cfg).
The operational display kept it last. The earlier reader only looked for
a trailing keyword, a bare leading number or an unnumbered rule. The reader
now recognizes the leading keyword too. The earlier captures remain unchanged.

The first guest's full configuration selection missed the outbound binding.
On the second guest, all eight full reads and the separate port checks
confirmed both the [incoming](../fixtures/captures/iosxe/c8000v-acl6/trial-2/inbound.cfg)
and [outgoing](../fixtures/captures/iosxe/c8000v-acl6/trial-2/outbound.cfg)
settings and their removal. One early filtered read was empty. A missing
line in a single selection cannot prove that a setting was removed.

### Separate message and fragment checks

The [additional rules](../fixtures/captures/iosxe/c8000v-acl6/trial-2/messages-input.cfg)
were never attached. The guest rejected sequence 60, which combines a UDP
fragment match with input logging. The test does not isolate which part
caused the rejection. Both [the full selection](../fixtures/captures/iosxe/c8000v-acl6/trial-2/messages-full.cfg)
and [the section selection](../fixtures/captures/iosxe/c8000v-acl6/trial-2/messages-section.cfg)
returned `port-unreachable` for ICMPv6 type 1 code 4 and preserved an
explicit zero code for type 2. The two selections contained five and ten
entries respectively. Neither selected sequence 20, a type-only rule
following the named packet-too-big entry. No deduplication or default
behavior is inferred. These discrepancies keep the whole trial partial.

### Replay

The [saved tests](../tests/opennv/test_c8000v_acl6_observations.py)
recheck the counts, scope and partial results without an OS boot.

```sh
python -m pytest -q tests/opennv/test_c8000v_acl6_observations.py tests/opennv/test_c8000v_replay_acl6.py
```

For a fresh live run, use a new private cache directory and the
[verified lab image](../lab/c8000v/README.md). Start only with the
other network labs stopped.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh acl6
python -m lab.c8000v.replay_acl6 "$ROSETTA_CACHE_DIR/captures/c8000v-acl6.psv"
```

The runner's exit code confirms collection. The replay returns 0 for a
complete match, 1 for a valid partial or mismatched trial and 2 for an
invalid record. Both saved trials return 1. Keep the traffic result
separate from the text comparisons.
