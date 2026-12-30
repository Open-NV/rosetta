"""Strict, selected Modular QoS CLI across IOS-family, EOS, NX-OS and XR.

This module represents policy definitions and attachments. It does not model
platform queue hardware, traffic counters, ACL contents, or service behavior.
"""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}")
DSCP_NAMES = {
    "af11",
    "af12",
    "af13",
    "af21",
    "af22",
    "af23",
    "af31",
    "af32",
    "af33",
    "af41",
    "af42",
    "af43",
    "cs0",
    "cs1",
    "cs2",
    "cs3",
    "cs4",
    "cs5",
    "cs6",
    "cs7",
    "ef",
}
DSCP_VALUES = {
    "af11": 10,
    "af12": 12,
    "af13": 14,
    "af21": 18,
    "af22": 20,
    "af23": 22,
    "af31": 26,
    "af32": 28,
    "af33": 30,
    "af41": 34,
    "af42": 36,
    "af43": 38,
    "cs0": 0,
    "cs1": 8,
    "cs2": 16,
    "cs3": 24,
    "cs4": 32,
    "cs5": 40,
    "cs6": 48,
    "cs7": 56,
    "ef": 46,
}


def _dscp_key(value: str) -> int:
    if value in DSCP_VALUES:
        return DSCP_VALUES[value]
    return int(value)


def _name(value: str) -> str:
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ConfigError("Invalid QoS identifier")
    return value


def _uint(value: str, low: int, high: int, *, label: str = "QoS number") -> int:
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,11}", value):
        raise ConfigError(f"Invalid {label}")
    result = int(value)
    if not low <= result <= high:
        raise ConfigError(f"{label} out of range")
    return result


def _leaf_uint(value, low: int, high: int, *, label: str = "QoS number") -> None:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(f"{label} out of range")


def _put(row: dict, key: str, value) -> None:
    if key in row:
        raise ConfigError("Duplicate QoS setting")
    row[key] = value


def _class_header(platform: str, line: str):
    if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"}:
        match = re.fullmatch(r"class-map(?: (match-any|match-all))? (\S+)", line)
        if match:
            return "standard", match[1] or "match-all", _name(match[2])
        return None
    if platform == "eos":
        match = re.fullmatch(r"class-map type qos(?: (match-any|match-all))? (\S+)", line)
        if match:
            return "qos", match[1] or "match-any", _name(match[2])
        return None
    if platform == "nxos":
        match = re.fullmatch(
            r"class-map type (qos|control-plane|queuing|network-qos) (match-any|match-all) (\S+)",
            line,
        )
        if match:
            return match[1], match[2], _name(match[3])
        return None
    return None


def _policy_header(platform: str, line: str):
    if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"}:
        match = re.fullmatch(r"policy-map (\S+)", line)
        if match:
            return "class-based", _name(match[1])
        return None
    if platform == "eos":
        match = re.fullmatch(r"policy-map type quality-of-service (\S+)", line)
        if match:
            return "quality-of-service", _name(match[1])
        return None
    if platform == "nxos":
        match = re.fullmatch(r"policy-map type (qos|queuing|network-qos) (\S+)", line)
        if match:
            return match[1], _name(match[2])
        return None
    return None


def _match(line: str, platform: str) -> dict | None:
    m = re.fullmatch(r"match dscp (\S+)", line)
    if m:
        value = m[1].lower()
        if value not in DSCP_NAMES:
            value = str(_uint(value, 0, 63, label="DSCP value"))
        return {"kind": "dscp", "value": value}
    cos_pattern = r"match cos[ \t]+([0-9]+)" if platform == "iosxe" else r"match cos ([0-9]+)"
    m = re.fullmatch(cos_pattern, line)
    if m:
        return {"kind": "cos", "value": str(_uint(m[1], 0, 7, label="CoS value"))}
    m = re.fullmatch(r"match qos-group ([0-9]+)", line)
    if m and platform == "nxos":
        return {"kind": "qos-group", "value": str(_uint(m[1], 0, 7, label="QoS group"))}
    m = re.fullmatch(r"match access-group(?: name)? (\S+)", line)
    if m:
        named = " name " in line
        return {"kind": "access-group", "value": _name(m[1]), "named": named}
    if platform == "eos" and (m := re.fullmatch(r"match ip access-group (\S+)", line)):
        return {"kind": "access-group", "value": _name(m[1]), "ip": True}
    return None


def _police_action(platform: str, line: str) -> dict | None:
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        if platform == "iosxe" and (m := re.fullmatch(r"police ([0-9]+)", line)):
            return {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 10_000_000_000, label="police rate")),
                "unit": "bps",
            }
        if platform == "iosxe" and (
            m := re.fullmatch(
                r"police cir ([0-9]+)(?: bc ([0-9]+))?"
                r"(?: conform-action (transmit|drop) exceed-action (transmit|drop))?",
                line,
            )
        ):
            row = {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 10_000_000_000, label="police rate")),
                "unit": "bps",
            }
            if m[2]:
                row["burst"] = _uint(m[2], 1, 4_000_000_000, label="police burst")
                row["burst-unit"] = "bytes"
            if m[3]:
                row["conform"] = m[3]
                row["exceed"] = m[4]
            return row
        m = re.fullmatch(
            r"police ([0-9]+)(?: ([0-9]+))?(?: ([0-9]+))? conform-action (transmit|drop) "
            r"exceed-action (transmit|drop)(?: violate-action (transmit|drop))?",
            line,
        )
        if m:
            row = {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 10_000_000_000, label="police rate")),
                "unit": "bps",
                "conform": m[4],
                "exceed": m[5],
            }
            if m[2]:
                row["burst"] = _uint(m[2], 1, 4_000_000_000, label="police burst")
                row["burst-unit"] = "bytes"
            if m[3]:
                row["excess-burst"] = _uint(m[3], 1, 4_000_000_000, label="excess burst")
                row["excess-burst-unit"] = "bytes"
            if m[6]:
                row["violate"] = m[6]
            return row
    if platform == "eos":
        m = re.fullmatch(
            r"police rate ([0-9]+) (kbps|mbps|gbps) burst-size ([0-9]+) (bytes|kbytes)",
            line,
        )
        if m:
            return {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 1_000_000_000, label="police rate")),
                "unit": m[2],
                "burst": _uint(m[3], 1, 4_000_000_000, label="police burst"),
                "burst-unit": m[4],
            }
    if platform == "nxos":
        m = re.fullmatch(
            r"police cir ([0-9]+) (kbps|mbs|gbps) bc ([0-9]+) (ms|bytes) "
            r"conform transmit violate (transmit|drop)",
            line,
        )
        if m:
            unit = {"mbs": "mbps"}.get(m[2], m[2])
            return {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 1_000_000_000, label="police rate")),
                "unit": unit,
                "burst": _uint(m[3], 1, 4_000_000_000, label="police burst"),
                "burst-unit": m[4],
                "conform": "transmit",
                "violate": m[5],
            }
    if platform == "iosxr":
        m = re.fullmatch(r"police rate ([0-9]+) (bps|kbps|mbps|gbps)", line)
        if m:
            return {
                "kind": "police",
                "rate": str(_uint(m[1], 1, 10_000_000_000, label="police rate")),
                "unit": m[2],
            }
    return None


