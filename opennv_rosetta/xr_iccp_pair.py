"""Offline checks for a pair of ASR 9000 Ethernet mLACP attachment points.

This deliberately narrow design uses directly connected LDP endpoints on
one routed Ethernet backbone and the same Bundle-Ether numbers at both ends.
"""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Interface

from .model import ROOT, ConfigError
from .parsers import parse
from .references import check_references
from .xr_bundle import is_member


@dataclass(frozen=True)
class IccpPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


@dataclass(frozen=True)
class _Peer:
    backbone: IPv4Interface
    backbone_mtu: int | None
    group: dict
    bundles: dict


@dataclass(frozen=True)
class _Bundle:
    mac: str
    mtu: int | None
    wait_while: int
    suppress_flaps: int
    non_revertive: bool | None
    minimum_active: int | None
    maximum_active: int | None
    hot_standby: bool
    minimum_active_bandwidth: int | None


_REVIEWS = (
    "verify-hardware-and-release",
    "verify-ldp-reachability-and-iccp-synchronization",
    "verify-dual-homed-device-partner-priorities-and-timers",
    "verify-isolation-failover-and-recovery-with-traffic",
)


def _require(check, code):
    if not check:
        raise _Incomplete(code)


class _Incomplete(Exception):
    """Only fixed, non-sensitive diagnostic categories enter a result."""


def _endpoint(text):
    if not isinstance(text, str):
        raise _Incomplete("invalid-configuration")
    model = parse("iosxr", text)
    device = model[ROOT]
    _require(
        set(device) <= {"xr-iccp", "mpls", "interfaces"}
        and {"xr-iccp", "mpls", "interfaces"} <= set(device),
        "unsupported-device-service",
    )
    iccp = device.get("xr-iccp", {})
    _require(
        set(iccp) == {"profile", "iccp-group"} and iccp.get("profile") == "iosxr",
        "unsupported-iccp-setting",
    )
    groups = iccp.get("iccp-group", [])
    _require(len(groups) == 1, "requires-one-iccp-group")
    group = groups[0]
    _require(
        "id" in group
        and set(group)
        <= {
            "id",
            "member-neighbor",
            "backbone-interface",
            "isolation-recovery-delay",
            "system-mac",
            "system-priority",
            "node",
        },
        "unsupported-iccp-setting",
    )
    _require(
        {"member-neighbor", "system-mac", "system-priority", "node"} <= group.keys(),
        "incomplete-iccp-identity",
    )
    interfaces = device.get("interfaces", {})
    _require(set(interfaces) == {"interface"}, "unsupported-interface-state")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    core = group.get("backbone-interface", [])
    _require(len(core) == 1 and core[0] in ports, "requires-one-backbone")
    link = ports[core[0]]
    _require(
        link.get("enabled") is True and "vrf" not in link and len(link.get("address", [])) == 1,
        "requires-enabled-global-backbone",
    )
    _require(
        "xr-frame-mtu" not in link
        or (type(link["xr-frame-mtu"]) is int and 64 <= link["xr-frame-mtu"] <= 65535),
        "invalid-backbone-mtu",
    )
    try:
        peer = IPv4Interface(link["address"][0])
    except ValueError:
        raise _Incomplete("backbone-ipv4-required") from None
    _require(
        peer.network.prefixlen in (30, 31)
        and (
            peer.network.prefixlen == 31
            or peer.ip not in {peer.network.network_address, peer.network.broadcast_address}
        ),
        "backbone-address-invalid",
    )
    labels = device.get("mpls", {})
    _require(
        set(labels) == {"profile", "ldp-enabled", "router-id", "interface"}
        and labels.get("profile") == "iosxr"
        and labels.get("ldp-enabled") is True
        and labels.get("router-id") == str(peer.ip)
        and labels.get("interface") == [{"name": core[0], "ldp-enabled": True}],
        "backbone-ldp-identity",
    )
    bundles = {}
    bundle_macs = set()
    for name, cfg in ports.items():
        if name == core[0]:
            _require(
                set(cfg) <= {"name", "address", "enabled", "xr-frame-mtu"}
                and cfg.get("enabled") is True
                and "vrf" not in cfg
                and len(cfg.get("address", [])) == 1
                and (
                    "xr-frame-mtu" not in cfg
                    or (type(cfg["xr-frame-mtu"]) is int and 64 <= cfg["xr-frame-mtu"] <= 65535)
                ),
                "unsupported-backbone-service",
            )
            continue
        if not name.startswith("Bundle-Ether") and not is_member(name):
            raise _Incomplete("unsupported-interface")
        if name.startswith("Bundle-Ether"):
            bundle = cfg.get("iosxr-bundle", {})
            _require(
                set(cfg) <= {"name", "iosxr-bundle", "enabled", "xr-frame-mtu"}
                and cfg.get("enabled") is True,
                "unsupported-bundle-service",
            )
            _require(
                set(bundle)
                <= {
                    "profile",
                    "mac-address",
                    "mlacp-iccp-group",
                    "mlacp-port-priority",
                    "wait-while",
                    "lacp-switchover-suppress-flaps",
                    "minimum-active-links",
                    "maximum-active-links",
                    "hot-standby",
                    "lacp-non-revertive",
                    "minimum-active-bandwidth",
                },
                "unsupported-bundle-setting",
            )
            _require(
                bundle.get("profile") == "iosxr" and bundle.get("mlacp-iccp-group") == group["id"],
                "bundle-group-binding",
            )
            _require(
                {
                    "mac-address",
                    "mlacp-port-priority",
                    "wait-while",
                    "lacp-switchover-suppress-flaps",
                }
                <= bundle.keys()
                and bundle["lacp-switchover-suppress-flaps"] > bundle["wait-while"],
                "bundle-timer-policy",
            )
            _require(
                "xr-frame-mtu" not in cfg
                or (type(cfg["xr-frame-mtu"]) is int and 64 <= cfg["xr-frame-mtu"] <= 65535),
                "invalid-bundle-mtu",
            )
            bundle_id = int(name.removeprefix("Bundle-Ether"))
            mac = bundle["mac-address"]
            _require(mac not in bundle_macs and mac != group["system-mac"], "duplicate-mlacp-mac")
            bundle_macs.add(mac)
            members = [
                row
                for port, row in ports.items()
                if is_member(port) and row.get("channel-group", {}).get("id") == bundle_id
            ]
            _require(
                members
                and all(
                    set(row) <= {"name", "channel-group", "enabled"}
                    and row.get("enabled") is True
                    and row["channel-group"].get("mode") == "active"
                    and set(row["channel-group"]) <= {"id", "mode"}
                    for row in members
                ),
                "requires-active-lacp-members",
            )
            _require(
                len(members) >= bundle.get("minimum-active-links", 1),
                "insufficient-member-links",
            )
            bundles[bundle_id] = _Bundle(
                mac,
                cfg.get("xr-frame-mtu"),
                bundle["wait-while"],
                bundle["lacp-switchover-suppress-flaps"],
                bundle.get("lacp-non-revertive"),
                bundle.get("minimum-active-links"),
                bundle.get("maximum-active-links"),
                bundle.get("hot-standby", False),
                bundle.get("minimum-active-bandwidth"),
            )
            continue
        _require(
            set(cfg) <= {"name", "channel-group", "enabled"}
            and cfg.get("enabled") is True
            and "channel-group" in cfg
            and set(cfg.get("channel-group", {})) <= {"id", "mode"},
            "unsupported-member-service",
        )
    _require(bundles, "no-bound-mlacp-bundle")
    member_ids = {
        cfg["channel-group"]["id"]
        for name, cfg in ports.items()
        if is_member(name) and "channel-group" in cfg
    }
    _require(member_ids == set(bundles), "orphan-or-unbound-member")
    _require(not check_references(model), "unresolved-references")
    return _Peer(peer, link.get("xr-frame-mtu"), group, bundles)


