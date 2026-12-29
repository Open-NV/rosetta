# SONiC CONFIG_DB path checks

`opennv_rosetta.sonic_paths` checks table and field names in a SONiC
CONFIG_DB JSON fragment against the repository's pinned SONiC YANG path
extract. It provides an offline structural check. Runtime acceptance requires
separate evidence.

```sh
python tools/sonic_paths.py candidate.json
cat candidate.json | python tools/sonic_paths.py
```

The report contains positional indexes and status codes only; it does not echo
table names, entry keys, field names, or values. `known` means the pinned
extract contains a table or field path. `unverified_table` and
`unverified_field` identify paths whose support cannot be established from the
available extract. `invalid_key` and `invalid_value` identify a known QoS map
child that violates the checked numeric bounds. Other value domains, required
fields, leafrefs, cross-field rules, and table-specific entry keys are not
validated.

The path snapshot contains 1,841 leaves from 144 source modules and records
five unresolved YANG imports. Common ACL CONFIG_DB tables remain unverified
because the available extraction does not include their schema.

Nine QoS mapping tables have additional shape checks based on the pinned YANG. See the [fabric trials](sonic-fabric-variants.md) for per-table sources and readbacks.

| Table | Child key domain | Child value |
| --- | --- | --- |
| `DSCP_TO_TC_MAP` | DSCP 0–63 | traffic class 0–15 |
| `DOT1P_TO_TC_MAP` | dot1p 0–7 | traffic class 0–15 |
| `TC_TO_DSCP_MAP` | traffic class 0–15 | DSCP 0–63 |
| `TC_TO_QUEUE_MAP` | traffic class 0–15 | queue index 0–9 |
| `TC_TO_PRIORITY_GROUP_MAP` | traffic class 0–15 | priority group 0–7 |
| `PFC_PRIORITY_TO_PRIORITY_GROUP_MAP` | priority 0–7 | priority group 0–7 |
| `MAP_PFC_PRIORITY_TO_QUEUE` | priority 0–7 | queue index 0–7 |
| `DSCP_TO_FC_MAP` | DSCP 0–63 | forwarding class 0–7 |
| `MPLS_TC_TO_TC_MAP` | MPLS TC 0–7 | traffic class 0–15 |

The dynamic child values must use CONFIG_DB's serialized string form. Nested
objects, arrays, and non-string scalars are rejected. Numeric keys outside the
YANG domain are reported as invalid. Nonnumeric keys stay unverified. The
`qindex` leaf is only typed as a string in the available YANG, so its
platform-specific availability remains unverified. The traffic-class domain
comes from the pinned `stypes:tc_type` typedef and the queue-index domain from
its YANG description. The remaining numeric domains come
from the pinned [DSCP-to-TC YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dscp-tc-map.yang),
[dot1p-to-TC YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dot1p-tc-map.yang),
[TC-to-DSCP YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tc-dscp-map.yang),
and [TC-to-queue YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-tc-queue-map.yang).
The optional empty `qindex` spelling is permitted by its YANG pattern but is
reported as unverified because it does not identify a usable queue.

Regenerate the compact table and field index after fetching the pinned inputs
with `python tools/schema_index.py --full`:

```sh
python tools/sonic_paths.py --generate
```

The generator input is `.lab-cache/sources/sonic-paths.tsv`. Its source
revision and summary are recorded in `inventory/schema/sonic.json`. The
generated index is `opennv_rosetta/yang/sonic-paths.json`.

## Strict QoS translation

The OpenNV `sonic-qos` container carries the nine maps above. Seven have
`PORT_QOS_MAP` bindings in the pinned schema. DSCP-to-FC and MPLS-TC-to-TC are standalone. Supply the referenced map in the same model.
Map edits match the kind, name and numeric input. This keeps equal names in
different tables independent. The parser accepts `global` and numbered
`Ethernet` targets. A port's existence and physical capabilities still need
to be checked against the device. The [pinned binding model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port-qos-map.yang)
references PORT or global. CONFIG_DB also stored a
[PortChannel1 binding](../fixtures/captures/sonic/campaigns/sonic-access-36/sonic-more-qos-portchannel-map.json).
That observation establishes storage only. Strict translation rejects this target.

The PFC and software watchdog priority masks are independent. A present empty
string disables all priorities for that property. Omitting a property from an
edit leaves the original mask intact. The hardware cases require separate
checks for buffer headroom, watchdog action, pause counters and queue programming.