def _action(platform: str, line: str) -> dict | None:
    if action := _police_action(platform, line):
        return action
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        if line == "random-detect":
            return {"kind": "wred-mode", "mode": "default"}
        if line in {"random-detect dscp-based", "random-detect precedence-based"}:
            return {"kind": "wred-mode", "mode": line.split()[-1]}
        match = re.fullmatch(r"random-detect dscp (\S+) percent ([0-9]+) ([0-9]+)", line)
        if match and platform == "iosxe":
            value = match[1].lower()
            if value not in DSCP_NAMES:
                value = str(_uint(value, 0, 63, label="WRED DSCP"))
            minimum = _uint(match[2], 1, 100, label="WRED minimum percent")
            maximum = _uint(match[3], 1, 100, label="WRED maximum percent")
            if minimum > maximum:
                raise ConfigError("WRED minimum exceeds maximum")
            return {
                "kind": "wred-dscp-percent",
                "dscp-entry": [{"value": value, "minimum": minimum, "maximum": maximum}],
            }
        match = re.fullmatch(r"queue-limit dscp (\S+) percent ([0-9]+)", line)
        if match and platform == "iosxe":
            value = match[1].lower()
            if value not in DSCP_NAMES:
                value = str(_uint(value, 0, 63, label="queue-limit DSCP"))
            return {
                "kind": "queue-limit-dscp-percent",
                "dscp-entry": [
                    {
                        "value": value,
                        "percent": _uint(match[2], 1, 100, label="queue-limit percent"),
                    }
                ],
            }
    if platform == "iosxr":
        m = re.fullmatch(
            r"random-detect dscp (\S+) ([0-9]+)(?: (bytes|gbytes|kbytes|mbytes|ms|packets|us))? "
            r"([0-9]+)(?: (bytes|gbytes|kbytes|mbytes|ms|packets|us))?",
            line,
        )
        if m:
            value = m[1].lower()
            if value not in DSCP_NAMES:
                value = str(_uint(value, 0, 63, label="WRED DSCP"))
            minimum = _uint(m[2], 0, 2_097_151, label="WRED minimum")
            maximum = _uint(m[4], 1, 2_097_151, label="WRED maximum")
            minimum_unit = m[3] or "packets"
            maximum_unit = m[5] or "packets"
            if minimum >= maximum or minimum_unit != maximum_unit:
                raise ConfigError("Invalid IOS XR WRED threshold range or units")
            return {
                "kind": "wred-dscp-threshold",
                "dscp-entry": [
                    {
                        "value": value,
                        "minimum": minimum,
                        "minimum-unit": minimum_unit,
                        "maximum": maximum,
                        "maximum-unit": maximum_unit,
                    }
                ],
            }
        m = re.fullmatch(r"shape average percent ([0-9]+)", line)
        if m:
            return {"kind": "shape-percent", "value": str(_uint(m[1], 1, 100))}
    if platform == "nxos":
        m = re.fullmatch(r"shape min ([0-9]+) (mbps|gbps) max ([0-9]+) (mbps|gbps)", line)
        if m:
            low = _uint(m[1], 1, 1_000_000, label="minimum shape rate")
            high = _uint(m[3], 1, 1_000_000, label="maximum shape rate")
            multipliers = {"mbps": 1_000_000, "gbps": 1_000_000_000}
            if low * multipliers[m[2]] > high * multipliers[m[4]]:
                raise ConfigError("QoS minimum shape rate exceeds maximum")
            return {
                "kind": "shape-range",
                "rate": str(low),
                "unit": m[2],
                "maximum-rate": str(high),
                "maximum-unit": m[4],
            }
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        m = re.fullmatch(r"shape average ([0-9]+)", line)
        if m:
            return {
                "kind": "shape-average",
                "rate": str(_uint(m[1], 1, 10_000_000_000, label="shape rate")),
                "unit": "bps",
            }
    if m := re.fullmatch(r"set dscp (\S+)", line):
        value = m[1].lower()
        if value not in DSCP_NAMES:
            value = str(_uint(value, 0, 63, label="DSCP value"))
        return {"kind": "set-dscp", "value": value}
    if m := re.fullmatch(r"set cos ([0-9]+)", line):
        return {"kind": "set-cos", "value": str(_uint(m[1], 0, 7, label="CoS value"))}
    if platform == "nxos" and (m := re.fullmatch(r"set qos-group ([0-9]+)", line)):
        return {"kind": "set-qos-group", "value": str(_uint(m[1], 0, 7, label="QoS group"))}
    if platform in {"iosxe", "iosxe_sdwan", "iosxr"}:
        if m := re.fullmatch(r"priority level ([0-9]+)", line):
            return {"kind": "priority-level", "value": str(_uint(m[1], 1, 2))}
        if m := re.fullmatch(r"priority percent ([0-9]+)", line):
            return {"kind": "priority-percent", "value": str(_uint(m[1], 1, 100))}
    if platform in {"iosxe", "iosxe_sdwan"} and (
        m := re.fullmatch(r"bandwidth percent ([0-9]+)", line)
    ):
        return {"kind": "bandwidth-percent", "value": str(_uint(m[1], 1, 100))}
    if platform == "nxos" and (m := re.fullmatch(r"bandwidth percent ([0-9]+)", line)):
        return {"kind": "bandwidth-percent", "value": str(_uint(m[1], 1, 100))}
    return None


