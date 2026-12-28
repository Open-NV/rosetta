"""Strict IOS and autonomous IOS XE Ethernet traffic-engineering subset."""

from __future__ import annotations

import re

from .model import ConfigError, ip
from .native import Statement

PROFILES = {"ios", "iosxe"}
ETHERNET = re.compile(
    r"(?i)(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Ethernet)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?"
)


def _insert(row, key, value):
    if key in row:
        raise ConfigError("Duplicate traffic-engineering setting")
    row[key] = value


class Projection:
    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported IOS traffic-engineering profile")
        self.profile = profile
        self.config = {"profile": profile}

        self.owners = set()
        self.tunnels = {}
        self.paths = {}

    def prepare(self, statements):
        # The destination may precede the mode. Never take ownership from GRE.
        self.owners = {
            s.parents[0]
            for s in statements
            if len(s.parents) == 1
            and s.command == "tunnel mode mpls traffic-eng"
            and re.fullmatch(r"interface Tunnel(?:0|[1-9][0-9]{0,9})", s.parents[0])
        }

    def consume(self, s: Statement) -> bool:
        if not isinstance(s, Statement):
            return False
        p, line, parents = self.profile, s.command, s.parents
        if not parents and line == "mpls traffic-eng tunnels":
            _insert(self.config, "rsvp-te-enabled", True)
            return True
        if not parents and line == "segment-routing mpls":
            if p != "iosxe":
                return False
            _insert(self.config, "sr-mpls-enabled", True)
            return True
        if p == "iosxe" and parents == ("segment-routing mpls",):
            if match := re.fullmatch(
                r"(segment-routing )?global-block ([0-9]{1,7}) ([0-9]{1,7})", line
            ):
                _insert(
                    self.config,
                    "sr-global-block",
                    {
                        "start": int(match[2]),
                        "end": int(match[3]),
                        "form": "qualified" if match[1] else "short",
                    },
                )
                return True
        if len(parents) == 1 and parents[0].startswith("interface "):
            intf = parents[0][10:]
            if line == "mpls traffic-eng tunnels" and ETHERNET.fullmatch(intf):
                self.config.setdefault("rsvp-interface", []).append(intf)
                return True
            m = re.fullmatch(r"ip rsvp bandwidth ([0-9]{1,7})", line)
            if m and ETHERNET.fullmatch(intf):
                rows = self.config.setdefault("rsvp-bandwidth", [])
                if any(x["interface"] == intf for x in rows):
                    raise ConfigError("Duplicate RSVP interface bandwidth")
                rows.append({"interface": intf, "kilobits": int(m[1])})
                return True
        if len(parents) == 1 and parents[0] in self.owners:
            name = parents[0][10:]
            if name not in self.tunnels:
                self.tunnels[name] = {"name": name}
                self.config.setdefault("tunnel", []).append(self.tunnels[name])
            row = self.tunnels[name]
            if line == "tunnel mode mpls traffic-eng":
                _insert(row, "mode", "mpls-te")
                return True
            if line == "tunnel mpls traffic-eng autoroute announce":
                _insert(row, "autoroute-announce", True)
                return True
            if x := re.fullmatch(r"tunnel destination (\S+)", line):
                _insert(row, "destination", ip(x[1], family=4))
                return True
            if x := re.fullmatch(r"ip unnumbered (\S+)", line):
                _insert(row, "unnumbered", x[1])
                return True
            if x := re.fullmatch(r"tunnel mpls traffic-eng bandwidth ([0-9]{1,7})", line):
                _insert(row, "bandwidth", int(x[1]))
                return True
            if line.startswith(("tunnel ", "keepalive ")):
                if not line.startswith("tunnel mpls traffic-eng path-option "):
                    raise ConfigError("Incompatible MPLS traffic-engineering tunnel setting")
            if x := re.fullmatch(
                r"tunnel mpls traffic-eng path-option ([1-9][0-9]{0,4}) dynamic( segment-routing)?",
                line,
            ):
                row.setdefault("path-option", []).append(
                    {"preference": int(x[1]), "kind": "dynamic-sr" if x[2] else "dynamic"}
                )
                return True
            if x := re.fullmatch(
                r"tunnel mpls traffic-eng path-option ([1-9][0-9]{0,4}) explicit name (\S+)( segment-routing)?",
                line,
            ):
                row.setdefault("path-option", []).append(
                    {
                        "preference": int(x[1]),
                        "kind": "explicit-sr" if x[3] else "explicit",
                        "path": x[2],
                    }
                )
                return True
        if not parents and (m := re.fullmatch(r"ip explicit-path name (\S+)", line)):
            rows = self.config.setdefault("explicit-path", [])
            if m[1] in self.paths:
                raise ConfigError("Duplicate explicit path")
            self.paths[m[1]] = {"name": m[1], "hop": []}
            rows.append(self.paths[m[1]])
            return True
        if len(parents) == 1 and parents[0].startswith("ip explicit-path name "):
            name = parents[0].removeprefix("ip explicit-path name ")
            row = self.paths.get(name)
            if row is None:
                raise ConfigError("Unresolved explicit path context")
            if m := re.fullmatch(r"next-address (?:(strict|loose) )?(\S+)", line):
                row["hop"].append(
                    {
                        "sequence": len(row["hop"]) + 1,
                        "address": ip(m[2], family=4),
                        "kind": m[1] or "strict",
                    }
                )
                return True
        return False

    def data(self):
        validate(self.config)
        return dict(self.config) if len(self.config) > 1 else None


