"""Typed IOS XR SR-MPLS, SRv6 locator, and SR-TE configuration subset."""

from __future__ import annotations

import ipaddress
import re

from . import xr_sid
from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,39}")
_ISIS = re.compile(r"router isis ([A-Za-z0-9_.-]{1,32})")
_LOCATOR = re.compile(r"locator ([A-Za-z][A-Za-z0-9_.-]{0,39})")
_POLICY = re.compile(r"policy ([A-Za-z][A-Za-z0-9_.-]{0,39})")
_SEGMENT_LIST = re.compile(r"segment-list ([A-Za-z][A-Za-z0-9_.-]{0,39})")


def _fail(message="Invalid or unsupported IOS XR segment-routing configuration"):
    raise ConfigError(message)


def _address(value, version=None):
    if not isinstance(value, str) or "%" in value:
        _fail("Invalid IOS XR segment-routing address")
    try:
        address = ipaddress.ip_address(value)
    except (ValueError, TypeError) as exc:
        raise ConfigError("Invalid IOS XR segment-routing address") from exc
    if address.is_unspecified or address.is_multicast or address.is_loopback:
        _fail("Invalid IOS XR segment-routing address")
    if version and address.version != version:
        _fail("Address family mismatch in IOS XR segment-routing configuration")
    return str(address)


def _validate(data):
    keys = {"profile", "isis", "srgb", "locator", "segment-list", "policy"}
    if (
        not isinstance(data, dict)
        or set(data) - {"sid", "srlb"} != keys
        or data["profile"] != "iosxr"
    ):
        _fail()
    if any(not isinstance(data[key], list) for key in keys - {"profile"}):
        _fail("Invalid IOS XR segment routing list")
    if "srlb" in data:
        local = data["srlb"]
        if (
            not isinstance(local, dict)
            or set(local) != {"first", "last"}
            or type(local["first"]) is not int
            or type(local["last"]) is not int
            or not 15000 <= local["first"] <= local["last"] <= 1048574
            or local["last"] - local["first"] + 1 > 262143
        ):
            _fail("Invalid IOS XR local block")
    afs = set()
    for row in data["isis"]:
        if (
            not isinstance(row, dict)
            or set(row) - {"sr-prefer"} != {"instance", "family", "sr-mpls"}
            or ("sr-prefer" in row and row["sr-prefer"] is not True)
            or not isinstance(row["instance"], str)
            or not _ISIS.fullmatch("router isis " + row["instance"])
            or not isinstance(row["family"], str)
            or row["family"] not in {"ipv4", "ipv6"}
            or row["sr-mpls"] is not True
        ):
            _fail("Invalid IS-IS SR-MPLS address-family data")
        key = (row["instance"], row["family"])
        if key in afs:
            _fail("Duplicate IS-IS SR-MPLS address family")
        afs.add(key)
    if "sid" in data:
        xr_sid.validate(xr_sid.shared_data(data))
    if len(data["srgb"]) > 1:
        _fail("Multiple SRGBs are outside this typed profile")
    for row in data["srgb"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"first", "last"}
            or type(row["first"]) is not int
            or type(row["last"]) is not int
            or not 16000 <= row["first"] < row["last"] <= 1048575
        ):
            _fail("Invalid IOS XR SRGB range")
        if "srlb" in data and local["first"] <= row["last"] and local["last"] >= row["first"]:
            _fail("IOS XR local and global label blocks must be disjoint")
    locators = set()
    for row in data["locator"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "prefix"}
            or not isinstance(row["name"], str)
            or not _NAME.fullmatch(row["name"])
        ):
            _fail("Invalid IOS XR SRv6 locator")
        if row["name"] in locators:
            _fail("Duplicate IOS XR SRv6 locator")
        locators.add(row["name"])
        try:
            prefix = ipaddress.ip_network(row["prefix"], strict=True)
        except (ValueError, TypeError) as exc:
            raise ConfigError("Invalid IOS XR SRv6 locator prefix") from exc
        if prefix.version != 6 or prefix.prefixlen > 64 or str(prefix) != row["prefix"]:
            _fail("SRv6 locator must be canonical IPv6 /0 through /64")
    lists = {}
    for row in data["segment-list"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "segment"}
            or not isinstance(row["name"], str)
            or not _NAME.fullmatch(row["name"])
        ):
            _fail("Invalid IOS XR explicit segment list")
        if row["name"] in lists:
            _fail("Duplicate IOS XR explicit segment list")
        lists[row["name"]] = row
        segments = row["segment"]
        if not isinstance(segments, list) or not segments:
            _fail("Explicit segment list must contain an MPLS label")
        indexes = set()
        for segment in segments:
            if not isinstance(segment, dict) or set(segment) != {"index", "label"}:
                _fail("Invalid IOS XR MPLS segment-list entry")
            index, label = segment["index"], segment["label"]
            if type(index) is not int or not 1 <= index <= 65535 or index in indexes:
                _fail("Invalid or duplicate IOS XR segment index")
            if type(label) is not int or not 16 <= label <= 1048575:
                _fail("Invalid IOS XR MPLS label")
            indexes.add(index)
    policies = set()
    identities = set()
    binding_sids = set()
    for row in data["policy"]:
        allowed = (
            {"name", "color", "endpoint", "path-kind", "preference", "segment-list"},
            {"name", "color", "endpoint", "path-kind", "preference"},
            {"name", "color", "endpoint", "path-kind", "preference", "pcep"},
            {"name", "color", "endpoint", "path-kind", "preference", "segment-list", "pcep"},
            {"name", "color", "endpoint", "path-kind", "preference", "binding-sid"},
            {"name", "color", "endpoint", "path-kind", "preference", "segment-list", "binding-sid"},
            {"name", "color", "endpoint", "path-kind", "preference", "pcep", "binding-sid"},
            {
                "name",
                "color",
                "endpoint",
                "path-kind",
                "preference",
                "segment-list",
                "pcep",
                "binding-sid",
            },
        )
        if not isinstance(row, dict) or set(row) not in allowed:
            _fail("Invalid IOS XR SR policy")
        if (
            not isinstance(row["name"], str)
            or not _NAME.fullmatch(row["name"])
            or row["name"] in policies
        ):
            _fail("Invalid or duplicate IOS XR SR policy")
        policies.add(row["name"])
        if type(row["color"]) is not int or not 0 <= row["color"] <= 4294967295:
            _fail("Invalid IOS XR SR policy color")
        _address(row["endpoint"])
        identity = (row["color"], row["endpoint"])
        if identity in identities:
            _fail("Duplicate IOS XR SR policy color and endpoint")
        identities.add(identity)
        if "binding-sid" in row:
            binding_sid = row["binding-sid"]
            if type(binding_sid) is not int or not 16 <= binding_sid <= 1048575:
                _fail("Invalid IOS XR MPLS binding SID")
            if binding_sid in binding_sids:
                _fail("Duplicate IOS XR MPLS binding SID")
            binding_sids.add(binding_sid)
        if (
            not isinstance(row["path-kind"], str)
            or row["path-kind"] not in {"explicit", "dynamic"}
            or type(row["preference"]) is not int
            or not 1 <= row["preference"] <= 65535
        ):
            _fail("Invalid IOS XR SR policy candidate path")
        if row["path-kind"] == "explicit":
            if not isinstance(row.get("segment-list"), str) or row["segment-list"] not in lists:
                _fail("Explicit SR policy references an undefined segment list")
        elif "segment-list" in row:
            _fail("Dynamic SR policy cannot reference an explicit segment list")
        if ("pcep" in row and type(row["pcep"]) is not bool) or (
            row.get("pcep") and row["path-kind"] != "dynamic"
        ):
            _fail("PCEP is only modeled beneath a dynamic candidate path")


