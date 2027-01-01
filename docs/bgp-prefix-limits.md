# BGP prefix limits on Ethernet peers

A prefix limit needs a neighbor, a direction, a routing instance and, on several platforms, an address family. The same numeric value can describe a route count, a percentage, seconds or minutes. Check the intended scope before using any of the [native examples](../fixtures/research/).

## What Rosetta preserves

| Profile | Native input | Interpretation and dependencies |
|---|---|---|
| [Classic IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-m1.html) | `maximum-prefix 500 restart 3` | The omitted warning percentage stays absent. The restart interval is three minutes. Check the feature set and train for automatic restart. |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-max-prefix.html) | `maximum-prefix 170 80 discard-extra` | 80 is a percentage. The discard action requires release support. The [command history](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-m1.html) dates it to XE 17.13.1a. Test loss and route refresh after the count falls. |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) | `neighbor LAB-EDGE maximum-prefix 800 95 restart 3` | The qualified AF command allows the limit, percentage and restart in minutes. Check group ownership, real membership and Manager's effective policy. Rosetta rejects warning-only and discard in this profile. |
| [Nexus 9000 NX-OS 10.6(3)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_m_cmds.pdf#page=140) | `maximum-prefix 1250 discard` | Use the neighbor address family. Rosetta keeps its conservative 300,000-prefix ceiling. Check target software and actual capacity for each SKU. |
| [NCS 5500 IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) | `maximum-prefix 3500 90 discard-extra-paths` | Applied under the neighbor AF. Received paths with different path IDs can count separately with additional paths. Check per-path behavior before sizing this limit. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) | `maximum-routes 10000 warning-limit 80 percent` | Without `percent`, 80 denotes a route count. A zero ceiling means unlimited. Rosetta requests a capacity review for this setting. A zero absolute warning count disables early notification. The [Arista collection example](https://docs.ansible.com/projects/ansible/15/collections/arista/eos/eos_bgp_global_module.html) illustrates the percentage suffix. |
| [SONiC](sonic-prefix-limits.md) | `BGP_NEIGHBOR_AF` | The AF key includes the VRF and peer. Preserve warning-only false separately from omission. The pinned schema specifies restart seconds. Check the active configuration manager and generated FRR command. |
| [VyOS rolling](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) | `maximum-prefix-out 400` | Limit advertisements for a unicast address family. The separate inbound limit protects the receive side. The guide describes outbound suppression with the session up and inbound overflow with teardown. Verify behavior with a peer. |

[Managed BGP configuration](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/routing/ios-xe-17/routing-configuration-guide-17-x/border-gateway-protocol/configure-bgp.html) also includes service VPN placement. Validate the release-specific workflow, controller preview, attachment and resulting device state. Successful parsing of a snippet cannot establish these steps.

For cross-platform conversion, see [per-neighbor limits in OpenConfig](openconfig-bgp-limits.md).

## Changing the policy

[Eight combined examples](../fixtures/devices/prefix-limits/) pair an inbound limit with an outbound export policy. [Mutations](../tests/opennv/test_bgp_limit_policy_bindings.py) check five receive limits, a one-prefix drift and a missing outbound policy independently for each profile.

The [YANG peer controls](../opennv_rosetta/yang/opennv-rosetta.yang) and [native implementation](../opennv_rosetta/bgp_controls.py) record the originating profile. A discard spelling belongs to its own operating system. The explicit `discard-excess` setting requests a review of release compatibility and recovery. The modeled subset accepts one overflow action and leaves combined or ambiguous actions for investigation.

A new CLI maximum replaces the previous line including any omitted inline warning, restart or discard options. A separate neighbor command, a weight, a different AF or the opposite direction stays independent. SONiC stores these properties in separate database fields. A partial database change can therefore retain other fields. Check the merged model for conflicts.

On IOS XR 7.10.1 and later `maximum-prefix-restart-time 91` under a neighbor stores **91 seconds**. In the AF, `maximum-prefix 900 80 restart 3` stores **three minutes**. The model preserves both settings and flags the neighbor timer for review. The combination is an offline hypothesis. Do not compute an effective timer from these values without target-specific precedence evidence.

Run the [action tests](../tests/opennv/test_bgp_limit_actions.py) and [native examples](../tests/opennv/test_bgp_controls.py) without images.

```sh
python -m pytest -q tests/opennv/test_bgp_limit_actions.py tests/opennv/test_bgp_controls.py \
  tests/opennv/test_eos_limits_probe.py tests/opennv/test_sonic_limit_relationships.py
```

## Release checks

Use a disposable isolated network, one guest at a time. Define a route budget far below lab capacity. The large numeric fixtures exercise field widths only. Never generate a route table at those values.

1. Identify the route family, VRF, address family activation, import policy, inherited settings and exact release. Read back the effective configuration.
2. Announce distinct routes up to the configured limit and repeat the last update. Check a local control route, the accepted set and the peer's state throughout. Test an extra path for the same prefix separately when negotiated.
3. Cross the limit and record the exact notification, which routes remain visible and when a warning appears. A generic Cease provides less evidence than [Cease subcode 1](https://www.rfc-editor.org/rfc/rfc4486.html#section-3).
4. Withdraw routes and observe recovery. Distinguish a retained session from a reconnect. Measure the timer, test refresh and re-advertisement, and confirm withdrawn routes leave the forwarding table.
5. Repeat with both address families, service VRFs, a filter that rejects some updates, full policy inheritance and the intended production release. Recheck state after restart and after any controller reconciliation.

The [qualification report](../inventory/qualification.md) keeps readback, protocol behavior and forwarding evidence separate. A routing table check cannot establish packet delivery, production capacity or resilience during failover.

## What happened on cEOSarm 4.35.8M

Six successful trials and one interrupted setup each used a fresh, disconnected guest with the same [baseline](../fixtures/captures/eos/routing/candidate.txt), one at a time. A private namespace contained the synthetic peer. The [test](../lab/eos/limits/invoke.py) checked two successive IPv4 BGP table samples at each step. It required the switch's own control route and verified the next hop and AS of each learned route. With one exception during baseline setup, each trial reached the same first three routes and a duplicate of the third. The [first percentage attempt](../fixtures/captures/eos/prefix-limits/percent-1/trial.json) stopped before the limit was sent.

| `maximum-routes` arguments | Fourth distinct prefix | Session evidence |
|---|---|---|
| [3](../fixtures/captures/eos/prefix-limits/hard-1/exchange.json) | Zero peer paths remained | Maximum-prefix Cease |
| [3 warning-limit 2](../fixtures/captures/eos/prefix-limits/count-1/exchange.json) | Zero peer paths remained | Early warning code and maximum-prefix Cease |
| [3 warning-limit 50 percent](../fixtures/captures/eos/prefix-limits/percent-2/exchange.json) | Zero peer paths remained | Early warning code and maximum-prefix Cease |
| [3 warning-only](../fixtures/captures/eos/prefix-limits/warning-1/exchange.json) | The original three stayed selected | Warning code. The original connection carried the subsequent changes. |
| [3 warning-limit 2 warning-only](../fixtures/captures/eos/prefix-limits/combined-1/exchange.json) | The original three stayed selected | Early warning and overflow warning codes. The connection remained up. |
| [0](../fixtures/captures/eos/prefix-limits/unlimited-1/exchange.json) | All four selected | The original connection carried the subsequent changes. |

In all three retained sessions the peer removed the second route, drained all routes, announced the fourth again and withdrew it. Each change had to appear in the correct order. The initial no-Cease window was six seconds. The [peer worker](../lab/eos/limits/worker.py) never opened a second connection. We retained event codes for the pinned neighbor from [buffered system logs](https://www.arista.com/en/um-eos/eos-system-event-logging). Sampling cannot establish the precise trigger time or rule out delayed messages.

[Offline replay](../tests/opennv/test_eos_bgp_limit_observations.py) checks the recorded digests, reconstructed configuration, event ordering, selected paths and guest intervals. To repeat on a licensed host, use `bash lab/eos/run.sh` with one of `limit-hard`, `limit-count`, `limit-percent`, `limit-warning`, `limit-combined` or `limit-unlimited` and a fresh private `ROSETTA_CACHE_DIR` per run. Confirm cleanup before the next guest.

### What the switch printed

The [first configuration trial](../fixtures/captures/eos/prefix-boundaries/trial-1.json) compared twelve exact scoped spellings on independent peers. Ten matched, including a ceiling of 4,294,967,294 and a count with `warning-only`. The CLI rejected `warning-limit 0 percent`. It accepted `warning-limit 0`, but the full line was missing. The expectation filter kept only lines it could match, so that first trial could not identify the returned spelling.

In a [fresh eight-case trial](../fixtures/captures/eos/prefix-boundaries/trial-2.json), the same zero-count input matched the bare ceiling. A second peer with `warning-limit 0 warning-only` matched the ceiling with just `warning-only`. Each had a control peer with the shorter input. A count of one, a percentage with `warning-only` and both combined forms on IPv6 peers all matched literally. No peers exchanged routes in either trial. Rosetta preserves the explicit zero in source intent and reports a different model if the device omits it. Check active state before reconciling.

Use `bash lab/eos/run.sh campaign-prefix-limits` and `bash lab/eos/run.sh campaign-prefix-limits-2` in separate fresh private caches. Shut down each instance before continuing.

## VyOS rolling 2026.12.24-0014

The [signed live image](../fixtures/captures/vyos/aflimits/provenance.json) committed the [six candidate statements](../fixtures/captures/vyos/aflimits/candidate.set). The [readback](../fixtures/captures/vyos/aflimits/running-readback.set) omitted quotes around both peer addresses. The typed controls kept a receive limit of 2,500 and a send limit of 400 on the IPv4 neighbor. Only a send limit of 600 appeared for the IPv6 neighbor. [Regression tests](../tests/opennv/test_vyos_aflimits_observations.py) check token and model equality independently. The [runner](../lab/vyos/aflimits/) did not connect to a peer or save to startup configuration.

## Catalyst 8000V 17.18.5 in autonomous mode

The [nine-peer probe](../fixtures/captures/iosxe/c8000v-limits/trial-1.json)
confirmed 19 of 20 exact lines. The missing line specified `180 75`.
The next [five-peer trial](../fixtures/captures/iosxe/c8000v-limitdefaults/trial-1.json)
confirmed only the process and router ID. All commands had been accepted.

The next guest used the same [candidate](../lab/c8000v/bgp-limitdefaults.cfg).
Its [immediate scan](../fixtures/captures/iosxe/c8000v-limitdefaults/initial-2.txt)
identified the following [forms](../fixtures/captures/iosxe/c8000v-limitdefaults/initial-projection-2.cfg)
in global BGP. The table shows arguments following `maximum-prefix`.

| Peer | Sent | Observed |
|---|---|---|
| 192.0.2.19 | `180 75` | `180` |
| 192.0.2.20 | `180` | `180` |
| 192.0.2.21 | `190 75 warning-only` | `190 warning-only` |
| 192.0.2.22 | `200 85 restart 7` | `200 85 restart 7` |
| 192.0.2.23 | `210 75 discard-extra` | `210 discard-extra` |

The [second scan](../fixtures/captures/iosxe/c8000v-limitdefaults/trial-2.json)
failed the command echo check. The [replay tests](../tests/opennv/test_c8000v_limit_observations.py)
retain both scans. Rosetta reports the three omitted thresholds as differences.
An omitted value survives translation without inserting `75`. These running
configuration observations do not establish effective defaults, warning
behavior, enforcement, recovery or persistence after a restart.

In the [final five-peer trial](../fixtures/captures/iosxe/c8000v-limitdefaults/trial-3.json),
the first response failed the framing checks. No second query ran. The
observations above come from one valid scan. Their repeatability remains open.

## Replaying the guest sequence

The [run ledger](../lab/bgp-guest-runs.json) links each run to the SHA-256
of its saved record and its UTC start and cleanup timestamps. It includes
interrupted runs. The [ledger test](../tests/opennv/test_bgp_guest_windows.py)
checks for missing records, content changes and overlapping guest windows.
The timestamps describe the recorded local runs. The shared Docker
container name remains the launch guard.
