"""Strict profile-bound Cisco Ethernet PTP and SyncE configuration."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "iosxr", "nxos"}
_ETHERNET = re.compile(r"(?:GigabitEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){1,2}")
_NX_ETHERNET = re.compile(r"Ethernet ?[0-9]+/[0-9]+(?:/[0-9]+)?", re.IGNORECASE)
_XR_ETHERNET = re.compile(r"(?:GigabitEthernet|TenGigE|HundredGigE)[0-9]+(?:/[0-9]+){3}")
_XR_PROFILE = re.compile(r"clock profile (g\.8275\.1) clock-type (T-BC|T-TSC|T-BC-P)")


def _fail():
    raise ConfigError("Invalid or unsupported Cisco PTP configuration")


def _put(row, key, value):
    if key in row:
        _fail()
    row[key] = value


def _interface_name(profile, value):
    if not isinstance(value, str):
        _fail()
    if profile == "iosxr":
        valid = _XR_ETHERNET.fullmatch(value)
    elif profile == "nxos":
        valid = _NX_ETHERNET.fullmatch(value)
    else:
        valid = _ETHERNET.fullmatch(value)
    if not valid:
        _fail()
    return "Ethernet" + value[8:].lstrip() if profile == "nxos" else value


def _interface(config, name, key="ptp-interface"):
    rows = config.setdefault(key, [])
    for row in rows:
        if row["interface-name"] == name:
            return row
    row = {"interface-name": name}
    rows.append(row)
    return row


def _ipv4(value):
    try:
        address = ipaddress.ip_address(value)
    except (ValueError, TypeError):
        _fail()
    if (
        address.version != 4
        or str(address) != value
        or address.is_unspecified
        or address.is_multicast
    ):
        _fail()
    return value


def _uint(value, low, high):
    if type(value) is not int or not low <= value <= high:
        _fail()


def validate(data):
    if not isinstance(data, dict) or "profile" not in data or data["profile"] not in PROFILES:
        _fail()
    profile = data["profile"]
    common = {"profile", "ptp-interface"}
    allowed = {
        "ios": common | {"mode", "delay-mechanism", "domain"},
        "iosxe": common | {"mode", "delay-mechanism", "domain"},
        "nxos": common | {"enabled", "device-type", "source", "domain"},
        "iosxr": common
        | {
            "clock-profile",
            "clock-type",
            "domain",
            "physical-layer-frequency",
            "time-of-day-priority",
            "prefer-interface-ptp-receiver",
            "explicit-commit",
            "ptp-frequency-interface",
        },
    }[profile]
    if set(data) - allowed:
        _fail()
    if profile in {"ios", "iosxe"}:
        modes = {"boundary", "e2etransparent"}
        delays = {"pdelay-req"}
        if profile == "iosxe":
            modes.add("p2ptransparent")
            delays.add("delay-req")
        if data.get("mode") not in modes:
            _fail()
        if data.get("mode") == "boundary":
            if data.get("delay-mechanism") not in delays:
                _fail()
        elif "delay-mechanism" in data:
            _fail()
        if "domain" in data:
            _uint(data["domain"], 4 if profile == "iosxe" else 0, 127)
    elif profile == "nxos":
        if data.get("enabled") is not True or data.get("device-type") != "boundary-clock":
            _fail()
        _ipv4(data.get("source"))
        _uint(data.get("domain"), 0, 127)
    else:
        has_clock_profile = bool({"clock-profile", "clock-type", "domain"} & set(data))
        if has_clock_profile:
            if (
                data.get("clock-profile") != "g.8275.1"
                or data.get("clock-type") != "T-BC"
                or "domain" not in data
            ):
                _fail()
            _uint(data["domain"], 24, 43)
        for key in ("physical-layer-frequency", "prefer-interface-ptp-receiver", "explicit-commit"):
            if key in data and data[key] is not True:
                _fail()
        if "time-of-day-priority" in data:
            _uint(data["time-of-day-priority"], 1, 254)

    rows = data.get("ptp-interface", [])
    if not isinstance(rows, list):
        _fail()
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or "interface-name" not in row:
            _fail()
        name = _interface_name(profile, row["interface-name"])
        if name != row["interface-name"] or name in seen:
            _fail()
        seen.add(name)
        if profile in {"ios", "iosxe"}:
            if (
                set(row) != {"interface-name", "enabled"}
                or type(row["enabled"]) is not bool
                or (profile == "ios" and not row["enabled"])
            ):
                _fail()
        elif profile == "nxos":
            if set(row) - {
                "interface-name",
                "enabled",
                "transport",
                "transmission",
                "role",
                "master",
                "slave",
                "peer",
            }:
                _fail()
            if (
                row.get("enabled") is not True
                or row.get("transport") != "ipv4"
                or row.get("transmission") != "unicast"
            ):
                _fail()
            if row.get("role") not in {"master", "slave", "dynamic"}:
                _fail()
            targets = [key for key in ("master", "slave", "peer") if key in row]
            if len(targets) != 1:
                _fail()
            _ipv4(row[targets[0]])
            target = (
                "slave"
                if row["role"] == "master"
                else "master"
                if row["role"] == "slave"
                else "peer"
            )
            if targets != [target] or row[target] == data["source"]:
                _fail()
        else:
            _fail()
    if profile == "iosxr":
        sync_rows = data.get("ptp-frequency-interface", [])
        if not isinstance(sync_rows, list):
            _fail()
        sync_seen = set()
        for row in sync_rows:
            if not isinstance(row, dict) or set(row) != {
                "interface-name",
                "selection-input",
                "time-of-day-priority",
            }:
                _fail()
            name = _interface_name(profile, row["interface-name"])
            if name in sync_seen or row["selection-input"] is not True:
                _fail()
            sync_seen.add(name)
            _uint(row["time-of-day-priority"], 1, 254)
        if sync_rows and "physical-layer-frequency" not in data:
            _fail()
        if not (has_clock_profile or sync_rows) and (
            "time-of-day-priority" in data or "physical-layer-frequency" in data
        ):
            _fail()
        if not has_clock_profile and not (sync_rows or "prefer-interface-ptp-receiver" in data):
            _fail()
    elif "ptp-frequency-interface" in data:
        _fail()
    if not (set(data) - {"profile"}):
        _fail()


class Projection:
    """Collect bounded Cisco PTP subsets without flattening platform scope."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.config = {"profile": profile}
        self._xr_ptp_header = False
        self._xr_sync_header = False
        self._xr_sync_interface_headers = set()

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        profile = self.profile
        if profile in {"ios", "iosxe"}:
            if not parents:
                match = re.fullmatch(
                    r"ptp mode (boundary (?:pdelay-req|delay-req)|e2etransparent|p2ptransparent)",
                    line,
                )
                if match:
                    mode = match[1].split()[0]
                    _put(self.config, "mode", mode)
                    if mode == "boundary":
                        self.config["delay-mechanism"] = match[1].split()[1]
                    return True
                if line.startswith("ptp mode "):
                    _fail()
                if match := re.fullmatch(r"ptp domain (0|[1-9][0-9]{0,2})", line):
                    _put(self.config, "domain", int(match[1]))
                    return True
                if line.startswith("ptp domain "):
                    _fail()
            if len(parents) == 1 and (match := re.fullmatch(r"interface (.+)", parents[0])):
                if line in {"ptp enable", "no ptp enable"}:
                    name = _interface_name(profile, match[1])
                    row = _interface(self.config, name)
                    _put(row, "enabled", line == "ptp enable")
                    return True
                if line.startswith("ptp "):
                    _fail()
            return False

        if profile == "nxos":
            # Other interface settings belong to the ordinary Ethernet model.
            if not (line == "feature ptp" or line == "ptp" or line.startswith("ptp ")):
                return False
            if not parents:
                if line == "feature ptp":
                    _put(self.config, "enabled", True)
                    return True
                if match := re.fullmatch(r"ptp device-type (boundary-clock)", line):
                    _put(self.config, "device-type", match[1])
                    return True
                if match := re.fullmatch(r"ptp source (\S+)", line):
                    _put(self.config, "source", _ipv4(match[1]))
                    return True
                if match := re.fullmatch(r"ptp domain (0|[1-9][0-9]{0,2})", line):
                    _put(self.config, "domain", int(match[1]))
                    return True
                if line.startswith("ptp "):
                    _fail()
            if len(parents) == 1 and (match := re.fullmatch(r"interface (.+)", parents[0])):
                name = _interface_name(profile, match[1])
                row = _interface(self.config, name)
                if line == "ptp":
                    _put(row, "enabled", True)
                elif line == "ptp transport ipv4":
                    _put(row, "transport", "ipv4")
                elif line == "ptp transmission unicast":
                    _put(row, "transmission", "unicast")
                elif match := re.fullmatch(r"ptp role (master|slave|dynamic)", line):
                    _put(row, "role", match[1])
                elif match := re.fullmatch(r"ptp (peer|master|slave) (\S+)", line):
                    _put(row, match[1], _ipv4(match[2]))
                elif line.startswith("ptp"):
                    _fail()
                else:
                    return False
                return True
            return False

        if self.config.get("explicit-commit"):
            _fail()
        if not parents:
            if line == "ptp":
                if self._xr_ptp_header:
                    _fail()
                self._xr_ptp_header = True
                return True
            if line == "frequency synchronization":
                if self._xr_sync_header:
                    _fail()
                self._xr_sync_header = True
                return True
            if line == "commit" and (self._xr_ptp_header or self._xr_sync_header):
                _put(self.config, "explicit-commit", True)
                return True
            return False
        if parents == ("ptp",):
            if match := _XR_PROFILE.fullmatch(line):
                _put(self.config, "clock-profile", match[1])
                _put(self.config, "clock-type", match[2])
            elif match := re.fullmatch(r"domain (0|[1-9][0-9]{0,2})", line):
                _put(self.config, "domain", int(match[1]))
            elif line == "physical-layer-frequency":
                _put(self.config, "physical-layer-frequency", True)
            elif match := re.fullmatch(r"time-of-day priority (0|[1-9][0-9]{0,2})", line):
                _put(self.config, "time-of-day-priority", int(match[1]))
            else:
                _fail()
            return True
        if parents == ("frequency synchronization",):
            if line == "synchronous-ethernet prefer-interface ptp-receiver":
                _put(self.config, "prefer-interface-ptp-receiver", True)
                return True
            _fail()
        if (
            len(parents) == 1
            and parents[0].startswith("interface ")
            and line == "frequency synchronization"
        ):
            name = _interface_name("iosxr", parents[0][10:])
            if name in self._xr_sync_interface_headers:
                _fail()
            self._xr_sync_interface_headers.add(name)
            return True
        if (
            len(parents) == 2
            and parents[0].startswith("interface ")
            and parents[1] == "frequency synchronization"
        ):
            name = _interface_name("iosxr", parents[0][10:])
            if line == "selection input":
                row = _interface(self.config, name, "ptp-frequency-interface")
                _put(row, "selection-input", True)
            elif match := re.fullmatch(r"time-of-day-priority (0|[1-9][0-9]{0,2})", line):
                row = _interface(self.config, name, "ptp-frequency-interface")
                _put(row, "time-of-day-priority", int(match[1]))
            else:
                _fail()
            return True
        if parents and parents[0] == "ptp":
            _fail()
        if parents and parents[-1] == "frequency synchronization":
            _fail()
        return False

    def data(self):
        if set(self.config) == {"profile"}:
            if self._xr_ptp_header or self._xr_sync_header or self._xr_sync_interface_headers:
                _fail()
            return None
        if self.profile == "iosxr":
            sync_names = {
                row["interface-name"] for row in self.config.get("ptp-frequency-interface", [])
            }
            if sync_names != self._xr_sync_interface_headers:
                _fail()
            if self._xr_sync_header != bool(
                sync_names or self.config.get("prefer-interface-ptp-receiver")
            ):
                _fail()
            if self._xr_ptp_header != (
                "clock-profile" in self.config or "physical-layer-frequency" in self.config
            ):
                _fail()
        validate(self.config)
        return self.config