def validate(data):
    if not isinstance(data, dict) or data.get("profile") not in PROFILES:
        raise ConfigError("Unsupported IOS traffic-engineering profile")
    if "sr-global-block" in data:
        block = data["sr-global-block"]
        if not data.get("sr-mpls-enabled") or not 16 <= block["start"] < block["end"] <= 1048575:
            raise ConfigError("Expected ordered MPLS label block within autonomous IOS XE SR")
    if data.get("sr-mpls-enabled") and data["profile"] != "iosxe":
        raise ConfigError("SR-MPLS traffic engineering requires autonomous IOS XE")
    if any(data.get(key, True) is not True for key in ("sr-mpls-enabled", "rsvp-te-enabled")):
        raise ConfigError("TE activation must be explicit")
    for name in data.get("rsvp-interface", []):
        if not ETHERNET.fullmatch(name):
            raise ConfigError("RSVP TE requires physical Ethernet interfaces")
    if len(data.get("rsvp-interface", [])) != len(set(data.get("rsvp-interface", []))):
        raise ConfigError("Duplicate RSVP interface")
    for row in data.get("rsvp-bandwidth", []):
        if (
            not ETHERNET.fullmatch(row.get("interface", ""))
            or not 1 <= row.get("kilobits", 0) <= 4294967
        ):
            raise ConfigError("Invalid RSVP bandwidth interface or range")
    paths = {x["name"] for x in data.get("explicit-path", [])}
    if len(paths) != len(data.get("explicit-path", [])):
        raise ConfigError("Duplicate explicit path name")
    for row in data.get("tunnel", []):
        if (
            not re.fullmatch(r"Tunnel(?:0|[1-9][0-9]{0,9})", row["name"])
            or int(row["name"][6:]) > 2147483647
        ):
            raise ConfigError("Invalid tunnel identifier")
        if row.get("mode") != "mpls-te" or row.get("autoroute-announce", True) is not True:
            raise ConfigError("Unsupported traffic engineering tunnel mode or announcement")
        source = row.get("unnumbered")
        if source is not None and not (
            re.fullmatch(r"Loopback[0-9]+", source) or ETHERNET.fullmatch(source)
        ):
            raise ConfigError("Expected Ethernet or loopback unnumbered source")
        if row.get("destination"):
            ip(row["destination"], family=4)
        options = row.get("path-option", [])
        prefs = [x["preference"] for x in options]
        if len(prefs) != len(set(prefs)):
            raise ConfigError("Duplicate tunnel path preference")
        for option in options:
            if option["kind"].endswith("-sr") and data["profile"] != "iosxe":
                raise ConfigError("SR-TE is autonomous IOS XE only")
            if option["kind"].startswith("explicit") and option.get("path") not in paths:
                raise ConfigError("Unresolved explicit path")
            if option["kind"].startswith("dynamic") and "path" in option:
                raise ConfigError("Dynamic path cannot reference an explicit path")
    for path in data.get("explicit-path", []):
        if not path.get("hop"):
            raise ConfigError("Explicit path must contain at least one hop")
        for hop in path["hop"]:
            ip(hop["address"], family=4)
        seq = [x["sequence"] for x in path["hop"]]
        if seq != list(range(1, len(seq) + 1)):
            raise ConfigError("Explicit path hop sequence is not contiguous")


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        raise ConfigError("Profile-bound configuration cannot change platforms")
    out = []
    if data.get("rsvp-te-enabled"):
        out.append("mpls traffic-eng tunnels")
    if data.get("sr-mpls-enabled"):
        out.append("segment-routing mpls")
        if block := data.get("sr-global-block"):
            prefix = "segment-routing " if block["form"] == "qualified" else ""
            out.append(f" {prefix}global-block {block['start']} {block['end']}")
    for path in data.get("explicit-path", []):
        out.append(f"ip explicit-path name {path['name']}")
        out.extend(f" next-address {hop['kind']} {hop['address']}" for hop in path["hop"])
    return "".join(line + "\n" for line in out)


def validate_device(data, device):
    ports = {r["name"]: r["config"] for r in device.get("interfaces", {}).get("interface", [])}
    for row in data.get("tunnel", []):
        if row["name"] not in ports or "ip-tunnel" in ports[row["name"]]:
            raise ConfigError("Expected a distinct MPLS traffic-engineering tunnel")
    links = set(data.get("rsvp-interface", [])) | {
        b["interface"] for b in data.get("rsvp-bandwidth", [])
    }
    if links - ports.keys():
        raise ConfigError("Missing RSVP Ethernet interface")


def interface_commands(profile, data):
    by_name = {}
    for name in data.get("rsvp-interface", []):
        by_name[name] = ["mpls traffic-eng tunnels"]
    for row in data.get("rsvp-bandwidth", []):
        by_name.setdefault(row["interface"], []).append(f"ip rsvp bandwidth {row['kilobits']}")
    for t in data.get("tunnel", []):
        out = by_name[t["name"]] = ["tunnel mode mpls traffic-eng"]
        if t.get("unnumbered"):
            out.append(f"ip unnumbered {t['unnumbered']}")
        if t.get("destination"):
            out.append(f"tunnel destination {t['destination']}")
        if t.get("bandwidth") is not None:
            out.append(f"tunnel mpls traffic-eng bandwidth {t['bandwidth']}")
        if t.get("autoroute-announce"):
            out.append("tunnel mpls traffic-eng autoroute announce")
        for option in t.get("path-option", []):
            kind = option["kind"]
            suffix = " segment-routing" if kind.endswith("-sr") else ""
            value = f"explicit name {option['path']}" if kind.startswith("explicit") else "dynamic"
            out.append(
                f"tunnel mpls traffic-eng path-option {option['preference']} {value}{suffix}"
            )
    return by_name
