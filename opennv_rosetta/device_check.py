"""Offline full-device checks. Results omit configuration, paths and supplied identifiers."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from ipaddress import ip_interface

from . import (
    acl,
    bgp_paths,
    catalyst_access,
    cisco_licensing,
    cisco_rep,
    control_plane_rates,
    eos_dcbx,
    ethernet,
    ios_instant_access,
    iox,
    managed_policy,
    managed_services,
    managed_sig,
    nat64_checks,
    nxos_fex,
    resource_controls,
    sdwan_bootstrap,
    sonic,
    sonic_dhcp_checks,
    sonic_dialout,
    sonic_features,
    sonic_hft,
    sonic_management,
    sonic_mux,
    sonic_ops,
    sonic_paths,
    sonic_resolver,
    vyos_bridge,
    vyos_firewall_base,
    vyos_ipsec,
    vyos_management,
    vyos_monitoring,
    vyos_ntp,
    vyos_offload,
    vyos_paths,
    vyos_wireguard,
    xe_sd_routing,
    xe_utd,
    xr_etree,
)
from .model import PLATFORMS, ROOT, ConfigError, datamodel
from .native import decode_json, inspect
from .parsers import parse
from .references import ReferenceIssue, check_references
from .render import normalized, translate
from .route_map import origin_maps
from .sonic_frr import check_ospf_template
from .xr_bundle import has_profile_bound_bundle


@dataclass(frozen=True)
class InputCheck:
    statements: int
    round_trip: bool
    issues: tuple[str, ...]
    unresolved: tuple[ReferenceIssue, ...]

    @property
    def passed(self):
        return self.round_trip and not self.issues and not self.unresolved


@dataclass(frozen=True)
class DeviceCheck:
    platform: str
    candidate: InputCheck
    readback: InputCheck | None
    comparison: str
    passed_offline_checks: bool
    changed_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Snapshot:
    """Compare canonical CONFIG_DB for SONiC and the normalized model elsewhere."""

    comparison_key: dict | str = field(repr=False)
    model: dict = field(compare=False, repr=False)


def _changed_fields(left, right):
    """Report only schema paths, never identifiers, configuration values or list positions."""
    changed = set()

    def visit(node, path, a, b):
        if a == b:
            return
        if not isinstance(a, dict) or not isinstance(b, dict):
            # Ordered lists stay intact. A reordering can change policy behavior.
            changed.add(path)
            return
        for key in a.keys() | b.keys():
            if isinstance(key, tuple):
                # normalized() indexes unordered lists by their potentially sensitive keys.
                child, next_path = node, path
            else:
                child = node.get_data_child(key, node.ns)
                if child is None:
                    if a.get(key) != b.get(key):
                        changed.add(path)
                    continue
                next_path = f"{path}/{child.name}" if path else child.name
            if key not in a or key not in b:
                changed.add(next_path)
            else:
                visit(child, next_path, a[key], b[key])

    root = datamodel().schema.get_data_child("device", "opennv-rosetta")
    visit(root, "", left.model[ROOT], right.model[ROOT])
    # CONFIG_DB array ordering can differ even when the normalized model agrees.
    return tuple(sorted(changed)) or ("CONFIG_DB",)


def _vyos_ebgp_review(bgp, policies, issues):
    """Review direct eBGP filters independently for each peer and address family."""
    process = bgp.get("config", {})
    required = "ebgp-requires-policy" in process.get("process-tuning", {})
    if required:
        issues.add("vyos-ebgp-policy-requirement-session-reset-review")
    for neighbor in bgp.get("neighbor", []):
        remote = neighbor["config"].get("remote-as")
        if remote is None:
            if required:
                issues.add("vyos-ebgp-inherited-policy-review-required")
            continue
        if remote == process.get("local-as"):
            continue
        bindings = policies.get(neighbor["address"], [])
        attached = {(item["family"], item["direction"]) for item in bindings}
        families = {name for name, _ in attached}
        for af in neighbor.get("neighbor-afi-safi", []):
            name = af["name"]
            if name not in {"ipv4-unicast", "ipv6-unicast"}:
                continue
            families.add(name)
            controls = af["config"].get("peer-controls", {})
            if "maximum-prefix" in controls and (name, "import") not in attached:
                issues.add("vyos-ebgp-prefix-limit-without-import-filter")
        if required:
            if not families:
                issues.add("vyos-ebgp-address-family-review-required")
            for name in families:
                for direction in ("import", "export"):
                    if (name, direction) not in attached:
                        issues.add(f"vyos-ebgp-{name}-{direction}-filter-missing")


def _tracking_review(profile, device, issues):
    """Identify cross-context dependencies without assuming a complete device."""
    probes = device.get("active-probes", {})
    routing = device.get("routing", {})
    routes = [
        route
        for key in ("static-route", "vrf-static-route")
        for route in routing.get(key, [])
        if "track" in route
    ]
    exits = {
        (route["exit-interface"], route["next-hop"])
        for kind in ("static-route", "vrf-static-route")
        for route in routing.get(kind, [])
        if "exit-interface" in route
    }
    if exits:
        issues.add("static-route-ethernet-next-hop-review-required")
        for setting in routing.get("bfd", {}).get("setting", []):
            for peer in setting.get("static-neighbor", []):
                if (setting["interface"], peer) not in exits:
                    issues.add("bfd-static-peer-without-explicit-exit-route-review-required")
    system = device.get("system", {}).get("config", {})
    groups = system.get("track-list", [])
    sources = system.get("interface-track", [])
    if "cisco-carrier" in device:
        issues.add("carrier-delay-interface-and-platform-review-required")
        if profile == "iosxe" and any(
            timer["direction"] != "both"
            for port in device["cisco-carrier"]["interface"]
            for timer in port["timer"]
        ):
            issues.add("iosxe-asymmetric-carrier-delay-rejected-on-c8000v-17-18-5")
    prefixes = {r["id"]: r for r in system.get("route-track", [])}
    if prefixes:
        issues.add("tracking-route-resolution-and-metric-review-required")
    if any("mode" not in row for row in probes.get("track", [])):
        issues.add("tracking-sla-default-mode-unconfirmed")
    timed = (*sources, *groups, *prefixes.values(), *probes.get("track", []))
    if any({"delay-up", "delay-down", "carrier-delay"} & r.keys() for r in timed):
        issues.add("tracking-notification-timing-review-required")
    if groups:
        issues.add("tracking-list-failover-review-required")
        group_ids = {g["id"] for g in groups}
        for row in groups:
            members = row["track-member"]
            if any(m["id"] in group_ids for m in members):
                issues.add("tracking-list-nesting-support-unverified")
            if row["mode"] in {"weight", "percentage"} and "up" not in row:
                issues.add("tracking-list-threshold-unspecified")
            if row["mode"] == "weight":
                if any("weight" not in m for m in members):
                    issues.add("tracking-list-member-weight-unspecified")
                elif sum(m["weight"] for m in members) < row.get("up", 0):
                    issues.add("tracking-list-up-threshold-unreachable")
    if any(
        "tloc-preference-increase" in group
        for port in device.get("interfaces", {}).get("interface", [])
        for group in port["config"].get("gateway-group", [])
    ):
        issues.add("sdwan-vrrp-tloc-preference-and-site-policy-review-required")
    gateways = [
        group
        for port in device.get("interfaces", {}).get("interface", [])
        for group in port["config"].get("gateway-group", [])
        if group.get("shutdown-track") or group.get("priority-track")
    ]
    if gateways:
        issues.add("gateway-tracking-election-and-failover-review-required")
        if any(g.get("shutdown-track") for g in gateways):
            issues.add("vrrp-tracking-shutdown-review-required")
        if any("decrement" not in t for g in gateways for t in g.get("priority-track", [])):
            issues.add("vrrp-default-track-decrement-unconfirmed")
    if profile == "iosxe_sdwan" and (sources or groups or gateways or system.get("service-track")):
        issues.add("sdwan-tracking-manager-preview-and-readback-required")
        if any("." in r["interface"] for r in sources):
            issues.add("sdwan-tracking-physical-uplink-or-tunnel-review-required")
        for port in device.get("interfaces", {}).get("interface", []):
            config = port["config"]
            if any(
                g["protocol"] == "vrrp" and (g.get("shutdown-track") or g.get("priority-track"))
                for g in config.get("gateway-group", [])
            ) and config.get("vrf") in {None, "0", "512"}:
                issues.add("sdwan-vrrp-service-vpn-unconfirmed")
    if not probes and not routes:
        return
    if routes:
        issues.add("static-route-tracking-failover-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-numeric-tracking-manager-readback-review-required")
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    operations = {op["id"]: op for op in probes.get("operation", [])}
    owners = {
        (config.get("vrf"), address.split("/", 1)[0])
        for config in ports.values()
        for address in config.get("address", [])
    }
    for op in operations.values():
        source = op.get("source-interface")
        if source in ports and op.get("vrf") != ports[source].get("vrf"):
            issues.add("probe-source-interface-vrf-review-required")
        if "source-ip" in op and (op.get("vrf"), op["source-ip"]) not in owners:
            issues.add("probe-source-ip-in-routing-context-unconfirmed")
    tracked = {row["id"]: row["operation-id"] for row in probes.get("track", [])}
    links = {row["id"]: row["interface"].casefold() for row in sources}
    link_vrfs = {name.casefold(): cfg.get("vrf") for name, cfg in ports.items()}
    lists = {g["id"]: [m["id"] for m in g["track-member"]] for g in groups}
    # Reuse each dependency check when many routes share a tracking object.
    seen = set()
    for route in routes:
        # A route can be installed in a customer VRF while its tracked WAN
        # next hop is resolved through the global IPv4 table.
        vrf = None if route.get("global") else route.get("vrf")
        pending = [route["track"]]
        while pending:
            obj = pending.pop()
            if (obj, vrf) in seen:
                continue
            seen.add((obj, vrf))
            pending.extend(lists.get(obj, ()))
            if obj in prefixes and prefixes[obj].get("vrf") != vrf:
                issues.add("tracked-route-and-prefix-vrf-review-required")
            probe = operations.get(tracked.get(obj))
            if probe and probe.get("vrf") != vrf:
                issues.add("tracked-route-and-probe-vrf-review-required")
            source = links.get(obj)
            if source in link_vrfs and link_vrfs[source] != vrf:
                issues.add("tracked-route-and-interface-vrf-review-required")


def _compare_eos_secondaries(cfg):
    """Compare secondary order only on Ethernet ports with distinct IPv4 networks."""
    addresses = cfg.get("address", [])
    if len(addresses) < 3 or not cfg["name"].startswith("Ethernet"):
        return
    slots = [i for i, address in enumerate(addresses) if ":" not in address]
    if len(slots) < 3:
        return
    networks = sorted(ip_interface(addresses[i]).network for i in slots)
    if any(a.overlaps(b) for a, b in zip(networks, networks[1:])):
        return
    # cEOS can reorder secondaries in running-config. Keep the primary and
    # every IPv6 slot in place. normalized() may share the original leaf-list.
    result = addresses.copy()
    for index, address in zip(slots[1:], sorted(addresses[i] for i in slots[1:])):
        result[index] = address
    cfg["address"] = result


def _check(profile, text, implicit_vrfs, mirror_platform=None):
    count = 0
    issues = set()
    try:
        statements = inspect(profile, text).statements
        count = len(statements)
        if profile in {"ios", "iosxe"} and any(
            s.command.startswith("interface range ") and not s.parents for s in statements
        ):
            issues.add("ethernet-range-port-and-capability-review-required")
        if profile == "eos":
            for stmt in statements:
                if stmt.parents:
                    continue
                fields = stmt.command.split()
                if (
                    fields[:2] == ["logging", "buffered"]
                    and len(fields) == 4
                    and fields[3].isdigit()
                ):
                    issues.add("eos-log-buffer-severity-first-rejected-on-ceos-4-35-8m")
                if fields[:3] == ["logging", "level", "all"]:
                    issues.add("eos-log-facility-readback-review-required")
        candidate = parse(profile, text, mirror_platform=mirror_platform)
        if not count or not candidate[ROOT]:
            return InputCheck(count, False, ("empty-configuration",), ()), None
        rendered = translate(profile, candidate)
        intent = normalized(candidate)
        if normalized(parse(profile, rendered, mirror_platform=mirror_platform)) != intent:
            return InputCheck(count, False, ("projection-mismatch",), ()), None
        if profile == "iosxr":
            # Each XR trap selector is independent. Preserve the input order when
            # rendering, but compare enabled and suppressed events as separate sets.
            groups = intent[ROOT].get("snmp-notifications", {}).get("notification-group", [])
            for group in groups:
                if group["family"] == "snmp":
                    for key in ("event", "disabled-event"):
                        if key in group:
                            group[key] = sorted(group[key])
        if profile == "iosxe":
            # C8000V can return UDP forwards before TCP on the same WAN
            # interface. These protocols cannot match one another. Keep order
            # within each protocol and preserve native order when rendering.
            forwards = intent[ROOT].get("nat44", {}).get("static-mapping", [])
            if forwards and all("global-interface" in row for row in forwards):
                forwards.sort(key=lambda row: row["protocol"])
                for position, row in enumerate(forwards, 1):
                    row["position"] = position
        if profile in {"eos", "iosxe"}:
            # Compare known numeric/name rewrites only after verifying that
            # the original spelling survives an independent round trip.
            acl.compare_ipv6_messages(
                intent[ROOT].get("access-lists", {}).get("cli-acl", {}).values()
            )
        if profile == "eos":
            # cEOS saves "protect log" before the limit and omits the standalone
            # enable. Keep native order for translation and compare only this
            # observed combination after the lossless per-file check above.
            # An ordered list of alternate DHCP gateways can affect pool selection.
            relay = candidate[ROOT].get("dhcp-relay", {})
            inherited = relay.get("global", {}).get("smart-relay", False)
            override = {
                entry["interface"]: entry["smart-relay"]
                for entry in relay.get("address-selection", [])
            }
            for port in intent[ROOT].get("interfaces", {}).get("interface", {}).values():
                if not override.get(port["config"]["name"], inherited):
                    _compare_eos_secondaries(port["config"])
                security = port["config"].get("port-security", {})
                if security.get("violation-log") and security.get("maximum-form") == "mac-address":
                    security["command-order"] = ["violation", "maximum"]
            if dcbx := intent[ROOT].get("eos-dcbx"):
                if "iscsi-priority" in dcbx:
                    rows = eos_dcbx.applications(candidate[ROOT]["eos-dcbx"])
                    dcbx["dcbx-application"] = normalized(rows, "dcbx-application")
                    dcbx.pop("iscsi-priority")
            if direct := intent[ROOT].get("eos-directflow"):
                if direct.get("flow") or direct.get("enabled"):
                    issues.add("eos-directflow-hardware-and-policy-review-required")
                    priorities = [row.get("priority", 0) for row in direct.get("flow", [])]
                    if len(priorities) != len(set(priorities)):
                        issues.add("eos-directflow-equal-priority-overlap-review-required")
            # cEOS reports a single link delay as equal up/down values.
            # Preserve the exact source spelling for native rendering.
            for row in intent[ROOT].get("interfaces", {}).get("interface", {}).values():
                timer = row["config"].get("ethernet", {}).get("link-debounce")
                if timer:
                    timer.setdefault("down", timer["up"])
        if profile == "iosxe":
            # The VPN family name already specifies unicast. Keep explicit
            # spelling in the model and omit it only from device comparison.
            families = intent[ROOT].get("routing", {}).get("bgp", {}).get("afi-safi", {})
            for family in families.values():
                family.pop("iosxe-explicit-unicast", None)
        comparison_key = intent
        if profile == "sonic":
            # A CONFIG_DB object has no member ordering contract. Compare the
            # validated canonical renderings, retaining array order and types.
            # Keep the strict model check above for each individual input.
            comparison_key = json.dumps(
                decode_json(rendered), sort_keys=True, separators=(",", ":")
            )
        unresolved = check_references(candidate, implicit_vrfs=implicit_vrfs)
    except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
        return InputCheck(count, False, ("invalid-or-unsupported-configuration",), ()), None

    device = candidate[ROOT]
    if profile == "iosxe" and any(
        ace.get("action") == "deny"
        and ace.get("protocol") == "udp"
        and ace.get("fragments")
        and ace.get("log-input")
        for group in device.get("access-lists", {}).get("cli-acl", [])
        if group["family"] == "ipv6"
        for ace in group["access-entry"]
    ):
        # The 17.18.05 guest rejected the combined command. Keep the
        # documented syntax parseable for target-specific review.
        issues.add("iosxe-ipv6-udp-fragments-log-input-c8000v-review-required")
    if profile == "nxos" and any(
        binding.get("scope") == "port"
        for port in device.get("interfaces", {}).get("interface", [])
        for binding in port["config"].get("access-group", [])
    ):
        issues.add("nxos-port-acl-layer2-and-hardware-review-required")
    if profile == "nxos" and "qos" in device:
        qos = device["qos"]
        types = (
            {item["map-type"] for item in qos["qos-class-map"]}
            | {item["policy-type"] for item in qos["qos-policy-map"]}
            | {item["policy-type"] for item in qos["qos-service-policy-binding"]}
        )
        if "network-qos" in types:
            issues.add("nxos-network-qos-buffer-and-pause-review-required")
        if "queuing" in types:
            issues.add("nxos-queuing-system-class-and-capacity-review-required")
        if any(row["target-kind"] == "system-qos" for row in qos["qos-service-policy-binding"]):
            issues.add("nxos-system-qos-disruption-review-required")
    if "iosxe-srv6" in device:
        issues.add("iosxe-srv6-locator-platform-and-forwarding-review-required")
    if cgn := device.get("ios-cgn"):
        if "mode" in cgn:
            issues.add("iosxe-cgn-mode-transition-and-outside-mapping-review-required")
        if pap := cgn.get("paired-address-pooling"):
            issues.add("iosxe-paired-address-pooling-session-reset-review-required")
            if "bulk-port-allocation" in pap:
                issues.add("iosxe-bulk-port-allocation-capacity-and-mapping-review-required")
                if "mode" not in cgn:
                    issues.add("iosxe-bulk-port-allocation-cgn-mode-unspecified")
        if "flow-export" in cgn:
            issues.add("iosxe-nat-logging-destination-and-data-review-required")
    global_bgp = device.get("routing", {}).get("bgp", {})
    if profile in {"ios", "iosxe", "iosxe_sdwan"}:
        _tracking_review(profile, device, issues)
    if profile == "vyos":
        routing = device.get("routing", {})
        if routing.get("vyos-interface-route"):
            issues.add("vyos-static-interface-on-link-review-required")
        for key in ("static-route", "vrf-static-route", "vyos-interface-route"):
            for route in routing.get(key, []):
                if key != "vyos-interface-route" and route.get("profile") != "vyos":
                    continue
                data = route if key == "vyos-interface-route" else route.get("vyos-options", {})
                if "bfd" in data:
                    issues.add("vyos-static-bfd-failover-review-required")
                    if "multi-hop-source" in data["bfd"]:
                        issues.add("vyos-static-bfd-multihop-source-review-required")
                if data.get("disabled") or route.get("distance") == 255:
                    issues.add("vyos-static-path-disabled-review-required")
                if "distance" in route or "interface" in data or "next-hop-vrf" in data:
                    issues.add("vyos-static-path-selection-review-required")
                if route.get("next-hop") in {"blackhole", "reject"}:
                    issues.add("vyos-static-discard-review-required")
        # A global network or an AF on a different peer did not activate a
        # peer-group member on the rolling image. Review inherited AFs, too.
        policy_peers = {
            row["address"]: row["vyos-af-policy"]
            for row in device.get("vyos-bgp-policy", {}).get("neighbor", [])
            if row.get("vyos-af-policy")
        }
        _vyos_ebgp_review(global_bgp, policy_peers, issues)
        for peer in global_bgp.get("neighbor", []):
            if (
                peer.get("config", {}).get("inherit-session", {}).get("kind") == "peer-group"
                and not peer.get("neighbor-afi-safi")
                and peer["address"] not in policy_peers
            ):
                issues.add("vyos-bgp-peer-group-address-family-review-required")
        if any(
            af.get("redistribute-static") or af.get("redistribute-connected")
            for af in global_bgp.get("afi-safi", [])
        ):
            issues.add("vyos-bgp-redistribution-policy-review-required")
    if profile == "iosxe":
        for family in global_bgp.get("afi-safi", []):
            issues.update(bgp_paths.iosxe_add_path_review(family))
    tuning = global_bgp.get("config", {}).get("process-tuning", {})
    if "default-ipv4-unicast" in tuning:
        issues.add("eos-bgp-default-family-activation-review-required")
    if tuning.keys() - {"profile", "default-ipv4-unicast"}:
        issues.add("bgp-global-session-timers-and-restart-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-bgp-manager-template-release-and-omp-review-required")
    for process in device.get("routing", {}).get("isis-process", []):
        if process.get("eos-multi-topology") or any(
            "multi-topology-family" in link or "ipv6-metric" in link
            for link in process.get("interface", [])
        ):
            issues.add("eos-isis-topology-cost-and-peer-review-required")
        if "nxos-maximum-paths" in process:
            issues.add("nxos-isis-ecmp-hardware-limit-review-required")
        if process.keys() & {"nxos-overload-wait-for-bgp-as", "nxos-overload-suppress"}:
            issues.add("nxos-isis-overload-recovery-and-leaks-review-required")
        if process.get("profile") == "nxos" and any(
            link.keys()
            & {
                "hello-auth-type-level-1",
                "hello-auth-type-level-2",
                "hello-auth-key-chain-level-1",
                "hello-auth-key-chain-level-2",
                "hello-auth-check-level-1",
                "hello-auth-check-level-2",
            }
            for link in process.get("interface", [])
        ):
            issues.add("nxos-isis-hello-authentication-keychain-review-required")
        if process.get("profile") == "eos" and any(
            port.get("network-type") == "point-to-point" for port in process.get("interface", [])
        ):
            issues.add("eos-isis-link-type-and-neighbor-review-required")
    if any(
        "prefix-limit-restart-seconds" in p["config"].get("peer-controls", {})
        for p in global_bgp.get("neighbor", [])
    ):
        issues.add("iosxr-neighbor-prefix-restart-timer-review-required")
    peer_rows = global_bgp.get("neighbor", [])
    scopes = [
        *peer_rows,
        *(af for p in peer_rows for af in p.get("neighbor-afi-safi", [])),
        *(p for f in global_bgp.get("afi-safi", []) for p in f.get("peer", [])),
        *(p for f in global_bgp.get("vrf-afi-safi", []) for p in f.get("neighbor", [])),
        *(
            af
            for v in global_bgp.get("vpn-instance", [])
            for peer in v.get("neighbor", [])
            for af in peer.get("neighbor-afi-safi", [])
        ),
    ]
    if any("maximum-prefix-out" in p.get("config", {}).get("peer-controls", {}) for p in scopes):
        issues.add("vyos-bgp-outbound-prefix-limit-and-advertisement-review-required")
    if any(p.get("config", {}).get("peer-controls", {}).get("discard-excess") for p in scopes):
        issues.add("bgp-prefix-discard-release-and-route-recovery-review-required")
    if any(p["config"].get("peer-controls", {}).get("threshold-routes") == 0 for p in peer_rows):
        issues.add("eos-bgp-zero-warning-count-readback-review-required")
    if any("iosxr-send-community-ebgp" in peer.get("config", {}) for peer in scopes):
        issues.add("iosxr-community-native-release-and-peer-review-required")
    if any(
        row["profile"] == "nxos" and "send-community" in row["config"]
        for neighbor in peer_rows
        for row in neighbor.get("neighbor-afi-safi", [])
    ):
        issues.add("nxos-bgp-community-export-and-peer-refresh-review-required")
    if any(
        family.get("profile") == "iosxe" and "send-community" in peer["config"]
        for family in global_bgp.get("afi-safi", [])
        for peer in family.get("peer", [])
    ):
        issues.add("iosxe-bgp-community-advertisement-review-required")
    if any("eos-send-community" in p["config"].get("peer-controls", {}) for p in peer_rows) or any(
        "eos-send-community" in row["config"]
        for row in global_bgp.get("peer-templates", {}).get("definition", [])
    ):
        issues.add("eos-bgp-community-advertisement-review-required")
    if any(af.get("eos-network-policy") for af in global_bgp.get("afi-safi", [])):
        issues.add("eos-bgp-network-origination-and-export-review-required")
    if any(af.get("eos-activate-peer-group") for af in global_bgp.get("afi-safi", [])):
        issues.add("eos-bgp-family-and-group-inheritance-review-required")
    if any(af.get("peer-group-limit") for af in global_bgp.get("afi-safi", [])):
        issues.add("bgp-peer-group-membership-and-prefix-limit-review-required")
    for peer in global_bgp.get("neighbor", []):
        controls = peer["config"].get("peer-controls", {})
        if controls.get("profile") == "eos" and controls.get("maximum-prefix") == 0:
            issues.add("eos-bgp-unlimited-prefix-capacity-review-required")
        if "default-originate" in controls:
            issues.add("bgp-default-origination-policy-review-required")
        if "soft-reconfiguration-inbound" in controls:
            issues.add("bgp-inbound-update-storage-review-required")
        if "ttl-security-hops" in controls:
            issues.add("bgp-ttl-security-peer-and-path-review-required")
    if profile in {"eos", "nxos"} and (
        any(
            "eos-isis-passive" in row["config"]
            for row in device.get("interfaces", {}).get("interface", [])
        )
        or any(
            "overload-mode" in proc
            or any(
                "activation-family" in row or "passive" in row for row in proc.get("interface", [])
            )
            for proc in device.get("routing", {}).get("isis-process", [])
        )
    ):
        issues.add("isis-adjacency-and-transit-impact-review-required")
    if "flowspec" in device:
        issues.add("flowspec-validation-actions-and-capacity-review-required")
    if profile in {"ios", "iosxe"} and "bmp" in device.get("routing", {}):
        issues.add(f"{profile}-bmp-collector-session-and-export-review-required")
    if profile == "eos" and "bmp" in device.get("routing", {}):
        issues.add("eos-bmp-station-connectivity-and-export-review-required")
    if "xr-te" in device:
        issues.add("xr-te-reservation-topology-and-repair-review-required")
    if "xr-rsvp" in device:
        issues.add("xr-rsvp-bandwidth-capacity-and-topology-review-required")
    if profile == "vyos":
        routing = device.get("routing", {})
        if any(r.get("vyos-distribute-link-state") for r in routing.get("isis-process", [])) or any(
            af["name"] == "link-state"
            for peer in routing.get("bgp", {}).get("neighbor", [])
            for af in peer.get("neighbor-afi-safi", [])
        ):
            issues.add("vyos-link-state-export-and-collector-review-required")
    if device.get("ethernet-services", {}).get("service-instance") or device.get(
        "ethernet-services", {}
    ).get("evc"):
        issues.add("ethernet-service-classifier-rewrite-and-bridge-review-required")
        if any(
            {"policy-input", "policy-output"} & row.keys()
            for row in device["ethernet-services"]["service-instance"]
        ):
            issues.add("iosxe-efp-qos-direction-and-hardware-review-required")
    if profile == "iosxe":
        implicit_rates = {
            action["rate"]
            for policy in device.get("qos", {}).get("qos-policy-map", [])
            for policy_class in policy["qos-policy-class"]
            for action in policy_class["qos-action"]
            if action["kind"] == "police" and set(action) == {"kind", "rate", "unit"}
        }
        if implicit_rates:
            issues.add("iosxe-police-implicit-action-and-burst-review-required")
        if "3000" in implicit_rates:
            issues.add("iosxe-police-3000-c8000v-lab-rejection")
    if profile in {"iosxe", "iosxr", "nxos"}:
        routing = device.get("routing", {})
        bgp = routing.get("bgp", {})
        if (
            any(
                "iosxe-bgp-ls" in proc
                for kind in ("ospfv2-process", "isis-process")
                for proc in routing.get(kind, [])
            )
            or any(af["name"].startswith("link-state") for af in bgp.get("afi-safi", []))
            or any(
                af["name"].startswith("link-state")
                for peer in bgp.get("neighbor", [])
                for af in peer.get("neighbor-afi-safi", [])
            )
        ):
            issues.add("bgp-link-state-export-and-collector-review-required")
    if "xr-ike" in device:
        issues.add("iosxr-ncs540-management-ipsec-peer-identity-and-policy-review-required")
    if "xr-ipoe" in device:
        issues.add("iosxr-ipoe-access-policy-dhcp-and-aaa-review-required")
    if "nxos-geneve" in device:
        issues.add("nxos-geneve-hardware-and-command-scope-review-required")
    if "nxos-otv" in device:
        issues.add("nxos-otv-n7k-license-site-igmpv3-and-multicast-review-required")
    if "cisco-l2vpn" in device:
        issues.add("mpls-pseudowire-peer-and-l2vpn-service-impact-review-required")
    port_configs = [row["config"] for row in device.get("interfaces", {}).get("interface", [])]
    if profile == "iosxr":
        issues.update(ethernet.xr_mtu_review(port_configs))
    for port in port_configs:
        if port.get("ios-ip-split-horizon") is False:
            issues.add("rip-split-horizon-disabled")
        if "eos-vmtracer-vmware-esx" in port:
            issues.add("eos-vmtracer-image-and-vswitch-review-required")
        issues.update(catalyst_access.issues(port))
        nd = port.get("neighbor-discovery", {})
        if "xr-solicited-ra" in nd or "xr-unsolicited-ra-disabled" in nd:
            issues.add("iosxr-ra-platform-and-host-discovery-review-required")
        if nd.get("xr-unsolicited-ra-disabled") and nd.get("xr-solicited-ra") == "disable":
            issues.add("iosxr-all-router-advertisements-disabled")
    if profile == "eos":
        routing = device.get("routing", {})
        peers = {
            peer
            for setting in routing.get("bfd", {}).get("setting", [])
            for peer in setting.get("static-neighbor", [])
        }
        for route in routing.get("static-route", []):
            if route.get("track-bfd"):
                issues.add("eos-static-bfd-session-and-route-failover-review-required")
            elif route["next-hop"] in peers:
                issues.add("eos-static-route-matching-bfd-peer-without-tracking")
    if profile in {"ios", "iosxe", "eos"}:
        for setting in device.get("routing", {}).get("bfd", {}).get("setting", []):
            if setting["kind"] != "interface-timers":
                continue
            if "transmit-interval-ms" not in setting:
                issues.add("bfd-interface-timers-missing-review-required")
            if "static-neighbor" in setting:
                issues.add("bfd-static-peer-and-matching-route-review-required")
            if "echo-mode" in setting or profile == "iosxe":
                issues.add("bfd-echo-state-timers-and-peer-review-required")

    if any("ipsec-esp" in port.get("ospfv3", {}) for port in port_configs):
        issues.add("nxos-ospfv3-esp-key-chains-peer-spi-and-platform-review-required")
    if any(
        port.get("stp-edge-mode", {}).get("form") in {"trunk", "edge-trunk"}
        for port in port_configs
    ):
        issues.add("stp-edge-trunk-direct-host-review-required")
    if any(port.get("stp-bpdu-filter", {}).get("enabled") for port in port_configs):
        issues.add("stp-bpdu-filter-loop-risk-review-required")
    if any({"stp-guard", "nxos-bpdu-guard"} & port.keys() for port in port_configs):
        issues.add("stp-guard-topology-inheritance-and-recovery-review-required")
    if any("ios-bpdu-guard" in port for port in port_configs):
        issues.add("ios-bpdu-guard-port-role-defaults-and-recovery-review-required")
    if any("nxos-fabricpath" in port for port in port_configs):
        issues.add("n7k-fabricpath-module-vdc-license-and-feature-set-review-required")
    if any("nxos-fcoe-vsan" in vlan["config"] for vlan in device.get("vlans", {}).get("vlan", [])):
        issues.add("n5k-fcoe-vsan-vlan-and-hardware-review-required")
    if any("nbar-protocol-discovery" in port for port in port_configs):
        issues.add("nbar-platform-protocol-pack-and-interface-load-review-required")
    if any("ip-subscriber" in port for port in port_configs):
        issues.add("ipoe-subscriber-dhcp-aaa-and-service-policy-review-required")
    if any(
        gateway.get("profile") == "eos"
        and gateway.keys()
        & {"no-preempt", "ipv4-secondary-address", "advertisement-seconds", "shutdown-track"}
        for port in port_configs
        for gateway in port.get("gateway-group", [])
    ):
        issues.add("eos-vrrp-interval-role-and-peer-review-required")
    if any(
        cfg.get("mode") == "dot1q-tunnel"
        or cfg.keys() & {"vlan-mapping", "eos-dot1q-ethertype", "eos-priority-tag-transmit"}
        for cfg in port_configs
    ):
        issues.add("qinq-port-roles-tpid-and-frame-size-review-required")
    if "ios-te" in device or any(
        "iosxe-sr-mpls" in r for r in device.get("routing", {}).get("ospfv2-process", [])
    ):
        issues.add("ios-te-reservations-labels-and-forwarding-review-required")
    system = device.get("system", {}).get("config", {})
    if defaults := system.get("stp-edge-defaults"):
        issues.add("stp-edge-defaults-operational-port-role-review-required")
        if defaults.get("bpdu-filter"):
            issues.add("stp-edge-default-filter-topology-review-required")
        role = defaults.get("port-role", {})
        if role.get("enabled") and role["mode"] in {"edge", "portfast"}:
            issues.add("stp-default-edge-uplink-and-loop-review-required")
        if profile == "nxos" and role == {"mode": "network", "enabled": True}:
            issues.add("nxos-default-network-bridge-assurance-review-required")
        for port in port_configs:
            guard = port.get("ios-bpdu-guard", {}).get("enabled")
            if profile in {"nxos", "eos"}:
                guard = port.get(profile + "-bpdu-guard")
            filtering = port.get("stp-bpdu-filter", {}).get("enabled")
            if (
                "bpdu-guard" in defaults and guard is not None and guard != defaults["bpdu-guard"]
            ) or (
                "bpdu-filter" in defaults
                and filtering is not None
                and filtering != defaults["bpdu-filter"]
            ):
                issues.add("stp-port-overrides-edge-default-review-required")
    if system.keys() & {
        "nxos-name-server",
        "nxos-domain-vrf",
        "nxos-search-vrf",
        "nxos-dns-source",
    } or any(
        "nxos-dns" in vrf["config"]
        for vrf in device.get("network-instances", {}).get("network-instance", [])
    ):
        issues.add("nxos-dns-fallback-vrf-and-order-review-required")
    if profile == "nxos" and any(
        "facility" in row or "vrf" in row for row in system.get("log-server", [])
    ):
        issues.add("nxos-syslog-facility-and-reachability-review-required")
    if device.get("dns", {}).get("lookup-source"):
        issues.add("eos-dns-interface-vrf-and-reachability-review-required")
    if any(len(h["address"]) > 1 for h in device.get("dns", {}).get("static-host", [])):
        issues.add("dns-static-host-address-order-review-required")
    if "interface-logging" in device:
        issues.add("link-status-defaults-and-event-delivery-review-required")
    if "otv" in system.get("nxos-feature", []):
        issues.add("nxos-otv-feature-and-hardware-review-required")
    issues.update(nat64_checks.review(device))
    issues.update(sonic_resolver.review(system))
    if any(
        "sonic-actions" in statement
        for policy in device.get("routing-policy", {}).get("route-map", [])
        for statement in policy["statement"]
    ) or any(
        {"local-preference", "sonic-actions", "match-prefix-set"}.intersection(statement)
        for statement in device.get("sonic-redistribution", {}).get("route-map-statement", [])
    ):
        issues.add("sonic-route-map-attachment-and-advertisement-review-required")
    if any(
        "match-ipv6-prefix-set" in statement
        for statement in device.get("sonic-redistribution", {}).get("route-map-statement", [])
    ):
        issues.add("sonic-ipv6-prefix-field-renderer-support-unverified")
    if profile == "vyos":
        issues.update(vyos_ntp.review(system))
    if system.get("ntp-ptp"):
        issues.add("vyos-ntp-transport-and-timestamp-review-required")
    if settings := device.get("control-plane-rates"):
        issues.update(control_plane_rates.review(settings))
    if settings := device.get("iox"):
        issues.update(iox.review(settings))
    if (
        "lisp" in system.get("nxos-feature", [])
        or device.get("lisp-itr", {}).get("profile") == "nxos"
    ):
        issues.add("n7k-lisp-line-card-epld-license-and-release-review-required")
    issues.update(xe_sd_routing.review(device))
    issues.update(xe_utd.review(device, port_configs))
    if utd := device.get("utd-threat-inspection"):
        issues.add("utd-engine-subscription-signatures-and-traffic-path-review-required")
        if utd["profile"] == "iosxe_sdwan":
            issues.add("utd-manager-template-and-binding-review-required")
    if interconnect := device.get("eos-interconnect"):
        if "vpn-multicast" in interconnect:
            issues.add("eos-mvpn-rsvp-underlay-and-replication-review-required")
        if "evpn-dci" in interconnect:
            issues.add("eos-dci-domain-isolation-and-route-target-review-required")
    if packages := device.get("eos-packages"):
        if packages.get("repository"):
            issues.add("eos-extension-repository-source-trust-review-required")
            if any("syntax" not in row for row in packages["repository"]):
                issues.add("eos-extension-repository-ceos-4-35-8m-syntax-review-required")
            if any("url" not in row for row in packages["repository"]):
                issues.add("eos-extension-repository-url-unspecified")
        if packages.get("virtual-machine"):
            issues.add("eos-kvm-platform-image-and-capacity-review-required")
    if "flexvpn" in device:
        issues.add("flexvpn-pool-allocation-identity-and-routing-review-required")
    if "xr-snoop" in device:
        issues.add("xr-dhcp-snoop-trust-direction-and-platform-review-required")
    if "nx-te" in device:
        issues.add("n7k-rsvp-te-line-card-igp-and-reservations-review-required")
    if "xr-lisp" in device:
        issues.add("xr-lisp-release-line-card-and-mapping-service-review-required")
        lisp = device["xr-lisp"]
        for scope in [lisp, *lisp.get("lisp-eid-table", [])]:
            for family in scope.get("lisp-address-family", []):
                if (family.get("proxy-itr") or family.get("itr")) and not family.get(
                    "map-resolver"
                ):
                    issues.add("xr-lisp-map-resolver-missing-in-family")
    if campus := device.get("ios-campus-vxlan"):
        issues.add("ios-campus-hardware-underlay-and-forwarding-review-required")
        if "campus-site" in campus:
            issues.add("ios-campus-site-authentication-review-required")
    if "lisp-itr" in device:
        issues.add("lisp-itr-map-resolver-and-underlay-review-required")
    if licensing := device.get("cisco-licensing"):
        issues.update(cisco_licensing.review(licensing))
    if settings := device.get("vyos-platform"):
        if "update-check" in settings:
            issues.add("vyos-update-source-and-egress-review-required")
        if "https-api" in settings:
            issues.add("vyos-api-access-and-credentials-review-required")
        if "container" in settings:
            issues.add("vyos-container-image-and-runtime-review-required")
    if "vyos-openvpn" in device:
        issues.add("vyos-openvpn-pki-cipher-policy-and-tunnel-review-required")
        for link in device["vyos-openvpn"]["interface"]:
            tls = link.get("tls", {})
            if "certificate" not in tls or not (
                "ca-certificate" in tls or "peer-fingerprint" in tls
            ):
                issues.add("vyos-openvpn-trust-or-identity-unconfirmed")
            if link["mode"] in {"client", "server"} and "role" in tls and "auth-key" not in tls:
                issues.add("vyos-openvpn-tls-role-without-auth-key-in-client-server-mode")
            if {"auth-key", "crypt-key"} <= tls.keys():
                issues.add("vyos-openvpn-control-channel-options-review-required")
            if link.get("hash") in {"md5", "sha1"} or tls.get("tls-version-min") in {"1.0", "1.1"}:
                issues.add("vyos-openvpn-security-policy-review-required")
            if (
                link["mode"] == "site-to-site"
                and not {"local-address", "remote-address"} <= link.keys()
            ):
                issues.add("vyos-openvpn-addresses-or-bridge-unconfirmed")
            if link["mode"] == "site-to-site" and not (
                {"cipher", "data-ciphers-fallback"} & link.keys()
            ):
                issues.add("vyos-openvpn-site-cipher-unconfirmed")
            if link["mode"] == "server" and not link.get("server-subnet"):
                issues.add("vyos-openvpn-server-network-unconfirmed")
            if link["mode"] == "client" and not link.get("remote-host"):
                issues.add("vyos-openvpn-missing-remote-host")
    if "vyos-wireguard" in device:
        issues.update(vyos_wireguard.review(device["vyos-wireguard"]))
    if "vyos-eapol" in device:
        issues.add("vyos-eapol-pki-and-supplicant-review-required")
        for port in device["vyos-eapol"]["ethernet-eapol"]:
            if not {"ca-certificate", "certificate"} <= port.keys():
                issues.add("vyos-eapol-certificate-chain-incomplete")
    if "xr-satellite" in device:
        issues.add("xr-satellite-host-icl-remote-ports-and-recovery-review-required")
        satellites = {row["id"]: row["type"] for row in device["xr-satellite"]["satellite"]}
        if any(
            satellites[row["satellite-id"]] == "8011-32Y8L2H2FH"
            and int(row["remote-port"].rsplit("/", 1)[1]) < 12
            for row in device["xr-satellite"]["fabric-link"]
        ):
            issues.add("xr-satellite-32y-ports-4-11-require-3x100-40x10-review-required")
    if "nxos-fex" in device:
        issues.update(nxos_fex.review(device["nxos-fex"]))
    if "ios-instant-access" in device:
        issues.update(ios_instant_access.review(device["ios-instant-access"]))
    if "managed-waas" in device:
        issues.add("managed-waas-policy-preview-transport-vpn-and-service-node-review-required")
    if "xe-appnav" in device:
        issues.add("appnav-xe-release-waas-node-availability-and-interception-review-required")
        if "reload-delay" in device["xe-appnav"].get("controller-group", {}):
            issues.add("appnav-xe-reload-delay-routing-impact-review-required")
    if "xe-otv" in device:
        overlays = device["xe-otv"].get("overlay-interface", [])
        if any("control-group" in row for row in overlays):
            issues.add("xe-otv-site-multicast-and-ethernet-service-review-required")
        if any("adjacency-server" in row or "use-adjacency-server" in row for row in overlays):
            issues.add("xe-otv-unicast-server-path-mtu-and-ethernet-service-review-required")
        if not overlays or any("join-interface" not in row for row in overlays):
            issues.add("xe-otv-control-plane-incomplete")
        if not {"site-identifier", "site-bridge-domain"} <= device["xe-otv"].keys():
            issues.add("xe-otv-site-definition-incomplete")
    if "sonic-mux" in device:
        issues.update(sonic_mux.review(device["sonic-mux"]))
    if "resource-controls" in device:
        issues.update(resource_controls.review(device["resource-controls"]))
    if "vyos-monitoring" in device:
        issues.update(vyos_monitoring.review(device["vyos-monitoring"], device))
    if "sdwan-low-watermark" in system:
        issues.add("sdwan-processor-memory-capacity-and-template-review-required")
    if "eos-counters" in device:
        issues.add("eos-counter-asic-and-forwarding-review-required")
        if any(
            row["enabled"] and row["direction"] == "out"
            for row in device["eos-counters"]["ip-layer3"]
        ):
            issues.add("eos-egress-counter-dedicated-arp-review-required")
    if "rmon" in device:
        issues.add("rmon-oid-sampling-and-event-delivery-review-required")
    if "xr-reactions" in device:
        issues.add("xr-ipsla-reaction-threshold-and-trigger-review-required")
        if any(
            "threshold-type" not in entry
            for operation in device["xr-reactions"]["operation"]
            for entry in operation["reaction"]
        ):
            issues.add("xr-ipsla-threshold-type-unverified")
    if "cisco-zones" in device or any("zone-member" in cfg for cfg in port_configs):
        issues.add("zone-firewall-policy-direction-and-session-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-zone-manager-preview-and-vpn-review-required")
    if "eem-applet" in device:
        if profile == "iosxe_sdwan":
            issues.add("managed-eem-manual-activation-and-notification-review-required")
        elif any(row.get("manual") for row in device["eem-applet"]):
            issues.add("eem-manual-activation-and-notification-review-required")
        if any("pattern" in row for row in device["eem-applet"]):
            issues.add("eem-syslog-matching-and-feedback-review-required")
    if "config-archive" in device:
        issues.add("configuration-history-storage-and-access-review-required")
    if (
        device.get("file-services", {}).get("scp-server-enabled")
        or "scp-server" in system.get("nxos-feature", [])
        or "vyos-files" in device
    ):
        issues.add("file-service-exposure-and-authorization-review-required")
    if profile == "nxos" and system.keys() & {"nxos-ssh-source-interface", "nxos-ssh-vrf-source"}:
        issues.add("ssh-source-address-and-vrf-review-required")
    if "cdp-tlv-list" in system:
        issues.add("cdp-filter-advertisement-and-reload-review-required")
        blocked = {row["name"]: set(row["blocked-tlv"]) for row in system["cdp-tlv-list"]}
        default = system.get("cdp-filter-tlv-list")
        bound = {cfg["cdp-filter-tlv-list"] for cfg in port_configs if "cdp-filter-tlv-list" in cfg}
        if (default or bound) and not system.get("cdp-enabled"):
            issues.add("cdp-filter-global-activation-unconfirmed")
        if default and bound - {default}:
            issues.add("cdp-interface-filter-overrides-global")
            if any(blocked[default] - blocked[name] for name in bound):
                issues.add("cdp-port-list-leaves-global-fields-unfiltered")
    if profile == "iosxr":
        if any(c.get("cdp-enabled") for c in port_configs) and not system.get("cdp-enabled"):
            issues.add("xr-cdp-global-activation-review-required")
        if any(
            row.get("kind") == "interface-detection"
            for row in device.get("routing", {}).get("bfd", {}).get("setting", [])
        ):
            issues.add("xr-bfd-member-links-timers-and-peer-review-required")
    if profile == "iosxe_sdwan" and (
        "managed-switching" in system or any("managed-switching" in cfg for cfg in port_configs)
    ):
        issues.add("sdwan-lan-switching-manager-preview-and-topology-review-required")
    if any("pref64" in cfg.get("neighbor-discovery", {}) for cfg in port_configs):
        issues.add("pref64-release-router-advertisement-and-translation-review-required")
        if profile == "iosxe":
            issues.add("pref64-catalyst-sku-review-required")
    if profile == "iosxe_sdwan" and (
        "iosxe-sdwan-lan-ip" in device
        or any("iosxe-sdwan-lan-ip-interface" in cfg for cfg in port_configs)
        or any("neighbor-discovery" in cfg for cfg in port_configs)
    ):
        issues.add("sdwan-lan-ip-manager-preview-and-service-review-required")
    if profile == "iosxe_sdwan" and (
        "iosxe-sdwan-nat" in device
        or any("iosxe-sdwan-nat-interface" in cfg for cfg in port_configs)
    ):
        issues.add("sdwan-nat-manager-preview-and-forwarding-review-required")
    if inspection := device.get("arp-inspection"):
        issues.add("arp-inspection-host-permits-and-binding-review-required")
        if any(item.get("static") for item in inspection["filter"]):
            issues.add("arp-inspection-static-implicit-deny-review-required")
    if "l2-protection" in device:
        from .l2_protection import scope_issues

        issues.update(scope_issues(device))
    if "private-vlan" in device:
        issues.add("private-vlan-isolation-and-trunk-review-required")
    if apis := device.get("management-apis"):
        if "netconf-accounting-method-list" in apis:
            issues.add("netconf-accounting-list-review-required")
        else:
            issues.add("management-api-exposure-review-required")
    if dns := device.get("dns"):
        if dns.get("server-enabled") or dns.get("proxy-enabled") or "forwarding" in dns:
            issues.add("dns-listener-and-client-scope-review-required")
    timers = [cfg["nxos-ospf-timers"] for cfg in port_configs if "nxos-ospf-timers" in cfg]
    for proc in device.get("routing", {}).get("ospfv2-process", []):
        if "path-limit" in proc or "ospf-path-vrf" in proc:
            issues.add(f"{profile}-ospf-platform-path-limit-review-required")
        timers.extend(proc.get("vyos-ospf-interface", []))
    for link in timers:
        if {"hello-interval", "dead-interval"} <= link.keys() and link["dead-interval"] <= link[
            "hello-interval"
        ]:
            issues.add("ospfv2-dead-interval-not-greater-than-hello")

    if profile == "nxos" and global_bgp.get("vpn-instance"):
        from .nxos_bgp_vrf import review as review_nexus_vrf

        review_nexus_vrf(device, issues)
    if profile == "iosxr":
        from .xr_l3vpn import review as review_xr_vpn

        review_xr_vpn(device, issues)
    if profile == "iosxe":
        from .bgp import VPN_FAMILIES

        for family in device.get("routing", {}).get("bgp", {}).get("afi-safi", []):
            if family["name"] not in VPN_FAMILIES:
                continue
            issues.add("iosxe-vpn-provider-peering-and-label-review-required")
            active = [p["config"] for p in family.get("peer", []) if p["config"].get("activate")]
            if not active:
                issues.add("iosxe-vpn-provider-active-peer-unconfirmed")
            if any(cfg.get("send-community") not in {"both", "extended"} for cfg in active):
                issues.add("iosxe-vpn-provider-route-target-export-unconfirmed")
    if (
        "vyos-vpn" in device
        or any(row["profile"] != "nxos" for row in global_bgp.get("vpn-instance", []))
        or any(
            "vpn-targets" in item["config"]
            for item in device.get("network-instances", {}).get("network-instance", [])
        )
    ):
        issues.add("vpn-route-leak-and-reachability-review-required")
    if profile == "iosxr" and any(
        "stitching-target-set" in item["config"].get("vpn-targets", {})
        for item in device.get("network-instances", {}).get("network-instance", [])
    ):
        issues.add("iosxr-evpn-stitching-route-import-and-export-review-required")
    if profile == "iosxe" and any(
        item["config"].get("vpn-targets", {}).get("iosxe-evpn-dci-stitching") is True
        for item in device.get("network-instances", {}).get("network-instance", [])
    ):
        issues.add("iosxe-asr1000-evpn-dci-stitching-platform-and-route-exchange-review-required")
    if any(
        item["config"].get("iosxe-sdwan-vrf")
        for item in device.get("network-instances", {}).get("network-instance", [])
    ):
        issues.add("sdwan-l3vpn-manager-preview-and-route-exchange-review-required")
    if profile == "iosxe" and any("iosxe-eogre" in cfg for cfg in port_configs):
        from .iosxe_eogre import source_addresses, source_findings, source_index

        eogre_index = source_index(port_configs)
        seen = set()
        for cfg in port_configs:
            if not (tunnel := cfg.get("iosxe-eogre")):
                continue
            issues.add("iosxe-eogre-endpoint-learning-and-forwarding-review-required")
            issues.update(source_findings(tunnel, eogre_index))
            if "address-client" in cfg:
                issues.add("iosxe-eogre-dhcp-lease-unverified")
            for endpoint in source_addresses(tunnel, eogre_index) or {tunnel["source-interface"]}:
                identity = (tunnel["transport"], endpoint, tunnel["tunnel-key"], tunnel["vlan-id"])
                if identity in seen:
                    issues.add("iosxe-eogre-overlapping-service-review-required")
                seen.add(identity)
    if profile == "eos" and any(
        cfg.get("ip-tunnel", {}).get("mode") == "gre-ipv4" for cfg in port_configs
    ):
        if "eos-vxlan" in device or "vxlan" in device.get("overlays", {}):
            issues.add("eos-gre-vxlan-coexistence-unsupported")
        if "multi-chassis" in device:
            issues.add("eos-gre-mlag-coexistence-unsupported")
    if any("nhrp" in cfg.get("ip-tunnel", {}) for cfg in port_configs):
        issues.add("nhrp-registration-reachability-and-security-review-required")
    if "vyos-bgp-policy" in device:
        issues.add("vyos-bgp-policy-peer-policy-and-family-review-required")
    if (
        device.keys() & {"cisco-nve", "vyos-vxlan", "eos-vxlan", "xr-evpn", "sonic-fabric"}
        or any("irb-gateway" in cfg or "vyos-ethernet-tunnel" in cfg for cfg in port_configs)
        or "evpn" in device.get("routing", {}).get("bgp", {})
    ):
        issues.add("fabric-underlay-and-forwarding-review-required")
    if "evpn-multihoming" in device.get("cisco-nve", {}):
        fabric = device["cisco-nve"]
        issues.add("nxos-esi-peer-platform-and-failover-review-required")
        if not fabric.get("esi-core-interface"):
            issues.add("nxos-esi-core-tracking-missing")
        if not fabric.get("cisco-esi-interface"):
            issues.add("nxos-esi-no-ethernet-segments")
        if "esi-frr-source" not in fabric:
            issues.add("nxos-esi-check-pip-mode-fast-reroute-source")
    if "multisite-site-id" in device.get("cisco-nve", {}):
        issues.add(
            "nxos-evpn-multisite-platform-license-underlay-and-site-consistency-review-required"
        )
    if switching := device.get("sonic-switching"):
        if switching.keys() & {"port", "global", "vlan-stp", "vlan-port-stp"}:
            issues.add("sonic-stp-topology-and-mode-review-required")
        if switching.keys() & {"vlan-stp", "vlan-port-stp"}:
            if switching.get("global", {}).get("mode") != "pvst":
                issues.add("sonic-stp-vlan-mode-unconfirmed")
            disabled_vlans = {
                v["vlan-id"] for v in switching.get("vlan-stp", []) if not v["enabled"]
            }
            disabled_ports = {
                p["interface"] for p in switching.get("port", []) if p.get("enabled") is False
            }
            if any(
                p["vlan-id"] in disabled_vlans or p["interface"] in disabled_ports
                for p in switching.get("vlan-port-stp", [])
            ):
                issues.add("sonic-stp-vlan-port-disabled-parent-review-required")
        if switching.get("mclag-domain") or switching.get("mclag-member"):
            issues.add("sonic-mclag-peer-and-dual-active-review-required")
            if any(
                cfg["name"].startswith("Ethernet") and "lanes" not in cfg for cfg in port_configs
            ):
                issues.add("sonic-mclag-port-lane-map-missing")
        if switching.get("mclag-unique-ip"):
            issues.add("sonic-mclag-unique-ip-peer-address-review-required")
    if profile == "sonic" and "fdb-sync-mode" in device.get("sonic-switching", {}):
        issues.add("sonic-fdb-sync-transport-review-required")
    if any("sonic-ra" in cfg and cfg["name"].startswith("Vlan") for cfg in port_configs):
        issues.add("sonic-vlan-router-advertisement-review-required")
    if profile == "sonic":
        issues.update(sonic.mtu_reviews(device))
    if any("nd-mtu" in cfg.get("sonic-ra", {}) for cfg in port_configs):
        issues.add("sonic-ra-mtu-advertisement-and-host-behavior-review-required")
    if any({"sonic-proxy-arp", "sonic-grat-arp"} & cfg.keys() for cfg in port_configs):
        issues.add("sonic-arp-control-behavior-review-required")
    if "sonic-bgp" in device:
        from . import sonic_bgp

        issues.update(sonic_bgp.issues(device))
    if "sonic-fg-ecmp" in device:
        issues.add("sonic-fg-ecmp-platform-capability-review-required")
        if any(
            row.get("legacy-missing-max-next-hops")
            for row in device["sonic-fg-ecmp"].get("group", [])
        ):
            issues.add("sonic-fg-ecmp-pinned-yang-max-next-hops-required")
    if profile in {"iosxr", "nxos", "iosxe"}:
        from .macsec import exposure_reviews, transport_reviews

        for policy in device.get("macsec", {}).get("policy", []):
            issues.update(exposure_reviews(policy["config"]))
        for cfg in port_configs:
            issues.update(transport_reviews(cfg.get("macsec-transport")))
    if profile == "eos":
        if "eos-entropy-source" in system:
            issues.add("eos-hardware-entropy-source-verification-required")
            issues.add("eos-hardware-entropy-ceos-4-35-8m-not-retained")
        if settings := device.get("macsec", {}).get("eos-global"):
            from .macsec import eos_global_reviews

            issues.update(eos_global_reviews(settings))
        if any("macsec" in cfg for cfg in port_configs):
            issues.add("eos-macsec-key-provisioning-and-secured-port-review-required")
        if any("macsec" in cfg and "." in cfg["name"] for cfg in port_configs):
            issues.add("eos-tagged-macsec-ceos-4-35-8m-rejection-review-required")
        for policy in device.get("macsec", {}).get("policy", []):
            macsec_config = policy["config"]
            if macsec_config.get("eos-allow-unprotected"):
                issues.add("eos-macsec-unprotected-traffic-allowed")
            elif "eos-allow-unprotected" in macsec_config:
                issues.add("eos-macsec-unprotected-fallback-removal-readback-required")
            if "eos-key-retirement-immediate" in macsec_config:
                issues.add("eos-macsec-key-retirement-and-election-review-required")
            if "eos-include-sci" in macsec_config:
                issues.add("eos-macsec-sci-platform-and-peer-review-required")
            if macsec_config.get("eos-replay-disabled"):
                issues.add("eos-macsec-replay-disabled-review-required")
            if "replay-window" in macsec_config:
                issues.add("eos-macsec-replay-window-review-required")
            if "eos-mka-rekey-period" in macsec_config:
                issues.add("eos-macsec-rekey-period-and-peer-review-required")
    if profile == "iosxe" and any(
        "fallback-key-chain" in cfg.get("macsec", {}) for cfg in port_configs
    ):
        issues.add("macsec-fallback-port-key-lifetime-and-peer-review-required")
    if profile == "iosxe_sdwan" and any("managed-macsec" in cfg for cfg in port_configs):
        issues.add("sdwan-macsec-manager-key-provisioning-and-physical-link-review-required")
        groups = {}
        physical = {
            port["name"]: port["config"]
            for port in device["interfaces"]["interface"]
            if "." not in port["name"]
        }
        for port in device["interfaces"]["interface"]:
            config = port["config"]
            link = config.get("managed-macsec")
            if group := config.get("channel-group"):
                groups.setdefault(group["id"], []).append(bool(link and link.get("enabled")))
            if link:
                if link.keys() & {"eapol-destination", "eapol-ethertype"}:
                    issues.add("sdwan-macsec-eapol-transparency-review-required")
                if link.get("replay-window") == 0:
                    issues.add("sdwan-macsec-strict-replay-window-review-required")
                if "." in port["name"]:
                    issues.add("sdwan-macsec-parent-inheritance-review-required")
                    parent = physical.get(port["name"].split(".")[0], {})
                    if parent.get("managed-macsec", {}).get("enabled") is not True:
                        issues.add("sdwan-macsec-parent-activation-unconfirmed")
                    if parent.get("enabled") is False:
                        issues.add("sdwan-macsec-parent-shutdown")
                    continue
                if link.get("access-control") != "must-secure":
                    issues.add("sdwan-macsec-access-control-review-required")
                if not {"policy", "key-chain", "enabled"} <= link.keys():
                    issues.add("sdwan-macsec-incomplete-explicit-binding")
                if "dot1q-in-clear" in link:
                    issues.add("sdwan-macsec-clear-vlan-tag-review-required")
        if any(any(values) for values in groups.values()):
            issues.add("sdwan-macsec-complete-member-inventory-review-required")
        if any(any(values) and not all(values) for values in groups.values()):
            issues.add("sdwan-macsec-partial-bundle-protection")
    if profile == "vyos" and any("vyos-macsec" in cfg for cfg in port_configs):
        disabled = {cfg["name"] for cfg in port_configs if cfg.get("enabled") is False}
        for cfg in port_configs:
            if settings := cfg.get("vyos-macsec"):
                if settings.keys() & {
                    "mka-cak-template",
                    "mka-cak-256-template",
                    "static-tx-template",
                    "static-tx-256-template",
                }:
                    issues.add("vyos-macsec-placeholder-provisioning-required")
                if cfg["name"] in disabled or settings["source-interface"] in disabled:
                    issues.add("macsec-disabled-interface")
                if settings.get("encrypt") is not True:
                    issues.add("macsec-authentication-only-review-required")
    for transport in device.get("sd-wan", {}).get("transport", []):
        if transport.get("local-access-group"):
            issues.add("sdwan-local-access-group-direction-and-device-readback-required")
            issues.add("managed-release-template-ownership-and-rollback-review-required")
        if transport.get("tunnel", {}).get("encapsulation-options"):
            issues.add("sdwan-transport-tloc-and-weight-review-required")
        for service in transport.get("tunnel", {}).get("service", []):
            name = service["name"]
            if service["enabled"]:
                if name in {"all", "https", "netconf", "snmp", "sshd"}:
                    issues.add("sdwan-transport-management-access-review-required")
                if name in {"all", "ntp"}:
                    issues.add("sdwan-transport-ntp-server-review-required")
            elif name in {"dhcp", "dns", "ntp", "stun"}:
                issues.add("sdwan-transport-service-denial-release-review-required")
    if "iosxr-nsr-disabled" in device.get("routing", {}).get("bgp", {}).get("config", {}):
        issues.add("iosxr-bgp-nsr-state-synchronization-review-required")
    if "stack-members" in device:
        issues.add("stack-members-sku-ring-and-interface-map-review-required")
    if chassis := device.get("chassis-control"):
        issues.add("chassis-hardware-and-redundancy-review-required")
        if fpd := chassis.get("fpd"):
            issues.add("iosxr-fpd-maintenance-window-review-required")
            if "power-module" in fpd or fpd.get("auto-upgrade"):
                issues.add("iosxr-fpd-power-module-release-review-required")
            if ("power-module" in fpd or fpd.get("auto-reload")) and not fpd.get("auto-upgrade"):
                issues.add("iosxr-fpd-auto-upgrade-state-review-required")
        if npu := chassis.get("npu-power"):
            issues.add("iosxr-npu-power-profile-reload-review-required")
            if any(row["mode"] == "high" for row in npu.get("line-card", [])):
                issues.add("iosxr-npu-high-mode-line-card-support-review-required")
        if "fabric-fec-monitor-disabled" in chassis:
            issues.add("iosxr-fabric-fec-monitor-disabled-review-required")
        if chassis.keys() & {
            "supply-redundancy",
            "module-power",
            "configured-power-capacity",
            "feed-redundancy",
        }:
            issues.add("chassis-power-budget-and-redundancy-review-required")
        if "shutdown" in chassis or any(
            row["state"] == "disabled" for row in chassis.get("module-power", [])
        ):
            issues.add("chassis-module-shutdown-review-required")
    if stack := device.get("stackwise-ports"):
        issues.add("stackwise-virtual-reload-and-physical-peer-review-required")
        links = [row for row in stack["interface"] if "stackwise-virtual-link" in row]
        if not links or len(links) == len(stack["interface"]):
            issues.add("stackwise-virtual-link-and-dual-active-detection-review-required")
        names = {row["name"] for row in stack["interface"]}
        if any(cfg["name"] in names and cfg.get("enabled") is False for cfg in port_configs):
            issues.add("stackwise-port-shutdown")
    if "managed-ha" in device:
        issues.add("sdwan-ha-manager-preview-and-peer-review-required")
        if device["managed-ha"].get("application-enabled"):
            issues.add("sdwan-ha-application-without-groups-review-required")
        if any(
            row.keys() & {"track", "track-enable"} for row in device["managed-ha"].get("group", [])
        ):
            issues.add("sdwan-ha-tracker-ownership-and-failover-review-required")
    if device.get("sd-wan", {}).keys() & {"port-channel-hash", "ipv4-algorithm", "ipv6-algorithm"}:
        issues.add("sdwan-load-sharing-release-and-path-review-required")
    if any(
        "iosxe-maximum-paths" in row for row in device.get("routing", {}).get("ospfv2-process", [])
    ):
        issues.add("iosxe-ospf-platform-path-limit-review-required")
    if any(
        "iosxe-spf-throttle" in row for row in device.get("routing", {}).get("ospfv2-process", [])
    ):
        issues.add("iosxe-spf-throttle-convergence-review-required")
    if "eos-l2-forwarding" in device:
        issues.add("eos-macsec-frame-forwarding-tcam-and-port-review-required")
        issues.add("eos-l2-protocol-ceos-4-35-8m-unavailable")
    if "eos-file-systems" in device:
        issues.add("eos-nfs-export-permissions-and-storage-review-required")
    if "eos-roles" in device:
        issues.add("eos-custom-role-assignment-and-command-authorization-review-required")
    if events := device.get("event-registration"):
        if events["profile"] == "iosxr":
            issues.add("iosxr-eem-file-authorization-and-runtime-review-required")
        else:
            issues.add("eos-event-handler-command-and-trigger-review-required")
            if any(h["trigger"] == "onboot" for h in events["event-handler"]):
                issues.add("eos-onboot-also-triggers-on-configuration-exit")
    if hosting := device.get("cisco-app-hosting"):
        issues.add("cisco-hosting-guest-network-capacity-and-platform-review-required")
        if hosting["profile"] == "iosxr":
            issues.add("iosxr-appmgr-dual-rp-address-and-resource-review-required")
    if provision := device.get("cisco-provisioning"):
        issues.add("cisco-provisioning-startup-and-external-service-review-required")
        if "autoinstall" in provision:
            issues.add("ios-autoinstall-tftp-integrity-review-required")
        if "cns-initial" in provision:
            issues.add("iosxe-cns-first-boot-only-review-required")
        if "pnp-profile" in provision:
            issues.add("iosxe-pnp-endpoint-and-certificate-review-required")
        if provision.get("perpetual-poap"):
            issues.add("nxos-poap-reload-with-saved-config-review-required")
    if "cisco-boot" in device:
        issues.add("cisco-boot-filesystem-and-recovery-review-required")
    if environment := device.get("eos-environment"):
        issues.add("eos-cooling-policy-and-sensor-review-required")
        if "ignore" in (
            environment.get("overheat-action"),
            environment.get("insufficient-fans-action"),
        ):
            issues.add("eos-automatic-thermal-shutdown-override")
        if environment.get("fan-speed", {}).get("mode") == "override":
            issues.add("eos-manual-fan-speed-override")
    if "eos-boot" in device:
        issues.add("eos-boot-image-and-console-recovery-review-required")
    if "xr-bootz" in device:
        issues.add("xr-bootz-trust-and-provisioning-review-required")
    if "xr-config-groups" in device:
        issues.add("xr-group-inheritance-and-override-review-required")
    if "xr-iccp" in device:
        issues.add("iosxr-iccp-ldp-and-peer-review-required")
    for config in port_configs:
        bundle = config.get("iosxr-bundle", {})
        if bundle.keys() & {"mlacp-iccp-group", "mlacp-port-priority"}:
            issues.add("iosxr-mlacp-peer-and-topology-review-required")
        if (
            "lacp-switchover-suppress-flaps" in bundle
            and "wait-while" in bundle
            and bundle["lacp-switchover-suppress-flaps"] <= bundle["wait-while"]
        ):
            issues.add("iosxr-lacp-suppression-and-wait-timer-review-required")
    if "ethernet-breakout" in device:
        issues.add("breakout-hardware-and-port-migration-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-breakout-manager-preview-review-required")
    if ipsec := device.get("ipsec"):
        from . import ipsec_policy

        issues.update(ipsec_policy.issues(ipsec))
    if "eos-dcbx" in device:
        issues.update(eos_dcbx.review(device))
    if "pfc" in device:
        issues.add("pfc-queue-and-peer-review-required")
        if profile == "eos" and any("mode" not in row for row in device["pfc"]["interface"]):
            issues.add("eos-pfc-enablement-unspecified")
    if "xr-trustsec" in device:
        issues.add("xr-trustsec-line-card-and-tag-propagation-review-required")
    if "xr-linux-protection" in device:
        issues.add("iosxr-app-hosting-linux-traffic-protection-review-required")
    if device.keys() & {"cisco-trustsec", "xr-trustsec"}:
        issues.add("trustsec-tag-and-enforcement-review-required")
    if "snmp-views" in device:
        issues.add("snmp-view-access-and-mib-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-snmp-view-manager-review-required")
        if any("*" in row["subtree"] for row in device["snmp-views"]["view-rule"]):
            issues.add("snmp-view-wildcard-review-required")
    if "snmp-notifications" in device:
        issues.add("snmp-notification-delivery-review-required")
    nat44 = device.get("nat44", {})
    if profile == "eos" and any(
        "eos-static-nat" in row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
    ):
        issues.add("eos-static-nat-platform-and-reverse-path-review-required")
    if profile in {"ios", "iosxe"} and nat44:
        from .nat44 import review_interfaces, review_route_maps

        review_interfaces(nat44, device.get("interfaces", {}).get("interface", []), issues)
        review_route_maps(nat44, device.get("routing-policy", {}), issues)
        if any(v in (0, "never") for v in nat44.get("translation-timeouts", {}).values()):
            issues.add("nat44-timeout-expiry-review-required")
    for service in nat44.get("cgn-service", []):
        for row in service["vrf-map"]:
            if not row.keys() & {"tcp-sequence-check", "filter-policy"}:
                continue
            issues.add("iosxr-cgn-firewall-vsm-and-session-review-required")
            if "outside-vrf" not in row:
                issues.add("iosxr-cgn-firewall-vrf-map-missing")
            if row.get("filter-policy") == "address-only":
                issues.add("iosxr-cgn-firewall-return-port-not-checked")
            if "difference-window" in row.get("tcp-sequence-check", {}):
                issues.add("iosxr-cgn-firewall-explicit-tcp-window")
    if nat := device.get("vyos-nat"):
        if "nat64" in nat:
            issues.add("vyos-nat64-prefix-routing-and-kernel-port-review-required")
        if "cgnat" in nat:
            issues.add("vyos-cgnat-subscriber-allocation-and-logging-review-required")
        if "nat44" in device:
            issues.add("vyos-nat-policy-interaction-review-required")
    if mgmt := device.get("vyos-management"):
        issues.update(vyos_management.issues(mgmt, device))
    if "vyos-ipoe" in device:
        issues.add("vyos-ipoe-address-allocation-client-identity-and-shaping-review-required")
    if edge := device.get("vyos-edge-services"):
        if "webproxy" in edge:
            issues.add("vyos-webproxy-listener-acl-and-content-review-required")
        if remote := edge.get("ipsec-remote-access"):
            issues.add("vyos-remote-access-pki-policy-and-routing-review-required")
            if not remote.get("connection"):
                issues.add("vyos-remote-access-pool-only")
            elif any("client-mode" not in row for row in remote["connection"]):
                issues.add("vyos-remote-access-client-authentication-unspecified")
    if ipsec := device.get("vyos-ipsec"):
        issues.update(vyos_ipsec.issues(ipsec, device))
    if profile == "vyos":
        issues.update(vyos_offload.issues(device))
        if system.get("vyos-lldp-snmp"):
            issues.add("vyos-lldp-snmp-service-required")
        if system.get("vyos-lldp-management-address"):
            issues.add("vyos-lldp-management-address-assignment-review-required")
        if system.get("vyos-lldp-location"):
            issues.add("vyos-lldp-med-location-and-advertisement-review-required")
    if profile == "sonic" and (
        system.get("lldp-enabled") is False
        or {
            "lldp-system-name",
            "lldp-system-description",
            "lldp-suppress-mgmt-address-tlv",
            "lldp-suppress-system-capabilities-tlv",
        }
        & system.keys()
    ):
        issues.add("sonic-lldp-daemon-delivery-and-advertisement-review-required")
    if firewall := device.get("vyos-firewall-base"):
        issues.update(vyos_firewall_base.issues(firewall))
    if hft := device.get("sonic-hft"):
        issues.update(sonic_hft.issues(hft))
    if dialout := device.get("sonic-dialout"):
        issues.update(sonic_dialout.issues(dialout))
    if services := device.get("sonic-management"):
        issues.update(sonic_management.issues(services))
    if features := device.get("sonic-feature"):
        issues.update(sonic_features.issues(features))
    if "sonic-techsupport" in device:
        issues.update(
            {
                "sonic-techsupport-diagnostic-collection-review-required",
                "sonic-techsupport-rate-and-trigger-review-required",
                "sonic-techsupport-storage-cleanup-review-required",
                "sonic-techsupport-data-handling-and-retention-review-required",
            }
        )
    if chassis := device.get("sonic-chassis"):
        if "module" in chassis:
            issues.add("chassis-power-and-redundancy-review-required")
            if any(module.get("graceful-shutdown-timeout") == 0 for module in chassis["module"]):
                issues.add("chassis-immediate-power-off")
        if "system-port" in chassis:
            issues.add("voq-asic-topology-review-required")
        if "thermal-poller" in chassis:
            issues.add("thermal-sensor-polling-review-required")
    if ops := device.get("sonic-non-bgp-ops"):
        issues.update(sonic_ops.issues(ops))
    if "sdwan-ptp" in device:
        issues.add("sdwan-ptp-manager-preview-and-port-review-required")
    if device.keys() & {"eos-ptp", "cisco-ptp", "eos-synce", "sdwan-ptp"}:
        issues.add("clock-hardware-profile-and-lock-review-required")
    if telemetry := device.get("telemetry"):
        issues.add("telemetry-transport-authentication-and-access-review-required")
        if profile == "iosxe":
            agent = telemetry.get("gnmi", {})
            if agent.get("server-enabled"):
                issues.add("iosxe-gnxi-cleartext-listener")
            if agent.get("secure-server-enabled"):
                if "secure-trustpoint" not in agent:
                    issues.add("iosxe-gnxi-trustpoint-unspecified")
                if not agent.get("secure-client-auth"):
                    issues.add("iosxe-gnxi-client-authentication-not-explicit")
                if agent.get("server-enabled") and agent.get("secure-port", 9339) == agent.get(
                    "port", 50052
                ):
                    issues.add("iosxe-gnxi-listener-port-conflict")
            if any(row.get("on-change") for row in telemetry.get("subscription", [])):
                issues.add("iosxe-telemetry-on-change-path-review-required")
        if profile == "eos" and telemetry.get("eos-gnmi", {}).get("enabled"):
            issues.add("eos-gnmi-api-no-shutdown-release-review-required")
        if profile == "eos" and telemetry.get("eos-gnmi", {}).get("provider-eos-native"):
            issues.add("eos-gnmi-native-origin-review-required")
        if profile == "iosxr" and (agent := telemetry.get("gnmi")):
            issues.add("iosxr-grpc-certificate-trust-and-authorization-review-required")
            if not agent.get("port"):
                issues.add("iosxr-grpc-effective-listener-unverified")
            if not agent.get("tls-mutual"):
                issues.add("iosxr-grpc-mutual-authentication-not-explicit")
    if "ipv6-first-hop-security" in device:
        issues.add("ipv6-first-hop-enforcement-review-required")
    if sid := device.get("xr-segment", {}).get("sid"):
        issues.add("iosxr-sid-domain-allocation-and-platform-review-required")
        if sid["adjacency-sid"]:
            issues.add("iosxr-adjacency-sid-local-block-and-link-review-required")
        if sid["mapping-server"]:
            issues.add("iosxr-srms-advertisement-and-prefix-range-review-required")
    if "srlb" in device.get("xr-segment", {}):
        issues.add("iosxr-srlb-active-pending-and-label-conflict-review-required")
    if "xr-segment" in device:
        issues.add("iosxr-segment-routing-label-and-forwarding-review-required")
    if mirrors := device.get("xr-mirroring"):
        issues.add("mirror-session-capability-and-data-exposure-review-required")
        if any("destination" in row for row in mirrors["session"]):
            issues.add("mirror-remote-destination-review-required")
        if any("file" in row for row in mirrors["session"]):
            issues.add("iosxr-mirror-buffer-capacity-and-retention-review-required")
            if any(
                src.get("file-direction") in ("both", "tx-only")
                for row in mirrors["session"]
                for src in row["source"]
            ):
                issues.add("iosxr-mirror-tx-release-and-line-card-review-required")
    if mirrors := device.get("mirroring"):
        if "platform" in mirrors:
            issues.add("iosxe-smx-intra-module-and-tag-handling-review-required")
        issues.add("mirror-session-capability-and-data-exposure-review-required")
        if any(
            row["destination"]["kind"] in {"erspan", "gre"}
            for row in mirrors.get("mirror-session", [])
        ):
            issues.add("mirror-remote-destination-review-required")
    if trust := device.get("trust-profiles"):
        issues.add("tls-trust-anchor-and-peer-validation-review-required")
        if any(row.get("revocation-check") == "none" for row in trust.get("trustpoint", [])):
            issues.add("certificate-revocation-disabled")
        if http_api := trust.get("http-commands"):
            if (
                http_api.get("enabled") is True
                or http_api.get("https-enabled") is True
                or any(row.get("enabled") is True for row in http_api.get("vrf", []))
            ):
                issues.add("management-api-exposure-review-required")
            if http_api.get("vrf"):
                issues.add("eos-http-api-vrf-and-service-acl-review-required")
        if trust.get("nxapi", {}).get("certificate") == "sudi":
            issues.add("nxapi-sudi-certificate-replacement-review-required")
    if profile == "iosxe_sdwan":
        if device.keys() & {
            "console",
            "eem-applet",
            "trust-profiles",
            "cisco-trustsec",
            "cisco-licensing",
            "iox",
            "managed-services",
            "managed-sig",
        }:
            issues.add("managed-release-template-ownership-and-rollback-review-required")
        if any(
            b["target-kind"] == "interface-control-plane"
            for b in device.get("qos", {}).get("qos-service-policy-binding", [])
        ):
            issues.add("managed-interface-control-policy-template-syntax-and-punt-review-required")
        if sig := device.get("managed-sig"):
            issues.update(managed_sig.review(sig))
        if services := device.get("managed-services"):
            issues.update(
                managed_services.review(services, device.get("interfaces", {}).get("interface", []))
            )
        if local := device.get("sd-wan", {}).get("managed-policy"):
            issues.update(managed_policy.review(local))
            issues.add("managed-release-template-ownership-and-rollback-review-required")
        wan = device.get("sd-wan", {})
        issues.update(sdwan_bootstrap.review(wan, port_configs))
        if "gps-location" in wan.get("config", {}):
            issues.add("sdwan-location-privacy-and-manager-preview-review-required")
        if wan.keys() & {"bfd-app-route", "bfd-enhanced-app-route", "bfd-sla-dampening"}:
            issues.add("sdwan-app-route-release-and-peer-review-required")
            issues.add("managed-release-template-ownership-and-rollback-review-required")
        for color in wan.get("bfd-color", []):
            if "multiplier" in color:
                issues.add("sdwan-bfd-color-multiplier-review-required")
            if color.get("hello-interval", 0) > 300000:
                issues.add("sdwan-bfd-manager-hello-interval-limit-review-required")
        managed_vpns = wan.get("multicast-vpn", [])
        multicast_instances = device.get("multicast", {}).get("multicast-instance", [])
        if managed_vpns or any(
            row.get("routing") or row.get("multicast-link") for row in multicast_instances
        ):
            issues.add("sdwan-multicast-manager-and-topology-review-required")
        if any(row.get("msdp-interworking") for row in managed_vpns):
            issues.add("sdwan-msdp-interworking-peer-and-cli-template-review-required")
    if "sdwan-l2vpn" in device:
        issues.add("sdwan-l2vpn-manager-bridge-and-peer-review-required")
    if nexus_l2vpn := device.get("nxos-l2vpn"):
        issues.add("nxos-n7k-l2vpn-platform-line-card-license-review-required")
        issues.add("nxos-l2vpn-mpls-transport-and-pseudowire-peer-review-required")
        if nexus_l2vpn.get("nx-l2vpn-vfi"):
            issues.add("nxos-vpls-peer-mesh-and-split-horizon-review-required")
        if nexus_l2vpn.keys() & {"nx-l2vpn-efp", "nx-vpls-bridge-domain"}:
            issues.add("nxos-n7k-efp-bridge-domain-capability-review-required")
    if vyos_segment := device.get("vyos-segment"):
        if vyos_segment.keys() & {
            "global-block",
            "local-block",
            "prefix-sid",
            "maximum-label-depth",
        }:
            issues.add("vyos-sr-mpls-label-plan-and-underlay-review-required")
        if vyos_segment.get("segment-list") or vyos_segment.get("database-import-protocol"):
            issues.add("vyos-sr-te-ted-and-segment-list-review-required")
        if vyos_segment.get("srv6-static-route"):
            issues.add("vyos-srv6-static-route-sid-reachability-review-required")
        if vyos_segment.get("ti-lfa"):
            issues.add("vyos-ti-lfa-interface-and-failure-testing-review-required")
    if "nxos-segment" in device:
        issues.add("nxos-segment-routing-platform-release-and-underlay-review-required")
        issues.add("nxos-segment-routing-label-allocation-and-forwarding-review-required")
        if device["nxos-segment"].get("locator"):
            issues.add("nxos-srv6-platform-and-mpls-coexistence-review-required")
        if device["nxos-segment"].get("pce"):
            issues.add("nxos-srte-pce-reachability-and-policy-review-required")
    if "rpki" in device or origin_maps(device):
        issues.add("rpki-cache-reachability-and-origin-policy-review-required")
    if "nxos-source-interface" in device.get("dhcpv6", {}) or any(
        "source-interface" in row for row in device.get("dhcpv6", {}).get("relay", [])
    ):
        issues.add("nxos-dhcpv6-relay-source-address-and-reachability-review-required")
    if device.get("dhcpv6", {}).keys() & {"server-pool", "eos-global-dns-server"}:
        issues.add("dhcp-server-allocation-and-binding-review-required")
    if any("static-delegation" in pool for pool in device.get("dhcpv6", {}).get("server-pool", [])):
        issues.add("dhcpv6-client-identity-and-delegated-prefix-review-required")
    if device.keys() & {"cisco-dhcp", "dhcp-scopes"}:
        issues.add("dhcp-server-allocation-and-binding-review-required")
        if profile == "vyos" and any(
            "subnet-id" not in subnet
            for group in device["dhcp-scopes"]["shared-network"]
            for subnet in group["subnet"]
        ):
            issues.add("dhcp-subnet-id-review-required")
        if profile == "iosxe_sdwan":
            issues.add("dhcp-manager-delivery-review-required")
    if profile == "iosxe_sdwan" and "smart-relay" in device.get("dhcp-relay", {}).get("global", {}):
        issues.add("sdwan-dhcp-smart-relay-retry-and-manager-review-required")
    elif profile in {"ios", "iosxe", "nxos", "eos"} and "dhcp-relay" in device:
        from . import relay_selection

        issues.update(relay_selection.issues(device))
    if exports := device.get("sonic-redistribution"):
        issues.add("redistribution-route-export-review-required")
        if any("route-map" not in row for row in exports.get("redistribution", [])):
            issues.add("unfiltered-redistribution-review-required")
    if sonic_dhcp := device.get("sonic-dhcp"):
        if "relay-target" in sonic_dhcp:
            issues.add("dhcp-relay-target-review-required")
        if sonic_dhcp.keys() - {"profile", "relay-target"}:
            issues.add("dhcp-server-allocation-and-binding-review-required")
            issues.update(sonic_dhcp_checks.issues(device))
    if "ethernet-oam" in device:
        issues.add("ethernet-oam-peer-and-hardware-review-required")
    clients = [cfg["address-client"] for cfg in port_configs if "address-client" in cfg]
    if any(c.get("autoconfig") for c in clients):
        issues.add("ipv6-autoconfig-prefix-and-router-advertisement-review-required")
    if any(c.get("autoconfig-default") for c in clients):
        issues.add("ipv6-autoconfig-default-route-review-required")
    if any(c.get("autoconfig") is False or c.get("ipv6-enable") is False for c in clients):
        issues.add("ipv6-interface-address-removal-review-required")
    if any("ipv4" in c or "ipv6" in c for c in clients):
        issues.add("dhcp-client-address-and-default-route-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-dhcp-client-manager-delivery-review-required")
    if "icmp" in system or any("ipv4-icmp" in cfg for cfg in port_configs):
        issues.add("icmp-control-plane-review-required")
    if profile == "iosxe_sdwan" and any("ipv4-icmp" in cfg for cfg in port_configs):
        issues.add("sdwan-lan-ip-manager-preview-and-service-review-required")
    if any(
        "on-match" in row
        for group in device.get("routing-policy", {}).get("route-map", [])
        for row in group["statement"]
    ):
        issues.add("route-map-continuation-and-set-order-review-required")
    policy = device.get("routing-policy", {})
    if any(item["kind"] == "large-community" for item in policy.get("bgp-filter", [])) or any(
        row.keys() & {"match-large-community", "set-large-community"}
        for rows in [
            policy.get("route-policy", []),
            *(group["statement"] for group in policy.get("route-map", [])),
        ]
        for row in rows
    ):
        issues.add("bgp-large-community-policy-and-advertisement-review-required")
    if any("set-med" in row for row in device.get("routing-policy", {}).get("route-policy", [])):
        issues.add("iosxr-bgp-med-and-attachment-review-required")
    if any(
        "set-metric" in row
        for group in device.get("routing-policy", {}).get("route-map", [])
        for row in group["statement"]
    ):
        issues.add("route-map-metric-and-attachment-review-required")
        if profile == "iosxe_sdwan":
            issues.add("sdwan-route-map-manager-delivery-review-required")
    if (
        "pbr-policy" in device
        or any("pbr-attachment" in cfg for cfg in port_configs)
        or any(
            "pbr" in row
            for group in device.get("routing-policy", {}).get("route-map", [])
            for row in group["statement"]
        )
    ):
        issues.add("pbr-forwarding-review-required")
        if profile == "iosxe_sdwan":
            issues.add("pbr-manager-delivery-review-required")
    if profile == "eos":
        objects = [r["name"] for r in system.get("eos-track", [])]
        objects.extend(
            track["object"]
            for port in port_configs
            for group in port.get("gateway-group", [])
            for kind in ("priority-track", "shutdown-track")
            for track in group.get(kind, [])
        )
        if any(not name.isascii() or not name.isalnum() for name in objects):
            issues.add("eos-track-name-punctuation-rejected-on-ceos")
    issues.update(ethernet.recovery_review(system))
    if profile == "eos":
        global_filter = system.get("stp-edge-defaults", {}).get("bpdu-filter")
        if any(
            cfg.get("eos-bpdu-guard")
            and cfg.get("stp-bpdu-filter", {}).get(
                "enabled", global_filter and cfg.get("eos-portfast") in {"edge", "enabled"}
            )
            for cfg in port_configs
        ):
            issues.add("eos-bpduguard-with-filter-can-disable-port")
        settings = system.get("ethernet", {})
        if (
            "bpduguard-recovery-interval" in settings
            and settings.get("bpduguard-recovery-mode") != "enabled"
        ):
            issues.add("eos-bpduguard-retry-enablement-unconfirmed")
    if profile in cisco_rep.PROFILES:
        issues.update(cisco_rep.review(system, port_configs))
    if profile == "eos":
        issues.update(
            ethernet.eos_review(system, device.get("interfaces", {}).get("interface", []))
        )
    if (
        "ethernet" in system
        or "eos-track" in system
        or any(
            {
                "ethernet",
                "sonic-autonegotiation",
                "sonic-fast-linkup",
                "sonic-link-training",
                "sonic-advertised-speeds",
            }
            & cfg.keys()
            for cfg in port_configs
        )
    ):
        issues.add("ethernet-port-and-peer-review-required")
        if any(
            "desired"
            in (
                cfg.get("ethernet", {}).get("send-pause"),
                cfg.get("ethernet", {}).get("receive-pause"),
            )
            for cfg in port_configs
        ):
            issues.add("cisco-pause-negotiated-direction-review-required")
        if profile in ethernet.IOS and any(
            ethernet.CATALYST_10G.fullmatch(cfg["name"])
            and {"send-pause", "receive-pause"}.intersection(cfg.get("ethernet", {}))
            for cfg in port_configs
        ):
            issues.add("catalyst-10g-pause-module-and-traffic-review-required")
        if profile == "iosxe_sdwan" and any(
            port["name"].lower().startswith("gigabitethernet")
            and "autonegotiation" in port["config"].get("ethernet", {})
            and "port-settings" not in port["config"]["ethernet"]
            for port in device.get("interfaces", {}).get("interface", [])
        ):
            issues.add("managed-gigabit-pause-advertisement-and-partner-review-required")
        if profile == "iosxe_sdwan" and any(
            port["name"].lower().startswith("tengigabitethernet")
            and "autonegotiation" in port["config"].get("ethernet", {})
            for port in device.get("interfaces", {}).get("interface", [])
        ):
            issues.add("managed-sfp-module-release-and-template-review-required")
    if any(
        cfg.get("ethernet", {}).get("carrier-up-ms", 10) < 10
        or cfg.get("ethernet", {}).get("carrier-down-ms", 10) < 10
        for cfg in port_configs
    ):
        issues.add("iosxr-carrier-delay-below-effective-minimum")
    if any(
        cfg.get("ethernet", {}).get("profile") == "nxos" and "udld" in cfg["ethernet"]
        for cfg in port_configs
    ) and "udld" not in system.get("nxos-feature", []):
        issues.add("nxos-udld-feature-missing")
    if "eos-segment" in device or any(
        set(p) & {"eos-segment-routing", "eos-af-repair"}
        for p in device.get("routing", {}).get("isis-process", [])
    ):
        issues.add("eos-segment-labels-paths-and-failure-recovery-review-required")
    if device.get("mpls", {}).keys() & {"eos-pseudowire", "eos-patch"}:
        issues.add("eos-patch-endpoint-mtu-and-ldp-review-required")
    if device.get("mpls", {}).get("eos-patch") and (
        "eos-vxlan" in device
        or any(
            cfg.get("mode") == "dot1q-tunnel"
            or "vlan-mapping" in cfg
            or ("dot1q" in cfg and cfg.get("routed") is False)
            for cfg in port_configs
        )
    ):
        # Arista documents tag handling interactions even on different ports.
        issues.add("eos-patch-switch-wide-tag-interaction-review-required")
    if "eos-vpls" in device.get("routing", {}).get("bgp", {}):
        issues.add("eos-vpls-peering-and-service-review-required")
    if device.get("mpls", {}).get("profile") == "iosxe_sdwan":
        issues.add("sdwan-csc-provider-peer-and-manager-review-required")
    if "mpls" in device or any("sonic-mpls-enabled" in cfg for cfg in port_configs):
        issues.add("mpls-label-forwarding-review-required")
    if "vyos-empty-protocols" in device:
        issues.add("vyos-empty-protocols-review-required")
    if "vyos-vpp" in device:
        issues.add("vyos-vpp-startup-and-memory-review-required")
    if "vyos-source-validation" in device:
        issues.add("urpf-global-and-interface-scope-review-required")
    if "vyos-source-validation" in device or any("urpf" in cfg for cfg in port_configs):
        issues.add("urpf-return-path-review-required")
        for cfg in port_configs:
            for family in ("ipv4", "ipv6"):
                options = cfg.get("urpf", {}).get(family, {})
                if "access-list" in options:
                    issues.add("urpf-exception-acl-review-required")
                if options.get("allow-self-ping"):
                    issues.add("urpf-self-ping-exception-review-required")
                if options.get("l2-src"):
                    issues.add("urpf-source-mac-and-hardware-review-required")
    if (
        "xr-storm" in device
        or "sonic-storm-control" in device
        or any("storm-control" in cfg for cfg in port_configs)
    ):
        issues.add("storm-control-hardware-review-required")
    if "xr-mstp" in device:
        issues.add("xr-mstp-topology-and-recovery-review-required")
    if "xr-mab" in device:
        issues.add("dot1x-aaa-and-access-policy-review-required")
    if profile == "iosxr":
        issues.update(xr_etree.review(device))
    xr_services = device.get("xr-services", {})
    xr_bridge_settings = xr_services.get("xr-bridge-settings", [])
    if any("routed-interface" in row for row in xr_bridge_settings):
        issues.add("xr-irb-bvi-attachment-tag-rewrite-and-forwarding-review-required")
    if (
        any(set(row) - {"group", "bridge-domain", "routed-interface"} for row in xr_bridge_settings)
        or any(
            "static-mac-address" in row
            for row in xr_services.get("ethernet-service", [])
            + xr_services.get("vpls-access-pw", [])
        )
        or any(
            "static-mac-address" in peer
            for row in xr_services.get("vpls-vfi", [])
            for peer in row["vpls-pw"]
        )
    ):
        issues.add("xr-bridge-fdb-and-forwarding-review-required")
    xr_attachments = xr_services.get("ethernet-service", [])
    xr_access_pws = xr_services.get("vpls-access-pw", [])
    xr_vfis = xr_services.get("vpls-vfi", [])
    if xr_vfis or xr_access_pws:
        issues.add("xr-vpls-split-horizon-and-peer-mesh-review-required")
    if (
        xr_vfis
        or xr_access_pws
        or xr_services.get("xr-pw-class")
        or any(row["kind"] == "pseudowire" for row in xr_attachments)
    ):
        issues.add("xr-l2vpn-mpls-transport-and-pw-encapsulation-review-required")
    if any("backup" in row for row in xr_attachments + xr_access_pws):
        issues.add("xr-l2vpn-pseudowire-failover-review-required")
    if any(row.get("split-horizon") for row in xr_attachments + xr_access_pws):
        issues.add("xr-vpls-split-horizon-and-peer-mesh-review-required")
    if any(row.get("shutdown") for row in xr_vfis):
        issues.add("xr-vpls-vfi-shutdown-service-impact-review-required")
    for attachment in xr_attachments:
        guard = attachment.get("attachment-security", {})
        if "mac-limit" in guard:
            issues.add("xr-mac-limit-action-and-recovery-review-required")
        if {"dynamic-arp-inspection", "ip-source-guard"} & guard.keys():
            issues.add("xr-attachment-binding-and-filter-review-required")
    if any("xr-outer-tag" in cfg.get("dot1q", {}) for cfg in port_configs):
        issues.add("xr-routed-qinq-platform-and-tag-review-required")
    if profile == "iosxr":
        issues.update(acl.xr_layer2_review(device, port_configs))
    if "xr-services" in device or any("xr-efp" in cfg for cfg in port_configs):
        issues.add("xr-ethernet-service-and-peer-review-required")
    if any(cfg.get("xr-efp", {}).get("ncs6k-dot1q-vlan") for cfg in port_configs):
        issues.add("xr-ncs6k-attachment-platform-and-release-review-required")
    if any("vyos-anycast" in cfg for cfg in port_configs):
        issues.add("vyos-anycast-peer-and-fdb-review-required")
    if any("vyos-bridge" in cfg for cfg in port_configs):
        issues.add("vyos-bridge-vlan-and-loop-review-required")
        issues.update(vyos_bridge.review(port_configs))
    if "vyos-qos" in device:
        issues.add("vyos-qos-qdisc-capacity-and-traffic-review-required")
    if any("vyos-qinq" in cfg for cfg in port_configs):
        issues.add("vyos-qinq-tag-mtu-and-vrf-forwarding-review-required")
    if "vyos-bridge-filter" in device:
        issues.add("bridge-filter-attachment-and-traffic-review-required")
    if "lacp" in system or any("lacp" in cfg for cfg in port_configs):
        issues.add("lacp-peer-and-platform-review-required")
        if "min-links-review-interval" in system.get("lacp", {}):
            issues.add("lacp-global-review-timer-affects-all-bundles")
        for cfg in port_configs:
            controls = cfg.get("lacp", {})
            if "min-links" in controls or "max-bundle" in controls:
                issues.add("lacp-member-limits-and-failure-policy-review-required")
            if controls.get("suspend-individual") is False or "fallback-mode" in controls:
                issues.add("lacp-unbundled-forwarding-review-required")
            if "fallback-timeout" in controls and "fallback-mode" not in controls:
                issues.add("lacp-fallback-timeout-without-mode")
            if controls.get("fallback-timeout", 30) < 30:
                issues.add("lacp-short-fallback-timeout-review-required")
    if "dot1x" in system:
        issues.add("dot1x-aaa-and-access-policy-review-required")
        for config in port_configs:
            auth = config.get("dot1x", {})
            interval = auth.get("reauthenticate")
            if isinstance(interval, int) and interval > 65535:
                issues.add("iosxe-reauthentication-release-review-required")
            if interval is not None and not auth.get("authentication-periodic"):
                issues.add("dot1x-reauthentication-activation-review-required")
            if auth.get("mab-always") or auth.get("host-mode") == "multi-host":
                issues.add("dot1x-host-admission-review-required")
    if "mac-acl" in device:
        issues.add("mac-acl-policy-and-hardware-review-required")
    if "flow-export" in device:
        issues.add("flow-export-collector-and-resource-review-required")
        if profile == "iosxe_sdwan":
            issues.add("flow-export-manager-delivery-review-required")
    if "sflow" in device:
        issues.add("sflow-export-and-sampling-review-required")
    if any("poe" in cfg.get("ethernet", {}) for cfg in port_configs):
        issues.add("poe-port-budget-and-device-review-required")
        if profile == "nxos" and "poe" not in system.get("nxos-feature", []):
            issues.add("nxos-poe-feature-missing")
    if "poe" in system.get("nxos-feature", []):
        issues.add("poe-port-budget-and-device-review-required")
    for cfg in port_configs:
        if isolation := cfg.get("port-isolation"):
            if "protected" in isolation:
                issues.add("protected-port-local-forwarding-review-required")
            if {"block-unknown-unicast", "block-unknown-multicast"} & isolation.keys():
                issues.add("switchport-unknown-flooding-review-required")
            if profile == "iosxe_sdwan":
                issues.add("managed-protected-port-module-and-preview-required")
    if any("port-security" in cfg for cfg in port_configs):
        issues.add("port-security-learning-and-violation-review-required")
        if any("secure-address" in cfg.get("port-security", {}) for cfg in port_configs):
            issues.add("secure-mac-binding-and-persistence-review-required")
        if profile == "nxos" and "port-security" not in system.get("nxos-feature", []):
            issues.add("nxos-port-security-feature-missing")
    if "active-probes" in device:
        issues.add("probe-target-and-schedule-review-required")
    if controls := device.get("eos-vlan-controls"):
        issues.add("eos-vlan-control-and-loop-prevention-review-required")
        trunks = {
            r["name"]
            for r in device.get("interfaces", {}).get("interface", [])
            if r["config"].get("mode") == "trunk"
        }
        groups = controls.get("interface-trunk-groups", [])
        for row in groups:
            if row["interface"] not in trunks:
                issues.add("eos-trunk-group-port-mode-unverified")
        if mc := device.get("multi-chassis"):
            svi = mc.get("local-interface")
            peer = mc.get("peer-link")
            disabled = set(controls.get("stp-disabled-vlans", []))
            if disabled and {f"Vlan{value}" for value in disabled} != {svi}:
                issues.add("mlag-stp-disabled-outside-control-vlan")
            for row in controls.get("vlan-trunk-groups", []):
                if f"Vlan{row['vlan-id']}" != svi:
                    continue
                members = {link["interface"] for link in groups if link["name"] == row["name"]}
                if not peer or members != {peer}:
                    issues.add("mlag-control-group-not-confined-to-peer-link")
    if mc := device.get("multi-chassis"):
        issues.add("multichassis-peer-review-required")
        if "heartbeat" in mc:
            issues.add("mlag-heartbeat-reachability-review-required")
        if mc.keys() & {"reload-delay", "reload-delay-non-mlag", "reload-delay-mode"}:
            issues.add("mlag-reload-and-convergence-review-required")
        ports = {
            entry["name"]: entry["config"]
            for entry in device.get("interfaces", {}).get("interface", [])
        }
        if not mc.get("domain") or ports.get(mc.get("peer-link"), {}).get("mode") != "trunk":
            issues.add("multichassis-domain-or-trunk-missing")
        if mc["profile"] == "eos" and not {"local-interface", "peer-address"} <= mc.keys():
            issues.add("mlag-control-endpoint-missing")
        if mc["profile"] == "nxos" and "keepalive" not in mc:
            issues.add("vpc-keepalive-missing")
    for key in ("ospfv2-process", "isis-process"):
        for process in device.get("routing", {}).get(key, []):
            for row in process.get("igp-redistribution", {}).get("source-protocol", []):
                issues.add("redistribution-route-export-review-required")
                if not row.keys() & {"route-map", "route-policy"}:
                    issues.add("unfiltered-redistribution-review-required")
    for family in device.get("routing", {}).get("bgp", {}).get("afi-safi", []):
        for source in family.get("redistribute-ospf", []):
            issues.add("redistribution-route-export-review-required")
            if not source.keys() & {"route-map", "route-policy"}:
                issues.add("unfiltered-redistribution-review-required")
    rip = device.get("rip", {})
    if rip.get("profile") == "iosxe_sdwan" and (
        "ripng-vrf-mode" in rip or any(p["family"] == "ipv6" for p in rip.get("rip-process", []))
    ):
        issues.add("managed-ripng-release-vpn-and-policy-review-required")
    for process in rip.get("rip-process", []):
        for scope in (process, *process.get("rip-interface", [])):
            disabled = (
                scope.get("split-horizon") is False or scope.get("split-horizon-mode") == "disable"
            )
            poison = (
                scope.get("poison-reverse") or scope.get("split-horizon-mode") == "poison-reverse"
            )
            if disabled:
                issues.add("rip-split-horizon-disabled")
            if poison:
                issues.add("rip-poison-reverse-peer-review-required")
            if disabled and poison and profile == "iosxr":
                issues.add("xr-rip-poison-reverse-ignored")
        if profile == "eos" and process["vrf"] != "default" and process.get("enabled") is True:
            # In cEOS, matching VRF configuration did not ensure connected routes appeared.
            issues.add("eos-rip-vrf-route-readiness-review-required")
        if (
            profile == "eos"
            and "redistribute-static-map" in process
            and process.get("enabled") is not True
        ):
            # The isolated cEOS readback included process shutdown even
            # when the input only shut the Ethernet interface.
            issues.add("eos-rip-static-export-process-enable-review-required")
        if process.keys() & {"redistribute-static-map", "redistribute-direct-map"}:
            issues.add("redistribution-route-export-review-required")
        if any(
            scope.keys() & {"route-policy-in", "route-policy-out"}
            for scope in [process, *process.get("rip-interface", [])]
        ):
            issues.add("xr-rip-import-and-export-policy-review-required")
        if profile == "iosxr" and any(
            port.get("passive") for port in process.get("rip-interface", [])
        ):
            issues.add("xr-rip-passive-receive-review-required")
        if any(
            scope.keys() & {"distribute-route-map-in", "distribute-route-map-out"}
            for scope in [process, *process.get("rip-interface", [])]
        ):
            issues.add("eos-rip-filter-precedence-and-match-review-required")
            # The cEOS lab retained interface maps in running-config but
            # selected an unapproved route. Never infer enforcement here.
            if any(
                link.keys() & {"distribute-route-map-in", "distribute-route-map-out"}
                for link in process.get("rip-interface", [])
            ):
                issues.add("eos-rip-interface-filter-lab-mismatch")
        if any(
            port.keys() & {"route-filter-in", "route-filter-out"}
            for port in process.get("rip-interface", [])
        ):
            issues.add("nxos-rip-route-filter-review-required")
        if "default-originate" in process:
            issues.add("rip-default-export-review-required")
        if timers := process.get("basic-timers"):
            if (
                min(timers["invalid"], timers["holddown"]) < 3 * timers["update"]
                or timers["flush"] <= timers["invalid"]
            ):
                issues.add("rip-timer-review-required")
        if any(
            "authentication-mode" in port or "authentication-key-chain" in port
            for port in process.get("rip-interface", [])
        ):
            issues.add("rip-authentication-review-required")
    if profile == "eos":
        stp = device.get("system", {}).get("config", {}).get("eos-spanning-tree", {})
        if stp:
            issues.add("eos-spanning-tree-topology-review-required")
        for link in device.get("interfaces", {}).get("interface", []):
            cfg = link["config"]
            if "eos-portfast" in cfg or "eos-bpdu-guard" in cfg:
                issues.add("eos-spanning-tree-port-review-required")
    if learning := device.get("mac-learning"):
        issues.add("mac-learning-platform-and-topology-review-required")
        if any(
            not row["enabled"] for scope in ("vlan", "interface") for row in learning.get(scope, [])
        ):
            issues.add("mac-learning-disabled-flooding-review-required")
    if any(
        "sonic-learn-mode" in port["config"]
        for port in device.get("interfaces", {}).get("interface", [])
    ):
        issues.add("sonic-port-learning-schema-and-forwarding-review-required")
    if timers := device.get("mac-aging"):
        issues.add("mac-aging-platform-and-learning-review-required")
        if 0 in (timers.get("global-seconds"), timers.get("routed-seconds")) or any(
            item["seconds"] == 0 for item in timers.get("vlan-timer", [])
        ):
            issues.add("mac-aging-disabled")
    if any(entry.get("drop") for entry in device.get("static-fdb", {}).get("entry", [])):
        issues.add("static-mac-drop-traffic-impact-review-required")
    fdb = device.get("static-fdb", {}).get("entry", [])
    for vlan in device.get("multicast", {}).get("snooping-vlan", []):
        if vlan.get("immediate-leave"):
            issues.add("igmp-immediate-leave-single-receiver-per-port-required")
        if "static-router-port" in vlan:
            issues.add("igmp-router-port-membership-and-forwarding-review-required")
    groups = {name for entry in fdb for name in entry.get("multicast-interface", [])}
    if groups:
        issues.add("static-multicast-replication-and-snooping-review-required")
    if profile == "eos" and fdb:
        ports = groups | {entry["interface"] for entry in fdb if "interface" in entry}
        for row in device.get("interfaces", {}).get("interface", []):
            cfg = row["config"]
            if row["name"] in ports and (cfg.get("routed") is not False or "mode" not in cfg):
                issues.add("eos-fdb-port-state-unverified")
    if profile == "eos" and "eos-chassis" in device:
        chassis = device["eos-chassis"]
        if "redundancy-protocol" in chassis:
            issues.add("eos-supervisor-redundancy-hardware-review-required")
        if "cpu-mirror-session" in chassis:
            issues.add("eos-cpu-mirroring-hardware-review-required")
    if profile == "iosxr" and has_profile_bound_bundle(device):
        issues.add("iosxr-bundle-hardware-review-required")
    if "ios-netconf" in device.get("system", {}).get("config", {}):
        issues.add("ios-netconf-access-review-required")
    if "console" in device:
        issues.add("console-access-review-required")
        if any(
            any(key.startswith("ssh-") for key in row) for row in device["console"].get("line", [])
        ):
            issues.add("eos-ssh-access-and-session-review-required")
    aaa = device.get("aaa-servers", {})
    if (
        profile == "iosxe"
        and aaa.get("enabled") is not True
        and (
            aaa.get("xe-tacacs")
            or aaa.get("group")
            or any("name" in row for row in aaa.get("server", []))
        )
    ):
        # The fresh C8000V rejected these declarations in the baseline probe.
        # A partial fragment can rely on an existing global setting. Never add it.
        issues.add("iosxe-aaa-new-model-prerequisite-unverified")
    if profile == "vyos" and aaa:
        from . import vyos_aaa

        issues.update(vyos_aaa.issues(aaa))
    if (
        profile == "nxos"
        and any(r["protocol"] == "tacacs-plus" for r in aaa.get("server", []))
        and "tacacs+" not in device.get("system", {}).get("config", {}).get("nxos-feature", [])
    ):
        issues.add("nxos-tacacs-feature-review-required")
    if profile != "vyos" and (
        aaa.get("server")
        or aaa.get("xe-tacacs")
        or aaa.get("eos-endpoints")
        or aaa.get("xr-radius")
    ):
        issues.add("aaa-external-credentials-review-required")
    aaa_methods = [*aaa.get("method-list", []), *aaa.get("command-method-list", [])]
    if aaa.get("enabled") or aaa_methods:
        # The profile cannot establish console recovery or live AAA policy.
        issues.add("aaa-access-review-required")
        radius_methods = {"group radius"} | {
            "group " + group["name"]
            for group in aaa.get("group", [])
            if group["protocol"] == "radius"
        }
        for row in aaa_methods:
            commands = row["kind"] in {"accounting-commands", "authorization-commands"}
            accounting = row["kind"].startswith("accounting-") and row["kind"] != "accounting-dot1x"
            if commands:
                issues.add("aaa-command-privilege-and-bindings-review-required")
                if set(row.get("method", [])) & {"if-authenticated", "none"}:
                    issues.add("aaa-command-authorization-fallback-review-required")
            if accounting:
                if commands and radius_methods.intersection(row.get("method", [])):
                    issues.add("aaa-command-accounting-radius-support-review-required")
                if row["kind"] == "accounting-system" and row["accounting-mode"] != "none":
                    issues.add("aaa-system-accounting-startup-review-required")
                if row["accounting-mode"] == "none":
                    issues.add("aaa-accounting-disabled-review-required")
                else:
                    issues.add("aaa-accounting-delivery-review-required")
                if row.get("broadcast") or row.get("broadcast-logger"):
                    issues.add("aaa-accounting-broadcast-review-required")
            if (commands or accounting) and row["profile"] == "iosxe_sdwan":
                issues.add("aaa-sdwan-manager-preview-review-required")
            if row["kind"] in {"authentication-dot1x", "authorization-network", "accounting-dot1x"}:
                if row["name"] != "default":
                    issues.add("wired-aaa-method-list-binding-review-required")
                if row["kind"] != "accounting-dot1x" and row["method"] != ["group radius"]:
                    issues.add("iosxe-wired-radius-method-support-review-required")
                if row.get("broadcast"):
                    issues.add("wired-accounting-broadcast-review-required")
    access = device.get("local-access", {})
    if access.get("account-privilege") or access.get("operator-membership"):
        issues.add("incomplete-account-metadata")
    if profile == "vyos":
        system = device.get("system", {}).get("config", {})
        if any(
            "vyos-bonding" in row["config"]
            for row in device.get("interfaces", {}).get("interface", [])
        ):
            issues.add("vyos-bond-peer-and-hardware-review-required")
        if any("evpn-mh" in cfg.get("vyos-bonding", {}) for cfg in port_configs):
            issues.add("vyos-evpn-segment-and-df-election-review-required")
        if system.get("vyos-commit-confirm-action"):
            issues.add("vyos-confirmed-commit-fallback-review-required")
        if "vyos-watchdog" in system:
            issues.add("vyos-watchdog-device-support-review-required")
        for instance in device.get("multicast", {}).get("multicast-instance", []):
            for link in instance.get("multicast-link", []):
                if "response-milliseconds" in link:
                    issues.add("vyos-mld-response-time-commit-risk")
                if "last-member-milliseconds" in link:
                    issues.add("vyos-mld-last-member-conversion-unverified")
        if not vyos_paths.validate(text).valid or not vyos_paths.validate(rendered).valid:
            issues.add("vyos-unverified-path")
    if profile == "sonic":
        # A stored mode/timer can outlive a failed team device startup.
        if any(
            {"lag-type", "fast-rate"} & cfg.get("sonic-portchannel", {}).keys()
            for cfg in port_configs
        ):
            issues.add("sonic-portchannel-runner-and-peer-review-required")
        if any(
            cfg.get("sonic-portchannel", {}).get("lag-type") == "STATIC" for cfg in port_configs
        ):
            issues.add("sonic-static-bundle-conflicts-with-pinned-team-manager")
        # A static route can reach Linux while the integrated FRR startup
        # path leaves SONiC's route consumer disconnected.
        if device.get("sonic-services", {}).get(
            "docker-routing-config-mode"
        ) == "split-unified" and any(
            device.get("routing", {}).get(kind) for kind in ("static-route", "vrf-static-route")
        ):
            issues.add("sonic-integrated-frr-loader-and-fpm-review-required")
        if any(
            row.get("outgoing-interface") == ""
            or row.get("sonic-options", {}).get("next-hop-vrf") == ""
            for kind in ("static-route", "vrf-static-route")
            for row in device.get("routing", {}).get(kind, [])
        ):
            issues.add("sonic-static-route-empty-path-slot-review-required")
        frr = device.get("routing", {}).get("sonic-frr", {})
        if frr.get("sonic-igmp-join") or frr.get("sonic-igmp-query"):
            issues.add("sonic-igmp-routed-interface-pimd-and-membership-review-required")
        for table in device.get("packet-filters", {}).get("access-list", []):
            issues.update(sonic.first_hop_reviews(table))
            for rule in table["rule"]:
                if table["family"] == "ipv6" and any(
                    m["kind"] == "protocol" for m in rule["match"]
                ):
                    issues.add("sonic-ipv6-acl-ip-protocol-compatibility-review-required")
                if redirect := rule.get("sonic-redirect"):
                    issues.add("sonic-acl-redirect-programming-and-traffic-review-required")
                    if "redirect-next-hop" in redirect:
                        issues.add("sonic-acl-next-hop-resolution-and-failover-review-required")
                        issues.add("sonic-acl-check-active-after-neighbor-change")
                        if len(redirect["redirect-next-hop"]) > 1:
                            issues.add("sonic-acl-redirect-group-member-state-review-required")
        if "sonic-mac" in device:
            issues.add("sonic-mac-acl-distribution-and-hardware-review-required")
        if access := device.get("sonic-access"):
            if "move-guard" in access:
                issues.add("sonic-mac-move-enforcement-unverified")
            if "pac-port" in access or "system-auth-control" in access:
                issues.add("sonic-pac-release-and-dialect-unverified")
        if any(
            "vlan-encoding" in item
            for item in device.get("overlays", {}).get("vxlan", {}).get("vlan-vni", [])
        ):
            issues.add("sonic-vxlan-numeric-vlan-release-review-required")
        for binding in device.get("sonic-qos", {}).get("qos-binding", []):
            if binding.keys() & {
                "tc-to-pg",
                "pfc-to-pg",
                "pfc-to-queue",
                "pfc-priority",
                "watchdog-priority",
            }:
                issues.add("sonic-qos-priority-headroom-and-pause-review-required")
            if binding.keys() & {"scheduler", "tc-to-queue", "pfc-to-queue"}:
                issues.add("sonic-qos-egress-queue-capability-review-required")
        if watchdog := device.get("sonic-pfc-watchdog"):
            issues.add("sonic-pfc-watchdog-buffer-and-asic-review-required")
            if any(row.get("big-red-switch") == "enable" for row in watchdog["row"]):
                issues.add("sonic-pfc-watchdog-forced-storm-all-ports")
            if any(row.get("action") == "drop" for row in watchdog["row"]):
                issues.add("sonic-pfc-watchdog-drop-traffic-impact-review-required")
        if profiles := device.get("sonic-macsec-profile"):
            from . import sonic_macsec

            issues.update(sonic_macsec.issues(profiles))
        if buffers := device.get("sonic-buffers"):
            issues.add("sonic-buffer-asic-capacity-and-queue-review-required")
            if any(
                "percentage" in row["fields"] or row["fields"].get("profile") == "NULL"
                for row in buffers["entry"]
            ):
                issues.add("sonic-dynamic-buffer-model-review-required")
        if device.get("sonic-mirroring", {}).get("session"):
            issues.add("sonic-mirror-capability-review-required")
        for source in (text, rendered):
            try:
                paths = sonic_paths.validate(source)
            except ConfigError:
                issues.add("sonic-invalid-shape")
                continue
            if paths.unverified_tables or paths.unverified_fields:
                issues.add("sonic-unverified-path")
            if paths.invalid_fields:
                issues.add("sonic-invalid-value")
        if any("OSPF" in table.upper() for table in decode_json(text)):
            try:
                issues.update(check_ospf_template(text)["issues"])
            except (ConfigError, KeyError, IndexError, TypeError):
                issues.add("sonic-ospf-unverified")
        nat = device.get("nat44", {})
        if nat.get("binding"):
            issues.add("sonic-unfiltered-nat-binding")
        if (nat.get("static-mapping") or nat.get("binding")) and nat.get("timeouts", {}).get(
            "admin-mode"
        ) != "enabled":
            issues.add("sonic-nat-activation-unconfirmed")
    return InputCheck(count, True, tuple(sorted(issues)), unresolved), _Snapshot(
        comparison_key, intent
    )


def check_device(
    platform: str,
    text: str,
    *,
    readback: str | None = None,
    implicit_vrfs: tuple[str, ...] = (),
    mirror_platform: str | None = None,
) -> DeviceCheck:
    """Check the supplied native configuration and optionally compare complete native readback.

    Typed equivalence permits canonical spellings, format changes and supported
    representation normalization. No device is contacted and no state is inferred.
    """
    if platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    if not isinstance(implicit_vrfs, tuple) or any(
        not isinstance(v, str) or not v for v in implicit_vrfs
    ):
        raise ConfigError("Invalid implicit VRF names")
    desired, left = _check(platform, text, implicit_vrfs, mirror_platform)
    observed = None
    comparison = "not-requested"
    changed_fields = ()
    passed = desired.passed
    if readback is not None:
        observed, right = _check(platform, readback, implicit_vrfs, mirror_platform)
        if left is None or right is None:
            comparison = "unavailable"
        elif left != right:
            comparison = "different"
            changed_fields = _changed_fields(left, right)
        elif text == readback:
            comparison = "identical"
        else:
            comparison = "equivalent-model"
        passed = passed and observed.passed and comparison in {"identical", "equivalent-model"}
    return DeviceCheck(platform, desired, observed, comparison, passed, changed_fields)
