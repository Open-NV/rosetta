"""Cisco 8000 Bootz configuration and the documented inert server readback.

Only an existing local certificate path is represented. No path is accessed.
"""

from __future__ import annotations

import re

from .model import ConfigError, ip

PROFILES = {"iosxr"}
_SERVER = re.compile(r"bootz-server ip (\S+) port ([1-9][0-9]{0,4}) trust-anchor (\S+)")
_MGMT = r"[0-9]{1,2}/RP[0-9]/CPU[0-9]/[0-9]{1,2}"
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_ANCHOR = r"/misc/disk1/[A-Za-z0-9][A-Za-z0-9_.-]{0,120}\.(?:pem|cert|crt)"


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or unsupported IOS XR Bootz setting")


def _server_host(value):
    _require(isinstance(value, str) and 1 <= len(value) <= 253)
    if ":" in value or re.fullmatch(r"[0-9.]+", value):
        return ip(value)
    _require(all(re.fullmatch(_LABEL, part) for part in value.split(".")))
    return value


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "iosxr")
    _require(set(data) <= {"profile", "server", "context"} and len(data) > 1)
    if "server" in data:
        row = data["server"]
        _require(isinstance(row, dict) and set(row) == {"host", "port", "trust-anchor"})
        _require(_server_host(row["host"]) == row["host"])
        _require(type(row["port"]) is int and 1 <= row["port"] <= 65535)
        _require(
            isinstance(row["trust-anchor"], str) and re.fullmatch(_ANCHOR, row["trust-anchor"])
        )
    if "context" in data:
        row = data["context"]
        _require(isinstance(row, dict) and set(row) == {"interface", "vrf"})
        _require(
            isinstance(row["interface"], str) and re.fullmatch("MgmtEth" + _MGMT, row["interface"])
        )
        _require(
            isinstance(row["vrf"], str)
            and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", row["vrf"])
        )


class Projection:
    def __init__(self, platform):
        _require(platform in PROFILES)
        self.config = {"profile": platform}
        self.pending_server = False

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if self.pending_server:
            _require(
                parents == ("ztp",)
                and line.startswith("bootz-server ")
                and line.endswith(" action none")
            )
            self.pending_server = False
        elif not parents and line == "ztp":
            _require("server" not in self.config)
            self.pending_server = True
            return True
        if not parents and line == "ztp bootz":
            _require("context" not in self.config)
            self.config["context"] = {}
            return True
        if parents == ("ztp bootz",):
            ctx = self.config["context"]
            if m := re.fullmatch(r"vrf (\S+)", line):
                _require("vrf" not in ctx)
                ctx["vrf"] = m[1]
            elif m := re.fullmatch(rf"interface MgmtEth ?({_MGMT})", line):
                _require("interface" not in ctx)
                ctx["interface"] = "MgmtEth" + m[1]
            else:
                raise ConfigError("Unsupported IOS XR Bootz context")
            return True
        if not parents and line.startswith("ztp bootz-server "):
            spec = line.removeprefix("ztp ")
        elif (
            parents == ("ztp",)
            and line.startswith("bootz-server ")
            and line.endswith(" action none")
        ):
            # show running-config ztp adds an explicit inert action. No other action is accepted.
            spec = line.removesuffix(" action none")
        else:
            return False
        m = _SERVER.fullmatch(spec)
        _require(m and "server" not in self.config)
        self.config["server"] = {
            "host": _server_host(m[1]),
            "port": int(m[2]),
            "trust-anchor": m[3],
        }
        return True

    def data(self):
        _require(not self.pending_server)
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def render(platform, data):
    _require(platform in PROFILES)
    validate(data)
    output = []
    if server := data.get("server"):
        output.append(
            f"ztp bootz-server ip {server['host']} port {server['port']} trust-anchor {server['trust-anchor']}"
        )
    if ctx := data.get("context"):
        output.extend(
            [
                "ztp bootz",
                " vrf " + ctx["vrf"],
                " interface MgmtEth " + ctx["interface"].removeprefix("MgmtEth"),
                "!",
            ]
        )
    return "\n".join(output) + "\n"