class Projection:
    """Incremental collector used before the platform's default CLI parser."""

    def __init__(self, platform: str):
        if platform not in PROFILES:
            raise ConfigError("QoS is not supported for this profile")
        self.platform = platform
        self.class_maps: dict[str, dict] = {}
        self.policies: dict[str, dict] = {}
        self.bindings: dict[tuple[str, str, str], dict] = {}
        self.interface_settings: dict[str, dict] = {}
        self._declared_nxos_policy_classes: set[tuple[str, str]] = set()
        self._xr_class_map_open = False
        self._xr_policy_open = False
        self._xr_policy_class_open = False
        self._control_plane_header = False
        self._system_qos_header = False

    def _class_map(self, name: str) -> dict:
        return self.class_maps.setdefault(name, {"name": name, "match": []})

    def _policy(self, name: str, policy_type: str) -> dict:
        existing = self.policies.get(name)
        if existing is None:
            existing = {"name": name, "policy-type": policy_type, "class": []}
            self.policies[name] = existing
        elif existing["policy-type"] != policy_type:
            raise ConfigError("Conflicting QoS policy types")
        return existing

    @staticmethod
    def _policy_class(policy: dict, name: str, class_type: str | None = None) -> dict:
        row = next((item for item in policy["class"] if item["name"] == name), None)
        if row is None:
            row = {"name": name, "action": []}
            if class_type is not None:
                row["class-type"] = class_type
            policy["class"].append(row)
        elif class_type is not None and row.get("class-type") != class_type:
            raise ConfigError("Conflicting QoS class types")
        return row

    def _consume_action(self, policy_name: str, class_name: str, line: str) -> bool:
        policy = self.policies.get(policy_name)
        if policy is None:
            raise ConfigError("QoS class has no policy map")
        row = self._policy_class(policy, class_name)
        action = None
        if self.platform == "nxos":
            match = re.fullmatch(
                r"random-detect minimum-threshold ([0-9]+) (packets|bytes|kbytes|mbytes) "
                r"maximum-threshold ([0-9]+) (packets|bytes|kbytes|mbytes)(?: drop-probability ([0-9]+))?",
                line,
            )
            if match:
                minimum, min_unit, maximum, max_unit, probability = match.groups()
                if policy["policy-type"] != "queuing" or row.get("class-type") != "queuing":
                    raise ConfigError("WRED requires an NX-OS queuing class")
                minimum = _uint(minimum, 1, 52_428_800, label="NX-OS minimum threshold")
                maximum = _uint(maximum, 1, 52_428_800, label="NX-OS maximum threshold")
                if min_unit != max_unit or not 1 <= minimum < maximum <= 52_428_800:
                    raise ConfigError("Invalid NX-OS WRED threshold")
                action = {
                    "kind": "wred",
                    "nx-minimum": minimum,
                    "nx-maximum": maximum,
                    "nx-unit": min_unit,
                }
                if probability is not None:
                    action["nx-drop-probability"] = _uint(
                        probability, 1, 100, label="NX-OS drop probability"
                    )
        if policy["policy-type"] == "network-qos":
            if m := re.fullmatch(r"pause pfc-cos ([0-7])( receive)?", line):
                action = {"kind": "pause-pfc-cos", "nx-pfc-cos": int(m[1])}
                if m[2]:
                    action["receive-only"] = True
            elif m := re.fullmatch(r"mtu ([0-9]+)", line):
                action = {
                    "kind": "network-mtu",
                    "nx-mtu": _uint(m[1], 1500, 9216, label="network QoS MTU"),
                }
            else:
                raise ConfigError("Unsupported NX-OS network QoS action")
        if action is None:
            action = _action(self.platform, line)
        if action is None:
            return False
        repeated_dscp_kinds = {
            "wred-dscp-threshold",
            "wred-dscp-percent",
            "queue-limit-dscp-percent",
        }
        if action["kind"] in repeated_dscp_kinds:
            incoming = action["dscp-entry"][0]
            existing = next(
                (item for item in row["action"] if item["kind"] == action["kind"]), None
            )
            if existing is None:
                row["action"].append(action)
                return True
            if any(
                _dscp_key(item["value"]) == _dscp_key(incoming["value"])
                for item in existing["dscp-entry"]
            ):
                raise ConfigError("Duplicate QoS DSCP action")
            existing["dscp-entry"].append(incoming)
            return True
        if action["kind"] in {item["kind"] for item in row["action"]}:
            raise ConfigError("Duplicate QoS action")
        row["action"].append(action)
        return True

    def consume(self, stmt) -> bool:
        line = stmt.command
        parents = stmt.parents
        if not parents:
            if self.platform == "iosxr":
                if self._xr_class_map_open and line != "end-class-map":
                    self._xr_class_map_open = False
                if self._xr_policy_open and line != "end-policy-map":
                    self._xr_policy_open = False
                    self._xr_policy_class_open = False
            if self.platform in {"ios", "iosxe", "iosxe_sdwan"} and line == "control-plane":
                self._control_plane_header = True
                return True
            if self.platform == "iosxr" and line == "end-class-map":
                if self._xr_class_map_open:
                    self._xr_class_map_open = False
                    return True
                return False
            if self.platform == "iosxr" and line == "end-policy-map":
                if self._xr_policy_open:
                    self._xr_policy_open = False
                    self._xr_policy_class_open = False
                    return True
                return False
            if self.platform == "nxos" and line == "system qos":
                if self._system_qos_header:
                    raise ConfigError("Duplicate NX-OS system QoS scope")
                self._system_qos_header = True
                return True
            if header := _class_header(self.platform, line):
                map_type, mode, name = header
                row = self._class_map(name)
                if "match-mode" in row or "map-type" in row:
                    raise ConfigError("Duplicate QoS class map")
                row["map-type"] = map_type
                row["match-mode"] = mode
                if self.platform == "iosxr":
                    self._xr_class_map_open = True
                return True
            if line.startswith(("class-map type qos ", "class-map match-")) or (
                self.platform == "nxos"
                and line.startswith(("class-map type queuing ", "class-map type network-qos "))
            ):
                raise ConfigError("Unsupported QoS class-map form")
            if header := _policy_header(self.platform, line):
                policy_type, name = header
                self._policy(name, policy_type)
                if self.policies[name].get("_declared"):
                    raise ConfigError("Duplicate QoS policy map")
                self.policies[name]["_declared"] = True
                if self.platform == "iosxr":
                    self._xr_policy_open = True
                return True
            if line.startswith("policy-map ") and self.platform in PROFILES:
                # Non-QoS typed policies belong to their own parsers.
                if line.startswith("policy-map type "):
                    return False
                if not _policy_header(self.platform, line):
                    raise ConfigError("Unsupported QoS policy-map form")
            return False

        if parents[-1].startswith("class-map "):
            if self.platform == "iosxr" and line == "end-class-map":
                if self._xr_class_map_open:
                    self._xr_class_map_open = False
                    return True
                return False
            match = _match(line, self.platform)
            if match is not None:
                header = _class_header(self.platform, parents[-1])
                if header is None:
                    raise ConfigError("Unsupported QoS class-map scope")
                row = self._class_map(header[2])
                match_key = (
                    match["kind"],
                    _dscp_key(match["value"]) if match["kind"] == "dscp" else match["value"],
                )
                if any(
                    (
                        item["kind"],
                        _dscp_key(item["value"]) if item["kind"] == "dscp" else item["value"],
                    )
                    == match_key
                    for item in row["match"]
                ):
                    raise ConfigError("Duplicate QoS class match")
                row["match"].append(match)
                return True
            if line.startswith("match "):
                raise ConfigError("Unsupported QoS class match")
            return False

        # A policy class starts directly under a policy map.
        if parents[-1].startswith("policy-map ") and line.startswith("class "):
            header = _policy_header(self.platform, parents[-1])
            if header is None:
                return False
            if self.platform == "nxos":
                match = re.fullmatch(r"class type (qos|queuing|network-qos) (\S+)", line)
                if not match or match[1] != header[0]:
                    raise ConfigError("QoS policy class type does not match policy map")
                class_type, class_name = match[1], _name(match[2])
            else:
                match = re.fullmatch(r"class (\S+)", line)
                if not match:
                    raise ConfigError("Unsupported QoS policy class")
                class_type, class_name = None, _name(match[1])
            policy = self._policy(header[1], header[0])
            if self.platform == "nxos":
                policy_class = (header[1], class_name)
                if policy_class in self._declared_nxos_policy_classes:
                    raise ConfigError("Duplicate NX-OS QoS policy class header")
                self._declared_nxos_policy_classes.add(policy_class)
            self._policy_class(policy, class_name, class_type)
            if self.platform == "iosxr":
                self._xr_policy_class_open = True
            return True

        # XR class/action terminators close typed scopes but do not carry data.
        if self.platform == "iosxr" and line in {"end-class", "end-policy-map"}:
            if line == "end-class" and parents[-1].startswith("policy-map "):
                if self._xr_policy_class_open:
                    self._xr_policy_class_open = False
                    return True
                return False
            return False

        if self.platform == "nxos" and line.startswith(("pause", "pfc-cos", "mtu ")):
            if parents[0].startswith("policy-map ") and (
                len(parents) != 2
                or not parents[0].startswith("policy-map type network-qos ")
                or not parents[1].startswith("class type network-qos ")
            ):
                raise ConfigError("Expected a direct NX-OS network QoS class action")
        if self.platform == "nxos" and line.startswith("random-detect "):
            if (
                len(parents) != 2
                or not parents[0].startswith("policy-map type queuing ")
                or not re.fullmatch(r"class type queuing \S+", parents[1])
            ):
                raise ConfigError("NX-OS WRED must be a direct queuing-class action")

        if (
            self.platform == "iosxe"
            and len(parents) == 3
            and parents[0].startswith("policy-map ")
            and re.fullmatch(r"class \S+", parents[1])
            and re.fullmatch(r"police cir [0-9]+(?: bc [0-9]+)?", parents[2])
        ):
            header = _policy_header(self.platform, parents[0])
            if header is None:
                raise ConfigError("Unsupported IOS XE policer parent")
            policy = self._policy(header[1], header[0])
            row = self._policy_class(policy, _name(parents[1][6:]))
            action = next((a for a in row["action"] if a["kind"] == "police"), None)
            subcommand = re.fullmatch(r"(conform|exceed)-action (transmit|drop)", line)
            if action and subcommand:
                _put(action, subcommand[1], subcommand[2])
                return True
            if line.startswith(("conform-action ", "exceed-action ")):
                raise ConfigError("Unsupported IOS XE nested policer action")
            return False

        if (
            len(parents) >= 2
            and parents[0].startswith("policy-map ")
            and parents[-1].startswith("class ")
        ):
            header = _policy_header(self.platform, parents[0])
            if header is None:
                return False
            class_parent = parents[-1]
            if self.platform == "nxos":
                class_match = re.fullmatch(
                    r"class type (qos|queuing|network-qos) (\S+)", class_parent
                )
                if not class_match or class_match[1] != header[0]:
                    raise ConfigError("QoS policy class type does not match policy map")
                class_name = _name(class_match[2])
            else:
                class_match = re.fullmatch(r"class (\S+)", class_parent)
                if not class_match:
                    raise ConfigError("Unsupported QoS policy class")
                class_name = _name(class_match[1])
            if self._consume_action(header[1], class_name, line):
                return True
            if line.startswith(
                (
                    "police ",
                    "conform-action ",
                    "exceed-action ",
                    "shape ",
                    "set ",
                    "priority ",
                    "bandwidth ",
                    "random-detect",
                    "queue-limit ",
                )
            ):
                raise ConfigError("Unsupported QoS class action")
            return False

        if self.platform == "iosxr" and parents and parents[-1].startswith("police rate "):
            policy_header = next((p for p in parents if p.startswith("policy-map ")), None)
            class_parent = next((p for p in parents if p.startswith("class ")), None)
            if policy_header and class_parent:
                header = _policy_header(self.platform, policy_header)
                class_match = re.fullmatch(r"class (\S+)", class_parent)
                if header and class_match:
                    policy = self._policy(header[1], header[0])
                    row = self._policy_class(policy, _name(class_match[1]))
                    action = next((a for a in row["action"] if a["kind"] == "police"), None)
                    subcommand = re.fullmatch(r"(conform|exceed)-action (transmit|drop)", line)
                    if action and subcommand:
                        _put(action, subcommand[1], subcommand[2])
                        return True
            return False

        # Interface and control-plane attachment/settings. The main parser owns
        # these parent stanzas; this module consumes only selected children.
        if (
            self.platform == "iosxe_sdwan"
            and len(parents) == 1
            and parents[0].startswith("interface ")
            and line.startswith("control-plane ")
        ):
            # Preserve the interface command shown in the qualified CLI examples.
            # The global control-plane service-policy is a different attachment.
            match = re.fullmatch(r"control-plane (input|output) (\S+)", line)
            if not match:
                raise ConfigError("Unsupported managed interface control-plane command")
            target = _name(parents[0][10:])
            key = ("interface-control-plane", target, match[1])
            if key in self.bindings:
                raise ConfigError("Duplicate managed interface control policy")
            self.bindings[key] = {
                "target-kind": key[0],
                "target": target,
                "direction": match[1],
                "policy-name": _name(match[2]),
                "policy-type": "class-based",
            }
            return True
        if self.platform == "nxos" and parents[0] == "system qos":
            match = re.fullmatch(r"service-policy type network-qos (\S+)", line)
            if len(parents) != 1 or not match or not self._system_qos_header:
                raise ConfigError("Unsupported NX-OS system QoS attachment")
            key = ("system-qos", "system-qos", "system")
            if key in self.bindings:
                raise ConfigError("Conflicting NX-OS system QoS policies")
            self.bindings[key] = {
                "target-kind": "system-qos",
                "target": "system-qos",
                "direction": "system",
                "policy-type": "network-qos",
                "policy-name": _name(match[1]),
            }
            return True
        if line.startswith("service-policy "):
            target = None
            target_kind = None
            if (
                len(parents) == 1
                and parents[0] == "control-plane"
                and self.platform in {"ios", "iosxe", "iosxe_sdwan"}
            ):
                target, target_kind = "control-plane", "control-plane"
            elif len(parents) == 1 and parents[0].startswith("interface "):
                target = _name(parents[0][10:])
                target_kind = "interface"
            if target is None:
                return False
            if self.platform == "nxos":
                match = re.fullmatch(
                    r"service-policy type (qos|queuing) (input|output) (\S+)", line
                )
                if not match:
                    raise ConfigError("Unsupported NX-OS service-policy form")
                policy_type, direction, policy_name = match[1], match[2], _name(match[3])
            else:
                match = re.fullmatch(r"service-policy (input|output) (\S+)", line)
                if not match:
                    raise ConfigError("Unsupported service-policy form")
                policy_type = {
                    "eos": "quality-of-service",
                    "ios": "class-based",
                    "iosxe": "class-based",
                    "iosxe_sdwan": "class-based",
                    "iosxr": "class-based",
                }[self.platform]
                direction, policy_name = match[1], _name(match[2])
            key = (target_kind, target, direction)
            if key in self.bindings:
                raise ConfigError("Conflicting QoS policies in one direction")
            self.bindings[key] = {
                "target-kind": target_kind,
                "target": target,
                "direction": direction,
                "policy-name": policy_name,
                "policy-type": policy_type,
            }
            return True

        if len(parents) == 1 and parents[0].startswith("interface "):
            if self.platform == "eos" and line.startswith("qos trust "):
                match = re.fullmatch(r"qos trust (dscp|cos)", line)
                if not match:
                    raise ConfigError("Unsupported EOS QoS trust mode")
                interface = _name(parents[0][10:])
                row = self.interface_settings.setdefault(interface, {"interface": interface})
                _put(row, "trust", match[1])
                return True
            if self.platform == "eos" and line.startswith("shape rate "):
                match = re.fullmatch(r"shape rate ([0-9]+)", line)
                if not match:
                    raise ConfigError("Unsupported EOS interface shape")
                interface = _name(parents[0][10:])
                row = self.interface_settings.setdefault(interface, {"interface": interface})
                _put(row, "shape-rate-kbps", _uint(match[1], 100, 10_000_000, label="shape rate"))
                return True
        return False

    def data(self) -> dict | None:
        if self._system_qos_header and not any(
            item["target-kind"] == "system-qos" for item in self.bindings.values()
        ):
            raise ConfigError("Empty NX-OS system QoS scope")
        if self._control_plane_header and not any(
            item["target-kind"] == "control-plane" for item in self.bindings.values()
        ):
            raise ConfigError("Empty control-plane QoS scope")
        if not (self.class_maps or self.policies or self.bindings or self.interface_settings):
            return None
        return {
            "profile": self.platform,
            "qos-class-map": [
                {
                    "name": row["name"],
                    "map-type": row["map-type"],
                    "match-mode": row["match-mode"],
                    "qos-match": row["match"],
                }
                for row in self.class_maps.values()
            ],
            "qos-policy-map": [
                {
                    "name": row["name"],
                    "policy-type": row["policy-type"],
                    "qos-policy-class": [
                        {
                            "name": c["name"],
                            **({"class-type": c["class-type"]} if "class-type" in c else {}),
                            "qos-action": c["action"],
                        }
                        for c in row["class"]
                    ],
                }
                for row in self.policies.values()
            ],
            "qos-service-policy-binding": list(self.bindings.values()),
            "qos-interface-setting": list(self.interface_settings.values()),
        }


