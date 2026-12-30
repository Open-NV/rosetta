"""Typed resource declarations. Installed capacity and reload state are external."""

from __future__ import annotations

import re

from .model import ConfigError

SDM = {
    "ios": {
        "access",
        "default",
        "routing",
        "vlan",
        "dual-ipv4-and-ipv6 default",
        "dual-ipv4-and-ipv6 routing",
        "indirect-ipv4-and-ipv6-routing",
        "dual-ipv4-and-ipv6 vlan",
    },
    "iosxe": {"core", "distribution", "nat"},
}
NX_MODES = {"dual-stack-host-scale", "lpm-heavy", "internet-peering"}
# One N9K static egress allocation profile only. Values are physical widths.
WIDTH = {
    "e-racl": 1,
    "e-qos-lite": 1,
    "e-qos": 2,
    "e-ipv6-qos": 2,
    "e-mac-qos": 2,
    "egr-l2-qos": 2,
    "egr-l3-vlan-qos": 2,
}
XR_SCALE = {"tcam-banks", "wide-entries shortened", "full-scale"}
XR_KEYS = {
    "ipv4": "src-addr dst-addr src-port dst-port proto tcp-flags frag-bit".split(),
    "ipv6": "src-addr src-port dst-addr next-hdr tcp-flags payload-length".split(),
}
SIZES = {"table-size": 1, "hash-size": 1024, "expect-table-size": 1}
FIELDS = {
    "ios": {"sdm-template"},
    "iosxe": {"sdm-template"},
    "iosxe_sdwan": {"qfp-monitor-load"},
    "nxos": {"routing-template", "egress-region"},
    "eos": {"tcam-copy", "capacity-alert"},
    "iosxr": {"lpm-mode", "acl-format", "acl-permit-statistics"},
    "vyos": set(SIZES),
}
PROFILES = set(FIELDS)
LOCATION = r"(?:0|[1-9][0-9]?)/(?:0|[1-9][0-9]?)/CPU0"
NAME = r"[A-Za-z][A-Za-z0-9_.-]{0,31}"
NUMBER = r"(?:0|[1-9][0-9]{0,7})"


def _require(ok):
    if not ok:
        raise ConfigError("Unsupported, conflicting or repeated resource setting")


def _choice(value, choices):
    _require(isinstance(value, str) and value in choices)


def _rows(data, name, fields, keys):
    rows = data.get(name, [])
    _require(isinstance(rows, list) and (name not in data or rows))
    seen = set()
    for row in rows:
        _require(isinstance(row, dict) and row.keys() == fields)
        identity = tuple(row[k] for k in keys)
        _require(all(type(value) in (str, int) for value in identity))
        _require(identity not in seen)
        seen.add(identity)
        yield row


def physical_entries(regions):
    """Physical entries represented by the selected static egress regions."""
    return sum(WIDTH[row["region"]] * row["entries"] for row in regions)


