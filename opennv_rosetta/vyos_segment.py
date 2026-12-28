"""Typed VyOS SR-MPLS, SR-TE segment lists, SRv6 routes and TI-LFA subset."""

from __future__ import annotations

import re

from .model import ConfigError, ip

PROFILES = {"vyos"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
INTERFACE = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,63}")


class Projection:
    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("Unsupported VyOS segment routing profile")
        self.config = {"profile": profile}

    def _set(self, key, value):
        if key in self.config:
            raise ConfigError("Duplicate VyOS segment-routing setting")
        self.config[key] = value

    def _prefix_sid(self, prefix):
        rows = self.config.setdefault("prefix-sid", [])
        for row in rows:
            if row["prefix"] == prefix:
                return row
        row = {"prefix": prefix}
        rows.append(row)
        return row

    def _segment_list(self, name):
        if not NAME.fullmatch(name):
            raise ConfigError("Invalid SR-TE segment-list name")
        rows = self.config.setdefault("segment-list", [])
        for row in rows:
            if row["name"] == name:
                return row
        row = {"name": name, "segment": []}
        rows.append(row)
        return row

    @staticmethod
    def _segment(row, index):
        for item in row["segment"]:
            if item["index"] == index:
                return item
        item = {"index": index}
        row["segment"].append(item)
        return item

    def consume(self, statement) -> bool:
        fields = getattr(statement, "fields", None)
        if not isinstance(fields, tuple) or not fields or fields[0] != "set":
            return False
        f = fields[1:]

        if len(f) == 5 and f[:3] == ("protocols", "isis", "segment-routing"):
            if f[3] == "maximum-label-depth" and f[4].isdigit():
                value = int(f[4])
                if not 1 <= value <= 16:
                    raise ConfigError("SR maximum-label-depth outside range")
                self._set("maximum-label-depth", value)
                return True

        if len(f) == 6 and f[:3] == ("protocols", "isis", "segment-routing"):
            if (
                f[3] in {"global-block", "local-block"}
                and f[4]
                in {
                    "low-label-value",
                    "high-label-value",
                }
                and f[5].isdigit()
            ):
                value = int(f[5])
                if not 16 <= value <= 1048575:
                    raise ConfigError("SR label outside range")
                block = self.config.setdefault(f[3], {})
                self._put(block, f[4], value)
                return True

        if len(f) >= 6 and f[:3] == ("protocols", "isis", "segment-routing") and f[3] == "prefix":
            prefix = ip(f[4], "network")
            row = self._prefix_sid(prefix)
            tail = f[5:]
            if (
                len(tail) == 3
                and tail[0] in {"index", "absolute"}
                and tail[1] == "value"
                and tail[2].isdigit()
            ):
                value = int(tail[2])
                limit = (0, 65535) if tail[0] == "index" else (16, 1048575)
                if not limit[0] <= value <= limit[1]:
                    raise ConfigError("Prefix-SID value outside range")
                self._put(row, "kind", tail[0])
                self._put(row, "value", value)
                return True
            if (
                len(tail) == 2
                and tail[0] in {"index", "absolute"}
                and tail[1] in {"explicit-null", "no-php-flag"}
            ):
                if "kind" in row and row["kind"] != tail[0]:
                    raise ConfigError("Prefix-SID cannot mix index and absolute forms")
                row["kind"] = tail[0]
                if "flag" in row:
                    raise ConfigError("Duplicate Prefix-SID processing flag")
                row["flag"] = tail[1]
                return True

        if f[:3] == ("protocols", "segment-routing", "traffic-engineering"):
            if f[3:] == ("database-import-protocol", "isis"):
                self._set("database-import-protocol", "isis")
                return True
            if f[3:] == ("database-import-protocol", "ospf"):
                self._set("database-import-protocol", "ospf")
                return True
            if len(f) >= 7 and f[3] == "segment-list" and f[5] == "index" and f[6].isdigit():
                listing = self._segment_list(f[4])
                index = int(f[6])
                if not 0 <= index <= 4294967295:
                    raise ConfigError("SR-TE segment index outside range")
                row = self._segment(listing, index)
                tail = f[7:]
                if len(tail) == 3 and tail[:2] == ("mpls", "label") and tail[2].isdigit():
                    label = int(tail[2])
                    if not 16 <= label <= 1048575:
                        raise ConfigError("SR-TE MPLS label outside range")
                    self._put(row, "mpls-label", label)
                    return True
                if (
                    len(tail) == 5
                    and tail[:2] == ("nai", "adjacency")
                    and tail[2] in {"ipv4", "ipv6"}
                    and tail[3] in {"source-identifier", "destination-identifier"}
                ):
                    addr = ip(tail[4], family=4 if tail[2] == "ipv4" else 6)
                    if row.get("nai-kind") not in (None, "adjacency") or row.get(
                        "nai-family"
                    ) not in (None, tail[2]):
                        raise ConfigError("Conflicting SR-TE NAI variants")
                    row["nai-kind"] = "adjacency"
                    row["nai-family"] = tail[2]
                    self._put(row, tail[3], addr)
                    return True
                if (
                    len(tail) == 5
                    and tail[:2] == ("nai", "prefix")
                    and tail[2] in {"ipv4", "ipv6"}
                    and tail[3] == "prefix-identifier"
                ):
                    prefix = ip(tail[4], "network", 4 if tail[2] == "ipv4" else 6)
                    if row.get("nai-kind") not in (None, "prefix") or row.get("nai-family") not in (
                        None,
                        tail[2],
                    ):
                        raise ConfigError("Conflicting SR-TE NAI variants")
                    row["nai-kind"] = "prefix"
                    row["nai-family"] = tail[2]
                    self._put(row, "prefix-identifier", prefix)
                    return True
                if (
                    len(tail) == 7
                    and tail[:2] == ("nai", "prefix")
                    and tail[2] in {"ipv4", "ipv6"}
                    and tail[3] == "prefix-identifier"
                    and tail[5] == "algorithm"
                    and tail[6] in {"spf", "strict-spf"}
                ):
                    prefix = ip(tail[4], "network", 4 if tail[2] == "ipv4" else 6)
                    if row.get("nai-kind") not in (None, "prefix") or row.get("nai-family") not in (
                        None,
                        tail[2],
                    ):
                        raise ConfigError("Conflicting SR-TE NAI variants")
                    row["nai-kind"] = "prefix"
                    row["nai-family"] = tail[2]
                    self._put(row, "prefix-identifier", prefix)
                    self._put(row, "algorithm", tail[6])
                    return True
            return False

        if (
            len(f) == 8
            and f[:3] == ("protocols", "static", "route6")
            and f[4] in {"next-hop", "interface"}
            and f[6] == "segments"
        ):
            # f[3] is destination; f[5] is gateway/interface; f[7] is SID string.
            destination = ip(f[3], "network", family=6)
            via = ip(f[5], family=6) if f[4] == "next-hop" else f[5]
            segments = f[7].split("/")
            if not segments or any(not sid for sid in segments):
                raise ConfigError("Invalid SRv6 segment sequence")
            sids = [ip(sid, family=6) for sid in segments]
            self.config.setdefault("srv6-static-route", []).append(
                {"destination": destination, "via-kind": f[4], "via": via, "segments": sids}
            )
            return True

        if (
            len(f) in {7, 8, 9}
            and f[:3] == ("protocols", "isis", "interface")
            and f[4:6] == ("fast-reroute", "ti-lfa")
            and f[6] in {"level-1", "level-2"}
            and f[7:] in {(), ("node-protection",), ("node-protection", "link-fallback")}
        ):
            # The interface name is f[3].
            row = {
                "interface": f[3],
                "level": f[6],
                "node-protection": "node-protection" in f[7:],
                "link-fallback": "link-fallback" in f[7:],
            }
            self.config.setdefault("ti-lfa", []).append(row)
            return True
        return False

    @staticmethod
    def _put(row, key, value):
        if key in row:
            raise ConfigError("Duplicate VyOS segment-routing field")
        row[key] = value

    def data(self):
        if len(self.config) == 1:
            return None
        validate(self.config)
        result = dict(self.config)
        result["segment-list"] = [
            {**listing, "segment": sorted(listing["segment"], key=lambda row: row["index"])}
            for listing in result.get("segment-list", [])
        ]
        return result


