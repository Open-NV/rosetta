"""Opt-in closed-world checks for references between modeled objects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .model import ROOT, ConfigError
from .model import validate as validate_model


@dataclass(frozen=True, order=True)
class ReferenceIssue:
    """A safe unresolved-reference result with no supplied name or value."""

    code: str
    item: int


def check_references(
    candidate: dict[str, Any], *, implicit_vrfs: tuple[str, ...] = ()
) -> tuple[ReferenceIssue, ...]:
    """Validate a candidate and return unresolved references in the closed world.

    Only definitions present in this candidate count as resolved. Callers that
    intentionally rely on definitions in other files should use ordinary
    ``model.validate`` instead, or combine those files before calling here.
    Results and errors contain static categories and one-based item positions,
    never configuration names, addresses, or other supplied values.
    """
    device = validate_model(candidate)[ROOT]
    if not isinstance(implicit_vrfs, tuple) or not all(
        isinstance(v, str) and v for v in implicit_vrfs
    ):
        raise ConfigError("Invalid implicit VRF names")
    issues: set[ReferenceIssue] = set()

    def ref(code: str, position: int, exists: bool) -> None:
        if not exists:
            issues.add(ReferenceIssue(code, position))

    instances = device.get("network-instances", {}).get("network-instance", [])
    vrfs = {row["config"]["name"] for row in instances} | set(implicit_vrfs)
    interfaces = device.get("interfaces", {}).get("interface", [])
    interface_names = {row["name"] for row in interfaces}
    routing = device.get("routing", {})
    policy = device.get("routing-policy", {})

    route_maps = {row["name"] for row in policy.get("route-map", [])}
    route_policies = {row["name"] for row in policy.get("route-policy", [])}
    prefix_lists = {(row["family"], row["name"]) for row in policy.get("prefix-list", [])}
    prefix_sets = {row["name"] for row in policy.get("prefix-set", [])}
    bgp_filters = {(row["kind"], row["name"]) for row in policy.get("bgp-filter", [])}
    acl_definitions = {
        (row["platform"], row["family"], row["name"])
        for row in device.get("access-lists", {}).get("cli-acl", [])
    }

    system = device.get("system", {}).get("config", {})
    if "ios-netconf" in system:
        ref("ios-netconf-ssh-version", 1, system.get("ssh-version") == 2)
        service = system["ios-netconf"]
        if "access-list" in service:
            ref(
                "ios-netconf-acl",
                1,
                any(
                    row["platform"] == "ios"
                    and row["type"] == "standard"
                    and row.get("numbered")
                    and row["name"] == str(service["access-list"])
                    for row in device.get("access-lists", {}).get("cli-acl", [])
                ),
            )

    access = device.get("local-access", {})
    groups = {r["name"] for r in access.get("operator-group", [])}
    for index, user in enumerate(access.get("operator-membership", []), 1):
        ref("operator-group", index, set(user["group"]) <= groups)

    bfd = routing.get("bfd", {}).get("setting", [])
    profiles = {r["name"] for r in bfd if r["kind"] == "named-profile"}
    for index, row in enumerate(bfd, 1):
        if "profile-name" in row:
            ref("bfd-profile", index, row["profile-name"] in profiles)
        if "source-interface" in row:
            ref("bfd-source-interface", index, row["source-interface"] in interface_names)
        if "vrf" in row:
            ref("bfd-vrf", index, row["vrf"] in vrfs)

    translation = device.get("nat44", {})
    pools = {r["name"] for r in translation.get("address-pool", [])}
    for index, mapping in enumerate(translation.get("dynamic-mapping", []), 1):
        ref(
            "nat-access-list",
            index,
            (translation["profile"], "ipv4", mapping["access-list"]) in acl_definitions,
        )
        if "pool" in mapping:
            ref("nat-address-pool", index, mapping["pool"] in pools)
        if "interface" in mapping:
            ref("nat-egress-interface", index, mapping["interface"] in interface_names)
    for index, binding in enumerate(translation.get("binding", []), 1):
        ref("nat-address-pool", index, binding["pool"] in pools)
    for index, rule in enumerate(translation.get("translation-rule", []), 1):
        for key in ("inbound-interface", "outbound-interface"):
            if key in rule:
                ref("nat-interface", index, rule[key] in interface_names)
    for index, service in enumerate(translation.get("cgn-service", []), 1):
        for mapping in service["vrf-map"]:
            for key in ("inside-vrf", "outside-vrf"):
                ref("nat-" + key, index, mapping[key] in vrfs)

    position = 0
    for route_map in policy.get("route-map", []):
        for statement in route_map.get("statement", []):
            position += 1
            for field, family in (
                ("match-ipv4-prefix-list", "ipv4"),
                ("match-ipv6-prefix-list", "ipv6"),
            ):
                if field in statement:
                    ref(
                        "route-map-prefix-list",
                        position,
                        (family, statement[field]) in prefix_lists,
                    )
            for field, kind in (("match-community", "community"), ("match-as-path", "as-path")):
                if field in statement:
                    ref("route-map-bgp-filter", position, (kind, statement[field]) in bgp_filters)

    for index, row in enumerate(policy.get("route-policy", []), start=1):
        if "prefix-set-ref" in row:
            ref("route-policy-prefix-set", index, row["prefix-set-ref"] in prefix_sets)

    bgp = routing.get("bgp", {})
    for index, row in enumerate(bgp.get("peer-templates", {}).get("definition", []), start=1):
        config = row["config"]
        for field in ("route-map-in", "route-map-out"):
            if field in config:
                ref("bgp-template-route-map", index, config[field] in route_maps)
        if "update-source" in config:
            ref("bgp-template-source-interface", index, config["update-source"] in interface_names)
    for index, family in enumerate(bgp.get("afi-safi", []), start=1):
        if selection := family.get("path-selection", {}).get("selection-policy"):
            ref("bgp-add-path-policy", index, selection in route_policies)
        if "redistribute-omp-route-map" in family:
            ref("bgp-route-map", index, family["redistribute-omp-route-map"] in route_maps)
        for peer in family.get("peer", []):
            for field in ("route-map-in", "route-map-out"):
                if field in peer.get("config", {}):
                    ref("bgp-route-map", index, peer["config"][field] in route_maps)
    for index, family in enumerate(bgp.get("vrf-afi-safi", []), start=1):
        ref("bgp-vrf", index, family["vrf"] in vrfs)
        if "redistribute-omp-route-map" in family:
            ref("bgp-route-map", index, family["redistribute-omp-route-map"] in route_maps)
        for peer in family.get("neighbor", []):
            for field in ("route-map-in", "route-map-out"):
                if field in peer.get("config", {}):
                    ref("bgp-route-map", index, peer["config"][field] in route_maps)
    for index, peer in enumerate(bgp.get("neighbor", []), start=1):
        for field in ("route-map-in", "route-map-out"):
            controls = peer["config"].get("peer-controls", {})
            if field in controls:
                ref("bgp-neighbor-route-map", index, controls[field] in route_maps)
        for family in peer.get("neighbor-afi-safi", []):
            config = family.get("config", {})
            if family["profile"] == "iosxr":
                for field in ("route-policy-in", "route-policy-out"):
                    if field in config:
                        ref("bgp-route-policy", index, config[field] in route_policies)
            else:
                for field in ("route-map-in", "route-map-out"):
                    if field in config:
                        ref("bgp-route-map", index, config[field] in route_maps)

    aaa = device.get("aaa-servers", {})
    configured = {server["protocol"] for server in aaa.get("server", [])}
    for index, row in enumerate(aaa.get("method-list", []), 1):
        if row["profile"] in {"ios", "iosxe"}:
            ref("aaa-new-model", index, aaa.get("enabled") is True)
        for method in row["method"]:
            if method in {"group radius", "radius"}:
                ref("aaa-radius-servers", index, "radius" in configured)
            if method == "group tacacs+":
                ref("aaa-tacacs-servers", index, "tacacs-plus" in configured)
            if method == "ldap":
                ref("aaa-ldap-servers", index, False)
    for section in ("server", "group"):
        for index, row in enumerate(device.get("aaa-servers", {}).get(section, []), start=1):
            if "vrf" in row:
                ref("aaa-" + section + "-vrf", index, row["vrf"] in vrfs)

    vlans = {r["vlan-id"] for r in device.get("vlans", {}).get("vlan", [])}
    for index, mapping in enumerate(
        device.get("overlays", {}).get("nvgre", {}).get("nvgre-map", []), 1
    ):
        ref("nvgre-vlan", index, mapping["vlan-id"] in vlans)
    policies = {r["name"] for r in device.get("macsec", {}).get("policy", [])}
    for index, interface in enumerate(interfaces, start=1):
        config = interface["config"]
        if source := config.get("ip-tunnel", {}).get("source-interface"):
            ref("gre-source-interface", index, source in interface_names)
        if "macsec" in config:
            ref("interface-macsec-policy", index, config["macsec"]["policy"] in policies)
        if "vyos-macsec" in config:
            ref(
                "macsec-source-interface",
                index,
                config["vyos-macsec"]["source-interface"] in interface_names,
            )
        if "vrf" in config:
            ref("interface-vrf", index, config["vrf"] in vrfs)
        for access_group in config.get("access-group", []):
            ref(
                "interface-acl",
                index,
                (access_group["platform"], access_group["family"], access_group["name"])
                in acl_definitions,
            )
        if "ospfv2" in config and "process" in config["ospfv2"]:
            process_ids = {row["id"] for row in routing.get("ospfv2-process", [])}
            ref("interface-ospfv2-process", index, config["ospfv2"]["process"] in process_ids)
        if "ospfv3" in config and "process" in config["ospfv3"]:
            process_ids = {row["id"] for row in routing.get("ospfv3-process", [])}
            ref("interface-ospfv3-process", index, config["ospfv3"]["process"] in process_ids)

    for index, row in enumerate(routing.get("vrf-static-route", []), start=1):
        ref("static-route-vrf", index, row["vrf"] in vrfs)

    protection = device.get("l2-protection", {})
    for index, vlan in enumerate(protection.get("dhcp-vlan", []), start=1):
        ref("snooping-vlan", index, vlan in vlans)
    for index, row in enumerate(device.get("dhcpv6", {}).get("relay", []), start=1):
        if row["profile"] not in {"sonic", "vyos"}:
            ref("dhcpv6-relay-interface", index, row["interface"] in interface_names)
        if "server-vrf" in row:
            ref("dhcpv6-server-vrf", index, row["server-vrf"] in vrfs)
        if "outgoing-interface" in row:
            ref("dhcpv6-outgoing-interface", index, row["outgoing-interface"] in interface_names)
        for item in row.get("upstream", []):
            ref("dhcpv6-upstream-interface", index, item["interface"] in interface_names)

    relay = device.get("dhcp-relay", {}).get("relay", [])
    for index, row in enumerate(relay, start=1):
        if row.get("interface") != "service":
            ref("dhcp-relay-interface", index, row.get("interface") in interface_names)
        for field, code in (
            ("interface-vrf", "dhcp-relay-vrf"),
            ("server-vrf", "dhcp-relay-vrf"),
        ):
            if field in row:
                ref(code, index, row[field] in vrfs)
        for field, code in (
            ("source-interface", "dhcp-relay-source-interface"),
            ("listen-interface", "dhcp-relay-listen-interface"),
            ("upstream-interface", "dhcp-relay-upstream-interface"),
        ):
            values = (
                row.get(field, [])
                if isinstance(row.get(field), list)
                else [row[field]]
                if field in row
                else []
            )
            for value in values:
                ref(code, index, value in interface_names)

    for index, row in enumerate(
        device.get("system", {}).get("config", {}).get("scoped-resolver", []), start=1
    ):
        ref("resolver-vrf", index, row["vrf"] in vrfs)

    return tuple(sorted(issues))


def require_resolved(
    candidate: dict[str, Any], *, implicit_vrfs: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Return a normally validated candidate or raise a value-free reference error."""
    issues = check_references(candidate, implicit_vrfs=implicit_vrfs)
    if issues:
        codes = ", ".join(sorted({issue.code for issue in issues}))
        raise ConfigError(f"Unresolved local references: {codes}") from None
    return validate_model(candidate)
