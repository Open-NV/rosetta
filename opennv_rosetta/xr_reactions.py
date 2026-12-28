"""IOS XR 7.11 IP SLA threshold reaction and trigger projection."""

from __future__ import annotations

import re

from .model import ConfigError

KEY = "xr-reactions"
PROFILES = {"iosxr"}
_OPERATION = re.compile(r"[1-9][0-9]{0,3}")
_REACT = re.compile(
    r"react (connection-loss|jitter-average(?: (?:dest-to-source|source-to-dest))?|"
    r"packet-loss(?: (?:dest-to-source|source-to-dest))?|rtt|timeout|verify-error)"
)
_NUMBER = re.compile(r"[0-9]+")


def _require(ok: bool, message: str = "Invalid or unsupported IOS XR IP SLA reaction") -> None:
    if not ok:
        raise ConfigError(message)


def _operation_id(value: str) -> int:
    _require(isinstance(value, str) and _OPERATION.fullmatch(value) is not None)
    ident = int(value)
    _require(1 <= ident <= 2048, "IOS XR IP SLA operation IDs must be 1 through 2048")
    return ident


def _int(value: str, low: int, high: int, what: str) -> int:
    _require(isinstance(value, str) and _NUMBER.fullmatch(value) is not None, f"Invalid {what}")
    result = int(value)
    _require(low <= result <= high, f"{what} is outside the documented range")
    return result


