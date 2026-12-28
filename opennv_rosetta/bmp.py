"""Source-specific BGP Monitoring Protocol configurations for offline review."""

import re
from dataclasses import dataclass, field
from ipaddress import ip_address

from .model import ConfigError, ip
from .policy import decimal, store

TABLES = {
    "bgp_neighbor_table": "neighbors",
    "bgp_rib_in_table": "rib-in",
    "bgp_rib_out_table": "rib-out",
}
LIMITS = {"ios": 2, "iosxe": 2, "iosxr": 8, "nxos": 2}
TIMERS = {"initial-delay", "stats-reporting-period"}
XE_TIMERS = {"failure-retry-delay", "flapping-delay"}


@dataclass
class Projection:
    settings: dict = field(default_factory=dict)
    targets: dict = field(default_factory=dict)
    opened: str | None = None

    def target(self, name):
        return self.targets.setdefault(name, {"name": name})

    def eos(self, line, parents):
        if not parents or not re.fullmatch(r"router bgp [0-9]+", parents[0]):
            return False
        station = r"monitoring station ([a-zA-Z][a-zA-Z0-9_-]{0,31})"
        if len(parents) == 1:
            if line == "monitoring bgp rib bestpaths":
                store(self.settings, "eos-export-bestpaths", True)
                return True
            if m := re.fullmatch(station, line):
                store(self.targets, m[1], {"name": m[1]})
                return True
            return False
        if len(parents) != 2 or not (m := re.fullmatch(station, parents[1])):
            return False
        row = self.targets.get(m[1])
        if row is None:
            raise ConfigError("Expected a BMP station parent")
        if host := re.fullmatch(r"connection address (\S+)(?: vrf ([A-Za-z0-9_-]+))?", line):
            store(row, "address", ip(host[1]))
            if host[2]:
                store(row, "eos-vrf", host[2])
        elif active := re.fullmatch(r"connection mode active port ([0-9]+)", line):
            store(row, "eos-mode", "active")
            store(row, "port", decimal(active[1], 65535))
        elif line == "connection mode passive":
            store(row, "eos-mode", "passive")
        elif keep := re.fullmatch(r"connection keepalive ([0-9]+) ([0-9]+) ([0-9]+)", line):
            store(
                row,
                "eos-keepalive",
                {
                    "idle": decimal(keep[1], 86400),
                    "interval": decimal(keep[2], 3600),
                    "probes": decimal(keep[3], 65535),
                },
            )
        elif line == "export-policy bgp rib bestpaths":
            store(row, "eos-bestpaths", True)
        elif line == "export-policy received routes additional-paths":
            store(row, "eos-additional-paths", True)
        else:
            raise ConfigError("Unsupported BMP station setting")
        return True

    def cli(self, platform, stmt):
        line = stmt.command
        parents = stmt.parents
        if platform == "eos":
            return self.eos(line, parents)
        if (
            platform == "iosxr"
            and not parents
            and (m := re.fullmatch(r"bmp server ([0-9]+) (.+)", line))
        ):
            row = self.target(m[1])
            if host := re.fullmatch(r"host (\S+) port ([0-9]+)", m[2]):
                store(row, "address", ip(host[1]))
                store(row, "port", decimal(host[2], 65535))
                return True
            return timer(row, m[2])
        if (
            platform not in {"ios", "iosxe", "nxos"}
            or not parents
            or not re.fullmatch(r"router bgp [0-9]+", parents[0])
        ):
            self.opened = None
            return False
        if len(parents) == 1:
            if platform in {"ios", "iosxe"} and line == "exit-bmp-server-mode":
                if self.opened is None:
                    raise ConfigError("Unexpected BMP mode exit")
                self.opened = None
                return True
            self.opened = None
            if m := re.fullmatch(r"bmp server ([0-9]+)", line):
                self.opened = m[1]
                store(self.targets, m[1], {"name": m[1]})
                return True
            if platform == "iosxe" and (
                m := re.fullmatch(r"bmp initial-refresh delay ([0-9]+)", line)
            ):
                store(self.settings, "refresh-delay", decimal(m[1], 3600))
                return True
            if platform in {"ios", "iosxe"} and (
                m := re.fullmatch(r"neighbor (\S+) bmp-activate server ([0-9]+)", line)
            ):
                self.bind(m[1], m[2])
                return True
        if len(parents) == 2:
            if (
                platform == "nxos"
                and (m := re.fullmatch(r"neighbor (\S+)", parents[1]))
                and (n := re.fullmatch(r"bmp-activate-server ([0-9]+)", line))
            ):
                self.bind(m[1], n[1])
                return True
            if not self.opened or parents[1] != f"bmp server {self.opened}":
                return False
            row = self.targets[self.opened]
            if m := re.fullmatch(r"address (\S+) port-number ([0-9]+)", line):
                store(row, "address", ip(m[1]))
                store(row, "port", decimal(m[2], 65535))
                return True
            if line == "activate" and platform in {"ios", "iosxe"}:
                store(row, "activate", True)
                return True
            return timer(row, line)
        return False

    def bind(self, peer, server):
        self.settings.setdefault("monitored-peer", []).append(
            {"address": ip(peer), "target": server}
        )

    def vyos(self, parts):
        match parts:
            case ("set", "system", "frr", "bmp"):
                store(self.settings, "frr-enabled", True)
            case ("set", "protocols", "bgp", "bmp", "target", name, "address", address):
                store(self.target(name), "address", ip(address))
            case ("set", "protocols", "bgp", "bmp", "target", name, "port", number):
                store(self.target(name), "port", decimal(number, 65535))
            case ("set", "protocols", "bgp", "bmp", "target", name, "monitor", family, stage):
                self.target(name).setdefault("monitor", []).append(
                    {"family": family, "stage": stage}
                )
            case _:
                return False
        return True

    def sonic(self, key, fields):
        if key != "table" or not fields or set(fields) - TABLES.keys():
            raise ConfigError("Unexpected SONiC BMP row")
        for k, v in fields.items():
            if v not in ("false", "true"):
                raise ConfigError("Expected CONFIG_DB boolean string")
            store(self.settings, TABLES[k], v == "true")
        return True

    def data(self, platform):
        if self.settings or self.targets:
            result = {"profile": platform, **self.settings}
            if self.targets:
                result["bmp-target"] = list(self.targets.values())
            return result
        return None