class Projection:
    """Consume only the documented IOS XR SR command subset described above."""

    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported segment-routing profile")
        self.config = {
            "profile": profile,
            "isis": [],
            "srgb": [],
            "locator": [],
            "segment-list": [],
            "policy": [],
        }
        self._sid = xr_sid.Projection(profile)
        self._mapping_root = False
        self._mapping_families = set()
        self._segment_list = None
        self._policy = None
        self._preference_seen = set()

    def _policy_for(self, parent):
        match = _POLICY.fullmatch(parent)
        if not match:
            return None
        return next((row for row in self.config["policy"] if row["name"] == match[1]), None)

    def consume(self, s: Statement) -> bool:
        command, parents = s.command, s.parents
        if parents and parents[0].startswith("router isis "):
            return self._sid.consume(s)
        if parents == ("segment-routing",) and command == "mapping-server":
            if self._mapping_root:
                _fail("Duplicate mapping-server scope")
            self._mapping_root = True
            return True
        if parents[:2] == ("segment-routing", "mapping-server"):
            if parents == ("segment-routing", "mapping-server") and command == "prefix-sid-map":
                if getattr(self, "_map_header", False):
                    _fail("Duplicate prefix-SID map")
                self._map_header = True
                return True
            if parents == ("segment-routing", "mapping-server", "prefix-sid-map") and command in {
                "address-family ipv4",
                "address-family ipv6",
            }:
                family = command.split()[-1]
                if family in self._mapping_families:
                    _fail("Duplicate mapping-server address family")
                self._mapping_families.add(family)
                return True
            return self._sid.consume(s)
        if not parents and (
            match := re.fullmatch(r"segment-routing local-block ([0-9]{1,7}) ([0-9]{1,7})", command)
        ):
            if "srlb" in self.config:
                _fail("Duplicate IOS XR local block")
            self.config["srlb"] = {"first": int(match[1]), "last": int(match[2])}
            return True
        if not parents and (
            match := re.fullmatch(
                r"segment-routing global-block ([0-9]{1,7}) ([0-9]{1,7})", command
            )
        ):
            if self.config["srgb"]:
                _fail("Duplicate IOS XR global SRGB")
            self.config["srgb"].append({"first": int(match[1]), "last": int(match[2])})
            return True
        if not parents and command == "segment-routing srv6":
            return True
        if parents == ("segment-routing srv6",) and command == "locators":
            return True
        if len(parents) == 2 and parents == ("segment-routing srv6", "locators"):
            match = _LOCATOR.fullmatch(command)
            if not match:
                _fail("Unsupported SRv6 locator header")
            self._locator_name = match[1]
            return True
        if (
            len(parents) == 3
            and parents[:2] == ("segment-routing srv6", "locators")
            and _LOCATOR.fullmatch(parents[2])
        ):
            match = re.fullmatch(r"prefix (\S+)", command)
            if not match:
                _fail("Unsupported SRv6 locator command")
            try:
                prefix = str(ipaddress.ip_network(match[1], strict=True))
            except ValueError as exc:
                raise ConfigError("Invalid SRv6 locator prefix") from exc
            self.config["locator"].append(
                {"name": _LOCATOR.fullmatch(parents[2])[1], "prefix": prefix}
            )
            return True
        if not parents and command == "segment-routing":
            return True
        if parents == ("segment-routing",) and command == "traffic-eng":
            return True
        if parents == ("segment-routing", "traffic-eng") and (
            match := _SEGMENT_LIST.fullmatch(command)
        ):
            row = {"name": match[1], "segment": []}
            if any(x["name"] == row["name"] for x in self.config["segment-list"]):
                _fail("Duplicate IOS XR segment list")
            self.config["segment-list"].append(row)
            self._segment_list = row
            return True
        if (
            len(parents) == 3
            and parents[:2] == ("segment-routing", "traffic-eng")
            and _SEGMENT_LIST.fullmatch(parents[2])
        ):
            match = re.fullmatch(r"index ([1-9][0-9]{0,4}) mpls label ([0-9]+)", command)
            if not match:
                _fail("Only indexed MPLS labels in named segment lists are modeled")
            row = next(
                x
                for x in self.config["segment-list"]
                if x["name"] == _SEGMENT_LIST.fullmatch(parents[2])[1]
            )
            row["segment"].append({"index": int(match[1]), "label": int(match[2])})
            return True
        if parents == ("segment-routing", "traffic-eng") and (match := _POLICY.fullmatch(command)):
            if any(x["name"] == match[1] for x in self.config["policy"]):
                _fail("Duplicate IOS XR SR policy")
            self._policy = {
                "name": match[1],
                "color": None,
                "endpoint": None,
                "path-kind": None,
                "preference": 100,
                "segment-list": None,
            }
            self.config["policy"].append(self._policy)
            return True
        if (
            len(parents) == 3
            and parents[:2] == ("segment-routing", "traffic-eng")
            and self._policy_for(parents[2])
        ):
            row = self._policy_for(parents[2])
            match = re.fullmatch(r"color ([0-9]+) end-point (ipv4|ipv6) (\S+)", command)
            if match:
                if row["color"] is not None:
                    _fail("Duplicate SR policy identity")
                version = int(match[2][-1])
                endpoint = _address(match[3], version)
                row["color"], row["endpoint"] = int(match[1]), endpoint
                return True
            if match := re.fullmatch(r"binding-sid mpls ([0-9]+)", command):
                if "binding-sid" in row:
                    _fail("Duplicate IOS XR MPLS binding SID")
                row["binding-sid"] = int(match[1])
                return True
            if command == "candidate-paths":
                return True
            _fail("Unsupported SR policy command")
        if (
            len(parents) == 4
            and parents[:2] == ("segment-routing", "traffic-eng")
            and self._policy_for(parents[2])
            and parents[3] == "candidate-paths"
        ):
            row = self._policy_for(parents[2])
            match = re.fullmatch(r"preference ([1-9][0-9]{0,4})", command)
            if not match or row["name"] in self._preference_seen:
                _fail("Invalid or duplicate candidate-path preference")
            row["preference"] = int(match[1])
            self._preference_seen.add(row["name"])
            return True
        if (
            len(parents) == 5
            and parents[:2] == ("segment-routing", "traffic-eng")
            and self._policy_for(parents[2])
            and re.fullmatch(r"preference [1-9][0-9]{0,4}", parents[4])
        ):
            row = self._policy_for(parents[2])
            if command == "dynamic":
                if row["path-kind"] is not None:
                    _fail("Duplicate candidate path")
                row["path-kind"] = "dynamic"
                return True
            if match := re.fullmatch(
                r"explicit segment-list ([A-Za-z][A-Za-z0-9_.-]{0,39})", command
            ):
                if row["path-kind"] is not None:
                    _fail("Duplicate candidate path")
                row["path-kind"], row["segment-list"] = "explicit", match[1]
                return True
            _fail("Unsupported SR-TE candidate path")
        if (
            len(parents) == 6
            and parents[:2] == ("segment-routing", "traffic-eng")
            and self._policy_for(parents[2])
            and parents[5] == "dynamic"
            and command == "pcep"
        ):
            row = self._policy_for(parents[2])
            if row.get("pcep"):
                _fail("Duplicate PCEP candidate-path option")
            row["pcep"] = True
            return True
        if parents and parents[0] in {"segment-routing", "segment-routing srv6"}:
            _fail("Unsupported IOS XR segment-routing command")
        if not parents and command.startswith("segment-routing"):
            _fail("Unsupported IOS XR segment-routing command")
        return False

    def data(self):
        parsed = self._sid.data()
        rows = (parsed or {}).get("mapping-server", [])
        if self._mapping_root and (
            not rows or {r["family"] for r in rows} != self._mapping_families
        ):
            _fail("Incomplete mapping-server declaration")
        if parsed:
            self.config["isis"] = [
                {
                    "instance": r["instance"],
                    "family": r["family"],
                    "sr-mpls": True,
                    **({"sr-prefer": True} if r["sr-prefer"] else {}),
                }
                for r in parsed["enablement"]
            ]
            if any(parsed[key] for key in xr_sid.SID_LISTS):
                self.config["sid"] = {key: parsed[key] for key in xr_sid.SID_LISTS}
        if not any(
            self.config.get(key)
            for key in ("isis", "srgb", "srlb", "locator", "segment-list", "policy", "sid")
        ):
            return None
        if any(
            row["color"] is None or row["endpoint"] is None or row["path-kind"] is None
            for row in self.config["policy"]
        ):
            _fail("Incomplete SR policy")
        data = {
            **self.config,
            "policy": [
                {k: v for k, v in row.items() if v is not None} for row in self.config["policy"]
            ],
        }
        _validate(data)
        return data