class Projection:
    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES, "IP SLA reactions require IOS XR"
        )
        self.profile = profile
        self.operations: dict[int, dict] = {}
        self.triggers: list[dict] = []
        self.trigger_pairs: set[tuple[int, int]] = set()
        self.current_reaction: tuple[int, str] | None = None

    def _operation(self, ident: int) -> dict:
        return self.operations.setdefault(ident, {"id": ident, "reaction": []})

    def _set_reaction(self, ident: int, react: str) -> dict:
        row = self._operation(ident)
        reactions = row["reaction"]
        _require(not any(item["type"] == react for item in reactions), "Duplicate IP SLA reaction")
        item = {"type": react, "action": []}
        reactions.append(item)
        self.current_reaction = (ident, react)
        return item

    def _current(self) -> dict:
        _require(self.current_reaction is not None, "Reaction child command has no react parent")
        ident, react = self.current_reaction
        row = self.operations[ident]
        return next(item for item in row["reaction"] if item["type"] == react)

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents

        # Accept both the flattened global syntax and the native XR `ipsla` block.
        match = re.fullmatch(r"(?:ipsla )?reaction operation ([0-9]+)", command)
        if match and (
            (not parents and command.startswith("ipsla "))
            or (parents == ("ipsla",) and command.startswith("reaction "))
        ):
            ident = _operation_id(match[1])
            _require(ident not in self.operations, "Duplicate IP SLA reaction operation")
            self._operation(ident)
            self.current_reaction = None
            return True

        match = re.fullmatch(r"(?:ipsla )?reaction trigger ([0-9]+) ([0-9]+)", command)
        if match and (
            (not parents and command.startswith("ipsla "))
            or (parents == ("ipsla",) and command.startswith("reaction "))
        ):
            source, target = _operation_id(match[1]), _operation_id(match[2])
            _require(source != target, "An IP SLA operation cannot trigger itself")
            pair = (source, target)
            _require(pair not in self.trigger_pairs, "Duplicate IP SLA reaction trigger")
            self.trigger_pairs.add(pair)
            self.triggers.append({"source-operation": source, "target-operation": target})
            return True

        operation_parent = None
        if len(parents) == 2 and parents[0] == "ipsla":
            m = re.fullmatch(r"reaction operation ([0-9]+)", parents[1])
            if m:
                operation_parent = _operation_id(m[1])
        elif len(parents) == 1:
            m = re.fullmatch(r"ipsla reaction operation ([0-9]+)", parents[0])
            if m:
                operation_parent = _operation_id(m[1])

        if operation_parent is not None:
            m = _REACT.fullmatch(command)
            if m:
                react = m[1]
                if react.startswith("jitter-average "):
                    react = "jitter-average " + react.split()[1]
                elif react.startswith("packet-loss "):
                    react = "packet-loss " + react.split()[1]
                self._set_reaction(operation_parent, react)
                return True
            if command.startswith("react "):
                raise ConfigError("Unsupported or malformed IOS XR reaction element")

        react_parent = None
        if len(parents) == 3 and parents[0] == "ipsla":
            m_op = re.fullmatch(r"reaction operation ([0-9]+)", parents[1])
            m_react = _REACT.fullmatch(parents[2])
            if m_op and m_react:
                ident = _operation_id(m_op[1])
                react = m_react[1]
                react_parent = (ident, react)
        elif len(parents) == 2:
            m_op = re.fullmatch(r"ipsla reaction operation ([0-9]+)", parents[0])
            m_react = _REACT.fullmatch(parents[1])
            if m_op and m_react:
                ident = _operation_id(m_op[1])
                react_parent = (ident, m_react[1])

        if react_parent is not None:
            self.current_reaction = react_parent
            _require(
                react_parent[0] in self.operations, "Reaction operation must be declared first"
            )
            row = self._current()
            if m := re.fullmatch(r"action (logging|trigger)", command):
                _require(m[1] not in row["action"], "Duplicate IP SLA reaction action")
                row["action"].append(m[1])
                return True
            if command.startswith("action "):
                raise ConfigError("Unsupported or malformed IOS XR reaction action")
            if m := re.fullmatch(r"threshold type immediate", command):
                self._put_threshold_type(row, {"type": "immediate"})
                return True
            if m := re.fullmatch(r"threshold type consecutive ([0-9]+)", command):
                self._put_threshold_type(
                    row, {"type": "consecutive", "occurrences": _int(m[1], 1, 16, "occurrences")}
                )
                return True
            if m := re.fullmatch(r"threshold type xofy ([0-9]+) ([0-9]+)", command):
                x = _int(m[1], 1, 16, "x-value")
                y = _int(m[2], 1, 16, "y-value")
                _require(x <= y, "IP SLA xofy threshold requires x no greater than y")
                self._put_threshold_type(row, {"type": "xofy", "x": x, "y": y})
                return True
            if m := re.fullmatch(r"threshold type average ([0-9]+)", command):
                _require(
                    row["type"].split()[0] in {"jitter-average", "packet-loss", "rtt"},
                    "Average threshold is supported only for jitter-average, packet-loss, and rtt",
                )
                self._put_threshold_type(
                    row, {"type": "average", "probes": _int(m[1], 1, 16, "number-of-probes")}
                )
                return True
            if m := re.fullmatch(r"threshold lower-limit ([0-9]+) upper-limit ([0-9]+)", command):
                _require(
                    row["type"].split()[0] in {"jitter-average", "packet-loss"},
                    "Numeric lower/upper thresholds are supported for jitter-average and packet-loss",
                )
                lower = _int(m[1], 1, 4294967295, "lower-limit")
                upper = _int(m[2], 5000, 4294967295, "upper-limit")
                _require(lower < upper, "IP SLA lower threshold must be less than upper threshold")
                _require("threshold" not in row, "Duplicate IP SLA numeric threshold")
                row["threshold"] = {"lower-limit": lower, "upper-limit": upper}
                return True
            if command.startswith("threshold "):
                raise ConfigError("Unsupported or malformed IOS XR reaction threshold")

        # Fail closed on malformed commands in the feature's own parent paths.
        if command.startswith("reaction operation ") or command.startswith("reaction trigger "):
            raise ConfigError("Malformed IOS XR reaction operation or trigger")
        if command.startswith("react ") and any("reaction operation " in p for p in parents):
            raise ConfigError("Malformed IOS XR reaction command")
        if (command.startswith("action ") or command.startswith("threshold ")) and any(
            p.startswith("react ") for p in parents
        ):
            raise ConfigError("Malformed IOS XR reaction child command")
        return False

    @staticmethod
    def _put_threshold_type(row: dict, value: dict) -> None:
        _require("threshold-type" not in row, "Duplicate IP SLA threshold type")
        row["threshold-type"] = value

    def data(self):
        if not self.operations and not self.triggers:
            return None
        data = {"profile": self.profile}
        if self.operations:
            data["operation"] = [self.operations[key] for key in sorted(self.operations)]
        if self.triggers:
            data["trigger"] = list(self.triggers)
        validate(data)
        return data


