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


EOS_PASSIVE_KINDS = {"loopback": "Loopback", "vlan": "Vlan", "port-channel": "Port-Channel"}


def _eos_passive_name(kind, number):
    if kind not in EOS_PASSIVE_KINDS or not re.fullmatch(r"0|[1-9][0-9]{0,4}", number):
        raise ConfigError("Invalid EOS passive interface")
    if (kind == "vlan" and not 1 <= int(number) <= 4094) or (
        kind == "port-channel" and int(number) == 0
    ):
        raise ConfigError("Invalid EOS passive VLAN or port-channel")
    return EOS_PASSIVE_KINDS[kind] + number


def _eos_passive_command(name):
    if isinstance(name, str) and (
        match := re.fullmatch(r"(Loopback|Vlan|Port-Channel)([0-9]+)", name)
    ):
        kind = match[1].lower()
        _eos_passive_name(kind, match[2])
        return f"passive {kind} {match[2]}"
    raise ConfigError("EOS passive Ethernet ports use the shared interface model")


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
    passive_ports: dict = field(default_factory=dict)

    def finish_passive_ports(self, interface):
        """EOS stores router-mode passive Ethernet independently of activation."""
        owners = {
            link["name"]: (proc["id"], link)
            for proc in self.processes.values()
            for link in proc.get("interface", [])
        }
        for port, requested in self.passive_ports.items():
            if port in owners:
                owner, link = owners[port]
                if requested is not None and owner != requested:
                    raise ConfigError("Conflicting EOS IS-IS interface ownership")
                _put(link, "passive", True)
            else:
                _put(interface(port), "eos-isis-passive", True)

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
            if self.profile == "iosxe" and (
                export := re.fullmatch(
                    r"distribute link-state(?: (level-1)| instance-id ([0-9]{1,10})| throttle ([0-9]{1,2}))?",
                    command,
                )
            ):
                settings = {}
                if export[1]:
                    settings["level"] = export[1]
                elif export[2]:
                    settings["instance-id"] = int(export[2])
                elif export[3]:
                    settings["throttle"] = int(export[3])
                _put(process, "iosxe-bgp-ls", settings)
                return True
            passive_logical = self.profile == "eos" and re.fullmatch(
                r"passive (loopback|port-channel|vlan) ?([0-9]{1,5})",
                command,
                re.ASCII | re.IGNORECASE,
            )
            if passive_logical or (
                command.startswith("passive-interface ") and self.profile in {"ios", "iosxe"}
            ):
                name = (
                    _eos_passive_name(passive_logical[1].lower(), passive_logical[2])
                    if passive_logical
                    else _name(command.removeprefix("passive-interface "))
                )
                rows = process.setdefault("passive-interface", [])
                if name in rows:
                    raise ConfigError("Duplicate IS-IS passive interface")
                rows.append(name)
                return True
            if self.profile == "eos" and (
                passive := re.fullmatch(r"passive (?i:ethernet) ?([0-9]+(?:/[0-9]+){0,2})", command)
            ):
                _put(self.passive_ports, _name("Ethernet" + passive[1]), process["id"])
                return True
            if self.profile in {"nxos", "eos"} and (
                overload := re.fullmatch(
                    r"set-overload-bit(?: (always|on-startup)(?: ([0-9]+))?)?", command
                )
            ):
                mode = overload[1]
                seconds = overload[2]
                if self.profile == "nxos" and mode is None:
                    return False
                if self.profile == "eos" and mode == "always":
                    return False
                if mode == "on-startup":
                    minimum = 5 if self.profile == "nxos" else 1
                    maximum = 86400 if self.profile == "nxos" else 4294967295
                    if seconds is None or not minimum <= int(seconds) <= maximum:
                        raise ConfigError("Invalid IS-IS overload startup interval")
                elif seconds is not None:
                    raise ConfigError("Unexpected IS-IS overload interval")
                _put(process, "overload-mode", mode or "always")
                if seconds is not None:
                    _put(process, "overload-seconds", int(seconds))
                return True
            if self.profile == "nxos" and (
                overload := re.fullmatch(
                    r"set-overload-bit (always|on-startup)(?: ([0-9]+)| wait-for bgp ([0-9]+))?(?: suppress(?: (interlevel|external))?)?",
                    command,
                )
            ):
                mode, seconds, wait_as, suppress = overload.groups()
                if mode == "on-startup" and seconds is None and wait_as is None:
                    raise ConfigError("NX-OS IS-IS startup overload requires a timer or BGP AS")
                if mode == "always" and (seconds is not None or wait_as is not None):
                    raise ConfigError("Unexpected NX-OS IS-IS overload startup control")
                _put(process, "overload-mode", mode)
                if seconds is not None:
                    if not 5 <= int(seconds) <= 86400:
                        raise ConfigError("Invalid IS-IS overload startup interval")
                    _put(process, "overload-seconds", int(seconds))
                if wait_as is not None:
                    if not 1 <= int(wait_as) <= 4294967295:
                        raise ConfigError("Invalid NX-OS IS-IS overload BGP AS")
                    _put(process, "nxos-overload-wait-for-bgp-as", int(wait_as))
                if "suppress" in command:
                    _put(process, "nxos-overload-suppress", suppress or "all")
                return True
            if self.profile == "nxos" and (
                maximum_paths := re.fullmatch(r"maximum-paths ([0-9]+)", command)
            ):
                value = int(maximum_paths[1])
                if not 1 <= value <= 64:
                    raise ConfigError("NX-OS IS-IS maximum-paths outside range 1..64")
                _put(process, "nxos-maximum-paths", value)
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
            if self.profile == "eos" and full[2] == "multi-topology":
                families = process.setdefault("eos-multi-topology", [])
                if af in families:
                    raise ConfigError("Duplicate EOS IS-IS multi-topology family")
                families.append(af)
                return True
            if full[2] == "metric-style wide" and self.profile == "nxos":
                return False
            return False
        return False

    def interface_cli(self, interface: str, line: str) -> bool:
        """Parse supported global interface-mode activation and attributes."""
        if self.profile not in {"ios", "iosxe", "nxos", "eos"}:
            return False

        def active_link():
            return next(
                (
                    row
                    for process in self.processes.values()
                    for row in process.get("interface", [])
                    if row["name"] == interface
                ),
                None,
            )

        activation = (
            re.fullmatch(r"isis enable (\S+)", line)
            if self.profile == "eos"
            else re.fullmatch(r"(ip|ipv6) router isis (\S+)", line)
            if self.profile == "nxos"
            else re.fullmatch(r"ip router isis (\S+)", line)
        )
        if activation:
            if self.profile == "nxos":
                family, name = activation.groups()
            else:
                family, name = "ip", activation[1]
            process = _process(self.processes, self.profile, name)
            row = _link(process, interface)
            if self.profile != "nxos" or "enabled" not in row:
                _put(row, "enabled", True)
            if self.profile == "nxos":
                native_family = "ipv6" if family == "ipv6" else "ipv4"
                families = row.setdefault("activation-family", [])
                if native_family in families:
                    raise ConfigError("Duplicate IS-IS interface activation family")
                families.append(native_family)
                families.sort(key=("ipv4", "ipv6").index)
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
        if self.profile == "eos" and (
            match := re.fullmatch(r"isis ipv6 metric ([0-9]{1,8})", line)
        ):
            value = int(match[1])
            if not 1 <= value <= 16777214:
                raise ConfigError("EOS IPv6 IS-IS metric outside wide range")
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    _put(row, "ipv6-metric", value)
                    return True
        if self.profile == "eos" and (
            match := re.fullmatch(r"isis multi-topology address-family (ipv4|ipv6) unicast", line)
        ):
            family = match[1] + "-unicast"
            for process in self.processes.values():
                row = next(
                    (x for x in process.get("interface", []) if x["name"] == interface), None
                )
                if row is not None:
                    families = row.setdefault("multi-topology-family", [])
                    if family in families:
                        raise ConfigError("Duplicate EOS IS-IS interface multi-topology family")
                    families.append(family)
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
        if self.profile == "nxos" and (
            hello := re.fullmatch(
                r"isis hello-(interval|multiplier) ([0-9]{1,5})(?: (level-1|level-2))?", line
            )
        ):
            kind, raw_value, level = hello.groups()
            value = int(raw_value)
            minimum, maximum = (1, 65535) if kind == "interval" else (3, 1000)
            if not minimum <= value <= maximum:
                raise ConfigError(f"NX-OS IS-IS hello {kind} outside range {minimum}..{maximum}")
            key = f"hello-{kind}" + (f"-{level}" if level else "")
            if row := active_link():
                _put(row, key, value)
                return True
        if self.profile == "nxos" and (
            csnp := re.fullmatch(r"isis csnp-interval ([0-9]{1,5})(?: (level-1|level-2))?", line)
        ):
            value = int(csnp[1])
            if not 1 <= value <= 65535:
                raise ConfigError("NX-OS IS-IS CSNP interval outside range 1..65535")
            key = "csnp-interval" + (f"-{csnp[2]}" if csnp[2] else "")
            if row := active_link():
                _put(row, key, value)
                return True
        if self.profile == "nxos" and (
            lsp := re.fullmatch(r"isis lsp-interval ([0-9]{1,5})", line)
        ):
            value = int(lsp[1])
            if not 10 <= value <= 65535:
                raise ConfigError("NX-OS IS-IS LSP interval outside range 10..65535")
            if row := active_link():
                _put(row, "lsp-interval", value)
                return True
        if self.profile == "nxos" and line in {"isis hello-padding", "no isis hello-padding"}:
            if row := active_link():
                _put(row, "hello-padding", line == "isis hello-padding")
                return True
        if self.profile == "nxos" and (
            auth_type := re.fullmatch(
                r"isis authentication-type (cleartext|md5) (level-1|level-2)", line
            )
        ):
            key = "hello-auth-type-" + auth_type[2]
            if row := active_link():
                _put(row, key, auth_type[1])
                return True
        if self.profile == "nxos" and (
            auth_chain := re.fullmatch(
                r"isis authentication key-chain ([A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}) (level-1|level-2)",
                line,
            )
        ):
            key = "hello-auth-key-chain-" + auth_chain[2]
            if row := active_link():
                _put(row, key, auth_chain[1])
                return True
        if self.profile == "nxos" and (
            auth_check := re.fullmatch(r"isis authentication-check (level-1|level-2)", line)
        ):
            key = "hello-auth-check-" + auth_check[1]
            if row := active_link():
                _put(row, key, True)
                return True
        if self.profile == "eos" and line == "isis passive":
            _put(self.passive_ports, interface, None)
            return True
        if (self.profile == "nxos" and line == "medium p2p") or (
            self.profile == "eos" and line == "isis network point-to-point"
        ):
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
        if "iosxe-bgp-ls" in process:
            if profile != "iosxe":
                raise ConfigError("IS-IS topology export requires autonomous IOS XE")
            cfg = process["iosxe-bgp-ls"]
            suffix = ""
            if "level" in cfg:
                suffix = " " + cfg["level"]
            elif cfg:
                key, value = next(iter(cfg.items()))
                suffix = f" {key} {value}"
            out.append(f"{indent}distribute link-state{suffix}")
        if profile == "eos":
            out.extend(eos_segment.isis_lines(process))
        if profile in {"nxos", "eos"} and process.get("overload-mode"):
            mode = process["overload-mode"]
            if mode == "always":
                command = "set-overload-bit" + (" always" if profile == "nxos" else "")
            elif profile == "nxos" and "nxos-overload-wait-for-bgp-as" in process:
                command = f"set-overload-bit on-startup wait-for bgp {process['nxos-overload-wait-for-bgp-as']}"
            else:
                command = f"set-overload-bit on-startup {process['overload-seconds']}"
            if profile == "nxos" and "nxos-overload-suppress" in process:
                suppress = process["nxos-overload-suppress"]
                command += " suppress" + (f" {suppress}" if suppress != "all" else "")
            out.append(f"{indent}{command}")
        if profile == "nxos" and "nxos-maximum-paths" in process:
            out.append(f"{indent}maximum-paths {process['nxos-maximum-paths']}")
        out.extend(redistribution.lines(profile, process, isis=True))
        if profile in {"eos", "nxos", "iosxr"}:
            for af in process.get("address-family", []):
                native_af = af.replace("-", " ")
                out.append(f"{indent}address-family {native_af}")
                if profile == "eos" and af in process.get("eos-multi-topology", []):
                    out.append(f"{indent}  multi-topology")
                if profile == "iosxr" and xr_sr:
                    out.extend("    " + line for line in xr_sr.get((name, af), ()))
                if profile == "eos":
                    out.extend(eos_segment.repair_lines(process, af))
                if profile == "iosxr" and process.get("metric-style") == "wide":
                    out.append("    metric-style wide")
        if profile in {"ios", "iosxe", "eos"}:
            for interface in process.get("passive-interface", []):
                if profile == "eos":
                    out.append(indent + _eos_passive_command(interface))
                else:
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
                    if xr_sr:
                        out.extend(
                            "      " + line for line in xr_sr.get((name, row["name"], af), ())
                        )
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
            if profile == "eos":
                out.append(f" isis enable {name}")
            elif profile == "nxos" and row.get("activation-family"):
                for family in ("ipv4", "ipv6"):
                    if family in row["activation-family"]:
                        protocol = "ip" if family == "ipv4" else "ipv6"
                        out.append(f" {protocol} router isis {name}")
            else:
                out.append(f" ip router isis {name}")
            if row.get("circuit-type") and profile in {"ios", "iosxe", "nxos"}:
                out.append(f" isis circuit-type {_native_level(row['circuit-type'], profile)}")
            if row.get("network-type") == "point-to-point" and profile == "eos":
                out.append(" isis network point-to-point")
            if row.get("network-type") == "point-to-point" and profile == "nxos":
                out.append(" medium p2p")
            if row.get("passive") and profile == "eos":
                out.append(" isis passive")
            if profile == "eos":
                for family in row.get("multi-topology-family", []):
                    out.append(f" isis multi-topology address-family {family.replace('-', ' ')}")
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
            for kind in ("interval", "multiplier"):
                for level in (None, "level-1", "level-2"):
                    key = f"hello-{kind}" + (f"-{level}" if level else "")
                    if key in row:
                        suffix = f" {level}" if level else ""
                        out.append(f" isis hello-{kind} {row[key]}{suffix}")
            for level in (None, "level-1", "level-2"):
                key = "csnp-interval" + (f"-{level}" if level else "")
                if key in row:
                    suffix = f" {level}" if level else ""
                    out.append(f" isis csnp-interval {row[key]}{suffix}")
            if "lsp-interval" in row:
                out.append(f" isis lsp-interval {row['lsp-interval']}")
            if "hello-padding" in row:
                out.append(
                    " isis hello-padding" if row["hello-padding"] else " no isis hello-padding"
                )
            for level in ("level-1", "level-2"):
                if key := row.get("hello-auth-type-" + level):
                    out.append(f" isis authentication-type {key} {level}")
                if key := row.get("hello-auth-key-chain-" + level):
                    out.append(f" isis authentication key-chain {key} {level}")
            for level in ("level-1", "level-2"):
                if row.get("hello-auth-check-" + level) is True:
                    out.append(f" isis authentication-check {level}")
            if profile == "eos" and "ipv6-metric" in row:
                out.append(f" isis ipv6 metric {row['ipv6-metric']}")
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
        if "iosxe-bgp-ls" in process:
            cfg = process["iosxe-bgp-ls"]
            if profile != "iosxe" or len(cfg) > 1:
                raise ConfigError("Expected one IOS XE IS-IS topology export selector at most")
            if "level" in cfg and process.get("level") == "level-2-only":
                raise ConfigError("Cannot export level 1 from a level 2 only IS-IS process")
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
        overload_mode = process.get("overload-mode")
        if overload_mode is not None and (
            profile not in {"nxos", "eos"} or overload_mode not in {"always", "on-startup"}
        ):
            raise ConfigError("Unsupported IS-IS overload mode")
        if (overload_mode == "on-startup") != ("overload-seconds" in process):
            if not (
                profile == "nxos"
                and overload_mode == "on-startup"
                and "nxos-overload-wait-for-bgp-as" in process
                and "overload-seconds" not in process
            ):
                raise ConfigError("IS-IS overload startup mode requires its interval")
        if "overload-seconds" in process and (
            isinstance(process["overload-seconds"], bool)
            or not isinstance(process["overload-seconds"], int)
            or not (5 if profile == "nxos" else 1)
            <= process["overload-seconds"]
            <= (86400 if profile == "nxos" else 4294967295)
        ):
            raise ConfigError("Invalid IS-IS overload startup interval")
        nxos_maximum_paths = process.get("nxos-maximum-paths")
        if nxos_maximum_paths is not None and (
            profile != "nxos"
            or isinstance(nxos_maximum_paths, bool)
            or not isinstance(nxos_maximum_paths, int)
            or not 1 <= nxos_maximum_paths <= 64
        ):
            raise ConfigError("Invalid NX-OS IS-IS maximum-paths")
        nxos_wait_as = process.get("nxos-overload-wait-for-bgp-as")
        if nxos_wait_as is not None and (
            profile != "nxos"
            or overload_mode != "on-startup"
            or "overload-seconds" in process
            or isinstance(nxos_wait_as, bool)
            or not isinstance(nxos_wait_as, int)
            or not 1 <= nxos_wait_as <= 4294967295
        ):
            raise ConfigError("Invalid NX-OS IS-IS overload BGP AS")
        nxos_suppress = process.get("nxos-overload-suppress")
        if nxos_suppress is not None and (
            profile != "nxos"
            or overload_mode is None
            or nxos_suppress not in {"all", "interlevel", "external"}
        ):
            raise ConfigError("Invalid NX-OS IS-IS overload suppress scope")
        afs = process.get("address-family", [])
        if len(afs) != len(set(afs)) or set(afs) - AFS:
            raise ConfigError("Invalid IS-IS address family")
        eos_multi_topology = process.get("eos-multi-topology", [])
        if (
            profile != "eos"
            and eos_multi_topology
            or not isinstance(eos_multi_topology, list)
            or len(eos_multi_topology) != len(set(eos_multi_topology))
            or set(eos_multi_topology) - set(afs)
        ):
            raise ConfigError("Invalid EOS IS-IS multi-topology address family")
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
        if profile == "eos":
            for name in passive:
                _eos_passive_command(name)
            if any(row["name"] in passive for row in process.get("interface", [])):
                raise ConfigError("Overlapping EOS IS-IS passive and activated logical scopes")
        links = set()
        for row in process.get("interface", []):
            _name(row["name"])
            if row["name"] in links or row.get("enabled") is not True:
                raise ConfigError("Invalid or duplicate IS-IS interface activation")
            if "activation-family" in row and (
                profile != "nxos"
                or not isinstance(row["activation-family"], list)
                or not row["activation-family"]
                or len(row["activation-family"]) != len(set(row["activation-family"]))
                or set(row["activation-family"]) - {"ipv4", "ipv6"}
            ):
                raise ConfigError("Unsupported IS-IS interface activation family")
            multi_topology_families = row.get("multi-topology-family", [])
            if (
                profile != "eos"
                and multi_topology_families
                or not isinstance(multi_topology_families, list)
                or len(multi_topology_families) != len(set(multi_topology_families))
                or set(multi_topology_families) - set(afs)
                or (multi_topology_families and not eos_multi_topology)
            ):
                raise ConfigError("Invalid EOS IS-IS interface multi-topology family")
            if "ipv6-metric" in row and (
                profile != "eos"
                or isinstance(row["ipv6-metric"], bool)
                or not isinstance(row["ipv6-metric"], int)
                or not 1 <= row["ipv6-metric"] <= 16777214
                or "ipv6-unicast" not in afs
                or "ipv6-unicast" not in eos_multi_topology
            ):
                raise ConfigError("Invalid EOS IPv6 IS-IS interface metric")
            if (
                row.get("activation-family")
                and "ipv6" in row["activation-family"]
                and "ipv6-unicast" not in afs
            ):
                raise ConfigError("NX-OS IPv6 IS-IS activation requires the IPv6 address family")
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
            for kind, minimum, maximum in (("interval", 1, 65535), ("multiplier", 3, 1000)):
                for level in (None, "level-1", "level-2"):
                    key = f"hello-{kind}" + (f"-{level}" if level else "")
                    if key in row and (
                        profile != "nxos"
                        or isinstance(row[key], bool)
                        or not isinstance(row[key], int)
                        or not minimum <= row[key] <= maximum
                    ):
                        raise ConfigError(f"Invalid NX-OS IS-IS hello {kind}")
            for level in (None, "level-1", "level-2"):
                key = "csnp-interval" + (f"-{level}" if level else "")
                if key in row and (
                    profile != "nxos"
                    or isinstance(row[key], bool)
                    or not isinstance(row[key], int)
                    or not 1 <= row[key] <= 65535
                ):
                    raise ConfigError("Invalid NX-OS IS-IS CSNP interval")
            if "lsp-interval" in row and (
                profile != "nxos"
                or isinstance(row["lsp-interval"], bool)
                or not isinstance(row["lsp-interval"], int)
                or not 10 <= row["lsp-interval"] <= 65535
            ):
                raise ConfigError("Invalid NX-OS IS-IS LSP interval")
            if "hello-padding" in row and (
                profile != "nxos" or not isinstance(row["hello-padding"], bool)
            ):
                raise ConfigError("Invalid NX-OS IS-IS hello padding setting")
            for level in ("level-1", "level-2"):
                auth_type_key = "hello-auth-type-" + level
                auth_chain_key = "hello-auth-key-chain-" + level
                check_key = "hello-auth-check-" + level
                if (auth_type_key in row) != (auth_chain_key in row):
                    raise ConfigError(
                        "NX-OS IS-IS Hello authentication type and keychain must be configured together"
                    )
                if auth_type_key in row and (
                    profile != "nxos" or row[auth_type_key] not in {"cleartext", "md5"}
                ):
                    raise ConfigError("Invalid NX-OS IS-IS Hello authentication type")
                if auth_chain_key in row and (
                    profile != "nxos"
                    or not isinstance(row[auth_chain_key], str)
                    or not ID_RE.fullmatch(row[auth_chain_key])
                ):
                    raise ConfigError("Invalid NX-OS IS-IS Hello authentication keychain")
                if check_key in row and (profile != "nxos" or row[check_key] is not True):
                    raise ConfigError("Invalid NX-OS IS-IS Hello authentication check")
                if check_key in row and (auth_type_key not in row or auth_chain_key not in row):
                    raise ConfigError(
                        "NX-OS IS-IS Hello authentication-check requires type and keychain"
                    )
            if "network-type" in row and (
                row["network-type"] != "point-to-point"
                or profile not in {"iosxr", "vyos", "nxos", "eos"}
            ):
                raise ConfigError("Invalid IS-IS network type")
            if "passive" in row and (row["passive"] is not True or profile not in {"vyos", "eos"}):
                raise ConfigError("Unsupported IS-IS passive interface")
            if "passive-level" in row and (profile != "nxos" or row["passive-level"] not in LEVELS):
                raise ConfigError("Unsupported IS-IS passive interface level")
            if "address-family" in row:
                if profile != "iosxr" or not set(row["address-family"]) <= set(afs):
                    raise ConfigError("Invalid IS-IS interface address family")
