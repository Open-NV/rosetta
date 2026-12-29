# BGP large communities

Use the [eight-profile inventory](../inventory/features.psv) to plan the lab. For a policy review, start with the [same export filter expressed in five native dialects](../fixtures/devices/large-communities/README.md). Its local tests compare the modeled prefix guard, two additive values, the final deny and the outbound attachment. No route is originated by these files.

## What is represented

[RFC 8092](https://www.rfc-editor.org/rfc/rfc8092.html) defines an optional transitive BGP attribute with type code 32. A value such as `4200000001:120:7` has three unsigned 32-bit fields. The first is the global administrator. The other two are locally assigned. Keep the administrator and intended export scope under review. Avoid administrators 0, 65535 and 4294967295. The parser preserves field values without truncation. It rejects leading zeroes and overflow in decimal literals.

The [OpenNV YANG module](../opennv_rosetta/yang/opennv-rosetta.yang) keeps the protocol attribute separate from ordinary communities and extended communities. The key for a list is its kind and name. A numbered standard community list and an identically numbered large-community list may coexist. The profile and list type preserve the distinction between explicit values and regular expressions. Expressions stay opaque. Rosetta does not execute them.

The policy operand is a list reference, a sequence of EOS list references, or explicit ordered values. The operation distinguishes replacement, addition, selective removal, clearing, and the IOS XR complement form. An omitted action leaves the attribute alone. A policy change that could leave an old predicate or operation in place requires review as a unit. The full-device check flags large-community policies even when syntax round-trips and references resolve.

## Platform boundaries

| Profile | Evidence and limits |
|---|---|
| Classic IOS | Native RFC 8092 configuration remains unresolved. Use an IOS release reference and an isolated IOSv target before extending the profile. |
| Autonomous IOS XE | [Cisco IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-large-comm.html) distinguishes standard numbers 1–99 and expanded numbers 100–500. Exact matches require a standard list. The default unicast family supports bare, standard, extended and both spellings. Standard can send ordinary **and** large communities. The current model caps explicit groups at six as a conservative subset. Recheck the target platform limit. |
| Managed IOS XE | The [qualified commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.html) and Manager preview must cover the target release, template and VPN. The existing managed both selector does not establish large-community policy support. |
| NX-OS | [Nexus 9000 route policy manager](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_route_policy_manager.html) documents named, sequenced lists, a maximum global administrator of 4294967294 and up to 32 values in the set command. The examples use unicast. EVPN support has a separate 10.6(2)F boundary. Confirm neighbor send behavior on the target image. |
| IOS XR | [NCS large-community RPL](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/26xx/configuration/guide/b-bgp-cg-ncs5500-26xx/implementing-bgp.html) and the [RPL reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/b-ncs5500-routing-cli-reference_chapter_0101.html) cover named sets, inline match terms, explicit pass or drop, and deletion. The model accepts literal named sets. Match and delete support whole-field wildcards inline. Variables, expressions and arbitrary control flow require separate review. |
| Arista EOS | [The BGP guide](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) shows explicit and regexp lists, dotted ASNs, multiple list references and the large export selector. Dotted and decimal representations of the same ASN cannot appear as duplicate values. The fixed [cEOS plan](../lab/eos/campaign/largecomm-v1.json) records the attempted spellings separately from running configuration. |
| SONiC | The [neighbor-family YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang) exposes a large selector. The [route-map model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) does not establish equivalent large-community list or mutation fields. This [CONFIG_DB capture](../fixtures/captures/sonic/campaigns/sonic-routing-18/sonic-bgp-family-reflect-self.json) covers the selector. Test [packaged FRR syntax](../lab/sonic/largecomm/README.md) separately. |
| VyOS | [The policy list](https://docs.vyos.io/en/rolling/configuration/policy/large-community-list.html) uses numbered regex rules. [Route-map actions](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html) include add, replace, delete and none. Each value occupies one invocation of the multi-value leaf. The [field validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/validators/bgp-large-community) checks a single triple. |

Confirm the IOS XR command against the device family. The [NCS command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/bgp/b-ncs5500-bgp-cli-reference/b-ncs5500-bgp-cli-reference_chapter_01.html) describes `send-community-ebgp` and inheritance suppression. The [ASR 9000 reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/routing/command/reference/b-routing-cr-asr9000/bgp-commands.html) marks native use deprecated from 7.11.1. The model accepts the explicit external unicast neighbor form for review. It rejects internal sessions, VPN families and cross-platform rendering. The release must be qualified separately.

## Verification levels

1. Replay the [hand-authored vectors](../tools/large_community_vectors.py) against [parser boundary and integration tests](../tests/opennv/test_large_community.py). Verify identical models after rendering and inspect every reference, including the AF and direction.
2. Use a disposable image with the matching dialect. Check pre-existing objects, CLI outcomes, commit status, actual running configuration and order. A command can be accepted and then normalized or omitted in readback.
3. Check a received UPDATE for exact 12-byte values, the permitted prefix, suppression under a different selector and withdrawal. Use an input route already carrying a third value to distinguish addition from replacement. Confirm re-advertisement after a policy refresh, peer restart and device reload.
4. Check policy scale and churn on representative releases. Keep attribute size, CPU, memory, import/export direction, rollback and unintended disclosure in the acceptance criteria. The offline fleet benchmark measures Rosetta throughput only.

## Observed exports on cEOSarm 4.35.8M

Each trial started with a fresh guest and an isolated synthetic eBGP peer. Both
local /25s were selected. The origin policy attached `64512:120:99` to
`198.51.100.0/25`. The outbound policy permitted that prefix and excluded
`198.51.100.128/25`. The receiver checked the attributes of the actual UPDATE.

| Trial | Selector | Large communities received on the permitted prefix |
|---|---|---|
| [Replace](../fixtures/captures/eos/largecomm/peer/replace/wire.json) | `large` | `64512:120:1`, `4200000001:4294967295:4294967294` |
| [Additive](../fixtures/captures/eos/largecomm/peer/additive/wire.json) | `large` | `64512:120:99`, `64512:120:1`, `4200000001:4294967295:4294967294` |
| [Replace with a different selector](../fixtures/captures/eos/largecomm/peer/disabled/wire.json) | `standard` | None. The route still arrived. |

In all three sessions, the peer saw exactly one exported prefix. Independently,
EOS selected the permitted inbound prefix and removed it after the peer sent
a withdrawal. No trial checked forwarding, reload persistence, route refresh
or failover. The standard-only observation applies to this EOS build. Treat
the IOS XE selector described above as a separate release-specific question.

## Configuration and parser observations

- [Autonomous Catalyst 8000V 17.18.5](../fixtures/captures/iosxe/c8000v-largecomm/trial-1.json)
  returned all 18 tested statements. The device regrouped named and numbered
  lists but preserved rule order within list 20. These maps were unattached.
- [SONiC VS](../lab/sonic/largecomm/README.md) retained the three selectors on
  IPv4 and IPv6 in six CONFIG_DB trials. Its packaged FRR syntax checker
  accepted both a two-field literal and an overflowing literal without a
  diagnostic. Rosetta rejects both. The checker also accepted the clear
  fragment and rejected a selective-delete fragment. No live daemon applied
  those policies. Use the [FRR parser](../opennv_rosetta/frr_large_community.py)
  separately from the CONFIG_DB model.
- [Nine EOS cases](../fixtures/captures/eos/largecomm/trial-1.json) produced
  seven exact matches, an explicit rejection of `4294967296:1:1` and one
  missing literal line after acceptance. [Six separate controls](../fixtures/captures/eos/largecomm-decimal/trial-1.json)
  isolated two changes. The administrator `10.10` came back as
  `655370` (10 × 65536 + 10). The three values entered with either dotted or
  decimal administrators matched ascending decimal output in separate maps.
  Both mixed-order expectations failed. The scoped recorder retains only
  matching lines. The two misses alone cannot establish what EOS emitted.
  Rosetta preserves the submitted spelling and order in the native model.
- [VyOS trial 1](../fixtures/captures/vyos/largecomm/trial-1/attempt.json)
  stopped at statement six before commit. The
  [original candidate](../fixtures/captures/vyos/largecomm/trial-1/candidate.set)
  used `[0-9]{1,2}`. The [VyOS list validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/validators/bgp-large-community-list)
  requires at least two colons and excludes the comma. Rosetta now checks
  both conditions. The revised example uses `[0-9]+`, which also permits
  longer digit strings. Replacing a bounded repetition this way could change
  policy scope. Rosetta never substitutes one expression for another.
- [VyOS trial 2](../fixtures/captures/vyos/largecomm/provenance.json)
  committed all 16 revised statements. The [readback](../fixtures/captures/vyos/largecomm/running-readback.set)
  quoted additional values and retained their order. The two replacement
  values survived as separate leaves. Deleting by list reference remained
  distinct from clearing all values. The generated FRR configuration,
  exported attributes and reboot persistence remain untested.

## Reproduce the checks

From a development checkout, review the source, assumptions and unresolved
release questions for all eight profiles. The following commands use stored
fixtures only.

```sh
python -I tools/lab_plan.py --feature "BGP large communities"
python -m pytest -q tests/opennv -k 'largecomm or large_community'
```

For live work, begin with [image identity and isolation](../lab/README.md).
Use the image versions and runner revisions in each record to reproduce the
original experiment. Select **one** test at a time. Use a fresh private cache
for each Catalyst or EOS mode, inspect its result and confirm shutdown
before continuing. Keep raw output and image files outside the repository.

| Target | Independent commands |
|---|---|
| [Catalyst](../lab/c8000v/README.md) | `bash lab/c8000v/run.sh largecomm` |
| [SONiC](../lab/sonic/largecomm/README.md) | Run the packaged syntax probe and the CONFIG_DB campaign separately. |
| [EOS](../lab/eos/README.md) | Use `bash lab/eos/run.sh MODE` with `campaign-largecomm` or `campaign-largecomm-decimal`. Each includes controls that deliberately miss. Inspect the report when the runner exits nonzero. |
| [EOS peer](../lab/eos/policy/README.md) | Use `bash lab/eos/run.sh MODE` with `policy-large`, `policy-large-additive` or `policy-large-disabled`. |
| [VyOS](../lab/vyos/README.md) | `bash lab/vyos/run.sh largecomm` |