def validate(data):
    _validate(data)


def validate_device(data, device):
    """Check SR-MPLS activation references the typed base IS-IS process/AF."""
    processes = device.get("routing", {}).get("isis-process", [])
    if "sid" in data:
        xr_sid.validate_bindings(data, processes)
    for row in data["isis"]:
        process = next(
            (
                item
                for item in processes
                if item.get("id") == row["instance"] and item.get("profile") == "iosxr"
            ),
            None,
        )
        family = row["family"] + "-unicast"
        if process is None or family not in process.get("address-family", []):
            raise ConfigError(
                "SR-MPLS activation requires a matching typed IOS XR IS-IS process/address family"
            )


def render(profile, data, *, include_isis=True):
    if profile != "iosxr":
        _fail()
    _validate(data)
    out = []
    if include_isis:
        if data["isis"] or data.get("sid"):
            out.extend(xr_sid.render(profile, xr_sid.shared_data(data)).splitlines())
    elif data.get("sid"):
        out.extend(xr_sid.mapping_lines(data["sid"]["mapping-server"]))
    for row in data["srgb"]:
        out.append(f"segment-routing global-block {row['first']} {row['last']}")
    if local := data.get("srlb"):
        out.append(f"segment-routing local-block {local['first']} {local['last']}")
    if data["locator"]:
        out.extend(["segment-routing srv6", " locators"])
        for row in data["locator"]:
            out.extend([f"  locator {row['name']}", f"   prefix {row['prefix']}"])
    if data["segment-list"] or data["policy"]:
        out.extend(["segment-routing", " traffic-eng"])
        for row in data["segment-list"]:
            out.append(f"  segment-list {row['name']}")
            for segment in row["segment"]:
                out.append(f"   index {segment['index']} mpls label {segment['label']}")
        for row in data["policy"]:
            family = "ipv4" if ipaddress.ip_address(row["endpoint"]).version == 4 else "ipv6"
            out.extend([f"  policy {row['name']}"])
            if "binding-sid" in row:
                out.append(f"   binding-sid mpls {row['binding-sid']}")
            out.extend(
                [
                    f"   color {row['color']} end-point {family} {row['endpoint']}",
                    "   candidate-paths",
                    f"    preference {row['preference']}",
                ]
            )
            if row["path-kind"] == "dynamic":
                out.append("     dynamic")
                if row.get("pcep"):
                    out.append("      pcep")
            else:
                out.append(f"     explicit segment-list {row['segment-list']}")
    return "\n".join(out) + ("\n" if out else "")
