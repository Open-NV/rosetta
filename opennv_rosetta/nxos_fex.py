"""Bounded NX-OS Fabric Extender parent and fabric-uplink projection."""

from __future__ import annotations

import re

from .model import ConfigError
from .ospfv3 import interface_name

PROFILES = {"nxos"}
_HEADER = re.compile(
    r"interface (Ethernet ?[1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4}){1,2}|port-channel ?[1-9][0-9]{0,4})",
    re.I | re.ASCII,
)
_FEX = re.compile(r"fex (10[1-9]|1[1-9][0-9])")


def _require(ok, message="Invalid or unsupported NX-OS FEX configuration"):
    if not ok:
        raise ConfigError(message)


def _id(value):
    _require(
        isinstance(value, int) and not isinstance(value, bool) and 101 <= value <= 199,
        "NX-OS FEX ID must be 101 through 199",
    )
    return value


def _uplink(kind, name):
    _require(
        isinstance(kind, str) and kind in {"ethernet", "port-channel"},
        "Unsupported FEX fabric uplink kind",
    )
    pattern = (
        r"Ethernet[1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4}){1,2}"
        if kind == "ethernet"
        else r"port-channel[1-9][0-9]{0,4}"
    )
    _require(
        isinstance(name, str) and re.fullmatch(pattern, name, re.I | re.ASCII),
        "Invalid NX-OS FEX fabric uplink",
    )
    return interface_name("nxos", name)


class Projection:
    def __init__(self, platform: str):
        _require(platform in PROFILES, "NX-OS FEX supports only the NX-OS profile")
        self.platform = platform
        self.installed = False
        self.enabled = False
        self.legacy_feature = False
        self.fexes: dict[int, dict] = {}
        self.interfaces: dict[str, dict] = {}

    def consume(self, statement) -> bool:
        line, parents = statement.command, statement.parents
        if not parents:
            if line == "feature fex":
                _require(
                    not (self.legacy_feature or self.installed or self.enabled),
                    "Conflicting NX-OS FEX activation commands",
                )
                self.legacy_feature = True
                return True
            if line.startswith(("feature ", "no feature ")):
                if line.startswith(("feature fex ", "no feature fex")):
                    raise ConfigError("Malformed or unsupported NX-OS FEX activation command")
                return False
            if line in {"install feature-set fex", "feature-set fex"}:
                _require(not self.legacy_feature, "Conflicting NX-OS FEX activation commands")
                key = "installed" if line.startswith("install") else "enabled"
                _require(not getattr(self, key), f"Duplicate NX-OS FEX {key} command")
                setattr(self, key, True)
                return True
            if line.startswith(
                ("install feature-set", "feature-set", "no feature-set", "no install feature-set")
            ):
                raise ConfigError("Malformed or unsupported NX-OS FEX feature-set command")
            if match := _FEX.fullmatch(line):
                fid = _id(int(match[1]))
                _require(fid not in self.fexes, "Duplicate NX-OS FEX definition")
                self.fexes[fid] = {"id": fid}
                return True
            if line.startswith(("fex ", "no fex ")):
                raise ConfigError("Malformed or unsupported NX-OS FEX definition")
            return False

        if len(parents) == 1 and (match := _FEX.fullmatch(parents[0])):
            fid = _id(int(match[1]))
            _require(fid in self.fexes, "FEX settings require a preceding FEX definition")
            max_links = re.fullmatch(r"pinning max-links ([1-8])", line)
            if max_links:
                _require("max-links" not in self.fexes[fid], "Duplicate NX-OS FEX max-links")
                self.fexes[fid]["max-links"] = int(max_links[1])
                return True
            if line.startswith(("pinning", "no pinning", "default pinning")):
                raise ConfigError("Malformed or unsupported NX-OS FEX pinning setting")
            raise ConfigError("Unsupported command in NX-OS FEX mode")

        if len(parents) == 1 and (header := _HEADER.fullmatch(parents[0])):
            name = _uplink(
                "port-channel" if header[1].lower().startswith("port-channel") else "ethernet",
                interface_name("nxos", header[1]),
            )
            assoc = re.fullmatch(r"fex associate (10[1-9]|1[1-9][0-9])", line)
            fabric = line == "switchport mode fex-fabric"
            if assoc or fabric:
                kind = (
                    "port-channel" if header[1].lower().startswith("port-channel") else "ethernet"
                )
                row = self.interfaces.setdefault(name, {"name": name, "kind": kind})
                if assoc:
                    _require("fex-id" not in row, "Duplicate NX-OS FEX association")
                    row["fex-id"] = _id(int(assoc[1]))
                else:
                    _require(not row.get("fabric"), "Duplicate NX-OS FEX fabric mode")
                    row["fabric"] = True
                return True
            if line.startswith(("fex associate", "no fex associate", "switchport mode fex")):
                raise ConfigError("Malformed or unsupported NX-OS FEX uplink command")
            return False
        if any(p.startswith("fex ") for p in parents):
            raise ConfigError("Unsupported nested NX-OS FEX command")
        return False

    def data(self):
        if not (
            self.installed or self.enabled or self.legacy_feature or self.fexes or self.interfaces
        ):
            return None
        _require(
            self.legacy_feature or (self.installed and self.enabled),
            "NX-OS FEX requires either feature fex or the installed and enabled feature set",
        )
        _require(bool(self.fexes), "NX-OS FEX requires a FEX definition")
        for row in self.interfaces.values():
            _require(
                row.get("fabric") is True and "fex-id" in row,
                "FEX uplink requires fabric mode and an association",
            )
            _require(
                row["fex-id"] in self.fexes,
                "FEX uplink association requires a matching FEX definition",
            )
        uplinks = [
            {"name": row["name"], "kind": row["kind"], "fex-id": row["fex-id"]}
            for row in self.interfaces.values()
        ]
        result = {
            "profile": "nxos",
            "feature-set": not self.legacy_feature,
            "fex": [dict(self.fexes[k]) for k in sorted(self.fexes)],
            "uplink": sorted(uplinks, key=lambda row: row["name"]),
        }
        validate(result)
        return result


