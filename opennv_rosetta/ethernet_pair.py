"""Compare administrative Ethernet settings without inferring negotiated state."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import cisco_pause, cisco_rep
from .ethernet import CATALYST, PORTS, XR_MTU, paired_negotiation, xr_mtu_review, xr_payload
from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate
from .switching import expand


@dataclass(frozen=True)
class EthernetPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]
    compared: tuple[str, ...]


@dataclass(frozen=True)
class _VlanPolicy:
    mode: str
    allowed: frozenset[int] | None
    # None is unknown. Zero means a SONiC port with only tagged memberships.
    untagged: int | None
    reviews: frozenset[str] = frozenset()


def _vlans(profile, device, cfg):
    """Compare the selected port only, without filling in a switch's defaults."""
    reviews = set()
    if profile == "sonic":
        vlans = device.get("vlans", {})
        members = [m for m in vlans.get("member", []) if m["interface"] == cfg["name"]]
        if not members:
            return None
        allowed = frozenset(m["vlan-id"] for m in members)
        plain = [m["vlan-id"] for m in members if m["tagging-mode"] == "untagged"]
        declared = {v["vlan-id"]: v["config"] for v in vlans.get("vlan", [])}
        if not allowed <= declared.keys():
            reviews.add("sonic-vlan-declaration-missing")
        if any(declared.get(vid, {}).get("enabled") is False for vid in allowed):
            reviews.add("sonic-vlan-administratively-disabled")
        if any(m["tagging-mode"] not in {"tagged", "untagged"} for m in members):
            reviews.add("priority-tagging-review-required")
        if {"vrf", "address"} & cfg.keys():
            reviews.add("mixed-routed-and-switched-settings")
        return _VlanPolicy(
            "access" if plain and len(allowed) == 1 else "trunk",
            allowed,
            plain[0] if plain else 0,
            frozenset(reviews),
        )

    if not (
        {"mode", "access-vlan", "trunk-allowed", "native-vlan", "dtp-mode", "catalyst-voice-vlan"}
        & cfg.keys()
        or cfg.get("routed") is False
    ):
        return None
    if cfg.get("routed") or {"vrf", "address"} & cfg.keys():
        reviews.add("mixed-routed-and-switched-settings")
    if {
        "catalyst-voice-vlan",
        "dtp-mode",
        "eos-priority-tag-transmit",
        "vlan-mapping",
        "eos-dot1q-ethertype",
    } & cfg.keys():
        reviews.add("additional-vlan-policy-review-required")
    mode = cfg.get("mode")
    if mode == "access":
        vlan = cfg.get("access-vlan")
        return _VlanPolicy(mode, frozenset({vlan}) if vlan else None, vlan, frozenset(reviews))
    if mode == "trunk":
        allowed = expand(cfg["trunk-allowed"]) if "trunk-allowed" in cfg else None
        return _VlanPolicy(mode, allowed, cfg.get("native-vlan"), frozenset(reviews))
    return _VlanPolicy("unknown", None, None, frozenset(reviews))


def _compare_vlans(a, b, issues, reviews, compared):
    left, right = a["switching"], b["switching"]
    if left is None and right is None:
        return True
    reviews.add("vlan-forwarding-unverified")
    pending = set()
    for endpoint in (a, b):
        if endpoint["bundled"]:
            pending.add("check-vlan-policy-on-aggregate")
        if endpoint["switching"]:
            pending.update(endpoint["switching"].reviews)
    reviews.update(pending)
    if not left or not right:
        other = b if left else a
        if other.get("routed") or other["families"]:
            issues.add("routed-switchport-mismatch")
        else:
            reviews.add("switchport-mode-not-explicit-on-both")
        return False
    if "unknown" in {left.mode, right.mode}:
        reviews.add("switchport-mode-not-explicit-on-both")
        return False
    compared.add("switchport-mode")
    if left.mode != right.mode:
        issues.add("switchport-mode-mismatch")
        return False
    if left.mode == "access":
        if left.untagged is None or right.untagged is None:
            reviews.add("access-vlan-not-explicit-on-both")
            return False
        compared.add("access-vlan")
        if left.untagged != right.untagged:
            issues.add("access-vlan-mismatch")
        return not pending
    if left.allowed is None or right.allowed is None:
        pending.add("trunk-allowed-not-explicit-on-both")
    else:
        compared.add("trunk-allowed")
        if left.allowed - right.allowed:
            issues.add("trunk-vlans-left-only")
        if right.allowed - left.allowed:
            issues.add("trunk-vlans-right-only")
        if not left.allowed or not right.allowed:
            pending.add("empty-trunk-vlan-set")
    if left.untagged is None or right.untagged is None:
        pending.add("native-vlan-not-explicit-on-both")
    else:
        compared.add("native-vlan")
        if left.untagged != right.untagged:
            issues.add("native-vlan-mismatch")
    if any(
        p.untagged and p.allowed is not None and p.untagged not in p.allowed for p in (left, right)
    ):
        pending.add("native-vlan-excluded-from-trunk")
    reviews.update(pending)
    return not pending


