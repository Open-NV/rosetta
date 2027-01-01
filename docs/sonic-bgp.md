# SONiC BGP groups, policy and routing instances

Use `parse("sonic", text)` with generic FRR management CONFIG_DB JSON. The shared BGP model owns supported default-instance globals and simple numbered peers. The `sonic-bgp` YANG container owns other routing instances, peer groups, dynamic listen ranges, network and aggregate statements, per-family global knobs and extended sessions. Every neighbor key is scoped by VRF. Its family rows stay with that neighbor even if the JSON tables arrive in a different order. Overlapping ownership, duplicate keys or an unsupported field stop translation.

A group member can omit inherited options. Explicit false values, a disabled family and a missing family have different meanings. Rosetta checks the explicit values against session dependencies without writing inherited values into members. Each route-map leaf-list permits a single entry. The older scalar spelling can be round-tripped and triggers a separate review warning.

[Translate paired route filters through OpenConfig](openconfig-bgp-filters.md#how-sonic-applies-the-filters) for explicitly enabled unicast families in the default table. The [SONiC VS trial](../lab/sonic/bgp_filters/README.md) checks both directions against a live BGP peer.

**Check active rules after restart.** On our [tested virtual switch](../lab/sonic/bgp_startup/README.md), all seven BGP policy tables survived a restart while the running router had none of the settings. [Compare the active FRR lines](openconfig-bgp-filters.md#compare-saved-and-active-sonic-filters) with the intended policy, then verify route exchange with a peer.

## Evidence and dependencies

All [18 original tests](../fixtures/captures/sonic/campaigns/sonic-routing-18/manifest.json) matched the supplied rows, field names and JSON types on Docker VS. Five also demonstrate that Redis accepts incomplete policy references.

| Fixture suffix | Additional dependency for policy validation |
| --- | --- |
| `family-apply-map` | Both inbound and outbound names need ROUTE_MAP_SET declarations and statements. |
| `family-default-map` | The default-originate policy needs a named set and statement. |
| `network-policy` | The network policy needs a named set and statement. |
| `vrf-import-map` | The import filter needs a named set and statement. |
| `family-prefix-in` | The referenced IPv6 set needs a matching PREFIX_SET and membership. An older PREFIX_LIST row does not declare that set. |

Use `check_device("sonic", text, readback=observed)` to compare typed intent and view outstanding dependencies separately. The comparison covers configuration only. Check FRR management mode, policy application, peer establishment, prefix counts and route selection in an isolated routing lab. Review VRF leaks, dynamic admission, reflection, default propagation, BFD and forwarding on the selected release and hardware.

## Pinned sources

The upstream models define the accepted key layouts and field types for [neighbor tables](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang), [common session and family fields](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang), [groups and listening prefixes](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-peergroup.yang), and [global BGP tables](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang). The [route-map](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang) and [routing-policy sets](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang) models define the policy targets. These pinned schemas are independent of the VS build recorded in each capture.
