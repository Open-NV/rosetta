"""Small profile-bound IS-IS configuration subset with NET validation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import eos_segment, redistribution
from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos", "iosxr", "vyos"}
LEVELS = {"level-1", "level-1-2", "level-2-only"}
AFS = {"ipv4-unicast", "ipv6-unicast"}
NET_RE = re.compile(r"[0-9A-Fa-f.]{8,80}")
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")


def _net(value: str) -> tuple[str, str]:
    if not isinstance(value, str) or not NET_RE.fullmatch(value):
        raise ConfigError("Invalid IS-IS NET")
    if "." in value and any(not group or len(group) % 2 for group in value.split(".")):
        raise ConfigError("Invalid IS-IS NET grouping")
    compact = value.replace(".", "").upper()
    if len(compact) % 2 or not re.fullmatch(r"[0-9A-F]+", compact):
        raise ConfigError("Invalid IS-IS NET")
    octets = len(compact) // 2
    area_octets = octets - 7
    if not 1 <= area_octets <= 13 or compact[-2:] != "00":
        raise ConfigError("Invalid IS-IS NET")
    system_id = compact[-14:-2]
    if len(system_id) != 12:
        raise ConfigError("Invalid IS-IS system ID")
    # Keep the submitted group layout but use a stable uppercase form.
    return value.upper(), system_id


def _net_key(value: str) -> str:
    return value.replace(".", "").upper()


def _name(value: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ConfigError("Invalid IS-IS process or interface name")
    return value


def _process(processes: dict, profile: str, name: str) -> dict:
    _name(name)
    current = processes.setdefault(name, {"id": name, "profile": profile, "net": []})
    if current["profile"] != profile:
        raise ConfigError("Conflicting IS-IS native profiles")
    return current


def _put(row: dict, key: str, value: object) -> None:
    if key in row:
        raise ConfigError("Duplicate IS-IS setting")
    row[key] = value


def _link(process: dict, name: str) -> dict:
    _name(name)
    rows = process.setdefault("interface", [])
    for row in rows:
        if row["name"] == name:
            return row
    row = {"name": name}
    rows.append(row)
    return row


def _level(value: str, profile: str) -> str:
    allowed = {
        "ios": {"level-1", "level-1-2", "level-2-only"},
        "iosxe": {"level-1", "level-1-2", "level-2-only"},
        "iosxr": {"level-1", "level-1-2", "level-2-only"},
        "nxos": {"level-1", "level-1-2", "level-2"},
        "eos": {"level-1", "level-1-2", "level-2"},
        "vyos": {"level-1", "level-1-2", "level-2-only"},
    }[profile]
    if value not in allowed:
        raise ConfigError("Invalid IS-IS level for native profile")
    return "level-2-only" if value == "level-2" else value


def _af(value: str) -> str | None:
    return {"ipv4 unicast": "ipv4-unicast", "ipv6 unicast": "ipv6-unicast"}.get(value)


def _native_level(value: str, profile: str) -> str:
    if profile in {"nxos", "eos"} and value == "level-2-only":
        return "level-2"
    return value


@dataclass
class Projection:
    """Collect statements using parsed native statement scope, not text filtering."""

    profile: str
    processes: dict = field(default_factory=dict)

    def cli(self, statement) -> bool:
        if self.profile not in PROFILES or self.profile == "vyos":
            return False
        full = (*statement.parents, statement.command)
        header = full[0]
        if not (match := re.fullmatch(r"router isis (\S+)", header)):
            return False
        process = _process(self.processes, self.profile, match[1])
        if len(full) == 1:
            return True

        if self.profile == "eos" and eos_segment.isis_consume(process, full[1:]):
            return True
        # IOS/IOS XE, NX-OS and EOS process-level commands.
        if len(full) == 2:
            command = full[1]
            if redistribution.consume(self.profile, process, command, isis=True):
                return True
            if command.startswith("net "):
                net, system_id = _net(command[4:])
                if any(_net(old)[1] != system_id for old in process["net"]):
                    raise ConfigError("IS-IS NETs must share one system ID")
                if any(_net_key(old) == _net_key(net) for old in process["net"]):
                    raise ConfigError("Duplicate IS-IS NET")
                process["net"].append(net)
                return True
            if command.startswith("is-type "):
                _put(process, "level", _level(command[8:], self.profile))
                return True
            if command == "metric-style wide" and self.profile in {"ios", "iosxe"}:
                _put(process, "metric-style", "wide")
                return True
            if command.startswith("passive-interface ") and self.profile in {"ios", "iosxe", "eos"}:
                name = _name(command.removeprefix("passive-interface "))
                rows = process.setdefault("passive-interface", [])
                if name in rows:
                    raise ConfigError("Duplicate IS-IS passive interface")
                rows.append(name)
                return True
            if (
                af := _af(command.removeprefix("address-family "))
                if command.startswith("address-family ")
                else None
            ):
                if self.profile not in {"eos", "nxos", "iosxr"}:
                    return False
                families = process.setdefault("address-family", [])
                if af in families:
                    raise ConfigError("Duplicate IS-IS address family")
                families.append(af)
                return True

        # XR interface scopes: router isis NAME / interface NAME / options.
        if self.profile == "iosxr":
            if len(full) == 2 and full[1].startswith("interface "):
                name = _name(full[1][10:])
                _put(_link(process, name), "enabled", True)
                return True
            if len(full) == 3 and full[1].startswith("interface "):
                row = _link(process, _name(full[1][10:]))
                command = full[2]
                if command.startswith("circuit-type "):
                    _put(row, "circuit-type", _level(command[13:], "iosxr"))
                    return True
                if command == "point-to-point":
                    _put(row, "network-type", "point-to-point")
                    return True
                if (
                    af := _af(command.removeprefix("address-family "))
                    if command.startswith("address-family ")
                    else None
                ):
                    row.setdefault("address-family", [])
                    if af in row["address-family"]:
                        raise ConfigError("Duplicate IS-IS interface address family")
                    row["address-family"].append(af)
                    return True
            if (
                len(full) == 4
                and full[1].startswith("interface ")
                and full[2].startswith("address-family ")
            ):
                row = _link(process, _name(full[1][10:]))
                af = _af(full[2][15:])
                if af is None or af not in process.get("address-family", []):
                    raise ConfigError("IS-IS interface address family is not enabled globally")
                if match := re.fullmatch(r"metric ([0-9]{1,8})(?: level ([12]))?", full[3]):
                    metric = int(match[1])
                    if not 1 <= metric <= 16777215:
                        raise ConfigError("IS-IS metric outside wide range")
                    key = "metric" if not match[2] else "metric-level-" + match[2]
                    _put(row, key, metric)
                    return True
            if (
                len(full) == 3
                and full[1].startswith("address-family ")
                and full[2] == "metric-style wide"
            ):
                af = _af(full[1][15:])
                if af is None:
                    raise ConfigError("Invalid IS-IS address family")
                families = process.setdefault("address-family", [])
                if af not in families:
                    families.append(af)
                _put(process, "metric-style", "wide")
                return True

        # Address-family submode for EOS/NX-OS. No unrelated commands pass.
        if len(full) == 3 and full[1].startswith("address-family "):
            af = _af(full[1][15:])
            if af is None or af not in process.get("address-family", []):
                raise ConfigError("IS-IS address family is not enabled")
            if full[2] == "metric-style wide" and self.profile == "nxos":
                return False
            return False
        return False

    def interface_cli(self, interface: str, line: str) -> bool:
        """Parse supported global interface-mode activation and attributes."""
        if self.profile not in {"ios", "iosxe", "nxos", "eos"}:
            return False
        activation = (
            re.fullmatch(r"isis enable (\S+)", line)
            if self.profile == "eos"
            else re.fullmatch(r"ip router isis (\S+)", line)
        )
        if activation:
            process = _process(self.processes, self.profile, activation[1])
            _put(_link(process, interface), "enabled", True)
            return True
        if match := re.fullmatch(
            r"isis circuit-type (level-1|level-1-2|level-2|level-2-only)", line
        ):
            for process in self.processes.values():
                if process["profile"] == self.profile and any(
                    x["name"] == interface for x in process.get("interface", [])
                ):
                    _put(_link(process, interface), "circuit-type", _level(match[1], self.profile))
                    return True
        if match := re.fullmatch(r"isis metric ([0-9]{1,8})(?: (level-1|level-2))?", line):
            value = int(match[1])
            if not 1 <= value <= (16777214 if self.profile == "nxos" else 16777215):
                raise ConfigError("IS-IS metric outside wide range")
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    key = "metric" if not match[2] else "metric-level-" + match[2][-1]
                    _put(row, key, value)
                    return True
        if self.profile == "nxos" and (
            passive := re.fullmatch(r"isis passive (level-1|level-2|level-1-2)", line)
        ):
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    _put(
                        row,
                        "passive-level",
                        "level-2-only" if passive[1] == "level-2" else passive[1],
                    )
                    return True
        if self.profile == "eos" and line == "isis passive":
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    _put(row, "passive", True)
                    return True
        if self.profile == "nxos" and line == "medium p2p":
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    _put(row, "network-type", "point-to-point")
                    return True
        return False

    def vyos(self, fields) -> bool:
        if self.profile != "vyos" or len(fields) < 5 or fields[:3] != ("set", "protocols", "isis"):
            return False
        process = _process(self.processes, self.profile, "default")
        tail = fields[3:]
        if tail == ("distribute", "link-state"):
            _put(process, "vyos-distribute-link-state", True)
            return True
        if len(tail) == 2 and tail[0] == "net":
            net, system_id = _net(tail[1])
            if any(_net(old)[1] != system_id for old in process["net"]):
                raise ConfigError("IS-IS NETs must share one system ID")
            if any(_net_key(old) == _net_key(net) for old in process["net"]):
                raise ConfigError("Duplicate IS-IS NET")
            process["net"].append(net)
            return True
        if len(tail) == 2 and tail[0] == "level":
            if tail[1] not in {"level-1", "level-1-2", "level-2"}:
                raise ConfigError("Invalid VyOS IS-IS process level")
            _put(process, "level", "level-2-only" if tail[1] == "level-2" else tail[1])
            return True
        if len(tail) == 2 and tail[0] == "metric-style" and tail[1] == "wide":
            _put(process, "metric-style", "wide")
            return True
        if len(tail) == 3 and tail[0] == "interface":
            row = _link(process, tail[1])
            row["enabled"] = True
            if tail[2] == "passive":
                _put(row, "passive", True)
                return True
        if len(tail) == 4 and tail[0] == "interface":
            row = _link(process, tail[1])
            row["enabled"] = True
            if tail[2] == "circuit-type":
                _put(row, "circuit-type", _level(tail[3], "vyos"))
                return True
            if tail[2] == "metric" and re.fullmatch(r"[0-9]{1,8}", tail[3]):
                metric = int(tail[3])
                if not 1 <= metric <= 16777215:
                    raise ConfigError("IS-IS metric outside wide range")
                _put(row, "metric", metric)
                return True
            if tail[2:4] == ("network", "point-to-point"):
                _put(row, "network-type", "point-to-point")
                return True
        return False


def settings(profile: str, processes: list[dict], *, xr_sr=()) -> list[str]:
    """Render only the profile-bound statements represented by this model."""
    if any(row.get("profile") != profile for row in processes):
        raise ConfigError("Cross-profile IS-IS rendering is not lossless")
    out: list[str] = []
    for process in processes:
        name = process["id"]
        if profile == "vyos":
            for net in process["net"]:
                out.append(f"set protocols isis net {net}")
            if "level" in process:
                level = "level-2" if process["level"] == "level-2-only" else process["level"]
                out.append(f"set protocols isis level {level}")
            if process.get("metric-style") == "wide":
                out.append("set protocols isis metric-style wide")
            if process.get("vyos-distribute-link-state"):
                out.append("set protocols isis distribute link-state")
            for row in process.get("interface", []):
                base = f"set protocols isis interface {row['name']}"
                if row.get("circuit-type"):
                    out.append(f"{base} circuit-type {row['circuit-type']}")
                if row.get("metric") is not None:
                    out.append(f"{base} metric {row['metric']}")
                if row.get("network-type") == "point-to-point":
                    out.append(f"{base} network point-to-point")
                if row.get("passive"):
                    out.append(f"{base} passive")
            continue
        out.append(f"router isis {name}")
        indent = "  "
        for net in process["net"]:
            out.append(f"{indent}net {net}")
        if "level" in process:
            native_level = _native_level(process["level"], profile)
            out.append(f"{indent}is-type {native_level}")
        if profile in {"ios", "iosxe"} and process.get("metric-style") == "wide":
            out.append(f"{indent}metric-style wide")
        if profile == "eos":
            out.extend(eos_segment.isis_lines(process))
        out.extend(redistribution.lines(profile, process, isis=True))
        if profile in {"eos", "nxos", "iosxr"}:
            for af in process.get("address-family", []):
                native_af = af.replace("-", " ")
                out.append(f"{indent}address-family {native_af}")
                if profile == "iosxr" and (name, af) in xr_sr:
                    out.append("    segment-routing mpls")
                if profile == "eos":
                    out.extend(eos_segment.repair_lines(process, af))
                if profile == "iosxr" and process.get("metric-style") == "wide":
                    out.append("    metric-style wide")
        if profile in {"ios", "iosxe", "eos"}:
            for interface in process.get("passive-interface", []):
                out.append(f"{indent}passive-interface {interface}")
        for row in process.get("interface", []):
            if profile == "iosxr":
                out.append(f"{indent}interface {row['name']}")
                if row.get("circuit-type"):
                    out.append(f"    circuit-type {row['circuit-type']}")
                if row.get("network-type") == "point-to-point":
                    out.append("    point-to-point")
                for af in row.get("address-family", []):
                    out.append(f"    address-family {af.replace('-', ' ')}")
                    if "metric" in row:
                        out.append(f"      metric {row['metric']}")
                    for level in (1, 2):
                        if f"metric-level-{level}" in row:
                            out.append(f"      metric {row[f'metric-level-{level}']} level {level}")
    return out


def attachments(profile, processes):
    """Share one native header with IP, BFD and other interface children."""
    result = {}
    if profile not in {"ios", "iosxe", "eos", "nxos"}:
        return result
    for process in processes:
        name = process["id"]
        for row in process.get("interface", []):
            out = result.setdefault(row["name"], [])
            out.append(f" {'isis enable' if profile == 'eos' else 'ip router isis'} {name}")
            if row.get("circuit-type") and profile in {"ios", "iosxe", "nxos"}:
                out.append(f" isis circuit-type {_native_level(row['circuit-type'], profile)}")
            if row.get("network-type") == "point-to-point" and profile == "nxos":
                out.append(" medium p2p")
            if row.get("passive") and profile == "eos":
                out.append(" isis passive")
            if row.get("passive-level") and profile == "nxos":
                passive_level = _native_level(row["passive-level"], profile)
                out.append(f" isis passive {passive_level}")
            for key, suffix in (
                ("metric", ""),
                ("metric-level-1", " level-1"),
                ("metric-level-2", " level-2"),
            ):
                if key in row:
                    out.append(f" isis metric {row[key]}{suffix}")
    return result


def validate(processes: list[dict], *, nxos_feature: bool = False) -> None:
    if not isinstance(processes, list):
        raise ConfigError("Invalid IS-IS process list")
    seen_ids = set()
    attachments = set()
    for process in processes:
        if not isinstance(process, dict) or not isinstance(process.get("id"), str):
            raise ConfigError("Invalid IS-IS process")
        profile = process["profile"]
        if profile not in PROFILES or process["id"] in seen_ids:
            raise ConfigError("Invalid IS-IS profile or duplicate process")
        seen_ids.add(process["id"])
        if "vyos-distribute-link-state" in process and (
            profile != "vyos" or process["vyos-distribute-link-state"] is not True
        ):
            raise ConfigError("Expected a VyOS IS-IS distribution flag")
        redistribution.validate(process, isis=True)
        eos_segment.validate_isis(process)
        if profile != processes[0]["profile"]:
            raise ConfigError("Mixed IS-IS native profiles")
        nets = process.get("net", [])
        if len(set(map(_net_key, nets))) != len(nets):
            raise ConfigError("Duplicate IS-IS NET")
        if not nets:
            raise ConfigError("IS-IS requires a NET")
        system_ids = {_net(net)[1] for net in nets}
        if len(system_ids) != 1:
            raise ConfigError("IS-IS NETs must share one system ID")
        if "level" in process and process["level"] not in LEVELS:
            raise ConfigError("Invalid IS-IS process level")
        if process.get("metric-style") not in (None, "wide"):
            raise ConfigError("Unsupported IS-IS metric style")
        afs = process.get("address-family", [])
        if len(afs) != len(set(afs)) or set(afs) - AFS:
            raise ConfigError("Invalid IS-IS address family")
        if profile in {"eos", "nxos", "iosxr"} and "ipv4-unicast" not in afs:
            raise ConfigError("Native profile requires an explicit IPv4 IS-IS address family")
        if profile == "iosxr" and process.get("metric-style") == "wide" and len(afs) != 1:
            raise ConfigError("XR wide metric style is modeled for one address family at a time")
        if profile == "vyos" and process["id"] != "default":
            raise ConfigError("Only the default VyOS IS-IS process is supported")
        if profile in {"ios", "iosxe", "vyos"} and afs:
            raise ConfigError("Unsupported IS-IS family configuration")
        if profile in {"eos", "nxos"} and "metric-style" in process:
            raise ConfigError("Unsupported IS-IS metric style")
        if profile == "nxos" and not nxos_feature:
            raise ConfigError("NX-OS IS-IS requires explicit feature activation")
        passive = process.get("passive-interface", [])
        if len(passive) != len(set(passive)) or profile not in {"ios", "iosxe", "eos"} and passive:
            raise ConfigError("Unsupported or duplicate IS-IS passive interface")
        links = set()
        for row in process.get("interface", []):
            _name(row["name"])
            if row["name"] in links or row.get("enabled") is not True:
                raise ConfigError("Invalid or duplicate IS-IS interface activation")
            links.add(row["name"])
            if profile in {"ios", "iosxe", "eos", "nxos"}:
                if row["name"] in attachments:
                    raise ConfigError("Ambiguous IS-IS interface attachment")
                attachments.add(row["name"])
            if (
                profile == "iosxr"
                and any(k.startswith("metric") for k in row)
                and len(row.get("address-family", ())) != 1
            ):
                raise ConfigError("XR interface metric requires exactly one address family")
            if profile == "vyos" and (
                set(row) == {"enabled", "name"}
                or "metric-level-1" in row
                or "metric-level-2" in row
            ):
                raise ConfigError("Invalid VyOS interface settings")
            if "circuit-type" in row and profile == "eos":
                raise ConfigError("Unsupported IS-IS circuit type")
            if row.get("circuit-type") not in (None, *LEVELS):
                raise ConfigError("Invalid IS-IS circuit type")
            for metric_key in ("metric", "metric-level-1", "metric-level-2"):
                if metric_key in row and (
                    isinstance(row[metric_key], bool)
                    or not isinstance(row[metric_key], int)
                    or not 1 <= row[metric_key] <= (16777214 if profile == "nxos" else 16777215)
                ):
                    raise ConfigError("IS-IS metric outside wide range")
                if (
                    profile in {"ios", "iosxe"}
                    and metric_key in row
                    and process.get("metric-style") != "wide"
                    and row[metric_key] > 63
                ):
                    raise ConfigError("IOS IS-IS metric above narrow range requires wide style")
            if "network-type" in row and (
                row["network-type"] != "point-to-point" or profile not in {"iosxr", "vyos", "nxos"}
            ):
                raise ConfigError("Invalid IS-IS network type")
            if "passive" in row and (row["passive"] is not True or profile not in {"vyos", "eos"}):
                raise ConfigError("Unsupported IS-IS passive interface")
            if "passive-level" in row and (profile != "nxos" or row["passive-level"] not in LEVELS):
                raise ConfigError("Unsupported IS-IS passive interface level")
            if "address-family" in row:
                if profile != "iosxr" or not set(row["address-family"]) <= set(afs):
                    raise ConfigError("Invalid IS-IS interface address family")