def validate(data):
    allowed = {
        "profile",
        "global-block",
        "local-block",
        "maximum-label-depth",
        "prefix-sid",
        "database-import-protocol",
        "segment-list",
        "srv6-static-route",
        "ti-lfa",
    }
    if not isinstance(data, dict) or data.get("profile") != "vyos" or not set(data) <= allowed:
        raise ConfigError("Unsupported VyOS segment-routing profile")
    if len(data) < 2:
        raise ConfigError("Empty VyOS segment-routing data")
    for name in ("global-block", "local-block"):
        if name in data:
            block = data[name]
            if not isinstance(block, dict) or set(block) != {"low-label-value", "high-label-value"}:
                raise ConfigError("SR label block requires both bounds")
            low, high = block["low-label-value"], block["high-label-value"]
            if (
                type(low) is not int
                or type(high) is not int
                or not 16 <= low <= 1048575
                or not 16 <= high <= 1048575
                or low > high
                or high - low + 1 > 65535
            ):
                raise ConfigError("Invalid SR label-block range")
    if "maximum-label-depth" in data and (
        type(data["maximum-label-depth"]) is not int or not 1 <= data["maximum-label-depth"] <= 16
    ):
        raise ConfigError("SR maximum-label-depth outside range")
    if "database-import-protocol" in data and (
        not isinstance(data["database-import-protocol"], str)
        or data["database-import-protocol"] not in {"isis", "ospf"}
    ):
        raise ConfigError("Invalid SR-TE database import protocol")
    if "local-block" in data:
        if "global-block" not in data:
            raise ConfigError("SR local block requires global block")
        a, b = data["global-block"], data["local-block"]
        if not (
            a["high-label-value"] < b["low-label-value"]
            or b["high-label-value"] < a["low-label-value"]
        ):
            raise ConfigError("SRGB and SRLB overlap")
    prefix_rows = data.get("prefix-sid", [])
    if not isinstance(prefix_rows, list):
        raise ConfigError("Prefix-SID entries must be a list")
    if any(
        not isinstance(row, dict) or not isinstance(row.get("prefix"), str) for row in prefix_rows
    ):
        raise ConfigError("Invalid Prefix-SID entry")
    if len({row["prefix"] for row in prefix_rows}) != len(prefix_rows):
        raise ConfigError("Duplicate Prefix-SID")
    for row in prefix_rows:
        if (
            not isinstance(row, dict)
            or not set(row) <= {"prefix", "kind", "value", "flag"}
            or "prefix" not in row
            or "kind" not in row
        ):
            raise ConfigError("Invalid Prefix-SID entry")
        if ip(row["prefix"], "network") != row["prefix"]:
            raise ConfigError("Noncanonical Prefix-SID prefix")
        if (
            not isinstance(row["kind"], str)
            or row["kind"] not in {"index", "absolute"}
            or "value" not in row
        ):
            raise ConfigError("Incomplete Prefix-SID")
        if "value" in row:
            limit = (0, 65535) if row["kind"] == "index" else (16, 1048575)
            if type(row["value"]) is not int or not limit[0] <= row["value"] <= limit[1]:
                raise ConfigError("Prefix-SID value outside range")
            if row["kind"] == "index" and "global-block" in data:
                block = data["global-block"]
                if row["value"] > block["high-label-value"] - block["low-label-value"]:
                    raise ConfigError("VyOS Prefix-SID index exceeds the configured SRGB")
        if "flag" in row and (
            not isinstance(row["flag"], str) or row["flag"] not in {"explicit-null", "no-php-flag"}
        ):
            raise ConfigError("Invalid Prefix-SID flag")
    lists = data.get("segment-list", [])
    if not isinstance(lists, list):
        raise ConfigError("SR-TE segment lists must be a list")
    if any(not isinstance(row, dict) or not isinstance(row.get("name"), str) for row in lists):
        raise ConfigError("Invalid SR-TE segment list")
    if any(
        not isinstance(row.get("segment"), list)
        or any(
            not isinstance(segment, dict) or type(segment.get("index")) is not int
            for segment in row["segment"]
        )
        for row in lists
    ):
        raise ConfigError("Invalid SR-TE segment entry")
    if len({row["name"] for row in lists}) != len(lists):
        raise ConfigError("Duplicate SR-TE segment list")
    for listing in lists:
        if (
            not isinstance(listing, dict)
            or set(listing) != {"name", "segment"}
            or not isinstance(listing["name"], str)
            or not NAME.fullmatch(listing["name"])
            or not isinstance(listing["segment"], list)
            or not listing["segment"]
        ):
            raise ConfigError("SR-TE segment list requires valid name and segment")
        indexes = [row["index"] for row in listing["segment"]]
        if len(indexes) != len(set(indexes)):
            raise ConfigError("Duplicate SR-TE segment index")
        if indexes != sorted(indexes):
            raise ConfigError("SR-TE segment indexes must be stored in ascending order")
        for row in listing["segment"]:
            if (
                not isinstance(row, dict)
                or not set(row)
                <= {
                    "index",
                    "mpls-label",
                    "nai-kind",
                    "nai-family",
                    "source-identifier",
                    "destination-identifier",
                    "prefix-identifier",
                    "algorithm",
                }
                or type(row.get("index")) is not int
                or not 0 <= row["index"] <= 4294967295
            ):
                raise ConfigError("Invalid SR-TE segment entry")
            if "mpls-label" in row and (
                type(row["mpls-label"]) is not int or not 16 <= row["mpls-label"] <= 1048575
            ):
                raise ConfigError("Invalid SR-TE MPLS label")
            if "mpls-label" not in row and "nai-kind" not in row:
                raise ConfigError("Empty SR-TE segment index")
            if "nai-kind" in row and (
                not isinstance(row["nai-kind"], str)
                or row["nai-kind"] not in {"adjacency", "prefix"}
            ):
                raise ConfigError("Invalid SR-TE NAI kind")
            if "nai-kind" in row and (
                not isinstance(row.get("nai-family"), str)
                or row["nai-family"] not in {"ipv4", "ipv6"}
            ):
                raise ConfigError("Invalid SR-TE NAI family")
            if row.get("nai-kind") == "adjacency" and not all(
                k in row for k in ("source-identifier", "destination-identifier")
            ):
                raise ConfigError("Adjacency NAI requires source and destination")
            if row.get("nai-kind") == "adjacency":
                if "prefix-identifier" in row or "algorithm" in row:
                    raise ConfigError("Adjacency NAI cannot contain prefix fields")
                family = 4 if row["nai-family"] == "ipv4" else 6
                ip(row["source-identifier"], family=family)
                ip(row["destination-identifier"], family=family)
            if row.get("nai-kind") == "prefix" and (
                "prefix-identifier" not in row
                or not isinstance(row.get("algorithm"), str)
                or row["algorithm"] not in {"spf", "strict-spf"}
            ):
                raise ConfigError("Prefix NAI requires prefix and algorithm")
            if row.get("nai-kind") == "prefix":
                if "source-identifier" in row or "destination-identifier" in row:
                    raise ConfigError("Prefix NAI cannot contain adjacency fields")
                ip(row["prefix-identifier"], "network", 4 if row["nai-family"] == "ipv4" else 6)
            if "nai-kind" not in row and set(row) & {
                "nai-family",
                "source-identifier",
                "destination-identifier",
                "prefix-identifier",
                "algorithm",
            }:
                raise ConfigError("NAI fields require an NAI kind")
    if (
        any(segment.get("nai-kind") for listing in lists for segment in listing["segment"])
        and "database-import-protocol" not in data
    ):
        raise ConfigError("SR-TE NAI requires a TED database import protocol")
    routes = data.get("srv6-static-route", [])
    if not isinstance(routes, list):
        raise ConfigError("SRv6 static routes must be a list")
    if any(
        not isinstance(route, dict)
        or not {"destination", "via-kind", "via"} <= set(route)
        or not all(isinstance(route.get(key), str) for key in ("destination", "via-kind", "via"))
        for route in routes
    ):
        raise ConfigError("Invalid SRv6 static route")
    route_keys = [(r["destination"], r["via-kind"], r["via"]) for r in routes]
    if len(route_keys) != len(set(route_keys)):
        raise ConfigError("Duplicate SRv6 static route")
    for route in routes:
        if (
            not isinstance(route, dict)
            or set(route) != {"destination", "via-kind", "via", "segments"}
            or route["via-kind"] not in {"next-hop", "interface"}
        ):
            raise ConfigError("Invalid SRv6 static route")
        ip(route["destination"], "network", family=6)
        if route["via-kind"] == "next-hop":
            ip(route["via"], family=6)
        elif not isinstance(route["via"], str) or not INTERFACE.fullmatch(route["via"]):
            raise ConfigError("Invalid SRv6 egress interface")
        if not isinstance(route["segments"], list) or not route["segments"]:
            raise ConfigError("SRv6 static route requires a SID list")
        for sid in route["segments"]:
            ip(sid, family=6)
    ti = data.get("ti-lfa", [])
    if not isinstance(ti, list):
        raise ConfigError("TI-LFA entries must be a list")
    if any(
        not isinstance(row, dict)
        or not {"interface", "level"} <= set(row)
        or not isinstance(row.get("interface"), str)
        or not isinstance(row.get("level"), str)
        for row in ti
    ):
        raise ConfigError("Invalid TI-LFA entry")
    ti_keys = [(row["interface"], row["level"]) for row in ti]
    if len(ti_keys) != len(set(ti_keys)):
        raise ConfigError("Duplicate TI-LFA interface level")
    for row in ti:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "level", "node-protection", "link-fallback"}
            or not isinstance(row["interface"], str)
            or not INTERFACE.fullmatch(row["interface"])
            or row["level"] not in {"level-1", "level-2"}
            or type(row["node-protection"]) is not bool
            or type(row["link-fallback"]) is not bool
        ):
            raise ConfigError("Invalid TI-LFA entry")
    if any(row.get("link-fallback") and not row.get("node-protection") for row in ti):
        raise ConfigError("TI-LFA link fallback requires node protection")


