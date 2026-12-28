"""Typed IOS XR RSVP-TE tunnels and OSPF per-link LFA subset."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .native import Statement

PROFILES = {"iosxr"}
_IF = re.compile(r"[A-Za-z][A-Za-z0-9./_-]{0,63}")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,39}")


def _fail(message="Invalid or unsupported IOS XR RSVP-TE/OSPF FRR configuration"):
    raise ConfigError(message)


def _validate(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"profile", "rsvp", "te-interface", "rsvp-tunnel", "lfa"}
        or data["profile"] != "iosxr"
    ):
        _fail()
    rsvp_seen, te_seen = set(), set()
    for row in data["rsvp"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "total", "flow", "sub-pool"}
            or not _IF.fullmatch(row["interface"])
        ):
            _fail("Invalid RSVP interface bandwidth")
        if row["interface"] in rsvp_seen:
            _fail("Duplicate RSVP interface")
        rsvp_seen.add(row["interface"])
        if (
            any(
                type(row[k]) is not int or not 1 <= row[k] <= 4294967295
                for k in ("total", "flow", "sub-pool")
            )
            or row["flow"] > row["total"]
            or row["sub-pool"] > row["total"]
        ):
            _fail("Invalid RSVP reservable bandwidth values")
    for name in ("te-interface",):
        for row in data[name]:
            if (
                not isinstance(row, dict)
                or set(row) != {"interface"}
                or not _IF.fullmatch(row["interface"])
            ):
                _fail("Invalid MPLS-TE interface")
            if row["interface"] in te_seen:
                _fail("Duplicate MPLS-TE interface")
            te_seen.add(row["interface"])
    tunnels = set()
    for row in data["rsvp-tunnel"]:
        if (
            not isinstance(row, dict)
            or set(row)
            not in (
                {"kind", "id", "destination", "unnumbered", "path-option"},
                {"kind", "id", "destination", "path-option"},
            )
            or row["kind"] not in {"numbered", "named"}
        ):
            _fail("Invalid RSVP-TE tunnel")
        identity = row["id"]
        if row["kind"] == "numbered":
            if (
                not isinstance(identity, str)
                or not identity.isdecimal()
                or not 0 <= int(identity) <= 65535
                or not row.get("unnumbered")
            ):
                _fail("Invalid numbered RSVP-TE tunnel")
        elif (
            not isinstance(identity, str)
            or not _NAME.fullmatch(identity)
            or row.get("unnumbered") is not None
        ):
            _fail("Invalid named RSVP-TE tunnel")
        key = (row["kind"], identity)
        if key in tunnels:
            _fail("Duplicate RSVP-TE tunnel")
        tunnels.add(key)
        try:
            address = ipaddress.ip_address(row["destination"])
        except (ValueError, TypeError) as exc:
            raise ConfigError("Invalid RSVP-TE tunnel destination") from exc
        if address.is_unspecified or address.is_multicast or address.is_loopback:
            _fail("Invalid RSVP-TE tunnel destination")
        if row["kind"] == "numbered" and (
            not isinstance(row["unnumbered"], str) or not _IF.fullmatch(row["unnumbered"])
        ):
            _fail("Invalid tunnel unnumbered interface")
        if not isinstance(row["path-option"], list) or not row["path-option"]:
            _fail("RSVP-TE tunnel requires a dynamic path option")
        prefs, names = set(), set()
        for path in row["path-option"]:
            expected = {"preference", "name"} if row["kind"] == "named" else {"preference"}
            if (
                not isinstance(path, dict)
                or set(path) != expected
                or type(path["preference"]) is not int
                or not 1 <= path["preference"] <= 65535
                or path["preference"] in prefs
            ):
                _fail("Invalid or duplicate tunnel path preference")
            prefs.add(path["preference"])
            if row["kind"] == "named":
                if (
                    not isinstance(path["name"], str)
                    or not _NAME.fullmatch(path["name"])
                    or path["name"] in names
                ):
                    _fail("Invalid or duplicate named path option")
                names.add(path["name"])
    lfa_seen = set()
    for row in data["lfa"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"process", "area", "interface"}
            or not _NAME.fullmatch(row["process"])
            or type(row["area"]) is not int
            or not 0 <= row["area"] <= 4294967295
            or not _IF.fullmatch(row["interface"])
        ):
            _fail("Invalid OSPF per-link LFA")
        key = (row["process"], row["area"], row["interface"])
        if key in lfa_seen:
            _fail("Duplicate OSPF per-link LFA")
        lfa_seen.add(key)


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported RSVP-TE/OSPF FRR profile")
        self.config = {
            "profile": profile,
            "rsvp": [],
            "te-interface": [],
            "rsvp-tunnel": [],
            "lfa": [],
        }
        self.rsvp = None
        self.tunnel = None
        self.named_tunnel = None
        self._active_named_path = None
        self._rsvp_root_seen = False
        self._te_root_seen = False
        self._named_root_seen = False

    def consume(self, s: Statement) -> bool:
        c, p = s.command, s.parents
        if c == "rsvp" and not p:
            if self._rsvp_root_seen:
                _fail("Duplicate RSVP root")
            self._rsvp_root_seen = True
            return True
        if len(p) == 1 and p == ("rsvp",):
            m = re.fullmatch(r"interface (\S+)", c)
            if m:
                row = {"interface": m[1]}
                if any(x["interface"] == row["interface"] for x in self.config["rsvp"]):
                    _fail("Duplicate RSVP interface")
                self.config["rsvp"].append(row)
                self.rsvp = row
                return True
        if len(p) == 2 and p[0] == "rsvp" and self.rsvp is not None:
            m = re.fullmatch(r"bandwidth ([0-9]+) mbps ([0-9]+) mbps sub-pool ([0-9]+) mbps", c)
            if not m or "total" in self.rsvp:
                _fail("Only documented RSVP bandwidth with total/flow/sub-pool Mbps is modeled")
            self.rsvp.update({"total": int(m[1]), "flow": int(m[2]), "sub-pool": int(m[3])})
            return True
        if not p and c == "mpls traffic-eng":
            if self._te_root_seen:
                _fail("Duplicate MPLS-TE root")
            self._te_root_seen = True
            return True
        if p == ("mpls traffic-eng",):
            m = re.fullmatch(r"interface (\S+)", c)
            if m:
                self.config["te-interface"].append({"interface": m[1]})
                return True
            if c == "named-tunnels":
                if self._named_root_seen:
                    _fail("Duplicate named-tunnels root")
                self._named_root_seen = True
                return True
        if p == ("mpls traffic-eng", "named-tunnels"):
            m = re.fullmatch(r"tunnel-te ([A-Za-z][A-Za-z0-9_.-]{0,39})", c)
            if not m:
                _fail("Unsupported named TE tunnel header")
            self.named_tunnel = {
                "kind": "named",
                "id": m[1],
                "destination": None,
                "unnumbered": None,
                "path-option": [],
            }
            self.config["rsvp-tunnel"].append(self.named_tunnel)
            self.tunnel = self.named_tunnel
            return True
        if len(p) == 3 and p[:2] == ("mpls traffic-eng", "named-tunnels") and self.named_tunnel:
            if m := re.fullmatch(r"destination (\S+)", c):
                if self.named_tunnel["destination"] is not None:
                    _fail("Duplicate named tunnel destination")
                self.named_tunnel["destination"] = m[1]
                return True
            m = re.fullmatch(r"path-option ([A-Za-z][A-Za-z0-9_.-]{0,39})", c)
            if m:
                if self._active_named_path is not None:
                    _fail("Incomplete named path option before next path")
                if any(x["name"] == m[1] for x in self.named_tunnel["path-option"]):
                    _fail("Duplicate named path option")
                self._active_named_path = {"name": m[1], "preference": None}
                return True
        active_parent = (
            self.named_tunnel is not None
            and len(p) == 4
            and p[:3]
            == ("mpls traffic-eng", "named-tunnels", f"tunnel-te {self.named_tunnel['id']}")
            and self._active_named_path is not None
            and p[3] == f"path-option {self._active_named_path['name']}"
        )
        if active_parent:
            if m := re.fullmatch(r"preference ([1-9][0-9]{0,4})", c):
                if self._active_named_path["preference"] is not None:
                    _fail("Duplicate named path preference")
                self._active_named_path["preference"] = int(m[1])
                return True
            if c == "computation dynamic":
                pref = self._active_named_path["preference"]
                if pref is None:
                    _fail("Named path computation requires preference")
                self.named_tunnel["path-option"].append(
                    {"preference": pref, "name": self._active_named_path["name"]}
                )
                self._active_named_path = None
                return True
            _fail("Only dynamic named-tunnel path computation is modeled")
        if not p and (m := re.fullmatch(r"interface tunnel-te ([0-9]+)", c)):
            self.tunnel = {
                "kind": "numbered",
                "id": m[1],
                "destination": None,
                "unnumbered": None,
                "path-option": [],
            }
            self.config["rsvp-tunnel"].append(self.tunnel)
            return True
        if p and p[0].startswith("interface tunnel-te "):
            if (
                len(p) != 1
                or self.tunnel is None
                or p[0] != f"interface tunnel-te {self.tunnel['id']}"
            ):
                _fail("Unsupported nested tunnel-te context")
            if m := re.fullmatch(r"ipv4 unnumbered (\S+)", c):
                if self.tunnel["kind"] != "numbered" or self.tunnel["unnumbered"] is not None:
                    _fail("Invalid or duplicate tunnel unnumbered interface")
                self.tunnel["unnumbered"] = m[1]
                return True
            if m := re.fullmatch(r"destination (\S+)", c):
                if self.tunnel["destination"] is not None:
                    _fail("Duplicate tunnel destination")
                self.tunnel["destination"] = m[1]
                return True
            if m := re.fullmatch(r"path-option ([1-9][0-9]{0,4}) dynamic", c):
                self.tunnel["path-option"].append({"preference": int(m[1])})
                return True
            if c.startswith("path-option"):
                _fail("Only numbered dynamic RSVP-TE path options are modeled")
        if (
            len(p) == 3
            and (m := re.fullmatch(r"router ospf ([A-Za-z0-9_.-]+)", p[0]))
            and (area := re.fullmatch(r"area ([0-9]+)", p[1]))
            and p[2].startswith("interface ")
        ):
            if c != "fast-reroute per-link enable":
                if c.startswith("fast-reroute"):
                    _fail("Only OSPF per-link LFA enable is modeled")
                return False
            self.config["lfa"].append(
                {"process": m[1], "area": int(area[1]), "interface": p[2][10:]}
            )
            return True
        if (
            (p and p[0] in {"rsvp", "mpls traffic-eng"})
            or (not p and c.startswith(("rsvp", "mpls traffic-eng", "interface tunnel-te")))
            or (p and p[0].startswith("interface tunnel-te"))
        ):
            _fail("Unsupported RSVP-TE command")
        return False

    def data(self):
        if self._rsvp_root_seen and not self.config["rsvp"]:
            _fail("Empty RSVP root")
        if (
            self._te_root_seen
            and not self.config["te-interface"]
            and not any(t["kind"] == "named" for t in self.config["rsvp-tunnel"])
        ):
            _fail("Empty MPLS-TE root")
        if self._named_root_seen and not any(
            t["kind"] == "named" for t in self.config["rsvp-tunnel"]
        ):
            _fail("Empty named-tunnels root")
        if self._active_named_path is not None:
            _fail("Incomplete named path option")
        if not any(self.config[k] for k in ("rsvp", "te-interface", "rsvp-tunnel", "lfa")):
            return None
        data = {
            **self.config,
            "rsvp-tunnel": [
                {k: v for k, v in row.items() if v is not None}
                for row in self.config["rsvp-tunnel"]
            ],
        }
        _validate(data)
        return data


def validate(data):
    _validate(data)


def validate_device(data, device):
    processes = device.get("routing", {}).get("ospfv2-process", [])
    for row in data["lfa"]:
        proc = next((p for p in processes if p.get("id") == row["process"]), None)
        if proc is None:
            _fail("OSPF LFA requires an existing typed OSPF process")
        area = next((a for a in proc.get("area", []) if a.get("id") == row["area"]), None)
        if area is None or not any(
            x.get("name") == row["interface"] for x in area.get("area-interface", [])
        ):
            _fail("OSPF LFA requires a matching typed area interface")


def render(profile, data):
    if profile != "iosxr":
        _fail()
    _validate(data)
    out = []
    if data["rsvp"]:
        out.append("rsvp")
        for row in data["rsvp"]:
            out.extend(
                [
                    f" interface {row['interface']}",
                    f"  bandwidth {row['total']} mbps {row['flow']} mbps sub-pool {row['sub-pool']} mbps",
                ]
            )
    if data["te-interface"] or any(t["kind"] == "named" for t in data["rsvp-tunnel"]):
        out.extend(["mpls traffic-eng"])
        out.extend(f" interface {r['interface']}" for r in data["te-interface"])
        named = [t for t in data["rsvp-tunnel"] if t["kind"] == "named"]
        if named:
            out.append(" named-tunnels")
            for t in named:
                out.extend([f"  tunnel-te {t['id']}", f"   destination {t['destination']}"])
                for i, p in enumerate(t["path-option"]):
                    out.extend(
                        [
                            f"   path-option {p['name']}",
                            f"    preference {p['preference']}",
                            "    computation dynamic",
                        ]
                    )
    for t in (t for t in data["rsvp-tunnel"] if t["kind"] == "numbered"):
        out.extend(
            [
                f"interface tunnel-te {t['id']}",
                f" ipv4 unnumbered {t['unnumbered']}",
                f" destination {t['destination']}",
            ]
        )
        out.extend(f" path-option {p['preference']} dynamic" for p in t["path-option"])
    return "\n".join(out) + ("\n" if out else "")