def validate(data: dict) -> None:
    if not isinstance(data, dict):
        raise ConfigError("Invalid QoS profile")
    platform = data.get("profile")
    if not isinstance(platform, str) or platform not in PROFILES:
        raise ConfigError("Invalid QoS profile")
    if data.get("profile") != platform:
        raise ConfigError("QoS data requires its original platform")
    allowed = {
        "profile",
        "qos-class-map",
        "qos-policy-map",
        "qos-service-policy-binding",
        "qos-interface-setting",
    }
    if set(data) != allowed:
        raise ConfigError("Unsupported QoS data shape")
    if not all(isinstance(data[key], list) for key in allowed - {"profile"}):
        raise ConfigError("Invalid QoS lists")
    if not any(data[key] for key in allowed - {"profile"}):
        raise ConfigError("QoS presence requires at least one non-empty list")
    classes = {}
    for row in data["qos-class-map"]:
        if not isinstance(row, dict) or set(row) != {"name", "map-type", "match-mode", "qos-match"}:
            raise ConfigError("Invalid QoS class-map")
        name = _name(row["name"])
        if name in classes or not isinstance(row["qos-match"], list) or not row["qos-match"]:
            raise ConfigError("Duplicate or empty QoS class-map")
        if not isinstance(row["match-mode"], str) or row["match-mode"] not in {
            "match-all",
            "match-any",
        }:
            raise ConfigError("Invalid QoS match mode")
        if not isinstance(row["map-type"], str):
            raise ConfigError("Invalid QoS class-map type")
        expected_type = (
            "standard" if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"} else "qos"
        )
        allowed_map_types = {
            expected_type,
            "control-plane" if platform == "nxos" else expected_type,
        }
        if platform == "nxos":
            allowed_map_types.update({"queuing", "network-qos"})
        if row["map-type"] not in allowed_map_types:
            raise ConfigError("QoS class-map type is not supported by this profile")
        seen = set()
        for item in row["qos-match"]:
            if (
                not isinstance(item, dict)
                or not set(item) <= {"kind", "value", "named", "ip"}
                or not {"kind", "value"} <= set(item)
            ):
                raise ConfigError("Invalid QoS class match")
            kind, value = item["kind"], item["value"]
            if not isinstance(kind, str) or not isinstance(value, str):
                raise ConfigError("Invalid QoS class match")
            if row["map-type"] in {"queuing", "network-qos"} and (
                row["match-mode"] != "match-any"
                or kind != "qos-group"
                or set(item) != {"kind", "value"}
            ):
                raise ConfigError("Expected NX-OS match-any QoS-group classification")
            if kind == "dscp":
                if not isinstance(value, str) or (
                    value not in DSCP_NAMES
                    and not re.fullmatch(r"(?:[0-9]|[1-5][0-9]|6[0-3])", value)
                ):
                    raise ConfigError("Invalid DSCP match")
            elif kind == "cos":
                _uint(value, 0, 7, label="CoS match")
            elif kind == "qos-group" and platform == "nxos":
                if row["map-type"] not in {"queuing", "network-qos"}:
                    raise ConfigError("NX-OS qos-group matches require queuing or network QoS")
                # User-defined network classifiers are documented for groups
                # 0..3. The eight-queue system can also expose groups 4..7.
                high = 7
                if row["map-type"] == "network-qos" and not re.fullmatch(r"c-8q-nq[4-7]", name):
                    high = 3
                _uint(value, 0, high, label="QoS-group match")
            elif kind == "access-group":
                _name(value)
                if "named" in item and type(item["named"]) is not bool:
                    raise ConfigError("Invalid access-group form")
                if "ip" in item and (type(item["ip"]) is not bool or platform != "eos"):
                    raise ConfigError("Invalid access-group protocol")
                if item.get("ip") and "named" in item:
                    raise ConfigError("Ambiguous EOS access-group match")
            else:
                raise ConfigError("Unsupported QoS class match")
            key = (kind, _dscp_key(value) if kind == "dscp" else value)
            if key in seen:
                raise ConfigError("Duplicate QoS class match")
            seen.add(key)
        classes[name] = row

    policies = {}
    for row in data["qos-policy-map"]:
        if not isinstance(row, dict) or set(row) != {"name", "policy-type", "qos-policy-class"}:
            raise ConfigError("Invalid QoS policy map")
        name = _name(row["name"])
        expected_type = (
            "class-based"
            if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"}
            else "quality-of-service"
            if platform == "eos"
            else None
        )
        allowed_types = {expected_type} if expected_type else {"qos", "queuing", "network-qos"}
        if (
            name in policies
            or not isinstance(row["policy-type"], str)
            or row["policy-type"] not in allowed_types
            or not isinstance(row["qos-policy-class"], list)
            or not row["qos-policy-class"]
        ):
            raise ConfigError("Duplicate or invalid QoS policy map")
        seen_class = set()
        for item in row["qos-policy-class"]:
            if not isinstance(item, dict) or set(item) not in (
                {"name", "qos-action"},
                {"name", "class-type", "qos-action"},
            ):
                raise ConfigError("Invalid QoS policy class")
            cname = _name(item["name"])
            if "class-type" in item and not isinstance(item["class-type"], str):
                raise ConfigError("Invalid QoS policy class type")
            if (
                cname in seen_class
                or not isinstance(item["qos-action"], list)
                or not item["qos-action"]
            ):
                raise ConfigError("Duplicate or invalid QoS policy class")
            seen_class.add(cname)
            if platform == "nxos" and item.get("class-type") != row["policy-type"]:
                raise ConfigError("NX-OS policy and class types differ")
            if platform != "nxos" and "class-type" in item:
                raise ConfigError("Class type is only modeled for NX-OS")
            if cname in classes:
                expected_class_type = item.get(
                    "class-type", "qos" if platform == "eos" else "standard"
                )
                if classes[cname]["map-type"] != expected_class_type:
                    raise ConfigError("QoS policy class references a different class-map type")
            action_kinds = set()
            actions = item["qos-action"]
            for action in item["qos-action"]:
                _validate_action(platform, action)
                if (row["policy-type"] == "network-qos") != (
                    action["kind"] in {"pause-pfc-cos", "network-mtu"}
                ):
                    raise ConfigError("Wrong action for NX-OS network QoS policy type")
                if action["kind"] == "wred" and (
                    platform != "nxos"
                    or row["policy-type"] != "queuing"
                    or item.get("class-type") != "queuing"
                ):
                    raise ConfigError("WRED requires an NX-OS queuing class")
                if action["kind"] in action_kinds:
                    raise ConfigError("Duplicate QoS action")
                action_kinds.add(action["kind"])
            wred_modes = [a["mode"] for a in actions if a["kind"] == "wred-mode"]
            if (
                any(a["kind"] == "wred-dscp-percent" for a in actions)
                and "dscp-based" not in wred_modes
            ):
                raise ConfigError("DSCP WRED thresholds require DSCP-based WRED")
        policies[name] = row
    seen_bindings = set()
    for row in data["qos-service-policy-binding"]:
        if not isinstance(row, dict) or set(row) != {
            "target-kind",
            "target",
            "direction",
            "policy-name",
            "policy-type",
        }:
            raise ConfigError("Invalid QoS service-policy binding")
        if not isinstance(row["target-kind"], str) or not isinstance(row["direction"], str):
            raise ConfigError("Invalid QoS binding scope")
        if row["target-kind"] not in {
            "interface",
            "control-plane",
            "interface-control-plane",
            "system-qos",
        } or row["direction"] not in {"input", "output", "system"}:
            raise ConfigError("Invalid QoS binding scope")
        if row["target-kind"] == "system-qos":
            if (
                platform != "nxos"
                or row["direction"] != "system"
                or row["target"] != "system-qos"
                or row["policy-type"] != "network-qos"
            ):
                raise ConfigError("Invalid NX-OS system QoS attachment")
        elif row["direction"] == "system" or row["policy-type"] == "network-qos":
            raise ConfigError("Network QoS requires the NX-OS system QoS scope")
        if row["target-kind"] == "control-plane" and (
            platform not in {"ios", "iosxe", "iosxe_sdwan"}
            or row["target"] != "control-plane"
            or row["direction"] != "input"
        ):
            raise ConfigError("Unsupported control-plane QoS binding")
        if row["target-kind"] == "interface":
            _name(row["target"])
        if row["target-kind"] == "interface-control-plane":
            if (
                platform != "iosxe_sdwan"
                or not re.fullmatch(
                    r"(?:GigabitEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
                    _name(row["target"]),
                )
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}", _name(row["policy-name"]))
            ):
                raise ConfigError("Unsupported managed interface control policy")
        if not isinstance(row["policy-type"], str):
            raise ConfigError("Invalid QoS binding policy type")
        binding_key = (row["target-kind"], row["target"], row["direction"])
        if binding_key in seen_bindings:
            raise ConfigError("Conflicting QoS policies in one direction")
        seen_bindings.add(binding_key)
        _name(row["policy-name"])
        expected_types = {
            "ios": {"class-based"},
            "iosxe": {"class-based"},
            "iosxe_sdwan": {"class-based"},
            "iosxr": {"class-based"},
            "eos": {"quality-of-service"},
            "nxos": {"qos", "queuing", "network-qos"},
        }
        if row["policy-type"] not in expected_types[platform]:
            raise ConfigError("QoS binding type is not supported")
        if (
            row["policy-name"] in policies
            and policies[row["policy-name"]]["policy-type"] != row["policy-type"]
        ):
            raise ConfigError("QoS binding references a different policy type")
    interfaces = set()
    for row in data["qos-interface-setting"]:
        if (
            not isinstance(row, dict)
            or set(row) - {"interface", "trust", "shape-rate-kbps"}
            or "interface" not in row
        ):
            raise ConfigError("Invalid QoS interface setting")
        interface = _name(row["interface"])
        if interface in interfaces or platform != "eos":
            raise ConfigError("Unsupported or duplicate QoS interface setting")
        interfaces.add(interface)
        if "trust" in row and (
            not isinstance(row["trust"], str) or row["trust"] not in {"dscp", "cos"}
        ):
            raise ConfigError("Invalid QoS trust mode")
        if "shape-rate-kbps" in row:
            _leaf_uint(row["shape-rate-kbps"], 100, 10_000_000, label="shape rate")