def timer(row, line):
    if m := re.fullmatch(r"([a-z-]+) ([0-9]+)", line):
        if m[1] in TIMERS | XE_TIMERS:
            store(row, m[1], decimal(m[2], 3600))
            return True
    return False


def validate(routing):
    if "bmp" not in routing:
        return
    settings = routing["bmp"]
    platform = settings["profile"]
    keys = set(settings) - {"profile"}
    if platform == "sonic":
        if not keys or keys - set(TABLES.values()):
            raise ConfigError("Expected a SONiC BMP table selection")
        return
    if platform == "eos":
        if (
            not routing.get("bgp", {}).get("config", {}).get("local-as")
            or not keys
            or keys - {"bmp-target", "eos-export-bestpaths"}
            or settings.get("eos-export-bestpaths", True) is not True
        ):
            raise ConfigError("Expected explicit EOS BGP monitoring under a BGP process")
        for row in settings.get("bmp-target", []):
            if (
                set(row)
                - {
                    "name",
                    "address",
                    "eos-mode",
                    "port",
                    "eos-vrf",
                    "eos-keepalive",
                    "eos-bestpaths",
                    "eos-additional-paths",
                }
                or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,31}", row["name"])
                or not re.fullmatch(r"[a-zA-Z0-9_-]+", row.get("eos-vrf", "default"))
                or (row.get("eos-mode") == "active") != ("port" in row)
                or row.get("eos-bestpaths", True) is not True
                or row.get("eos-additional-paths", True) is not True
            ):
                raise ConfigError("Unexpected EOS BMP mode or target option")
            host = ip_address(ip(row["address"]))
            if (
                str(host) != row["address"]
                or host.is_unspecified
                or host.is_multicast
                or str(host) == "255.255.255.255"
            ):
                raise ConfigError("Expected a unicast EOS BMP endpoint")
        return
    allowed = {"bmp-target"}
    bgp = routing.get("bgp", {})
    if platform in {"ios", "iosxe", "nxos"}:
        if not bgp:
            raise ConfigError("BMP requires the associated BGP configuration")
        allowed.add("monitored-peer")
        if platform == "iosxe":
            allowed.add("refresh-delay")
    if platform == "vyos":
        allowed.add("frr-enabled")
        if settings.get("frr-enabled") is not True:
            raise ConfigError("Explicit FRR BMP enablement required")
    targets = settings.get("bmp-target", [])
    if keys - allowed or not targets and platform != "vyos":
        raise ConfigError("Missing BMP server or incompatible BMP setting")
    for row in targets:
        if ip(row["address"]) != row["address"]:
            raise ConfigError("Noncanonical BMP address")
        options = {"name", "address", "port"}
        if platform == "vyos":
            options.add("monitor")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", row["name"]):
                raise ConfigError("Invalid BMP target name")
        else:
            if not decimal(row["name"], LIMITS[platform]) or "port" not in row:
                raise ConfigError("Expected a numbered BMP server with port")
            if platform != "ios":
                options.update(TIMERS)
            if platform == "iosxe":
                options.update(XE_TIMERS)
            if platform in {"ios", "iosxe"}:
                options.add("activate")
                if row.get("activate", True) is not True:
                    raise ConfigError("Unsupported BMP server deactivation")
            if platform == "nxos":
                for key in TIMERS.intersection(row):
                    if not 30 <= row[key] <= 720:
                        raise ConfigError("Invalid Nexus BMP timer")
        if set(row) - options:
            raise ConfigError("Incompatible BMP server properties")
    peers = {p["address"] for p in bgp.get("neighbor", [])}
    names = {t["name"] for t in targets}
    for binding in settings.get("monitored-peer", []):
        if binding["address"] not in peers or binding["target"] not in names:
            raise ConfigError("Unresolved BMP peer or server")


