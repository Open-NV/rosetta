# Replaying stored configuration evidence

The [Catalyst 8000V edge example](../fixtures/captures/iosxe/c8000v-edge/README.md) checks IOS XE NAT, TCP and UDP port forwarding, separate link notifications, BGP import policy and a default route in one saved configuration. Replay the [24 selected settings and 13 routed datagrams](../fixtures/captures/iosxe/c8000v-edge/README.md#nat-traffic-on-two-isolated-links) with `python -m pytest -q tests/opennv/test_c8000v_edge*.py tests/opennv/test_edge_traffic_replay.py`.

The [EOS route tracking experiments](bfd.md#eos-static-neighbors-and-route-tracking)
pair repeated configuration, neighbor and route-table reads with per-destination
forwarding counts. Replay the untracked control and the tracked variants with
`python -m pytest -q tests/opennv/test_eos_bfd_replay.py`.
Both Ethernet ports stayed up during interruption. The selected readback
omits explicit administrative enablement, which remains visible in the comparison.

The [static BFD path trial](bfd.md#static-route-failover-on-catalyst-8000v)
compares both CLI reads with control packets and Ethernet forwarding across
seven windows. Replay it with
`python -m pytest -q tests/opennv/test_static_bfd_recording.py`.

The [Ethernet BFD trial](bfd.md#what-the-catalyst-8000v-returned) compares a
baseline and two later readings. The positive echo command was accepted
but absent from both later snapshots. Run the separate replay with
`python -m pytest -q tests/opennv/test_c8000v_bfd_capture.py`.

The [dual-stack Catalyst trial](iosxe-routing.md#what-the-isolated-catalyst-returned) compares 31 planned settings with two context-checked reads. The first incomplete attempt is retained separately.

[Arista custom roles](eos-roles.md#what-the-guest-returned) and [VyOS staged changes](../lab/vyos/commit_review/README.md) have separate phase-by-phase tests. Run `python -m pytest -q tests/opennv/test_eos_management_observations.py tests/opennv/test_vyos_review_observations.py` to replay these observations, including the incomplete VyOS attempt.

[BGP large-community coverage](bgp-large-communities.md) includes an isolated export test with three independent peer sessions. The [decimal controls](../fixtures/captures/eos/largecomm-decimal/trial-1.json) tested alternate expectations for the same values on separate route maps. Both input-order misses remain in the ledger.

[Prefix limit experiments](bgp-prefix-limits.md) compare scoped readbacks with actual route overflow, warning and recovery observations. [SONiC cases](sonic-prefix-limits.md) use configuration database projections.

[Route metric trials](route-metrics.md) include [18 independent Catalyst policy observations](../fixtures/captures/iosxe/c8000v-policy/trial-1.json), [both cEOS sign tests](../fixtures/captures/eos/route-metric/), [a separate BGP exchange](../fixtures/captures/eos/policy-med/exchange.json), [eight committed VyOS metric forms](../fixtures/captures/vyos/metric/trial-1.json) and [declared SONiC map sets](../fixtures/captures/sonic/campaigns/sonic-route-map-actions-6/manifest.json). Only records with complete candidate and readback files enter the paired audit. Replay the scoped observations with `python3 -m pytest -q tests/opennv/test_c8000v_policy_evidence.py tests/opennv/test_metric_lab_results.py`.

[PREF64 Ethernet checks](pref64.md) retain the first failed VyOS verification
and a later readback with all six prefixes received in a single advertisement
on a second virtual port.

Run from the repository root after installing Rosetta.

```sh
PYTHONPATH=. python tools/readback_audit.py
PYTHONPATH=. python tools/readback_audit.py --details
python -m pytest -q tests/opennv/test_readback_audit.py
```

The [audit](../tools/readback_audit.py) uses only the public fixture tree. It has no device connections or credential inputs. Its output includes record paths, input and observation digests, comparison classes, and review codes. It omits configuration values. The digests represent the compared text, with sorted JSON object keys for SONiC. Use each original capture manifest for the hashes of files or commands used during the live run.

The [Catalyst Ethernet and tracking trial](../fixtures/captures/iosxe/c8000v-track/trial-1.json)
stores 13 command responses and 13 independently counted matches. Its
[regression test](../tests/opennv/test_c8000v_track_evidence.py) verifies
the pinned candidate, probe dependencies, backup distance and retained
operational review flags. The filtered record contains no full running
configuration and contributes no synthetic pair to this audit.

The [Catalyst BGP timer trial](../fixtures/captures/iosxe/c8000v-tuning/trial-1.json) stores per-command matches separately from full native readback pairs. Its [dedicated tests](../tests/opennv/test_c8000v_tuning.py) require both the original synthetic input and independent outcome markers. It contributes no reconstructed device snapshot to the pair audit.

The [Catalyst FlexVPN trial](../fixtures/captures/iosxe/c8000v-flex/trial-1.json)
uses the same per-command format as the BGP timer trial. The [dedicated tests](../tests/opennv/test_c8000v_flex.py)
preserve both matching address pools, the rejected policy header and the two
out-of-context inputs. A completed capture can contain a rejection.

The [VyOS proxy](../fixtures/captures/vyos/webproxy/) and
[IPoE](../fixtures/captures/vyos/ipoe/) records preserve the fixed input,
actual scoped lines, image signature evidence and commit provenance.
[Regression checks](../tests/opennv/test_access_boundaries.py) compare
both typed models, including the implicit MAC parent with all three children.

The [VyOS DHCP relay capture](../lab/vyos/relayedge/README.md#recorded-run)
retains the original failed verification and the corrected offline comparison
of the same commit. Six exact commands matched. The live guest elided the
empty interface names once their address children were present.

The [VyOS packet experiment](../lab/vyos/relayprobe/README.md) reuses the same candidate with two isolated endpoints. The first attempt stopped at probe verification. The second returned all six commands and completed the four-message DHCPv4 exchange. A separate [Option 82 trial](../lab/vyos/relayguard/README.md) retained all three policy states. The server received three, zero and three marked requests across those states, along with all six controls.

The [dual-stack VyOS relay](../lab/vyos/relaydual/README.md) matched 14 statements
on a separate boot. Its IPv6 listener address implicitly declares the listener.
The [EOS DHCP client](address-clients.md) matched all four scoped readback
lines. Neither trial demonstrated a lease.

## Ethernet controls and live observations

The [interface-only](../fixtures/captures/vyos/urpf/) and [global override](../fixtures/captures/vyos/rpfpolicy/) runs each have four named policy snapshots. The paired audit compares each snapshot to its own complete input. The [UDP results](urpf.md#global-and-interface-precedence) and [bridge counters](vyos-bridge-filter.md#measured-bridge-forwarding) have separate replay tests. The [SONiC ARP campaign](sonic-proxy-arp.md#isolated-database-readback) adds twelve projected database pairs. The [autonomous XE trial](urpf.md#catalyst-virtual-readback) uses filtered sections with its own replay verifier. That capture cannot serve as a complete running configuration.

The [EOS API probes](eos-management-transports.md) use a separate scoped
format with two reads per phase. Their tests retain service status separately
from configuration and include CLI diagnostics. The [VyOS observations](../lab/vyos/observability/README.md)
export the matched token sequences in input order. The [SONiC RA MTU cases](sonic-icmp.md)
compare projected CONFIG_DB fields and scalar types.

## Scope

The audit discovers EOS, autonomous IOS XE and VyOS `running-readback` files paired with actual inputs. Some VyOS inputs live under the corresponding lab phase. A planned file without a confirmed input, such as [Catalyst trial 11](../fixtures/captures/iosxe/c8000v-trial-11/), cannot identify which lines the guest received. These cases stay outside this comparison. The audit also checks paired `expected_config` and `sanitized_readback_config` objects from SONiC. It compares only the recorded fields. Other packet, topology, controller, rejection and boot evidence is covered by the [lab ledger](../lab/README.md).

For each eligible pair, the comparison requires both typed inputs to round-trip. A model-equivalent result can have different command spelling or ordering. A review requirement or an external dependency can hold the offline device check even when the configurations match. An observed omission is a difference in the two selected configurations. It cannot establish default state on the device by itself.

The [exception ledger](../inventory/readback-exceptions.psv) records each known difference or unavailable comparison with a specific reason. The test checks both directions. Investigate a changed result and update the ledger only with evidence. Never change a historical readback to make the comparison pass.

The [VyOS static BFD trial](../lab/vyos/bfd_static/README.md) pairs the same eight-command candidate with two reads bracketing expiry and recovery. Each read retains the observed ordering and quotes. The separate [dual-stack trial](../fixtures/captures/vyos/staticpaths/) compares 31 scoped statements in candidate order. All three reads match the requested models and retain deployment review flags.

The [VyOS bridge lab](../lab/vyos/bridgevlans/README.md) preserves the device's reordered and quoted commands alongside the ten inputs. The [SONiC Ethernet campaign](sonic-ethernet-variants.md) preserves 22 supplied and retrieved field sets, including multihop eBGP and priority-tagged membership. Neither trial exercised forwarding.

## SONiC release boundaries

Nine older DHCP inputs matched the database but cannot be converted. They used `up` for server state or a string where the model requires an array. The [exception ledger](../inventory/readback-exceptions.psv) identifies each affected field. Keep these negative examples alongside the [corrected DHCP cases and image validation results](sonic-dhcp.md).

The [VXLAN schema and storage comparison](sonic-vxlan.md#image-schema-and-storage-comparison)
pairs 31 isolated validator trials with two storage campaigns. Two numeric
VLAN values matched CONFIG_DB and failed model loading. The incomplete
historical fragments below remain unchanged.

- The [resolver model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dns.yang) specifies a search list. The [virtual switch observation](../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-dns-resolver-options.json) stored one scalar. Rosetta retains that distinction and flags it for review. Resolver options use bounded decimal strings. Confirm the configured nameserver and generated resolver file.
- The [NTP model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-ntp.yang) permits pool and server associations. The [pool record](../fixtures/captures/sonic/campaigns/sonic-research-21/sonic-clock-ntp-pool.json) contains a reserved test name and a repeated address. Rosetta keeps explicit fields separate from defaults. Test resolution and time synchronization on a compatible release.
- The [route-map model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) includes MED and inline community actions. The [MED](../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-med.json) and [community](../fixtures/captures/sonic/campaigns/sonic-extra-20/sonic-route-map-set-community.json) observations establish stored values. The typed actions stay SONiC-specific. Retain list order and verify policy attachment and actual exported attributes with a peer.
- [PortChannel QoS](sonic-paths.md#strict-qos-translation) and the two [VXLAN](../fixtures/captures/sonic/sonic-vxlan-tunnel.json) [map observations](../fixtures/captures/sonic/sonic-vxlan-evpn-vlan.json) remain outside strict translation. The [capture image schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vxlan.yang) requires the VLAN field. A map key that resembles a VLAN name cannot provide that reference.

## cEOS campaign reports

The [interface alert trial](../fixtures/captures/eos/interface-events/trial-1.json) checks the SNMP and logging settings independently across three ports. Run `python -m pytest -q tests/opennv/test_common_link_alerts.py` to compare the filtered output with the three requested configurations. This check covers configuration readback only.

The [static Ethernet unicast trial](static-fdb.md#static-unicast-across-access-and-trunk-ports)
includes two independent samples in each of five states. Its
[offline replay](../tests/opennv/test_eos_fdb_transition.py) checks the
static table, selected configuration and individual egress counts outside
the generic campaign totals below.

The [routed Ethernet and VPNv4 trial](eos-routed-vrf.md) matched both
fragments. Their typed models matched even though the device reordered
commands. The two VRFs are distinct.

The [Ethernet limits trial](eos-ethernet-limits.md) matched 15 of 16 settings verbatim. The second guest returned a single debounce value as two equal delays. Its 108 packet checks are separate from the configuration totals below.

The [campaign audit](../tools/eos_campaign_audit.py) reads a separate archive of scoped cEOS trials. It rechecks the selected output against the recorded expectation. The reports contain only the allowlisted statements. A matching selection cannot establish the content of the rest of a running configuration. Trials can repeat statements or exercise the same feature as the CLI file pairs above. Keep the two result sets separate.

```sh
PYTHONPATH=. python tools/eos_campaign_audit.py
PYTHONPATH=. python tools/eos_campaign_audit.py --details
PYTHONPATH=. python tools/eos_campaign_audit.py --ledger | diff -u inventory/eos-campaigns.psv -
python -m pytest -q tests/opennv/test_eos_campaign_audit.py
```

The [per-trial ledger](../inventory/eos-campaigns.psv) pins each report digest, counts the outcomes and identifies every matched fragment still missing a typed comparison. A report marked `current-plan` also passed the [manifest validator](../lab/eos/campaign/validate_report.py). The [first six campaigns](../fixtures/captures/eos/campaign/) used older manifests. The [QinQ report](../fixtures/captures/eos/qinq/trial-1.json) includes packet data covered by [dedicated tests](../tests/opennv/test_eos_carrier_lab.py). The audit checks the original outcomes and missing lines in all three formats. It never imports an updated command plan into a historical record.

| Recorded result | Checks | What to investigate |
|---|---:|---|
| Selected lines matched | 590 | Confirm dependencies and behavior before using any setting. |
| CLI rejected a command | 59 | Check image, interface type, mode and release prerequisites. |
| Unexpected prompt | 46 | Verify the runner recognized the right mode before interpreting acceptance. |
| Expected lines missing after accepted commands | 52 | Inspect scope, defaults, syntax normalization and active state. |

The archive covers 747 attempts in 128 reports, including repeats. Of the 590 matches, 429 were identical, 121 produced equivalent structured data and 40 lacked a complete standalone comparison. Of the matched cases, 285 passed all offline checks.

The [shared switch trial](../lab/README.md#reuse-one-arista-switch-for-several-checks) repeated 75 of these checks in one boot. All 75 outcomes matched the original reports, including eight failures. The totals above count only the original reports.

Each of the six [IS-IS passive trials](../lab/eos/isis/passive/README.md) contributes two initial CLI cases. The peer observation files record subsequent adjacency changes and point back to the corresponding baseline digest. [Peer replay](../tests/opennv/test_eos_isis_passive_capture.py) checks those transitions separately. An initial match can coexist with a later recovery failure.

All seven valid [PREF64 prefixes](../fixtures/captures/eos/pref64/trial-1.json) matched on separate SVIs. The switch rejected the /72 control. In both [same-SVI checks](../fixtures/captures/eos/pref64-multi/trial-1.json) only the last prefix remained. This checks the active configuration only. See the [packet and translation checks](pref64.md) for the remaining work.

All twelve [EOS community selector checks](../fixtures/captures/eos/community-selection/trial-1.json) matched. Each carries an advertisement review flag. An unlimited route ceiling also triggers capacity review even when the input matches the running line.

In [prefix boundary trial 2](../fixtures/captures/eos/prefix-boundaries/trial-2.json), two zero-count commands used the shorter returned form as the expected text. The audit compares the expected lines to observed lines. Both literal inputs still differ from their readbacks. [Specific regression checks](../tests/opennv/test_eos_bgp_limit_observations.py) cover both comparisons.

The 31 incomplete fragments come from VXLAN flooding, BMP and IS-IS, private VLANs and segment routing. Keep parent configuration and referenced objects together when reviewing those features. The [full private VLAN readback](../fixtures/captures/eos/pvlan/combined-readback.cfg) and [combined multi-topology IS-IS trial](../fixtures/captures/eos/isis-mt/combined-scoped.cfg) illustrate the difference between an individual setting and a larger configuration. Never fill a missing statement with an expectation from a different trial.

[EVPN interconnect](eos-interconnect.md) accounts for one unexpected
prompt and two missing IPv4 route-target hierarchies. All three original
reports remain in the ledger. CLI acceptance alone cannot establish that
the requested route policy was retained.

## Checking historical lab scripts

Run `python3 -I tools/runner_history.py` from a full Git clone. The
[audit](../tools/runner_history.py) reads the Git blob for each recorded
revision and compares its SHA-256 digest with the recorded file digest.
It checks top-level and phase-specific `runner_sha256` groups in provenance
records with a `runner_revision`. The [additional index](../lab/runner-history.json)
links six capture files to their fixed plans and launchers. It also
pins the capture files themselves. A shared launcher can gain new modes
after an earlier observation. Keep the original digest and revision
when that happens.

The audit needs those objects in the local clone. A Git archive or
shallow checkout may lack them. Ordinary offline tests can still verify
capture integrity and replay the expected results in a source archive.
Script identity covers only the listed paths. It cannot authenticate a
guest, prove the entire worktree was clean at execution time or establish
that a reported operation succeeded.