def _validate_action(platform: str, action: dict) -> None:
    if not isinstance(action, dict) or "kind" not in action:
        raise ConfigError("Invalid QoS action")
    kind = action["kind"]
    if not isinstance(kind, str):
        raise ConfigError("Invalid QoS action")
    if kind == "pause-pfc-cos":
        if (
            platform != "nxos"
            or set(action) - {"receive-only"} != {"kind", "nx-pfc-cos"}
            or action.get("receive-only", True) is not True
        ):
            raise ConfigError("Invalid NX-OS PFC pause action")
        _leaf_uint(action["nx-pfc-cos"], 0, 7, label="PFC CoS")
        return
    if kind == "network-mtu":
        if platform != "nxos" or set(action) != {"kind", "nx-mtu"}:
            raise ConfigError("Invalid NX-OS network QoS MTU")
        _leaf_uint(action["nx-mtu"], 1500, 9216, label="network QoS MTU")
        return
    schemas = {
        "wred": {"kind", "nx-minimum", "nx-maximum", "nx-unit", "nx-drop-probability"},
        "set-dscp": {"kind", "value"},
        "set-cos": {"kind", "value"},
        "set-qos-group": {"kind", "value"},
        "priority-level": {"kind", "value"},
        "priority-percent": {"kind", "value"},
        "bandwidth-percent": {"kind", "value"},
        "shape-percent": {"kind", "value"},
        "shape-average": {"kind", "rate", "unit"},
        "shape-range": {"kind", "rate", "unit", "maximum-rate", "maximum-unit"},
        "wred-mode": {"kind", "mode"},
        "wred-dscp-percent": {"kind", "dscp-entry"},
        "wred-dscp-threshold": {"kind", "dscp-entry"},
        "queue-limit-dscp-percent": {"kind", "dscp-entry"},
        "police": {
            "kind",
            "rate",
            "unit",
            "burst",
            "burst-unit",
            "excess-burst",
            "excess-burst-unit",
            "conform",
            "exceed",
            "violate",
        },
    }
    if (
        kind not in schemas
        or not set(action) <= schemas[kind]
        or not schemas[kind]
        - {
            "burst",
            "burst-unit",
            "excess-burst",
            "excess-burst-unit",
            "conform",
            "exceed",
            "violate",
            "nx-drop-probability",
        }
        <= set(action)
    ):
        raise ConfigError("Invalid QoS action shape")
    if kind == "wred":
        if platform != "nxos":
            raise ConfigError("WRED is only supported in NX-OS queue policies")
        if (
            type(action["nx-minimum"]) is not int
            or type(action["nx-maximum"]) is not int
            or not 1 <= action["nx-minimum"] < action["nx-maximum"] <= 52_428_800
            or not isinstance(action["nx-unit"], str)
            or action["nx-unit"] not in {"packets", "bytes", "kbytes", "mbytes"}
            or (
                "nx-drop-probability" in action
                and (
                    type(action["nx-drop-probability"]) is not int
                    or not 1 <= action["nx-drop-probability"] <= 100
                )
            )
        ):
            raise ConfigError("Invalid NX-OS WRED action")
        return
    if kind in {"set-dscp"}:
        value = action["value"]
        if not isinstance(value, str) or (
            value not in DSCP_NAMES and not re.fullmatch(r"(?:[0-9]|[1-5][0-9]|6[0-3])", value)
        ):
            raise ConfigError("Invalid DSCP value")
    elif kind == "wred-mode":
        modes = {"default", "precedence-based"}
        if platform != "iosxe_sdwan":
            modes.add("dscp-based")
        if (
            platform not in {"ios", "iosxe", "iosxe_sdwan"}
            or not isinstance(action["mode"], str)
            or action["mode"] not in modes
        ):
            raise ConfigError("Unsupported WRED mode")
    elif kind in {"wred-dscp-percent", "wred-dscp-threshold", "queue-limit-dscp-percent"}:
        expected_profile = "iosxr" if kind == "wred-dscp-threshold" else "iosxe"
        if platform != expected_profile:
            raise ConfigError("DSCP WRED settings require their supported profile")
        entries = action["dscp-entry"]
        if not isinstance(entries, list) or not entries:
            raise ConfigError("DSCP WRED actions require entries")
        seen_dscp = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ConfigError("Invalid DSCP WRED entry")
            if kind == "wred-dscp-percent":
                required = {"value", "minimum", "maximum"}
            elif kind == "queue-limit-dscp-percent":
                required = {"value", "percent"}
            else:
                required = {"value", "minimum", "minimum-unit", "maximum", "maximum-unit"}
            if set(entry) != required:
                raise ConfigError("Invalid DSCP WRED entry shape")
            value = entry["value"]
            if not isinstance(value, str) or (
                value not in DSCP_NAMES and not re.fullmatch(r"(?:[0-9]|[1-5][0-9]|6[0-3])", value)
            ):
                raise ConfigError("Invalid WRED DSCP")
            normalized = _dscp_key(value)
            if normalized in seen_dscp:
                raise ConfigError("Duplicate QoS DSCP entry")
            seen_dscp.add(normalized)
            if kind == "wred-dscp-percent":
                _leaf_uint(entry["minimum"], 1, 100, label="WRED minimum percent")
                _leaf_uint(entry["maximum"], 1, 100, label="WRED maximum percent")
                if entry["minimum"] > entry["maximum"]:
                    raise ConfigError("WRED minimum exceeds maximum")
            elif kind == "queue-limit-dscp-percent":
                _leaf_uint(entry["percent"], 1, 100, label="queue-limit percent")
            else:
                _leaf_uint(entry["minimum"], 0, 2_097_151, label="WRED minimum")
                _leaf_uint(entry["maximum"], 1, 2_097_151, label="WRED maximum")
                units = {"packets", "bytes", "gbytes", "kbytes", "mbytes", "ms", "us"}
                if (
                    entry["minimum"] >= entry["maximum"]
                    or entry["minimum-unit"] != entry["maximum-unit"]
                    or entry["minimum-unit"] not in units
                ):
                    raise ConfigError("Invalid IOS XR WRED thresholds or units")
    elif kind in {"set-cos", "set-qos-group"}:
        if not isinstance(action["value"], str):
            raise ConfigError("Invalid QoS marking")
        _uint(action["value"], 0, 7, label="QoS marking")
        if kind == "set-qos-group" and platform != "nxos":
            raise ConfigError("QoS group marking requires NX-OS")
    elif kind in {"priority-level", "priority-percent", "bandwidth-percent", "shape-percent"}:
        bounds = (1, 2) if kind == "priority-level" else (1, 100)
        _uint(action["value"], *bounds, label="QoS percentage or level")
        if kind == "priority-percent" and platform not in {"iosxe", "iosxe_sdwan"}:
            raise ConfigError("Priority percent is not modeled for this profile")
        if kind == "priority-level" and platform not in {"iosxe", "iosxe_sdwan", "iosxr"}:
            raise ConfigError("Priority level is not modeled for this profile")
        if kind == "bandwidth-percent" and platform not in {"iosxe", "iosxe_sdwan", "nxos"}:
            raise ConfigError("Bandwidth percent is not modeled for this profile")
        if kind == "shape-percent" and platform != "iosxr":
            raise ConfigError("Percent shaping is modeled only for IOS XR")
    elif kind in {"shape-average", "shape-range"}:
        if not isinstance(action["unit"], str):
            raise ConfigError("Invalid QoS shaping unit")
        if kind == "shape-range" and action["unit"] not in {"mbps", "gbps"}:
            raise ConfigError("Invalid QoS minimum shape unit")
        for field in ("rate", "maximum-rate") if kind == "shape-range" else ("rate",):
            if not isinstance(action[field], str):
                raise ConfigError("Invalid QoS rate")
            _uint(action[field], 1, 10_000_000_000, label="QoS rate")
        if kind == "shape-range":
            if not isinstance(action["maximum-unit"], str) or action["maximum-unit"] not in {
                "mbps",
                "gbps",
            }:
                raise ConfigError("Invalid QoS maximum shape unit")
            multipliers = {"mbps": 1_000_000, "gbps": 1_000_000_000}
            minimum = int(action["rate"]) * multipliers[action["unit"]]
            maximum = int(action["maximum-rate"]) * multipliers[action["maximum-unit"]]
            if minimum > maximum:
                raise ConfigError("QoS minimum shape rate exceeds maximum")
        if kind == "shape-average" and (
            action["unit"] != "bps" or platform not in {"ios", "iosxe", "iosxe_sdwan"}
        ):
            raise ConfigError("Average shaping syntax is not modeled for this profile")
        if kind == "shape-range" and platform != "nxos":
            raise ConfigError("Range shaping is modeled only for NX-OS")
    elif kind == "police":
        if (
            not isinstance(action["rate"], str)
            or not isinstance(action["unit"], str)
            or action["unit"] not in {"bps", "kbps", "mbps", "gbps"}
        ):
            raise ConfigError("Invalid QoS policer rate")
        if ("burst" in action) != ("burst-unit" in action):
            raise ConfigError("QoS burst value and unit must appear together")
        if ("excess-burst" in action) != ("excess-burst-unit" in action):
            raise ConfigError("QoS excess burst value and unit must appear together")
        _uint(action["rate"], 1, 10_000_000_000, label="police rate")
        for field in ("burst", "excess-burst"):
            if field in action:
                _leaf_uint(action[field], 1, 4_000_000_000, label="police burst")
        for field in ("burst-unit", "excess-burst-unit"):
            if field in action and (
                not isinstance(action[field], str) or action[field] not in {"bytes", "kbytes", "ms"}
            ):
                raise ConfigError("Invalid QoS burst unit")
        for field in ("conform", "exceed", "violate"):
            if field in action and (
                not isinstance(action[field], str) or action[field] not in {"transmit", "drop"}
            ):
                raise ConfigError("Invalid QoS policer action")
        if platform in {"ios", "iosxe", "iosxe_sdwan"} and action["unit"] != "bps":
            raise ConfigError("Cisco IOS policer syntax uses bits per second")
        allowed_units = {
            "ios": {"bps"},
            "iosxe": {"bps"},
            "iosxe_sdwan": {"bps"},
            "eos": {"kbps", "mbps", "gbps"},
            "nxos": {"kbps", "mbps", "gbps"},
            "iosxr": {"bps", "kbps", "mbps", "gbps"},
        }
        if action["unit"] not in allowed_units[platform]:
            raise ConfigError("QoS policer unit is not supported by this profile")
        if platform in {"ios", "iosxe", "iosxe_sdwan"}:
            shorthand = platform == "iosxe" and set(action) == {"kind", "rate", "unit"}
            if not shorthand and not {"conform", "exceed"} <= set(action):
                raise ConfigError("IOS policer requires conform and exceed actions")
        if platform in {"ios", "iosxe", "iosxe_sdwan"} and any(
            action.get(field) != "bytes"
            for field in ("burst-unit", "excess-burst-unit")
            if field in action
        ):
            raise ConfigError("IOS policer burst values use bytes")
        if platform == "eos" and not {"burst", "burst-unit"} <= set(action):
            raise ConfigError("EOS policer requires a burst size")
        if platform == "eos" and set(action) - {"kind", "rate", "unit", "burst", "burst-unit"}:
            raise ConfigError("Unsupported EOS policer fields")
        if platform == "nxos" and not {"burst", "burst-unit", "conform", "violate"} <= set(action):
            raise ConfigError("NX-OS policer requires burst and actions")
        if platform == "nxos" and (
            action["conform"] != "transmit"
            or set(action) - {"kind", "rate", "unit", "burst", "burst-unit", "conform", "violate"}
        ):
            raise ConfigError("Unsupported NX-OS policer fields")
        if platform == "iosxr" and not {"conform", "exceed"} <= set(action):
            raise ConfigError("IOS XR policer requires conform and exceed actions")
        if platform == "iosxr" and set(action) - {"kind", "rate", "unit", "conform", "exceed"}:
            raise ConfigError("Unsupported IOS XR policer fields")


