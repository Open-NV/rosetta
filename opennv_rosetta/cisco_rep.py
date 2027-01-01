"""Cisco Resilient Ethernet Protocol settings on IOS and standalone IOS XE."""

import re
from collections import defaultdict

from .model import ConfigError
from .switching import compact, expand

PORT = r"(?:(?:Fast|Gigabit|TenGigabit)Ethernet[0-9]+(?:/[0-9]+){1,3}|Port-channel[1-9][0-9]{0,3})"
PROFILES = {"ios", "iosxe"}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or conflicting Cisco REP settings")


def _ranges(raw, *, segments=False):
    values = expand(raw)
    _require(values and (not segments or max(values) <= 1024))
    return compact(values)


def _decode(profile, command):
    if m := re.fullmatch(
        r"rep segment ([1-9][0-9]{0,3})(?: (edge)( no-neighbor)?( primary)?)?( preferred)?",
        command,
    ):
        role = "primary" if m[4] else "secondary" if m[2] else "internal"
        result = {"segment-id": int(m[1]), "role": role}
        if m[3]:
            result["no-neighbor"] = True
        if m[5]:
            result["preferred"] = True
        return result
    if command == "rep stcn stp":
        return {"notify-stp": True}
    if m := re.fullmatch(r"rep stcn segment ([0-9,-]+)", command):
        return {"notify-segments": _ranges(m[1], segments=True)}
    if m := re.fullmatch(rf"rep stcn interface ({PORT})", command, re.IGNORECASE):
        return {"notify-interface": m[1]}
    if m := re.fullmatch(
        r"rep block port (preferred|-?[1-9][0-9]{0,2}|(?:id )?[0-9a-fA-F]{16}) vlan (all|[0-9,-]+)",
        command,
    ):
        which = m[1]
        block = {"vlans": _ranges(m[2])}
        if which == "preferred":
            block["preferred"] = True
        elif len(which) >= 16:
            if which.startswith("id "):
                block["port-id"] = which[3:]
            else:
                _require(profile == "ios")
                block["port-id"] = which
                block["omit-id-keyword"] = True
        else:
            block["offset"] = int(which)
        return {"block": block}
    for token, leaf in (
        ("preempt delay", "preempt-delay-s"),
        ("lsl-retries", "lsl-retries"),
        ("lsl-age-timer", "lsl-age-ms"),
    ):
        if m := re.fullmatch(rf"rep {token} ([1-9][0-9]{{0,4}})", command):
            _require(token != "lsl-retries" or profile == "iosxe")
            return {leaf: int(m[1])}
    raise ConfigError("Unsupported Cisco REP command")


def consume(profile, command, cfg):
    if profile not in PROFILES or not command.startswith("rep "):
        return False
    fields = _decode(profile, command)
    data = cfg.setdefault("rep", {"profile": profile})
    if profile == "iosxe" and "block" in data and "block" in fields:
        # IOS XE appends VLANs for the same alternate. Never combine targets.
        before, after = data["block"].copy(), fields["block"].copy()
        left, right = expand(before.pop("vlans")), expand(after.pop("vlans"))
        _require(before == after and left.isdisjoint(right))
        data["block"]["vlans"] = compact(left | right)
    else:
        _require(data.keys().isdisjoint(fields))
        data.update(fields)
    return True


def lines(data):
    cmd = f"rep segment {data['segment-id']}"
    if data["role"] != "internal":
        cmd += " edge"
        if data.get("no-neighbor"):
            cmd += " no-neighbor"
        if data["role"] == "primary":
            cmd += " primary"
    if data.get("preferred"):
        cmd += " preferred"
    yield cmd
    if data.get("notify-stp"):
        yield "rep stcn stp"
    if "notify-segments" in data:
        yield "rep stcn segment " + data["notify-segments"]
    if "notify-interface" in data:
        yield "rep stcn interface " + data["notify-interface"]
    if block := data.get("block"):
        if "port-id" in block:
            target = ("" if block.get("omit-id-keyword") else "id ") + block["port-id"]
        elif "offset" in block:
            target = str(block["offset"])
        else:
            target = "preferred"
        yield f"rep block port {target} vlan {block['vlans']}"
    for leaf, keyword in (
        ("lsl-retries", "lsl-retries"),
        ("lsl-age-ms", "lsl-age-timer"),
        ("preempt-delay-s", "preempt delay"),
    ):
        if leaf in data:
            yield f"rep {keyword} {data[leaf]}"