def check_xr_iccp_pair(left: str, right: str) -> IccpPairResult:
    """Check the explicit local design, returning no supplied text in results."""
    failures = set()
    peers = []
    for side, text in (("left", left), ("right", right)):
        try:
            peers.append(_endpoint(text))
        except _Incomplete as exc:
            failures.add(f"{side}-{exc}")
        except (
            ConfigError,
            TypeError,
            ValueError,
            KeyError,
            IndexError,
            AttributeError,
            RecursionError,
        ):
            failures.add(f"{side}-invalid-configuration")
    if not failures:
        a, b = peers
        if a.backbone.network != b.backbone.network or a.backbone.ip == b.backbone.ip:
            failures.add("backbone-subnet-or-endpoint-mismatch")
        if a.backbone_mtu != b.backbone_mtu:
            failures.add("backbone-mtu-mismatch")
        if a.group["member-neighbor"] != str(b.backbone.ip) or b.group["member-neighbor"] != str(
            a.backbone.ip
        ):
            failures.add("nonreciprocal-ldp-peers")
        if a.group["node"] == b.group["node"]:
            failures.add("duplicate-mlacp-node")
        for key in ("id", "system-mac", "system-priority"):
            if a.group[key] != b.group[key]:
                failures.add(f"iccp-{key}-mismatch")
        if a.bundles.keys() != b.bundles.keys():
            failures.add("mlacp-bundle-set-mismatch")
        for key in a.bundles.keys() & b.bundles.keys():
            if a.bundles[key].mac != b.bundles[key].mac:
                failures.add("bundle-mac-mismatch")
            left_bundle, right_bundle = a.bundles[key], b.bundles[key]
            if left_bundle.mtu != right_bundle.mtu:
                failures.add("bundle-mtu-mismatch")
            if left_bundle.minimum_active_bandwidth != right_bundle.minimum_active_bandwidth:
                failures.add("bundle-minimum-active-bandwidth-mismatch")
            if (
                left_bundle.wait_while != right_bundle.wait_while
                or left_bundle.suppress_flaps != right_bundle.suppress_flaps
                or left_bundle.non_revertive != right_bundle.non_revertive
                or left_bundle.minimum_active != right_bundle.minimum_active
                or left_bundle.maximum_active != right_bundle.maximum_active
                or left_bundle.hot_standby != right_bundle.hot_standby
            ):
                failures.add("bundle-policy-mismatch")
        if a.group.get("isolation-recovery-delay") != b.group.get("isolation-recovery-delay"):
            failures.add("iccp-isolation-delay-mismatch")
    return IccpPairResult(not failures, tuple(sorted(failures)), _REVIEWS)