def interface_commands(platform, data):
    """Attach XE policies to the declared port, preserving each direction."""
    if platform not in {"iosxe", "iosxe_sdwan"} or data["profile"] != platform:
        raise ConfigError("Expected IOS XE QoS attachments")
    ports = {}
    for row in data["qos-service-policy-binding"]:
        if row["target-kind"] == "control-plane":
            continue
        keyword = (
            "control-plane" if row["target-kind"] == "interface-control-plane" else "service-policy"
        )
        ports.setdefault(row["target"], []).append(
            f"{keyword} {row['direction']} {row['policy-name']}"
        )
    return ports


def render_definitions(platform, data):
    return render(platform, data, include_ports=False)


def render(platform: str, data: dict, *, include_ports=True) -> str:
    validate(data)
    if platform not in PROFILES:
        raise ConfigError("QoS is not supported for this profile")
    if data["profile"] != platform:
        raise ConfigError("QoS data requires its original platform")
    lines = []
    for row in data["qos-class-map"]:
        if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"}:
            lines.append(f"class-map {row['match-mode']} {row['name']}")
        elif platform == "eos":
            lines.append(f"class-map type qos {row['match-mode']} {row['name']}")
        else:
            lines.append(f"class-map type {row['map-type']} {row['match-mode']} {row['name']}")
        for match in row["qos-match"]:
            if match["kind"] == "access-group":
                if match.get("ip"):
                    lines.append(f"  match ip access-group {match['value']}")
                    continue
                named = " name" if match.get("named") else ""
                lines.append(f"  match access-group{named} {match['value']}")
            else:
                lines.append(f"  match {match['kind']} {match['value']}")
        if platform == "iosxr":
            lines.append("end-class-map")
    for policy in data["qos-policy-map"]:
        if platform in {"ios", "iosxe", "iosxe_sdwan", "iosxr"}:
            lines.append(f"policy-map {policy['name']}")
        elif platform == "eos":
            lines.append(f"policy-map type quality-of-service {policy['name']}")
        else:
            lines.append(f"policy-map type {policy['policy-type']} {policy['name']}")
        for row in policy["qos-policy-class"]:
            if platform == "nxos":
                lines.append(f"  class type {row['class-type']} {row['name']}")
            else:
                lines.append(f"  class {row['name']}")
            for action in row["qos-action"]:
                # Embedded autonomous XE policies share ports with Ethernet
                # service instances. Use the observed one-rate submode for
                # a complete single policer. Preserve all other renderings.
                if (
                    platform == "iosxe"
                    and not include_ports
                    and len(row["qos-action"]) == 1
                    and action["kind"] == "police"
                    and set(action)
                    == {"kind", "rate", "unit", "burst", "burst-unit", "conform", "exceed"}
                ):
                    lines.extend(
                        [
                            f"    police cir {action['rate']} bc {action['burst']}",
                            f"      conform-action {action['conform']}",
                            f"      exceed-action {action['exceed']}",
                        ]
                    )
                else:
                    lines.extend(_render_action(platform, action))
            if platform == "iosxr":
                lines.append(" end-class")
        if platform == "iosxr":
            lines.append("end-policy-map")
    for binding in data["qos-service-policy-binding"]:
        if binding["target-kind"] == "system-qos":
            lines.extend(
                ["system qos", f"  service-policy type network-qos {binding['policy-name']}"]
            )
            continue
        if not include_ports and binding["target-kind"] != "control-plane":
            continue
        if binding["target-kind"] == "interface-control-plane":
            lines.append(f"interface {binding['target']}")
            lines.append(f" control-plane {binding['direction']} {binding['policy-name']}")
            continue
        if binding["target-kind"] == "interface":
            lines.append(f"interface {binding['target']}")
            indent = "  " if platform == "eos" else " "
        else:
            lines.append("control-plane")
            indent = " "
        if platform == "nxos":
            line = f"service-policy type {binding['policy-type']} {binding['direction']} {binding['policy-name']}"
        else:
            line = f"service-policy {binding['direction']} {binding['policy-name']}"
        lines.append(indent + line)
    for row in data["qos-interface-setting"]:
        lines.append(f"interface {row['interface']}")
        if "trust" in row:
            lines.append(f"  qos trust {row['trust']}")
        if "shape-rate-kbps" in row:
            lines.append(f"  shape rate {row['shape-rate-kbps']}")
    return "\n".join(lines) + ("\n" if lines else "")


