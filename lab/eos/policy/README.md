# Isolated BGP prefix-policy campaign

## Compare two providers

The [two-provider test](competing.py) converts an IOS XE policy through OpenConfig and checks the exact EOS commands before applying them. Use the [licensed local image](../README.md#image-and-isolation) and run from the repository root with Rosetta installed.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh policy-competing
cat "$ROSETTA_CACHE_DIR/captures/policy-competing/exchange.json"
```

The switch uses three private Ethernet links and Docker networking is disabled. Ethernet1 and Ethernet2 connect to [BGP speakers](competing_worker.py) in one separate network namespace. Ethernet3 connects a [UDP client](competing_traffic.py) in that namespace. The router ports use `192.0.2.101/30`, `192.0.2.105/30` and `198.51.100.1/30` respectively. All three are routed interfaces.

The backup announces first. The primary advertises a longer AS path but receives higher local preference from the translated import policy. The primary withdraws and returns, then both neighbors withdraw. At each stage the runner checks both paths, the selected route, packet delivery, the blocked prefix and the absence of transit advertisements. The guest is removed on exit. See the [results and offline tests](../../../fixtures/captures/eos/policy-competing/README.md).

## Check an inbound preference of 150

The original `eos-prefix-list-route-map` [example](../../../fixtures/research/eos.json) names a neighbor without giving its AS number. Rosetta keeps this as an incomplete input. The [regression test](../../../tests/opennv/test_eos_policy_preference.py) shows exactly which line supplies the missing context.

The separate `eos-bgp-inbound-policy-complete` case uses peer 192.0.2.102 in AS 64513. The import and export maps have different names and match different prefixes. A filter moved to the wrong direction can still look like valid configuration.

Run `ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh policy-preference` from the repository root with the [local image](../README.md#image-and-isolation) and Rosetta installed. The runner checks Rosetta's commands against a fixed list before applying them. It reads back the route maps and neighbor attachments in context, then checks the local preference on the selected route before and after verifying exports.

| Direction | Required result |
|---|---|
| Inbound | Select 203.0.113.0/25 through 192.0.2.102 at local preference 150. Exclude 203.0.113.128/25. |
| Outbound | Keep both 198.51.100.0/25 and 198.51.100.128/25 locally. Send the peer only 198.51.100.0/25. |
| Withdrawal | Remove the imported route. Keep both locally originated routes. |

The [filtered configuration](../../../fixtures/captures/eos/policy-preference/preference.cfg) preserves the order returned by the switch. The [Arista BGP reference](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) shows the optional AIGP column. The test checks the labeled local preference field so a matching metric or weight cannot count as success.

### What the switch returned

In the [recorded exchange](../../../fixtures/captures/eos/policy-preference/exchange.json), cEOSarm-lab 4.35.8M returned the AIGP column. Both samples identified 150 as the local preference. All three checks above passed. This one-peer experiment cannot show how two competing paths would be ranked or whether packets would reach the destination.

The first attempt matched the configuration but the checker expected fewer columns. A second stopped when a hostname change altered the CLI prompt. [Trial 3](https://github.com/Open-NV/rosetta/commit/e99bc27ddf7ddf8e1b6513454dfce3e7b2d1b039) kept the guest hostname and completed the exchange. Use `python -m pytest -q tests/opennv/test_eos_policy_preference.py` for offline replay.

## Check prefix filters alone

Run this experiment with `bash lab/eos/run.sh policy`. It starts one new guest using the same verified
local image, one CPU, 3 GiB memory cap, Docker `--network none`, internal
veth-only peer link, and existing owned-container cleanup.

The campaign installs one IPv4 prefix-list and route-map in each direction.
The isolated Python peer advertises `203.0.113.0/25` and
`203.0.113.128/25`.
EOS should accept the first and reject the second. EOS originates
`198.51.100.0/25` and `198.51.100.128/25`. The campaign confirms both routes
are selected locally, then the peer requires the first as the exact export
set and rejects any extra announcement. It then withdraws both
inbound prefixes, and the host requires a live BGP table with the permitted
local route still selected and both peer routes absent.

All values use RFC 5737 documentation networks and private BGP endpoints.
The campaign checks route selection and BGP UPDATEs; it does not test packet
forwarding, production convergence, other address families, hardware behavior,
or policy scale. Readback JSON is sanitized and stored in the external EOS
cache; raw CLI output is not retained by the policy checker.

The policy uses Arista's documented prefix-list and route-map match syntax,
and BGP neighbor route-map application syntax:
[ACLs and Route Maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps),
[BGP](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp).

Run the offline checks with `python -m pytest tests/opennv/test_eos_peer_policy.py`.

## Observed on cEOSarm-lab 4.35.8M

The [submitted commands](../../../fixtures/captures/eos/policy/candidate.txt) include configuration mode transitions. The [verified lines](../../../fixtures/captures/eos/policy/verified-lines.txt) are a sorted set of exact matches from the guest's running configuration. Sorting discards CLI context. Do not apply that file as configuration.

The [BGP exchange](../../../fixtures/captures/eos/policy/readback.json) passed on an isolated guest. The peer advertised both incoming prefixes in the same UPDATE. The default BGP table showed the permitted route through the peer and no entry for the other prefix. Both locally originated routes were selected. The peer received only the permitted export during the observation window. The learned prefix disappeared after withdrawal while both local routes remained selected. This verifies one set of IPv4 policies and peer behavior. It does not establish packet forwarding, timing guarantees or support for other releases.

## Translated route filters

Run `bash lab/eos/run.sh policy-openconfig` with the [EOS lab prerequisites](../README.md) and Rosetta installed in the active Python environment. The launcher uses the isolated peer above. It first converts [the IOS XE file](../../../examples/iosxe-bgp-filters.cfg) through OpenConfig and checks that every command matches the approved EOS input. Its inbound policy denies the upper /25 before allowing a wider range. Its export policy permits only the lower local /25.

The launcher puts the translated files, lab setup and filtered configuration under `captures/policy/` in the external cache. The speaker saves its observations under `policy/`. Use a fresh cache for each trial. The [recorded results](../../../docs/openconfig-bgp-filters.md) separate the translated settings from the lab-only routes.

## Continuation trial

Run `bash lab/eos/run.sh policy-continue` with the image and ownership checks from the [EOS lab](../README.md). Start with all network guests stopped. The [fixed plan](continue_policy.py) replaces only the prefix and map definitions of the standard peer exchange. A scoped allowlist checks the running map children and BGP attachments. The runner normalizes trailing spaces and retains indentation. An unexpected child, duplicate, or changed parent fails the trial.

The first attempt stopped before the peer exchange because the depth check compared the entire CLI line including trailing whitespace. A fresh cEOSarm 4.35.8M guest passed the revised comparison, peer exchange, second inbound check after export, and withdrawal. The [stored readback](../../../fixtures/captures/eos/policy-continue/continuation.cfg) contains only the policy and neighbor subset. The [peer result](../../../fixtures/captures/eos/policy-continue/readback.json) contains the exact prefix decisions. No assertions cover convergence time, path attributes, persistence, or packet forwarding.

Replay the retained configuration and status locally with `python -m pytest -q tests/opennv/test_eos_policy_continue.py`.

## Exported MED after continuation

Run `bash lab/eos/run.sh policy-med` with all other lab guests stopped. This mode adds one command to the existing continuation test. In the outbound map, permit 10 continues evaluation, deny 20 filters the second prefix and permit 30 sets MED 75 for the survivor. The configuration check requires the action within that last clause and verifies both attachment directions.

The [synthetic peer](peer_worker.py) uses a [MED decoder](med_wire.py) on every IPv4 announcement. Its verification event requires the allowed export to have appeared with a single four-byte MED of 75. Missing, duplicate, malformed or different values stop the run. End-of-RIB and plain withdrawals carry no announcements. The original inbound selection, export set, stability and withdrawal checks still apply.

The private capture holds a filtered `med.cfg`, submitted commands and fixed outcome fields. The peer checks IPv4 eBGP within a private guest namespace. See the [metric guide](../../../docs/route-metrics.md) for other profiles and command forms.

## Standard community export

Use a fresh private cache and a fresh cEOS instance for each selector. Run one command at a time and verify that the first container stopped before starting the second.

```sh
ROSETTA_CACHE_DIR="$HOME/Library/Caches/opennv-rosetta/eos/export-standard" bash lab/eos/run.sh policy-standard
ROSETTA_CACHE_DIR="$HOME/Library/Caches/opennv-rosetta/eos/export-extended" bash lab/eos/run.sh policy-extended
```

Both variants add `set community 64512:120 additive` to the final permit of the existing MED policy. The same isolated eBGP peer must see only 198.51.100.0/25 with MED 75. The `standard` selector must carry precisely the synthetic standard community. The `extended` selector must suppress that standard attribute. Neither variant originates extended or large communities. The negative control cannot establish that an actual extended community would traverse the session.

The worker checks each IPv4 announcement through the final withdrawal check. [Assembly tests](../../../tests/opennv/test_eos_community_peer.py) execute the same worker with synthetic UPDATE payloads. [Decoder tests](../../../tests/opennv/test_eos_community_wire.py) check lengths, flags, duplicates, incorrect values and end-of-RIB handling. Keep the sanitized candidate, scoped `communities.cfg` and exchange evidence. Keep the raw CLI logs private.
