# SONiC fabric variants

The `sonic-fabric-30` campaign exercised 30 research configurations against SONiC VS build `master.1318746-cbd805516`, source revision `cbd805516d447590cbfaa934ee0a444a66673b2f`. The trial ran 2026-12-29 from 08:48:26Z to 08:53:50Z. All 30 cases passed exact CONFIG_DB comparisons. The isolated guest was removed after the run. The [capture manifest](../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json) records the artifact and image digests and per-case input hashes. The exported readbacks and this repository's replay test are evidence for those CONFIG_DB fields and types. They do not prove traffic forwarding, ASIC programming, buffer adequacy, service behavior, or support on another release or platform.

## Priority maps and port bindings

The candidate adds `TC_TO_PRIORITY_GROUP_MAP`, `PFC_PRIORITY_TO_PRIORITY_GROUP_MAP`, and `MAP_PFC_PRIORITY_TO_QUEUE`. They project as `tc-to-pg`, `pfc-to-pg`, and `pfc-to-queue` maps. Their CONFIG_DB map keys are decimal strings. The supported domains are traffic class 0–15 to priority group 0–7, PFC priority 0–7 to priority group 0–7, and PFC priority 0–7 to queue 0–7. Sparse entries are valid. Both `global` and Ethernet port binding cases were captured.

`PORT_QOS_MAP` uses the modeled SONiC spellings `tc_to_pg_map`, `pfc_to_pg_map`, and `pfc_to_queue_map`. Each value names a map of the corresponding kind. `DSCP_TO_FC_MAP` and `MPLS_TC_TO_TC_MAP` are represented as standalone definitions because the pinned per-port model has no binding leaf for either table. Their ranges are DSCP 0–63 to forwarding class 0–7, and MPLS TC 0–7 to traffic class 0–15.

The [pinned TC-to-priority-group YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tc-priority-group-map.yang), [PFC-priority-to-queue YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-pfc-priority-queue-map.yang), [PFC-priority-to-priority-group YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-pfc-priority-priority-group-map.yang), [DSCP-to-forwarding-class YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dscp-fc-map.yang), [MPLS-TC YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mpls-tc-map.yang), and [port QoS YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang) use schema revision `07b0b1a0`. That revision is independent of the VS build revision `cbd80551`.

The flow cases keep `pfc_enable` and `pfcwd_sw_enable` independent. They cover omitted fields, nonempty masks, explicit empty masks, different priorities on two ports, and a port override of a global map. An empty string means the field is present with an empty mask. It is not equivalent to omission. Mask values use unique priorities 0–7.

These mappings only describe stored classification and pause relationships. They do not establish peer pause agreement, lossless behavior, headroom, watchdog safety, queue count, or ASIC support. Device checks report priority/headroom/pause review and queue-capability review flags for relevant bindings. Validate those matters against the target ASIC and release before deployment.

## Scheduler binding

The `scheduler` binding names a local `SCHEDULER` definition. The device check reports an unresolved name when the referenced scheduler is missing. Captured byte-rate and packet-rate examples use `meter_type`, `cir`, and `cbs`. The local scheduler key allows up to 64 characters, including periods after the initial alphanumeric character. Map names use a separate 32-character limit. The campaign tested CONFIG_DB storage only. It did not verify rate units, granularity, burst behavior, queue association, or ASIC support.

## VXLAN and EVPN variants

The remaining cases cover two IPv4 VTEPs, two IPv6 VTEPs, mixed address families across separate tunnels, selecting the second tunnel as an NVO source, VNI endpoints 1 and 16,777,215, L3 VNI-to-VRF and VLAN-interface associations, and IPv6 underlay addresses. They also preserve two CONFIG_DB encodings for the map's VLAN value. The common encoding uses a VLAN object name such as `Vlan100`. The numeric encoding stores the VLAN ID as a string such as `100`. A standalone dynamic map name is also retained because the YANG key does not need to embed its VLAN or VNI.

References remain explicit. A tunnel map names its tunnel and VLAN, an NVO names its source VTEP, and an L3 VNI case associates the VLAN interface with the same VRF whose VNI matches the map. The numeric VLAN-value case carries a device-check release review flag. Exact database storage does not establish that a particular release accepts both encodings operationally. The [pinned VXLAN YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang) and [pinned SONiC type definitions](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-types.yang) are the upstream sources for the campaign's modeled fields and VNI bounds.

## Replay and live rerun

The following command replays the saved evidence offline.

```sh
.venv/bin/python -m pytest tests/opennv/test_sonic_capture.py tests/opennv/test_sonic_fabric_capture.py tests/opennv/test_sonic_priority_maps.py tests/opennv/test_sonic_dual_tunnel.py tests/opennv/test_sonic_vxlan.py -q
```

A live rerun uses the prepared pinned SONiC VS image and a fresh private campaign cache. Do not reuse prior case results. The campaign runner checks the expected image identity. Export only after the runner finishes and removes its guest. Live execution is separate from the checked-in readbacks.

```sh
bash lab/sonic/run.sh campaign lab/sonic/campaign-fabric-30.json
bash lab/sonic/run.sh export-campaign lab/sonic/campaign-fabric-30.json "$(mktemp -d)/sonic-fabric-replay"
```

Keep the checked-in historical captures intact. Compare the fresh export separately.
