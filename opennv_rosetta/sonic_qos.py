"""SONiC traffic-class mappings, priority masks and explicitly scoped bindings."""

import re

from .model import ConfigError
from .sonic_paths import _model, _nested_map_status

KINDS = {
    "DSCP_TO_TC_MAP": "dscp-to-tc",
    "DOT1P_TO_TC_MAP": "dot1p-to-tc",
    "TC_TO_QUEUE_MAP": "tc-to-queue",
    "TC_TO_DSCP_MAP": "tc-to-dscp",
    "TC_TO_PRIORITY_GROUP_MAP": "tc-to-pg",
    "PFC_PRIORITY_TO_PRIORITY_GROUP_MAP": "pfc-to-pg",
    "MAP_PFC_PRIORITY_TO_QUEUE": "pfc-to-queue",
    "MPLS_TC_TO_TC_MAP": "mpls-tc-to-tc",
    "DSCP_TO_FC_MAP": "dscp-to-fc",
}
TABLES = {kind: name for name, kind in KINDS.items()}
# PORT_QOS_MAP uses abbreviated keys, and the pinned binding model has no
# per-port fields for MPLS_TC_TO_TC_MAP or DSCP_TO_FC_MAP.
BINDINGS = {
    "dscp_to_tc_map": "dscp-to-tc",
    "dot1p_to_tc_map": "dot1p-to-tc",
    "tc_to_queue_map": "tc-to-queue",
    "tc_to_dscp_map": "tc-to-dscp",
    "tc_to_pg_map": "tc-to-pg",
    "pfc_to_pg_map": "pfc-to-pg",
    "pfc_to_queue_map": "pfc-to-queue",
    "scheduler": "scheduler",
}
MASKS = {"pfc_enable": "pfc-priority", "pfcwd_sw_enable": "watchdog-priority"}


def _check(table, key, value):
    spec = _model()["tables"][table]
    if _nested_map_status(spec, key, value) != "known":
        raise ConfigError("Invalid or unverifiable SONiC QoS map element")


def consume(qos, table, key, fields):
    if table in KINDS:
        entries = []
        for index, value in fields.items():
            _check(table, index, value)
            entries.append({"input": int(index), "output": int(value)})
        qos.setdefault("qos-map", []).append(
            {"kind": KINDS[table], "name": key, "map-entry": entries}
        )
        return True
    if table != "PORT_QOS_MAP":
        return False
    row = {"port": key}
    for field, value in fields.items():
        if field in BINDINGS:
            row[BINDINGS[field]] = value
        elif (
            field in MASKS
            and isinstance(value, str)
            and re.fullmatch(r"([0-7](,[0-7]){0,7})?", value)
        ):
            # A present empty mask explicitly disables that function on all priorities.
            row[MASKS[field]] = {"priority": [int(n) for n in value.split(",")]} if value else {}
        else:
            raise ConfigError("Unsupported SONiC port QoS property")
    qos.setdefault("qos-binding", []).append(row)
    return True


def validate(qos):
    definitions = set()
    for row in qos.get("qos-map", []):
        definitions.add((row["kind"], row["name"]))
        for pair in row["map-entry"]:
            _check(TABLES[row["kind"]], str(pair["input"]), str(pair["output"]))
    for binding in qos.get("qos-binding", []):
        if len(binding) <= 1:
            raise ConfigError("Empty SONiC QoS binding")
        for kind in TABLES:
            if kind in binding and (kind, binding[kind]) not in definitions:
                raise ConfigError("SONiC QoS binding requires a matching map definition")


def render(qos):
    result = {}
    for row in qos.get("qos-map", []):
        entries = {str(pair["input"]): str(pair["output"]) for pair in row["map-entry"]}
        result.setdefault(TABLES[row["kind"]], {})[row["name"]] = entries
    for row in qos.get("qos-binding", []):
        fields = {field: row[kind] for field, kind in BINDINGS.items() if kind in row}
        for field, key in MASKS.items():
            if key in row:
                fields[field] = ",".join(str(n) for n in row[key].get("priority", []))
        result.setdefault("PORT_QOS_MAP", {})[row["port"]] = fields
    return result