def validate(data):
    _require(isinstance(data, dict))
    profile = data.get("profile")
    _choice(profile, PROFILES)
    keys = data.keys() - {"profile"}
    _require(keys and keys <= FIELDS[profile])
    if profile in SDM:
        _choice(data["sdm-template"], SDM[profile])
    elif profile == "iosxe_sdwan":
        n = data["qfp-monitor-load"]
        _require(type(n) is int and 0 <= n <= 65535)
    elif profile == "vyos":
        for key in keys:
            _require(type(data[key]) is int and SIZES[key] <= data[key] <= 50_000_000)
    elif profile == "nxos":
        if "routing-template" in keys:
            _choice(data["routing-template"], NX_MODES)
        for row in _rows(data, "egress-region", {"region", "entries"}, ("region",)):
            _choice(row["region"], WIDTH)
            _require(type(row["entries"]) is int and row["entries"] in {256, 512, 768})
        # Preserve at least 256 entries for egr-sup in this four-slice profile.
        # Other existing or mandatory allocations can further reduce capacity.
        _require(physical_entries(data.get("egress-region", [])) <= 768)
    elif profile == "iosxr":
        # The NCS 5500 key format belongs to a different hardware family.
        _require("acl-format" not in keys or len(keys) == 1)
        if "acl-permit-statistics" in keys:
            _require(type(data["acl-permit-statistics"]) is bool)
        if "lpm-mode" in keys:
            _choice(data["lpm-mode"], XR_SCALE)
        for row in _rows(
            data,
            "acl-format",
            {"family", "location", "qualifier", "common-acl"},
            ("location", "family"),
        ):
            _choice(row["family"], XR_KEYS)
            _require(isinstance(row["location"], str) and re.fullmatch(LOCATION, row["location"]))
            _require(row["qualifier"] == XR_KEYS[row["family"]] and row["common-acl"] is True)
    elif profile == "eos":
        # Copied profiles and Strata slice warnings come from different hardware.
        _require(len(keys) == 1)
        if "tcam-copy" in keys:
            value = data["tcam-copy"]
            _require(
                isinstance(value, str) and re.fullmatch(NAME, value) and value.lower() != "default"
            )
        for row in _rows(
            data, "capacity-alert", {"table", "slice", "threshold"}, ("table", "slice")
        ):
            _choice(row["table"], {"EFP", "IFP"})
            _require(type(row["slice"]) is int and 0 <= row["slice"] <= 15)
            value = row["threshold"]
            _require(type(value) is int and (value == 0 or 91 <= value <= 99))


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.config = {"profile": profile}
        self.tcam_header = False

    def _put(self, key, value):
        _require(key not in self.config)
        self.config[key] = value

    def consume(self, stmt):
        p = self.profile
        s = stmt.command
        if p == "vyos":
            fields = stmt.fields
            if (
                fields[:3] != ("set", "system", "conntrack")
                or len(fields) != 5
                or fields[3] not in SIZES
            ):
                return False
            _require(re.fullmatch(NUMBER, fields[4]))
            self._put(fields[3], int(fields[4]))
        elif stmt.parents:
            if p != "eos" or stmt.parents != ("hardware tcam",):
                return False
            m = re.fullmatch(rf"profile ({NAME}) copy default", s)
            _require(self.tcam_header and m)
            self._put("tcam-copy", m[1])
        elif p in SDM and s.startswith("sdm prefer "):
            self._put("sdm-template", s.removeprefix("sdm prefer "))
        elif p == "iosxe_sdwan" and (
            m := re.fullmatch(rf"platform qfp utilization monitor load ({NUMBER})", s)
        ):
            self._put("qfp-monitor-load", int(m[1]))
        elif p == "nxos" and s.startswith("system routing template-"):
            self._put("routing-template", s.removeprefix("system routing template-"))
        elif p == "nxos" and (
            m := re.fullmatch(rf"hardware access-list tcam region ([a-z0-9-]+) ({NUMBER})", s)
        ):
            self.config.setdefault("egress-region", []).append(
                {"region": m[1], "entries": int(m[2])}
            )
        elif p == "iosxr" and s in {
            "hw-module profile stats acl-permit",
            "no hw-module profile stats acl-permit",
        }:
            self._put("acl-permit-statistics", not s.startswith("no "))
        elif p == "iosxr" and s.startswith("hw-module profile route scale lpm "):
            self._put("lpm-mode", s.removeprefix("hw-module profile route scale lpm "))
        elif p == "iosxr" and (
            m := re.fullmatch(
                rf"hw-module profile tcam format access-list (ipv[46]) ([a-z -]+) common-acl location ({LOCATION})",
                s,
            )
        ):
            self.config.setdefault("acl-format", []).append(
                {"family": m[1], "qualifier": m[2].split(), "common-acl": True, "location": m[3]}
            )
        elif p == "eos" and s == "hardware tcam":
            _require(not self.tcam_header)
            self.tcam_header = True
        elif p == "eos" and (
            m := re.fullmatch(
                rf"hardware capacity alert table (IFP|EFP) feature Slice-({NUMBER}) threshold ({NUMBER})",
                s,
            )
        ):
            self.config.setdefault("capacity-alert", []).append(
                {"table": m[1], "slice": int(m[2]), "threshold": int(m[3])}
            )
        else:
            return False
        return True

    def data(self):
        _require(not self.tcam_header or "tcam-copy" in self.config)
        if len(self.config) == 1:
            return None
        validate(self.config)
        return self.config


def render(profile, data):
    validate(data)
    _require(profile == data["profile"])
    lines = []
    if profile in SDM:
        lines.append("sdm prefer " + data["sdm-template"])
    elif profile == "iosxe_sdwan":
        lines.append(f"platform qfp utilization monitor load {data['qfp-monitor-load']}")
    elif profile == "vyos":
        for field in SIZES:
            if field in data:
                lines.append(f"set system conntrack {field} '{data[field]}'")
    elif profile == "nxos":
        if "routing-template" in data:
            lines.append("system routing template-" + data["routing-template"])
        for r in data.get("egress-region", []):
            lines.append(f"hardware access-list tcam region {r['region']} {r['entries']}")
    elif profile == "iosxr":
        if "acl-permit-statistics" in data:
            prefix = "" if data["acl-permit-statistics"] else "no "
            lines.append(prefix + "hw-module profile stats acl-permit")
        if "lpm-mode" in data:
            lines.append("hw-module profile route scale lpm " + data["lpm-mode"])
        for r in data.get("acl-format", []):
            lines.append(
                f"hw-module profile tcam format access-list {r['family']} {' '.join(r['qualifier'])} common-acl location {r['location']}"
            )
    elif profile == "eos":
        if "tcam-copy" in data:
            lines.extend(["hardware tcam", f" profile {data['tcam-copy']} copy default"])
        for r in data.get("capacity-alert", []):
            lines.append(
                f"hardware capacity alert table {r['table']} feature Slice-{r['slice']} threshold {r['threshold']}"
            )
    return "\n".join(lines) + "\n"


def review(data):
    profile = data["profile"]
    if profile == "vyos":
        return {"vyos-conntrack-memory-and-reboot-review-required"}
    if profile == "iosxe_sdwan":
        return {"sdwan-qfp-load-units-and-manager-review-required"}
    if profile == "eos":
        if "tcam-copy" in data:
            return {"eos-tcam-copy-availability-and-activation-review-required"}
        issues = {"eos-tcam-slice-and-notification-review-required"}
        if any(row["threshold"] == 0 for row in data["capacity-alert"]):
            issues.add("eos-tcam-capacity-warnings-disabled")
        return issues
    return {f"{profile}-resource-profile-hardware-entitlement-and-reload-review-required"}