def render_definitions(profile, data):
    if profile not in PROFILES or not isinstance(data, dict) or data.get("profile") != profile:
        _fail()
    validate(data)
    lines = []
    if profile in {"ios", "iosxe"}:
        suffix = " " + data["delay-mechanism"] if data["mode"] == "boundary" else ""
        lines.append("ptp mode " + data["mode"] + suffix)
        if "domain" in data:
            lines.append(f"ptp domain {data['domain']}")
    elif profile == "nxos":
        lines.extend(
            (
                "feature ptp",
                f"ptp device-type {data['device-type']}",
                f"ptp source {data['source']}",
                f"ptp domain {data['domain']}",
            )
        )
    else:
        if "ptp-frequency-interface" in data or "prefer-interface-ptp-receiver" in data:
            lines.append("frequency synchronization")
            if data.get("prefer-interface-ptp-receiver"):
                lines.append(" synchronous-ethernet prefer-interface ptp-receiver")
        if "clock-profile" in data or "physical-layer-frequency" in data:
            lines.append("ptp")
        if "clock-profile" in data:
            lines.append(f" clock profile {data['clock-profile']} clock-type {data['clock-type']}")
            lines.append(f" domain {data['domain']}")
        if data.get("physical-layer-frequency"):
            lines.append(" physical-layer-frequency")
        if "time-of-day-priority" in data:
            lines.append(f" time-of-day priority {data['time-of-day-priority']}")
    return "\n".join(lines) + "\n"


def interface_commands(profile, data):
    ports = {}
    for row in data.get("ptp-interface", []):
        name = row["interface-name"]
        if profile == "nxos":
            target = {"master": "slave", "slave": "master", "dynamic": "peer"}[row["role"]]
            ports[name] = [
                "ptp",
                "ptp transport ipv4",
                "ptp transmission unicast",
                f"ptp role {row['role']}",
                f"ptp {target} {row[target]}",
            ]
        else:
            ports[name] = ["ptp enable" if row["enabled"] else "no ptp enable"]
    for row in data.get("ptp-frequency-interface", []):
        ports[row["interface-name"]] = [
            "frequency synchronization",
            " selection input",
            f" time-of-day-priority {row['time-of-day-priority']}",
        ]
    return ports


def render(profile, data):
    lines = render_definitions(profile, data).splitlines()
    for name, commands in interface_commands(profile, data).items():
        lines.append("interface " + name)
        lines.extend(" " + cmd for cmd in commands)
    if data.get("explicit-commit"):
        lines.append("commit")
    return "\n".join(lines) + "\n"