def _render_action(platform: str, action: dict) -> list[str]:
    kind = action["kind"]
    if kind == "pause-pfc-cos":
        suffix = " receive" if action.get("receive-only") else ""
        return [f"    pause pfc-cos {action['nx-pfc-cos']}{suffix}"]
    if kind == "network-mtu":
        return [f"    mtu {action['nx-mtu']}"]
    if kind == "wred":
        return [
            "    random-detect minimum-threshold "
            f"{action['nx-minimum']} {action['nx-unit']} maximum-threshold "
            f"{action['nx-maximum']} {action['nx-unit']}"
            + (
                f" drop-probability {action['nx-drop-probability']}"
                if "nx-drop-probability" in action
                else ""
            )
        ]
    if kind == "set-dscp":
        return [f"    set dscp {action['value']}"]
    if kind == "set-cos":
        return [f"    set cos {action['value']}"]
    if kind == "set-qos-group":
        return [f"    set qos-group {action['value']}"]
    if kind == "wred-mode":
        return ["    random-detect" + ("" if action["mode"] == "default" else f" {action['mode']}")]
    if kind == "wred-dscp-threshold":
        return [
            f"    random-detect dscp {entry['value']} {entry['minimum']} {entry['minimum-unit']} "
            f"{entry['maximum']} {entry['maximum-unit']}"
            for entry in action["dscp-entry"]
        ]
    if kind == "wred-dscp-percent":
        return [
            f"    random-detect dscp {entry['value']} percent {entry['minimum']} {entry['maximum']}"
            for entry in action["dscp-entry"]
        ]
    if kind == "queue-limit-dscp-percent":
        return [
            f"    queue-limit dscp {entry['value']} percent {entry['percent']}"
            for entry in action["dscp-entry"]
        ]
    if kind in {"priority-level", "priority-percent", "bandwidth-percent"}:
        verb = {
            "priority-level": "priority level",
            "priority-percent": "priority percent",
            "bandwidth-percent": "bandwidth percent",
        }[kind]
        return [f"    {verb} {action['value']}"]
    if kind == "shape-percent":
        return [f"    shape average percent {action['value']}"]
    if kind == "shape-average":
        return [f"    shape average {action['rate']}"]
    if kind == "shape-range":
        return [
            f"    shape min {action['rate']} {action['unit']} max {action['maximum-rate']} {action['maximum-unit']}"
        ]
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        if platform == "iosxe" and set(action) == {"kind", "rate", "unit"}:
            return [f"    police {action['rate']}"]
        args = [action["rate"]]
        if "burst" in action:
            args.append(str(action["burst"]))
        if "excess-burst" in action:
            args.append(str(action["excess-burst"]))
        line = f"    police {' '.join(args)} conform-action {action['conform']} exceed-action {action['exceed']}"
        if "violate" in action:
            line += f" violate-action {action['violate']}"
        return [line]
    if platform == "eos":
        return [
            f"    police rate {action['rate']} {action['unit']} burst-size {action['burst']} {action['burst-unit']}"
        ]
    if platform == "nxos":
        unit = {"mbps": "mbs"}.get(action["unit"], action["unit"])
        return [
            f"    police cir {action['rate']} {unit} bc {action['burst']} {action['burst-unit']} conform {action['conform']} violate {action['violate']}"
        ]
    return [
        f"    police rate {action['rate']} {action['unit']}",
        f"     conform-action {action['conform']}",
        f"     exceed-action {action['exceed']}",
    ]
