# Neighbor limits with outbound policy

Each offline input configures a receive limit of 200 alongside the [export metric example](../route-metrics/). The local AS is 64512 and the neighbor is 192.0.2.2 in AS 64513. Each test changes one cap or breaks one policy reference while leaving the other setting alone. The [profile-specific assertions](../../../tests/opennv/test_bgp_limit_policy_bindings.py) cover both the scope and the resulting values.

| Input | Scope | What to check |
|---|---|---|
| [Classic IOS](ios.cfg) | Global neighbor | 90 percent and restart in five minutes |
| [Autonomous IOS XE](iosxe.cfg) | IPv4 unicast with explicit activation | 90 percent and discard-extra |
| [Managed IOS XE](iosxe_sdwan.cfg) | Service VRF 10 with explicit remote AS | 90 percent and restart in five minutes. Confirm Manager ownership and preview. |
| [NX-OS](nxos.cfg) | Neighbor IPv4 unicast | 90 percent and discard |
| [IOS XR](iosxr.cfg) | Neighbor IPv4 unicast | 90 percent and discard-extra-paths. Review additional paths and apply an inbound policy separately. |
| [EOS](eos.cfg) | Global neighbor | 90 percent and warning-only. Check the routes retained above the cap. |
| [SONiC](sonic.json) | Default VRF, IPv4 unicast | Threshold 90, explicit false warning flag and 300-second restart field in CONFIG_DB |
| [VyOS](vyos.set) | IPv4 unicast | Independent send cap of 40 alongside the receive cap |

**Use these fragments only for offline regression.** The SONiC example has an unfiltered permit. The other policies select one test prefix. None provisions a complete peering, traffic path, inbound filter or change procedure. The [vendor references and separate guest results](../../../docs/bgp-prefix-limits.md) apply to individual settings. These combined examples have no end-to-end lab result.

## Multi-peer regression

Run this from the repository root with Rosetta available in the Python environment.

```sh
python tools/metric_neighbors.py --prefix-limits
```

The [offline sweep](../../../tools/metric_neighbors.py) generates 128 synthetic neighbors per profile. Each gets its own receive limit, export policy and metric. It checks the typed value under every peer and compares three readbacks. One increases the final receive limit by one, another swaps the first and last limits and the third swaps the two valid export attachments. All referenced policies still exist. The two swaps leave aggregate totals unchanged. The output contains hashes and counts. This measures configuration drift detection only.
