"""Offline compatibility checks for two managed IOS XE P2P L2VPN endpoints."""

from __future__ import annotations

from dataclasses import dataclass

from .model import ROOT, ConfigError
from .parsers import parse

PROFILE = "iosxe_sdwan"


@dataclass(frozen=True)
class SdwanPairResult:
    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


@dataclass(frozen=True)
class _Service:
    instance_id: int
    vc_id: int
    service_instance: int
    vlan_id: int
    peer_protocols: tuple[str, ...]
    remote_site: int

    @property
    def identity(self) -> tuple[int, int, int]:
        return (self.instance_id, self.vc_id, self.service_instance)


def _invalid(side: str) -> SdwanPairResult:
    return SdwanPairResult(
        False,
        (f"{side}-configuration-invalid-or-incomplete",),
        ("controller-deployment-not-tested", "forwarding-not-tested"),
    )


def _endpoint(text: str, local_site: int) -> tuple[_Service, ...]:
    tree = parse(PROFILE, text)
    device = tree[ROOT]
    observed_site = device.get("sd-wan", {}).get("config", {}).get("site-id")
    if observed_site is not None and observed_site != local_site:
        raise ConfigError("Conflicting managed site identity")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    l2vpn = device.get("sdwan-l2vpn")
    if not isinstance(l2vpn, dict):
        raise ConfigError("Incomplete managed L2VPN endpoint")
    instances = l2vpn.get("sdwan-l2vpn-instance")
    bridges = l2vpn.get("sdwan-bridge")
    if not isinstance(instances, list) or not instances:
        raise ConfigError("Incomplete managed L2VPN endpoint")
    if not isinstance(bridges, list) or not bridges:
        raise ConfigError("Incomplete managed L2VPN endpoint")

    # parse() has validated references and uniqueness inside each endpoint.
    controls = {}
    for row in instances:
        if row["mode"] != "point-to-point":
            raise ConfigError("Unsupported managed L2VPN mode")
        controls[row["id"]] = tuple(row.get("control", {}).get("protocol", ()))

    services: list[_Service] = []
    used_instances: set[int] = set()
    for row in bridges:
        instance_id = row["instance-id"]
        if ports[row["interface"]].get("enabled") is False:
            raise ConfigError("Managed L2VPN attachment is disabled")
        if row["homing"] != "single-homing":
            raise ConfigError("Unsupported managed L2VPN homing mode")
        remote_site = row["remote-site"]
        if remote_site == local_site:
            raise ConfigError("Invalid managed L2VPN site pairing")
        service = _Service(
            instance_id=instance_id,
            vc_id=row["vc-id"],
            service_instance=row["service-instance"],
            vlan_id=row["vlan-id"],
            peer_protocols=controls[instance_id],
            remote_site=remote_site,
        )
        used_instances.add(instance_id)
        services.append(service)
    if used_instances != set(controls):
        raise ConfigError("Unbound managed L2VPN instance")
    return tuple(sorted(services, key=lambda item: item.identity))


def check_sdwan_pair(left: str, right: str, left_site: int, right_site: int) -> SdwanPairResult:
    """Check reciprocal, explicit P2P service intent without exposing config values."""
    reviews = {"controller-deployment-not-tested", "forwarding-not-tested"}
    if (
        type(left_site) is not int
        or type(right_site) is not int
        or not 0 <= left_site <= 4294967295
        or not 0 <= right_site <= 4294967295
        or left_site == right_site
    ):
        return SdwanPairResult(
            False, ("site-identifiers-invalid-or-not-distinct",), tuple(sorted(reviews))
        )
    if not isinstance(left, str) or not isinstance(right, str):
        return SdwanPairResult(False, ("configuration-input-invalid",), tuple(sorted(reviews)))
    try:
        a = _endpoint(left, left_site)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        return _invalid("left")
    try:
        b = _endpoint(right, right_site)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        return _invalid("right")

    issues: set[str] = set()
    amap = {item.identity: item for item in a}
    bmap = {item.identity: item for item in b}
    if set(amap) != set(bmap):
        issues.add("service-set-mismatch")
    else:
        for identity in sorted(amap):
            lhs = amap[identity]
            rhs = bmap[identity]
            if lhs.remote_site != right_site or rhs.remote_site != left_site:
                issues.add("remote-site-not-reciprocal")
            if lhs.vlan_id != rhs.vlan_id:
                issues.add("tagged-vlan-mismatch")
            if lhs.peer_protocols != rhs.peer_protocols:
                issues.add("control-protocol-asymmetry")

    return SdwanPairResult(not issues, tuple(sorted(issues)), tuple(sorted(reviews)))