def _endpoint(profile, text, selected):
    model = parse(profile, text)
    if normalized(parse(profile, translate(profile, model))) != normalized(model):
        raise ConfigError("Ethernet endpoint failed round trip")
    pattern = r"Ethernet[0-9]+" if profile == "sonic" else PORTS.get(profile, CATALYST)
    flags = 0 if profile in {"sonic", "vyos"} else re.IGNORECASE
    rows = model[ROOT].get("interfaces", {}).get("interface", [])
    ports = [row for row in rows if re.fullmatch(pattern, row["name"], flags)]
    if profile == "sonic":
        # VLAN_MEMBER can refer to a front-panel port with no separate PORT stanza.
        names = {row["name"] for row in ports}
        for member in model[ROOT].get("vlans", {}).get("member", []):
            name = member["interface"]
            if name not in names and re.fullmatch(pattern, name, flags):
                ports.append({"name": name, "config": {"name": name}})
                names.add(name)
    if selected is not None:
        if not isinstance(selected, str):
            raise ConfigError("Invalid Ethernet selector")
        ports = [row for row in ports if row["name"].casefold() == selected.casefold()]
    if len(ports) != 1 or (selected is not None and ports[0]["name"] != selected):
        raise ConfigError("Expected one unambiguous Ethernet port")
    config = ports[0]["config"]
    values = dict(config.get("ethernet", {}))
    values["port-name"] = ports[0]["name"]
    if "rep" in config:
        values["rep"] = config["rep"]
        admin = (
            model[ROOT]
            .get("system", {})
            .get("config", {})
            .get("ethernet", {})
            .get("rep-admin-vlan")
        )
        if admin is not None:
            values["rep-admin-vlan"] = admin
    values["switching"] = _vlans(profile, model[ROOT], config)
    if profile == "nxos" and values.get("autonegotiation") is False:
        # The negative form disables negotiation without fixing a line rate.
        values.pop("speed-mbps", None)
    if "advertised-speeds-mbps" in values:
        values["advertisements"] = values["advertised-speeds-mbps"]
        values["autonegotiation"] = True
    if profile == "sonic":
        for field, key in (
            ("speed-mbps", "speed-mbps"),
            ("sonic-autonegotiation", "autonegotiation"),
            ("fec", "fec"),
        ):
            if field in config:
                values[key] = config[field]
        # PORT.speed can be dormant when autoneg is on. It does not
        # substitute for an explicit list of advertised rates.
        auto = values.get("autonegotiation")
        if auto is True or (auto is None and "sonic-advertised-speeds" in config):
            values.pop("speed-mbps", None)
            values["advertisements"] = config.get("sonic-advertised-speeds", [])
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