def validate(name, cfg):
    data = cfg["rep"]
    _require(re.fullmatch(PORT, name, re.IGNORECASE))
    if name.lower().startswith("port-channel") and data["profile"] == "ios":
        _require(int(name[len("Port-channel") :]) <= 48)
    _require(cfg.get("mode", "trunk") == "trunk" and not cfg.get("routed"))
    _require(
        not {"access-vlan", "address", "dtp-mode", "dot1q", "aggregate-id", "channel-group"}
        & cfg.keys()
    )
    if data["role"] == "internal":
        _require(
            not {"no-neighbor", "notify-stp", "notify-interface", "notify-segments"} & data.keys()
        )
    if data["role"] != "primary":
        _require("block" not in data and "preempt-delay-s" not in data)
    if "lsl-age-ms" in data and data["profile"] == "ios":
        age = data["lsl-age-ms"]
        _require(age >= 3000 and age % 40 == 0)
    rebuilt = {}
    for line in lines(data):
        consume(data["profile"], line, rebuilt)
    _require(rebuilt.get("rep") == data)


def review(system, configs):
    """A fragment can omit the rest of the ring. Avoid inferring remote roles."""
    issues = set()
    groups = defaultdict(list)
    admin = system.get("ethernet", {}).get("rep-admin-vlan")
    for cfg in configs:
        if "rep" not in cfg:
            continue
        data = cfg["rep"]
        groups[data["segment-id"]].append(data)
        if cfg.get("mode") != "trunk":
            issues.add("rep-trunk-mode-not-explicit")
        if "trunk-allowed" in cfg:
            allowed = expand(cfg["trunk-allowed"])
            if admin is not None and admin not in allowed:
                issues.add("rep-admin-vlan-outside-trunk-review-required")
            if "block" in data and data["block"]["vlans"] != "all":
                if not expand(data["block"]["vlans"]) <= allowed:
                    issues.add("rep-block-vlans-outside-trunk")
        if "preempt-delay-s" in data and "block" not in data:
            issues.add("rep-preempt-without-local-block-policy")
    if groups or admin is not None:
        issues.add("rep-hardware-and-segment-topology-review-required")
    for members in groups.values():
        if len(members) > 2:
            issues.add("rep-more-than-two-local-segment-ports")
        if len({m["role"] == "internal" for m in members}) > 1:
            issues.add("rep-mixed-local-edge-and-internal-ports")
        for role in ("primary", "secondary"):
            if sum(m["role"] == role for m in members) > 1:
                issues.add(f"rep-multiple-local-{role}-edges")
    return issues


def compare(left, right, issues, reviews, compared):
    """Check explicit settings on a direct Ethernet link, not an entire ring."""
    a, b = left.get("rep"), right.get("rep")
    if not a and not b:
        return True
    reviews.add("rep-topology-and-failover-unverified")
    if not a or not b:
        if not (a or b).get("no-neighbor"):
            reviews.add("rep-peer-membership-not-explicit")
            return False
        reviews.add("rep-no-neighbor-boundary")
        return True
    if a.get("no-neighbor") or b.get("no-neighbor"):
        issues.add("rep-no-neighbor-facing-rep-port")
        return False
    compared.add("rep-segment-id")
    if a["segment-id"] != b["segment-id"]:
        issues.add("rep-segment-id-mismatch")
    elif a["role"] == b["role"] != "internal":
        reviews.add("rep-duplicate-edge-role-review-required")
    if "lsl-age-ms" in a and "lsl-age-ms" in b:
        compared.add("rep-lsl-age-ms")
        if a["lsl-age-ms"] != b["lsl-age-ms"]:
            issues.add("rep-lsl-age-mismatch")
    elif "lsl-age-ms" in a or "lsl-age-ms" in b:
        reviews.add("rep-lsl-age-not-explicit-on-both")
    if "rep-admin-vlan" in left and "rep-admin-vlan" in right:
        compared.add("rep-admin-vlan")
        if left["rep-admin-vlan"] != right["rep-admin-vlan"]:
            issues.add("rep-admin-vlan-mismatch")
    else:
        reviews.add("rep-admin-vlan-not-explicit-on-both")
    return "rep-admin-vlan" in compared and ("lsl-age-ms" in a) == ("lsl-age-ms" in b)