def validate(subtree):
    _require(
        isinstance(subtree, dict)
        and subtree.get("profile") == "iosxr"
        and set(subtree) <= {"profile", "operation", "trigger"}
        and bool(set(subtree) - {"profile"}),
        "Invalid IOS XR reactions model",
    )
    _require(
        bool(subtree.get("operation") or subtree.get("trigger")),
        "IOS XR reactions model cannot be empty",
    )
    operations = subtree.get("operation", [])
    _require(isinstance(operations, list))
    indexed = {}
    for operation in operations:
        _require(
            isinstance(operation, dict)
            and set(operation) == {"id", "reaction"}
            and type(operation["id"]) is int
            and 1 <= operation["id"] <= 2048
            and operation["id"] not in indexed
            and isinstance(operation["reaction"], list)
            and bool(operation["reaction"]),
            "Invalid IOS XR reaction operation",
        )
        indexed[operation["id"]] = operation
        seen_reactions = set()
        for reaction in operation["reaction"]:
            _require(
                isinstance(reaction, dict)
                and set(reaction) <= {"type", "action", "threshold-type", "threshold"}
                and isinstance(reaction.get("type"), str)
                and isinstance(reaction.get("action"), list)
                and bool(reaction["action"])
                and all(
                    isinstance(item, str) and item in {"logging", "trigger"}
                    for item in reaction["action"]
                )
                and len(set(reaction["action"])) == len(reaction["action"]),
                "Invalid IOS XR reaction entry",
            )
            kind = reaction["type"]
            _require(
                kind
                in {
                    "connection-loss",
                    "jitter-average",
                    "jitter-average dest-to-source",
                    "jitter-average source-to-dest",
                    "packet-loss",
                    "packet-loss dest-to-source",
                    "packet-loss source-to-dest",
                    "rtt",
                    "timeout",
                    "verify-error",
                }
                and kind not in seen_reactions,
                "Invalid or duplicate IOS XR reaction type",
            )
            seen_reactions.add(kind)
            threshold_type = reaction.get("threshold-type")
            if "threshold-type" in reaction:
                _require(
                    isinstance(threshold_type, dict) and isinstance(threshold_type.get("type"), str)
                )
                t = threshold_type["type"]
                if t == "immediate":
                    _require(set(threshold_type) == {"type"})
                elif t == "consecutive":
                    _require(
                        set(threshold_type) == {"type", "occurrences"}
                        and type(threshold_type["occurrences"]) is int
                        and 1 <= threshold_type["occurrences"] <= 16
                    )
                elif t == "xofy":
                    _require(
                        set(threshold_type) == {"type", "x", "y"}
                        and type(threshold_type["x"]) is int
                        and type(threshold_type["y"]) is int
                        and 1 <= threshold_type["x"] <= threshold_type["y"] <= 16
                    )
                elif t == "average":
                    _require(
                        kind.split()[0] in {"jitter-average", "packet-loss", "rtt"}
                        and set(threshold_type) == {"type", "probes"}
                        and type(threshold_type["probes"]) is int
                        and 1 <= threshold_type["probes"] <= 16
                    )
                else:
                    raise ConfigError("Unsupported IOS XR threshold type")
            if "threshold" in reaction:
                threshold = reaction["threshold"]
                _require(
                    kind.split()[0] in {"jitter-average", "packet-loss"}
                    and isinstance(threshold, dict)
                    and set(threshold) == {"lower-limit", "upper-limit"}
                    and type(threshold["lower-limit"]) is int
                    and type(threshold["upper-limit"]) is int
                    and 1 <= threshold["lower-limit"] < threshold["upper-limit"] <= 4294967295
                    and threshold["upper-limit"] >= 5000,
                    "Invalid IOS XR lower/upper threshold",
                )
    triggers = subtree.get("trigger", [])
    _require(isinstance(triggers, list))
    seen_pairs = set()
    for trigger in triggers:
        _require(
            isinstance(trigger, dict)
            and set(trigger) == {"source-operation", "target-operation"}
            and type(trigger["source-operation"]) is int
            and type(trigger["target-operation"]) is int
            and 1 <= trigger["source-operation"] <= 2048
            and 1 <= trigger["target-operation"] <= 2048
            and trigger["source-operation"] != trigger["target-operation"],
            "Invalid IOS XR reaction trigger",
        )
        pair = (trigger["source-operation"], trigger["target-operation"])
        _require(pair not in seen_pairs, "Duplicate IOS XR reaction trigger")
        seen_pairs.add(pair)
        source = indexed.get(pair[0])
        _require(
            source is not None
            and any("trigger" in reaction["action"] for reaction in source["reaction"]),
            "Trigger source must have an action trigger reaction",
        )


def render(profile: str, subtree) -> str:
    validate(subtree)
    _require(profile == subtree["profile"], "IOS XR reactions require their source profile")
    lines = ["ipsla"]
    for operation in subtree.get("operation", []):
        lines.append(f" reaction operation {operation['id']}")
        for reaction in operation["reaction"]:
            lines.append(f"  react {reaction['type']}")
            for action in reaction["action"]:
                lines.append(f"   action {action}")
            threshold_type = reaction.get("threshold-type")
            if threshold_type:
                kind = threshold_type["type"]
                if kind == "immediate":
                    lines.append("   threshold type immediate")
                elif kind == "consecutive":
                    lines.append(f"   threshold type consecutive {threshold_type['occurrences']}")
                elif kind == "xofy":
                    lines.append(
                        f"   threshold type xofy {threshold_type['x']} {threshold_type['y']}"
                    )
                else:
                    lines.append(f"   threshold type average {threshold_type['probes']}")
            threshold = reaction.get("threshold")
            if threshold:
                lines.append(
                    "   threshold lower-limit "
                    f"{threshold['lower-limit']} upper-limit {threshold['upper-limit']}"
                )
            lines.append("  !")
        lines.append(" !")
    for trigger in subtree.get("trigger", []):
        lines.append(
            f" reaction trigger {trigger['source-operation']} {trigger['target-operation']}"
        )
    lines.append("!")
    return "\n".join(lines) + "\n"