def _compare_speeds(a, b, issues, reviews, compared):
    """Require a common explicit offer before accepting a negotiation match."""
    offers = []
    for port in (a, b):
        rates = port.get("advertisements")
        if rates is not None:
            if not rates or "all" in rates or port.get("autonegotiation") is not True:
                reviews.add("advertised-speeds-unknown")
                return
        elif (
            "speed-mbps" in port
            and port.get("autonegotiation") is True
            and port.get("profile") in {"nxos", "eos"}
        ):
            rates = [port["speed-mbps"]]
        else:
            reviews.add("advertised-speeds-not-explicit-on-both")
            return
        offers.append(set(rates))
    compared.add("advertised-speeds")
    if not offers[0].intersection(offers[1]):
        issues.add("no-common-advertised-speed")
    reviews.add("negotiated-rate-unverified")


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
    left_profile,
    left,
    right_profile,
    right,
    *,
    left_port=None,
    right_port=None,
    left_flowcontrol=None,
    right_flowcontrol=None,
):
    """Compare saved intent and optional Cisco pause observations without exposing inputs."""
    reviews = {"physical-link-and-negotiated-state-unverified"}
    issues = set()
    compared = set()
    try:
        a = _endpoint(left_profile, left, left_port)
        b = _endpoint(right_profile, right, right_port)
    except (ConfigError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        return EthernetPairResult(False, ("invalid-or-ambiguous-endpoint",), tuple(reviews), ())

    rep_checked = cisco_rep.compare(a, b, issues, reviews, compared)
    for side, profile, settings, text in (
        ("left", left_profile, a, left_flowcontrol),
        ("right", right_profile, b, right_flowcontrol),
    ):
        if text is None:
            continue
        try:
            table = cisco_pause.read_table(profile, settings["port-name"], text)
        except ConfigError:
            issues.add(f"pause-{side}-invalid-observation")
            continue
        settings["observed-pause"] = table
        cisco_pause.compare(side, settings, table, issues, reviews, compared)

    if a.get("enabled") is False or b.get("enabled") is False:
        issues.add("port-administratively-disabled")
    elif "enabled" not in a or "enabled" not in b:
        reviews.add("port-state-not-explicit")
    if a.get("disable-link-detect") or b.get("disable-link-detect"):
        reviews.add("link-detection-disabled")

    for field in ("speed-mbps", "duplex", "autonegotiation"):
        if field == "speed-mbps" and ("advertisements" in a or "advertisements" in b):
            _compare_speeds(a, b, issues, reviews, compared)
            continue
        if field not in a or field not in b or "auto" in (a.get(field), b.get(field)):
            reviews.add(field + "-not-explicit-on-both")
        else:
            compared.add(field)
            if a[field] != b[field]:
                issues.add(field + "-mismatch")

    if "autonegotiation" not in compared:
        modes = [paired_negotiation(port["port-name"], port) for port in (a, b)]
        if None not in modes and modes[0] != modes[1]:
            issues.add("autonegotiation-mismatch")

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
        if "observed-pause" in sender and "observed-pause" in receiver:
            tx = sender["observed-pause"]["send"][1]
            rx = receiver["observed-pause"]["receive"][1]
            if "disagree" not in (tx, rx):
                compared.add("pause-" + direction + "-operational")
                if tx == "on" and rx == "off":
                    issues.add("pause-" + direction + "-active-receiver-disabled")
        elif "desired" in (sender.get("send-pause"), receiver.get("receive-pause")):
            reviews.add("pause-" + direction + "-negotiation-unverified")
        if "send-pause" in sender and "receive-pause" in receiver:
            if "desired" not in (sender["send-pause"], receiver["receive-pause"]):
                compared.add("pause-" + direction)
            if sender["send-pause"] is True and receiver["receive-pause"] is False:
                issues.add("pause-" + direction + "-receiver-disabled")
        elif "send-pause" in sender or "receive-pause" in receiver:
            reviews.add("pause-" + direction + "-incomplete")

    # An automatic or absent speed leaves the essential rate comparison open.
    mtu_checked = _compare_mtu(left_profile, a, right_profile, b, issues, reviews, compared)
    vlans_checked = _compare_vlans(a, b, issues, reviews, compared)
    rate_checked = bool(compared & {"speed-mbps", "advertised-speeds"})
    passed = mtu_checked and vlans_checked and rep_checked and not issues and rate_checked
    return EthernetPairResult(
        passed, tuple(sorted(issues)), tuple(sorted(reviews)), tuple(sorted(compared))
    )