def validate(data):
    _require(
        isinstance(data, dict)
        and set(data) == {"profile", "feature-set", "fex", "uplink"}
        and data["profile"] == "nxos"
        and type(data["feature-set"]) is bool,
        "NX-OS FEX settings require the NX-OS profile and a valid activation mode",
    )
    _require(isinstance(data["fex"], list) and data["fex"], "NX-OS FEX requires definitions")
    ids = set()
    for row in data["fex"]:
        _require(
            isinstance(row, dict) and set(row) <= {"id", "max-links"} and "id" in row,
            "Invalid NX-OS FEX definition",
        )
        fid = _id(row["id"])
        _require(fid not in ids, "Duplicate NX-OS FEX definition")
        ids.add(fid)
        if "max-links" in row:
            _require(
                type(row["max-links"]) is int and 1 <= row["max-links"] <= 8,
                "NX-OS FEX max-links must be 1 through 8",
            )
    _require(isinstance(data["uplink"], list), "Invalid NX-OS FEX uplinks")
    names = set()
    for row in data["uplink"]:
        _require(
            isinstance(row, dict)
            and set(row) == {"name", "kind", "fex-id"}
            and isinstance(row["kind"], str)
            and row["kind"] in {"ethernet", "port-channel"},
            "Invalid NX-OS FEX uplink",
        )
        name = _uplink(row["kind"], row["name"])
        _require(
            name.casefold() not in names and name == row["name"],
            "Duplicate or inconsistent NX-OS FEX uplink",
        )
        names.add(name.casefold())
        _require(
            _id(row["fex-id"]) in ids, "FEX uplink association requires a matching FEX definition"
        )


def validate_device(data, device):
    validate(data)
    interfaces = {r["name"]: r["config"] for r in device.get("interfaces", {}).get("interface", [])}
    for binding in data["uplink"]:
        port = interfaces.get(binding["name"])
        if (
            port is None
            or port.get("routed") is True
            or port.keys()
            & {
                "mode",
                "access-vlan",
                "native-vlan",
                "allowed-vlan",
                "address",
                "vrf",
                "port-security",
                "channel-group",
                "ospfv2",
                "ospfv3",
            }
        ):
            raise ConfigError("FEX fabric mode requires an unambiguous Layer 2 uplink")


def render_definitions(profile, data):
    validate(data)
    _require(profile == "nxos", "NX-OS FEX cannot change profiles")
    lines = (
        ["install feature-set fex", "feature-set fex"] if data["feature-set"] else ["feature fex"]
    )
    for row in sorted(data["fex"], key=lambda item: item["id"]):
        lines.append(f"fex {row['id']}")
        if "max-links" in row:
            lines.append(f" pinning max-links {row['max-links']}")
    return "\n".join(lines) + "\n"


def interface_commands(profile, data):
    validate(data)
    _require(profile == "nxos", "NX-OS FEX cannot change profiles")
    return {
        row["name"]: ["switchport mode fex-fabric", f"fex associate {row['fex-id']}"]
        for row in sorted(data["uplink"], key=lambda item: item["name"])
    }


def render(profile, data):
    lines = render_definitions(profile, data).splitlines()
    for name, commands in interface_commands(profile, data).items():
        lines.append("interface " + name)
        lines.extend(" " + command for command in commands)
    return "\n".join(lines) + "\n"


def review(data):
    """Keep CLI readback distinct from a physically coherent pinning plan."""
    issues = {"nxos-fex-parent-hardware-and-association-review-required"}
    ports = {row["id"]: [] for row in data["fex"]}
    for binding in data["uplink"]:
        ports[binding["fex-id"]].append(binding["kind"])
    for row in data["fex"]:
        links = ports[row["id"]]
        if not links:
            issues.add("nxos-fex-no-fabric-attachment")
        if "port-channel" in links:
            if "max-links" in row:
                issues.add("nxos-fex-static-pinning-on-port-channel-review-required")
            if len(links) > 1:
                issues.add("nxos-fex-multiple-fabric-paths-review-required")
        elif links and len(links) != row.get("max-links", 1):
            issues.add("nxos-fex-static-link-count-mismatch")
    return issues