def validate_device(data, device):
    isis = device.get("routing", {}).get("isis-process", [])
    if any(
        k in data
        for k in ("global-block", "local-block", "maximum-label-depth", "prefix-sid", "ti-lfa")
    ):
        if not any(row.get("profile") == "vyos" and row.get("id") == "default" for row in isis):
            raise ConfigError("VyOS IS-IS segment routing requires an IS-IS process")
    if data.get("database-import-protocol") == "isis" and not any(
        row.get("profile") == "vyos" and row.get("id") == "default" for row in isis
    ):
        raise ConfigError("SR-TE IS-IS database import requires an IS-IS process")
    if data.get("database-import-protocol") == "ospf" and not any(
        row.get("profile") == "vyos" for row in device.get("routing", {}).get("ospfv2-process", [])
    ):
        raise ConfigError("SR-TE OSPF database import requires an OSPF process")
    for row in data.get("ti-lfa", []):
        if not any(i.get("name") == row["interface"] for p in isis for i in p.get("interface", [])):
            raise ConfigError("TI-LFA requires a modeled IS-IS interface")


def render(profile, data):
    validate(data)
    if profile != "vyos" or data["profile"] != profile:
        raise ConfigError("Profile-bound configuration cannot change platforms")
    lines = []
    for block in ("global-block", "local-block"):
        if block in data:
            for edge in ("low-label-value", "high-label-value"):
                lines.append(
                    f"set protocols isis segment-routing {block} {edge} '{data[block][edge]}'"
                )
    if "maximum-label-depth" in data:
        lines.append(
            f"set protocols isis segment-routing maximum-label-depth '{data['maximum-label-depth']}'"
        )
    for row in data.get("prefix-sid", []):
        if "value" in row:
            lines.append(
                f"set protocols isis segment-routing prefix '{row['prefix']}' {row['kind']} value '{row['value']}'"
            )
        if "flag" in row:
            lines.append(
                f"set protocols isis segment-routing prefix '{row['prefix']}' {row['kind']} {row['flag']}"
            )
    if "database-import-protocol" in data:
        lines.append(
            f"set protocols segment-routing traffic-engineering database-import-protocol '{data['database-import-protocol']}'"
        )
    for listing in data.get("segment-list", []):
        for row in sorted(listing["segment"], key=lambda item: item["index"]):
            base = f"set protocols segment-routing traffic-engineering segment-list '{listing['name']}' index '{row['index']}'"
            if "mpls-label" in row:
                lines.append(f"{base} mpls label '{row['mpls-label']}'")
            if row.get("nai-kind") == "adjacency":
                for key in ("source-identifier", "destination-identifier"):
                    lines.append(f"{base} nai adjacency {row['nai-family']} {key} '{row[key]}'")
            if row.get("nai-kind") == "prefix":
                lines.append(
                    f"{base} nai prefix {row['nai-family']} prefix-identifier '{row['prefix-identifier']}' algorithm {row['algorithm']}"
                )
    for route in data.get("srv6-static-route", []):
        via = f"{route['via-kind']} '{route['via']}'"
        lines.append(
            f"set protocols static route6 '{route['destination']}' {via} segments '{'/'.join(route['segments'])}'"
        )
    for row in data.get("ti-lfa", []):
        line = (
            f"set protocols isis interface '{row['interface']}' fast-reroute ti-lfa {row['level']}"
        )
        if row.get("node-protection"):
            line += " node-protection"
        if row.get("link-fallback"):
            line += " link-fallback"
        lines.append(line)
    return "".join(line + "\n" for line in lines)