def render(settings):
    platform = settings["profile"]
    if platform == "eos":
        lines = []
        if settings.get("eos-export-bestpaths"):
            lines.append("   monitoring bgp rib bestpaths")
        for row in settings.get("bmp-target", []):
            lines.append(f"   monitoring station {row['name']}")
            suffix = f" vrf {row['eos-vrf']}" if "eos-vrf" in row else ""
            lines.append(f"      connection address {row['address']}{suffix}")
            if mode := row.get("eos-mode"):
                port = f" port {row['port']}" if mode == "active" else ""
                lines.append(f"      connection mode {mode}{port}")
            if k := row.get("eos-keepalive"):
                lines.append(
                    f"      connection keepalive {k['idle']} {k['interval']} {k['probes']}"
                )
            if row.get("eos-bestpaths"):
                lines.append("      export-policy bgp rib bestpaths")
            if row.get("eos-additional-paths"):
                lines.append("      export-policy received routes additional-paths")
        return lines
    if platform == "sonic":
        return {
            "BMP": {
                "table": {
                    key: "true" if settings[name] else "false"
                    for key, name in TABLES.items()
                    if name in settings
                }
            }
        }
    lines = []
    if platform == "vyos":
        lines.append("set system frr bmp")
    if "refresh-delay" in settings:
        lines.append(f" bmp initial-refresh delay {settings['refresh-delay']}")
    for row in settings.get("bmp-target", []):
        name = row["name"]
        if platform == "vyos":
            lead = f"set protocols bgp bmp target {name}"
            lines.append(f"{lead} address {row['address']}")
            if "port" in row:
                lines.append(f"{lead} port {row['port']}")
            for monitor in row.get("monitor", []):
                lines.append(f"{lead} monitor {monitor['family']} {monitor['stage']}")
            continue
        if platform == "iosxr":
            indent = f"bmp server {name} "
            lines.append(f"{indent}host {row['address']} port {row['port']}")
        else:
            indent = "  "
            lines.append(f" bmp server {name}")
            if row.get("activate"):
                lines.append("  activate")
            lines.append(f"  address {row['address']} port-number {row['port']}")
        for timer_name in sorted(TIMERS | XE_TIMERS):
            if timer_name in row:
                lines.append(f"{indent}{timer_name} {row[timer_name]}")
        if platform in {"ios", "iosxe"}:
            lines.append(" exit-bmp-server-mode")
    return lines
