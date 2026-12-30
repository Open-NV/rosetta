"""Compare administrative Ethernet settings without inferring negotiated state."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .ethernet import CATALYST, PORTS, XR_MTU, xr_mtu_review, xr_payload
from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate


@dataclass(frozen=True)
class EthernetPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]
    compared: tuple[str, ...]


def _endpoint(profile, text, selected):
    model = parse(profile, text)
    if normalized(parse(profile, translate(profile, model))) != normalized(model):
        raise ConfigError("Ethernet endpoint failed round trip")
    pattern = r"Ethernet[0-9]+" if profile == "sonic" else PORTS.get(profile, CATALYST)
    flags = 0 if profile in {"sonic", "vyos"} else re.IGNORECASE
    rows = model[ROOT].get("interfaces", {}).get("interface", [])
    ports = [row for row in rows if re.fullmatch(pattern, row["name"], flags)]
    if selected is not None:
        if not isinstance(selected, str):
            raise ConfigError("Invalid Ethernet selector")
        ports = [row for row in ports if row["name"].casefold() == selected.casefold()]
    if len(ports) != 1 or (selected is not None and ports[0]["name"] != selected):
        raise ConfigError("Expected one unambiguous Ethernet port")
    config = ports[0]["config"]
    values = dict(config.get("ethernet", {}))
    if profile == "sonic":
        for field, key in (
            ("speed-mbps", "speed-mbps"),
            ("sonic-autonegotiation", "autonegotiation"),
            ("fec", "fec"),
        ):
            if field in config:
                values[key] = config[field]
    if values.get("disable-flow-control"):
        values["send-pause"] = values["receive-pause"] = False
    for key in ("enabled", "mtu", "routed", *XR_MTU):
        if key in config:
            values[key] = config[key]
    values["families"] = {"ipv6" if ":" in addr else "ipv4" for addr in config.get("address", ())}
    values["bundled"] = bool(
        {"aggregate-id", "channel-group", "iosxr-bundle-member"} & config.keys()
    )
    if profile == "iosxr":
        values["mtu-issues"] = xr_mtu_review([config]) - {
            "iosxr-mtu-platform-and-encapsulation-review-required"
        }
    return values


def _compare_mtu(left, a, right, b, issues, reviews, compared):
    """Withhold a pass when the two configured limits cannot be reconciled."""
    keys = {"mtu", *XR_MTU}
    if not (keys & (a.keys() | b.keys())):
        return True
    reviews.add("operational-mtu-unverified")
    if not keys.intersection(a) or not keys.intersection(b):
        reviews.add("mtu-not-explicit-on-both")
        return False
    if a.get("bundled") or b.get("bundled"):
        reviews.add("aggregate-mtu-review-required")
        return False
    for profile, values in ((left, a), (right, b)):
        if profile == "eos" and values.get("mtu", 0) > 9214:
            issues.add("eos-ip-mtu-above-documented-limit")
        if profile == "iosxr":
            issues.update(values["mtu-issues"])
    if left == right:
        if keys.intersection(a) != keys.intersection(b):
            reviews.add("mtu-scope-not-explicit-on-both")
        for key in keys.intersection(a, b):
            compared.add(key)
            if a[key] != b[key]:
                issues.add(key + "-mismatch")
        return keys.intersection(a) == keys.intersection(b)
    if {left, right} == {"iosxr", "eos"}:
        xr, eos = (a, b) if left == "iosxr" else (b, a)
        # Physical routed ports only. Do not infer the payload from a tag stack,
        # an aggregate member, an omitted default or an EOS switchport.
        families = xr["families"] & eos["families"]
        if eos.get("routed") and families:
            for family in families:
                limit = xr.get(f"xr-{family}-mtu")
                if limit is None:
                    if "xr-frame-mtu" not in xr:
                        reviews.add("mtu-scope-not-explicit-on-both")
                        continue
                    limit = xr_payload(xr)
                    reviews.add("iosxr-main-ethernet-header-assumption")
                compared.add(family + "-mtu")
                if limit != eos["mtu"]:
                    issues.add(family + "-mtu-mismatch")
            return "mtu-scope-not-explicit-on-both" not in reviews
    reviews.add("mtu-units-or-interface-role-unverified")
    return False


def check_ethernet_pair(
    left_profile, left, right_profile, right, *, left_port=None, right_port=None
):
    """Compare explicit intent only. Never return input interface names or configuration."""
    reviews = {"physical-link-and-negotiated-state-unverified"}
    issues = set()
    compared = set()
    try:
        a = _endpoint(left_profile, left, left_port)
        b = _endpoint(right_profile, right, right_port)
    except (ConfigError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        return EthernetPairResult(False, ("invalid-or-ambiguous-endpoint",), tuple(reviews), ())

    if a.get("enabled") is False or b.get("enabled") is False:
        issues.add("port-administratively-disabled")
    elif "enabled" not in a or "enabled" not in b:
        reviews.add("port-state-not-explicit")
    if a.get("disable-link-detect") or b.get("disable-link-detect"):
        reviews.add("link-detection-disabled")

    for field in ("speed-mbps", "duplex", "autonegotiation"):
        if field not in a or field not in b or "auto" in (a.get(field), b.get(field)):
            reviews.add(field + "-not-explicit-on-both")
        else:
            compared.add(field)
            if a[field] != b[field]:
                issues.add(field + "-mismatch")

    # FEC tokens are not interchangeable across vendor, optics and PHY profiles.
    if "fec" in a or "fec" in b:
        if (
            left_profile == right_profile
            and "fec" in a
            and "fec" in b
            and "auto" not in (a["fec"], b["fec"])
        ):
            compared.add("fec")
            if a["fec"] != b["fec"]:
                issues.add("fec-mismatch")
        else:
            reviews.add("fec-compatibility-unverified")

    # Each transmitting port is compared to the receiver on the opposite end.
    for direction, sender, receiver in (("left-to-right", a, b), ("right-to-left", b, a)):
        if "send-pause" in sender and "receive-pause" in receiver:
            compared.add("pause-" + direction)
            if sender["send-pause"] and not receiver["receive-pause"]:
                issues.add("pause-" + direction + "-receiver-disabled")
        elif "send-pause" in sender or "receive-pause" in receiver:
            reviews.add("pause-" + direction + "-incomplete")

    # An automatic or absent speed leaves the essential rate comparison open.
    mtu_checked = _compare_mtu(left_profile, a, right_profile, b, issues, reviews, compared)
    passed = mtu_checked and not issues and "speed-mbps" in compared
    return EthernetPairResult(
        passed, tuple(sorted(issues)), tuple(sorted(reviews)), tuple(sorted(compared))
    )
