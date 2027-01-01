"""Generate deterministic test vectors independently of Rosetta's production renderer."""

from __future__ import annotations

import json
from pathlib import Path

if __package__:
    from .eos_forwarding_vectors import vectors as forwarding_vectors
    from .ios_reflector_vectors import vectors as ios_reflector_vectors
    from .isis_vectors import vectors as isis_vectors
    from .large_community_vectors import vectors as large_community_vectors
    from .managed_acl_vectors import vectors as managed_acl_vectors
    from .managed_bgp_vectors import vectors as managed_bgp_vectors
    from .managed_dhcp_vectors import vectors as managed_dhcp_vectors
    from .provisioning_vectors import vectors as provisioning_vectors
    from .tracker_vectors import vectors as tracker_vectors
    from .urpf_vectors import vectors as urpf_vectors
    from .vyos_evpn_vectors import vectors as vyos_evpn_vectors
    from .vyos_mka_vectors import vectors as vyos_mka_vectors
    from .vyos_qos_vectors import vectors as vyos_qos_vectors
else:
    from eos_forwarding_vectors import vectors as forwarding_vectors
    from ios_reflector_vectors import vectors as ios_reflector_vectors
    from isis_vectors import vectors as isis_vectors
    from large_community_vectors import vectors as large_community_vectors
    from managed_acl_vectors import vectors as managed_acl_vectors
    from managed_bgp_vectors import vectors as managed_bgp_vectors
    from managed_dhcp_vectors import vectors as managed_dhcp_vectors
    from provisioning_vectors import vectors as provisioning_vectors
    from tracker_vectors import vectors as tracker_vectors
    from urpf_vectors import vectors as urpf_vectors
    from vyos_evpn_vectors import vectors as vyos_evpn_vectors
    from vyos_mka_vectors import vectors as vyos_mka_vectors
    from vyos_qos_vectors import vectors as vyos_qos_vectors

ROOT = Path(__file__).resolve().parents[1]
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet2",
    "nxos": "Ethernet1/1",
    "iosxr": "GigabitEthernet0/0/0/0",
    "eos": "Ethernet1",
    "sonic": "Ethernet0",
    "vyos": "eth0",
}


def app_route_vectors(case):
    """Independent expected controls for standard, enhanced and recovery intervals."""

    def app(name, text, **settings):
        return case("appmeasure-" + name, text, **{"sd-wan": settings})

    for name, interval, multiplier in (
        ("floor", 1, 1),
        ("six-buckets", 600000, 6),
        ("ceiling", 4294967295, 6),
        ("shorter", 60000, 3),
        ("asymmetric", 120000, 4),
    ):
        yield app(
            name,
            f"bfd app-route poll-interval {interval}\nbfd app-route multiplier {multiplier}",
            **{"bfd-app-route": {"poll-interval": interval, "multiplier": multiplier}},
        )
    for key, value in (("poll-interval", 30000), ("multiplier", 2)):
        yield app("only-" + key, f"bfd app-route {key} {value}", **{"bfd-app-route": {key: value}})
    yield app(
        "disabled",
        "no bfd enhanced-app-route enable",
        **{"bfd-enhanced-app-route": {"enable": False}},
    )
    yield app(
        "enabled", "bfd enhanced-app-route enable", **{"bfd-enhanced-app-route": {"enable": True}}
    )
    for mode, interval, mult, recovery in (
        ("aggressive", 10000, 6, 120),
        ("moderate", 60000, 5, 40),
        ("conservative", 300000, 6, 12),
    ):
        for ignored in (False, True):
            lines = [
                "bfd enhanced-app-route enable",
                f"bfd enhanced-app-route pfr-poll-interval {interval}",
                f"bfd enhanced-app-route pfr-multiplier {mult}",
            ]
            eaar = {"enable": True, "pfr-poll-interval": interval, "pfr-multiplier": mult}
            if ignored:
                lines.append("bfd enhanced-app-route ignore-local-loss")
                eaar["ignore-local-loss"] = True
            lines.extend(["bfd sla-dampening enable", f"bfd sla-dampening multiplier {recovery}"])
            yield app(
                mode + ("-wan-loss" if ignored else "-default-loss"),
                "\n".join(lines),
                **{
                    "bfd-enhanced-app-route": eaar,
                    "bfd-sla-dampening": {"enable": True, "multiplier": recovery},
                },
            )
    yield app(
        "nested-colors",
        "bfd\n app-route\n  multiplier 5\n  poll-interval 60000\n color mpls\n  hello-interval 3000\n  multiplier 60\n  no pmtu-discovery\n color biz-internet\n  hello-interval 1000\n  multiplier 7\n  pmtu-discovery",
        **{
            "bfd-app-route": {"multiplier": 5, "poll-interval": 60000},
            "bfd-color": [
                {
                    "color": "mpls",
                    "hello-interval": 3000,
                    "multiplier": 60,
                    "pmtu-discovery": False,
                },
                {
                    "color": "biz-internet",
                    "hello-interval": 1000,
                    "multiplier": 7,
                    "pmtu-discovery": True,
                },
            ],
        },
    )
    for n in (1, 7, 60):
        yield case(
            f"colorbfd-failure-multiplier-{n}",
            f"bfd color mpls multiplier {n}",
            **{"sd-wan": {"bfd-color": [{"color": "mpls", "multiplier": n}]}},
        )


def rip_vectors(platform, port, case):
    # Pin expected policy directions independently of the vendor CLI renderer.
    if platform in {"ios", "iosxe"}:
        for directions in (["in"], ["out"], ["in", "out"]):
            link = {"name": port}
            commands = ["router rip", " version 2"]
            for direction in directions:
                label = "PARTNER-" + direction.upper()
                link["distribute-list-" + direction] = label
                commands.append(f" distribute-list prefix {label} {direction} {port}")
            process = {
                "id": "default",
                "family": "ipv4",
                "syntax": "classic",
                "vrf": "default",
                "version": 2,
                "rip-interface": [link],
            }
            yield case(
                "rip-extranet-" + "-".join(directions),
                "\n".join(commands),
                rip={"profile": platform, "rip-process": [process]},
            )
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        instance = "sdwan" if platform == "iosxe_sdwan" else "PARTNER"
        process = {
            "id": instance,
            "family": "ipv6",
            "syntax": "ripng",
            "vrf": "default",
            "rip-interface": [{"name": port, "enabled": True}],
        }
        yield case(
            "rip-ipv6-partner",
            f"ipv6 router rip {instance}\ninterface {port}\n ipv6 rip {instance} enable",
            interfaces={"interface": [{"name": port, "config": {"name": port}}]},
            rip={"profile": platform, "rip-process": [process]},
        )
    if platform == "iosxe_sdwan":
        mode = "ipv6 rip vrf-mode enable"
        for enabled in (False, True):
            yield case(
                "rip-ipv6-mode-" + str(int(enabled)),
                ("" if enabled else "no ") + mode,
                rip={"profile": platform, "ripng-vrf-mode": enabled},
            )
        for tag, vpns, metric, summary in (
            ("minimum", [1], 1, None),
            ("maximum", [65530], 16, None),
            ("summary", [511, 513], None, "2001:db8:1200::/40"),
            ("partner-aggregate", [10, 513], 10, "2001:db8:1200::/40"),
        ):
            lines = [mode, "ipv6 router rip sdwan"]
            for vpn in vpns:
                lines.extend((f" address-family ipv6 vrf {vpn}", " exit-address-family"))
            lines.extend((f"interface {port}", " ipv6 rip sdwan enable"))
            link = {"name": port, "enabled": True}
            if metric is not None:
                link["metric-offset"] = metric
                lines.append(f" ipv6 rip sdwan metric-offset {metric}")
            if summary:
                link["summary-address"] = summary
                lines.append(f" ipv6 rip sdwan summary-address {summary}")
            yield case(
                "rip-ipv6-" + tag,
                "\n".join(lines),
                interfaces={"interface": [{"name": port, "config": {"name": port}}]},
                rip={
                    "profile": platform,
                    "ripng-vrf-mode": True,
                    "rip-process": [{**process, "service-vpn": vpns, "rip-interface": [link]}],
                },
            )
    if platform == "eos":
        for vrf in ("default", "PARTNER", "PARTNER-B"):
            header = "router rip" if vrf == "default" else f"router rip vrf {vrf}"
            process = {
                "id": "default",
                "family": "ipv4",
                "syntax": "eos",
                "vrf": vrf,
                "enabled": True,
                "rip-network": [{"address": "198.51.100.0/31"}],
            }
            yield case(
                "rip-wan-" + vrf.lower(),
                header + "\n   no shutdown\n   network 198.51.100.0/31",
                rip={"profile": platform, "rip-process": [process]},
            )
    if platform == "vyos":
        for family, protocol in (("ipv4", "rip"), ("ipv6", "ripng")):
            process = {
                "id": "default",
                "family": family,
                "syntax": "set",
                "vrf": "default",
                "timeout": 205,
                "garbage-collection": 135,
            }
            yield case(
                "rip-timers-" + family,
                f"set protocols {protocol} timers timeout 205\nset protocols {protocol} timers garbage-collection 135",
                rip={"profile": platform, "rip-process": [process]},
            )

    if platform == "iosxe_sdwan":
        # Service-VPN selection is scoped to the address family. The router
        # version remains global in this qualified subset.
        family = {"id": "default", "family": "ipv4", "syntax": "managed"}
        global_process = {**family, "vrf": "default", "version": 2}
        yield case(
            "rip-extranet-service-vpn",
            "router rip\n version 2\n address-family ipv4 vrf 100\n  network 198.51.100.0",
            rip={
                "profile": platform,
                "rip-process": [
                    global_process,
                    {**family, "vrf": "100", "rip-network": [{"address": "198.51.100.0"}]},
                ],
            },
        )
        yield case(
            "rip-extranet-passive-interface",
            f"router rip\n version 2\n network 192.0.2.0\n passive-interface {port}",
            rip={
                "profile": platform,
                "rip-process": [
                    {
                        **global_process,
                        "rip-network": [{"address": "192.0.2.0"}],
                        "rip-passive-interface": [{"name": port, "passive": True}],
                    }
                ],
            },
        )
    if platform == "iosxr":
        port = "TenGigE0/0/0/1"
        yield case(
            "rip-ethernet-global-policy-with-port-override",
            "router rip\n"
            " route-policy BLOCK in\n"
            " route-policy BLOCK out\n"
            f" interface {port}\n"
            "  receive version 2\n"
            "  send version 2\n"
            "  route-policy RX in\n"
            "  route-policy TX out",
            rip={
                "profile": "iosxr",
                "rip-process": [
                    {
                        "id": "default",
                        "family": "ipv4",
                        "syntax": "xr",
                        "vrf": "default",
                        "route-policy-in": "BLOCK",
                        "route-policy-out": "BLOCK",
                        "rip-interface": [
                            {
                                "name": port,
                                "enabled": True,
                                "receive-version": "2",
                                "send-version": "2",
                                "route-policy-in": "RX",
                                "route-policy-out": "TX",
                            }
                        ],
                    }
                ],
            },
        )
        port = "TenGigE0/0/0/2"
        yield case(
            "rip-ethernet-passive-port-policy-guard",
            "router rip\n"
            f" interface {port}\n"
            "  passive-interface\n"
            "  route-policy BLOCK in\n"
            "  route-policy BLOCK out",
            rip={
                "profile": "iosxr",
                "rip-process": [
                    {
                        "id": "default",
                        "family": "ipv4",
                        "syntax": "xr",
                        "vrf": "default",
                        "rip-interface": [
                            {
                                "name": port,
                                "enabled": True,
                                "passive": True,
                                "route-policy-in": "BLOCK",
                                "route-policy-out": "BLOCK",
                            }
                        ],
                    }
                ],
            },
        )

    if platform == "nxos":
        partner = "Ethernet1/30"
        local = "Ethernet1/31"
        yield case(
            "rip-ethernet-partner-exact-filters-and-passive-lan-guard",
            "feature rip\n"
            "router rip PARTNER\n"
            " address-family ipv4 unicast\n"
            f"interface {partner}\n"
            " ip router rip PARTNER\n"
            " ip rip route-filter prefix-list PARTNER-IN in\n"
            " ip rip route-filter prefix-list PARTNER-OUT out\n"
            f"interface {local}\n"
            " ip router rip PARTNER\n"
            " ip rip passive-interface\n"
            " ip rip route-filter prefix-list LOCAL-BLOCK in",
            interfaces={
                "interface": [
                    {"name": partner, "config": {"name": partner}},
                    {"name": local, "config": {"name": local}},
                ]
            },
            system={"config": {"nxos-feature": ["rip"]}},
            rip={
                "profile": "nxos",
                "rip-process": [
                    {
                        "id": "PARTNER",
                        "family": "ipv4",
                        "syntax": "nxos",
                        "vrf": "default",
                        "rip-interface": [
                            {
                                "name": partner,
                                "enabled": True,
                                "route-filter-in": {"prefix-list": "PARTNER-IN"},
                                "route-filter-out": {"prefix-list": "PARTNER-OUT"},
                            },
                            {
                                "name": local,
                                "enabled": True,
                                "passive": True,
                                "route-filter-in": {"prefix-list": "LOCAL-BLOCK"},
                            },
                        ],
                    }
                ],
            },
        )


def extension_vectors(platform, port, case):
    """Hand-authored expected values, independent of the CLI projection and renderer."""
    if platform == "iosxe_sdwan":
        yield case(
            "listener-ssm-dns",
            "ip igmp ssm-map query dns",
            multicast={
                "profile": platform,
                "multicast-instance": [
                    {"family": "ipv4", "vrf": "default", "ssm-map-query-dns": True}
                ],
            },
        )
        return
    if platform == "sonic":
        for speed in (9600, 115200):
            for flow in (False, True):
                yield case(
                    f"console-serial-{speed}-{int(flow)}",
                    {
                        "CONSOLE_PORT": {
                            "3": {"baud_rate": str(speed), "flow_control": str(int(flow))}
                        }
                    },
                    console={
                        "profile": platform,
                        "remote-console-port": [
                            {"name": 3, "baud-rate": speed, "flow-control": flow}
                        ],
                    },
                )
        return
    if platform == "vyos":
        for speed in (9600, 38400, 115200):
            yield case(
                f"console-serial-{speed}",
                f"set system console device ttyS0 speed {speed}",
                console={"profile": platform, "line": [{"name": "serial:ttyS0", "speed": speed}]},
            )
    else:
        for minutes in (5, 15, 30):
            if platform == "eos":
                native = f"management console\n   idle-timeout {minutes}"
                row = {"name": "management-console", "idle-timeout-minutes": minutes}
            else:
                row = {"name": "console", "exec-timeout-minutes": minutes}
                header = "line console"
                if platform in {"ios", "iosxe"}:
                    row["name"] = "console:0"
                    header += " 0"
                native = f"{header}\n exec-timeout {minutes}"
                if platform != "nxos":
                    native += " 30"
                    row["exec-timeout-seconds"] = 30
            yield case(
                f"console-timeout-{minutes}", native, console={"profile": platform, "line": [row]}
            )
    for ordinal in (10, 11, 12):
        addr = f"192.0.2.{ordinal}"
        rp = {"address": addr}
        extra = {}
        if platform == "iosxr":
            body = f"router pim\n address-family ipv4\n  rp-address {addr}\n !\n!"
        elif platform == "eos":
            body = f"router pim sparse-mode\n   ipv4\n      rp address {addr}"
        elif platform == "vyos":
            groups = [f"239.{ordinal}.0.0/16", f"239.{ordinal + 10}.0.0/16"]
            body = "\n".join(
                f"set protocols pim rp address {addr} group {prefix}" for prefix in groups
            )
            rp["group-prefix"] = groups
        elif platform == "nxos":
            extra["system"] = {"config": {"nxos-feature": ["pim"]}}
            body = f"feature pim\nip pim rp-address {addr}"
        else:
            body = f"ip pim rp-address {addr}"
            if ordinal == 12:
                body += " override"
                rp["override"] = True
        yield case(
            f"pim-static-rp-{ordinal}",
            body,
            **extra,
            multicast={
                "profile": platform,
                "multicast-instance": [{"vrf": "default", "family": "ipv4", "static-rp": [rp]}],
            },
        )
    if platform == "vyos":
        for v, interval in [(1, 100), (2, 110), (2, 130)]:
            body = f"set protocols pim6 interface {port} mld version {v}\nset protocols pim6 interface {port} mld interval {interval}"
            yield case(
                f"listener-mld-{v}-{interval}",
                body,
                multicast={
                    "profile": platform,
                    "multicast-instance": [
                        {
                            "vrf": "default",
                            "family": "ipv6",
                            "multicast-link": [
                                {"interface": port, "version": v, "query-interval": interval}
                            ],
                        }
                    ],
                },
            )
    if platform == "iosxe":
        for vlan, v in [(120, 1), (700, 2), (1006, 2)]:
            prefix = f"ip igmp snooping vlan {vlan} querier"
            yield case(
                f"snoop-version-{v}-vlan-{vlan}",
                prefix + "\n" + prefix + f" version {v}",
                multicast={
                    "profile": platform,
                    "snooping-vlan": [{"vlan-id": vlan, "querier": True, "querier-version": v}],
                },
            )


def access_vectors(platform, port, case):
    """Pin Ethernet service and admission semantics independently of production code."""
    if platform == "iosxr":
        for outer, inner in ((1, None), (120, None), (4094, 1), (1, 4094), (120, 120)):
            name = port + ".888"
            native = f"interface {name} l2transport\n encapsulation dot1q {outer}"
            efp = {"match": "dot1q", "outer-id": outer}
            if inner is not None:
                native += f" second-dot1q {inner}"
                efp["inner-id"] = inner
            for pop in range(3 if inner else 2):
                expected = dict(efp)
                if pop:
                    expected["pop"] = pop
                yield case(
                    f"efp-{outer}-{inner or 0}-{pop}",
                    native + (f"\n rewrite ingress tag pop {pop} symmetric" if pop else ""),
                    interfaces={
                        "interface": [{"name": name, "config": {"name": name, "xr-efp": expected}}]
                    },
                )
    if platform in {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos"}:
        system = {"profile": platform, "system-auth-control": True}
        native = "dot1x system-auth-control"
        if platform == "nxos":
            system["feature-enabled"] = True
            native = "feature dot1x\n" + native
        yield case("dot1x-system", native, system={"config": {"dot1x": system}})
    if platform in {"ios", "iosxe"}:
        for first in ("mab", "dot1x"):
            order = [first, "dot1x" if first == "mab" else "mab"]
            name = "GigabitEthernet1/0/4"
            auth = {
                "profile": platform,
                "port-control": "auto",
                "pae": "authenticator",
                "mab": True,
                "method-order": order,
            }
            yield case(
                "dot1x-prefer-" + first,
                native
                + f"\ninterface {name}\n authentication port-control auto\n dot1x pae authenticator\n mab\n authentication order "
                + " ".join(order),
                system={"config": {"dot1x": system}},
                interfaces={"interface": [{"name": name, "config": {"name": name, "dot1x": auth}}]},
            )
    if platform in {"ios", "iosxe", "iosxr", "nxos", "eos"}:
        header = {
            "ios": "mac access-list extended",
            "iosxe": "mac access-list extended",
            "iosxr": "ethernet-services access-list",
        }.get(platform, "mac access-list")
        for action in ("permit", "deny"):
            ace = {
                "position": 1,
                "action": action,
                "source": {"kind": "any"},
                "destination": {"kind": "any"},
            }
            sequence = ""
            if platform not in {"ios", "iosxe"}:
                sequence = "20 "
                ace["sequence"] = 20
            yield case(
                "macacl-" + action,
                f"{header} EDGE\n {sequence}{action} any any",
                **{
                    "mac-acl": {
                        "profile": platform,
                        "access-list": [{"name": "EDGE", "mac-rule": [ace]}],
                    }
                },
            )
    if platform == "vyos":
        for hook in ("input", "output", "forward", "prerouting"):
            for side in ("source", "destination"):
                prefix = f"set firewall bridge {hook} filter"
                field = side + "-mac-address"
                mac = "02:00:00:00:00:80"
                rule = {
                    "number": 20,
                    "action": "drop",
                    field: mac,
                    "command-order": ["action", field],
                }
                yield case(
                    f"macacl-{hook}-{side}",
                    f"{prefix} default-action accept\n{prefix} rule 20 action drop\n{prefix} rule 20 {side} mac-address {mac}",
                    **{
                        "vyos-bridge-filter": {
                            "profile": "vyos",
                            "filter-set": [
                                {"hook": hook, "default-action": "accept", "bridge-rule": [rule]}
                            ],
                        }
                    },
                )
        # Explicit expectations for hook direction, transport ports and order.
        for hook, direction in (
            ("forward", "inbound"),
            ("input", "inbound"),
            ("prerouting", "inbound"),
            ("forward", "outbound"),
            ("output", "outbound"),
        ):
            for protocol in ("udp", "tcp", "tcp_udp"):
                for action, default in (("drop", "accept"), ("accept", "drop")):
                    prefix = f"set firewall bridge {hook} filter"
                    field = f"{direction}-interface"
                    rule = {
                        "number": 20,
                        "action": action,
                        field: "eth0",
                        "protocol": protocol,
                        "source-port": 1068,
                        "destination-port": 1067,
                        "command-order": [
                            "action",
                            field,
                            "protocol",
                            "source-port",
                            "destination-port",
                        ],
                    }
                    native = f"{prefix} default-action {default}" + "".join(
                        f"\n{prefix} rule 20 {child}"
                        for child in (
                            f"action {action}",
                            f"{field} name eth0",
                            f"protocol {protocol}",
                            "source port 1068",
                            "destination port 1067",
                        )
                    )
                    yield case(
                        f"bridgefilter-{hook}-{direction}-{protocol.replace('_', '-')}-{action}",
                        native,
                        **{
                            "vyos-bridge-filter": {
                                "profile": "vyos",
                                "filter-set": [
                                    {"hook": hook, "default-action": default, "bridge-rule": [rule]}
                                ],
                            }
                        },
                    )
    if platform == "sonic":
        for interval in (0, 30, 300):
            for direction in ("rx", "tx", "both"):
                yield case(
                    f"sflow-{direction}-{interval}",
                    {
                        "SFLOW": {
                            "global": {
                                "admin_state": "up",
                                "polling_interval": str(interval),
                                "sample_direction": direction,
                            }
                        }
                    },
                    sflow={
                        "profile": "sonic",
                        "sonic-global": {
                            "admin-state": "up",
                            "polling-interval": str(interval),
                            "sample-direction": direction,
                        },
                    },
                )
    if platform == "eos":
        for rate in (256, 1024, 4096):
            yield case(
                f"sflow-rate-{rate}",
                f"sflow sample {rate}\nsflow polling-interval 60\nsflow run",
                sflow={
                    "profile": "eos",
                    "enabled": True,
                    "sample-rate": rate,
                    "polling-interval": 60,
                },
            )


def bridge_vectors(platform, case):
    if platform != "vyos":
        return
    base = "set interfaces bridge br12"

    def example(key, commands, settings):
        return case(
            key,
            "\n".join(f"{base} {command}" for command in commands),
            interfaces={
                "interface": [{"name": "br12", "config": {"name": "br12", "vyos-bridge": settings}}]
            },
        )

    for timer, values in (
        ("hello-time", (1, 2, 10)),
        ("forwarding-delay", (0, 15, 200)),
        ("max-age", (1, 20, 40)),
        ("priority", (0, 4096, 61440)),
    ):
        for value in values:
            yield example(
                f"brstp-{timer}-{value}", ["stp", f"{timer} {value}"], {"stp": True, timer: value}
            )
    for flag in ("bpdu-guard", "root-guard", "isolated", "disable-learning"):
        key = "brguard" if flag.endswith("guard") else "bridge"
        yield example(
            f"{key}-{flag}",
            ["stp", f"member interface eth2 {flag}"],
            {"stp": True, "bridge-member": [{"interface": "eth2", flag: True}]},
        )
    for vlan in (1, 101, 4094):
        for address in ("192.0.2.1/24", "2001:db8:1::1/64"):
            family = 6 if ":" in address else 4
            yield example(
                f"brvif-{vlan}-ipv{family}",
                ["enable-vlan", f"vif {vlan} address {address}"],
                {"enable-vlan": True, "bridge-vif": [{"vlan-id": vlan, "vif-address": [address]}]},
            )
    for values in (["1"], ["1-4094"], ["20-30", "40", "4094"]):
        yield example(
            "brtrunk-" + "-".join(values),
            ["enable-vlan", *(f"member interface eth2 allowed-vlan {value}" for value in values)],
            {"enable-vlan": True, "bridge-member": [{"interface": "eth2", "allowed-vlan": values}]},
        )


def switching_typed_vectors(platform, case):
    if platform not in {"ios", "iosxe", "nxos", "eos"}:
        return
    # These expected projections are authored from the documented model and
    # inventory, independently of the production renderer.
    aging = {
        "ios": [
            ("global", "mac address-table aging-time 300", {"global-seconds": 300}),
            (
                "vlan",
                "mac address-table aging-time 600 vlan 101",
                {"vlan-timer": [{"vlan": 101, "seconds": 600}]},
            ),
        ],
        "iosxe": [
            (
                "all-scopes",
                "mac address-table aging-time 300\nmac address-table aging-time 900 routed-mac\nmac address-table aging-time 600 vlan 101",
                {
                    "global-seconds": 300,
                    "routed-seconds": 900,
                    "vlan-timer": [{"vlan": 101, "seconds": 600}],
                },
            )
        ],
        "nxos": [("global", "mac address-table aging-time 918000", {"global-seconds": 918000})],
        "eos": [("global", "mac address-table aging-time 1000000", {"global-seconds": 1000000})],
    }
    for tag, native, settings in aging[platform]:
        yield case(
            "bridge-mac-aging-" + tag, native, **{"mac-aging": {"profile": platform, **settings}}
        )

    target = {
        "ios": "GigabitEthernet0/1",
        "iosxe": "GigabitEthernet1",
        "nxos": "Ethernet1/1",
        "eos": "Ethernet1",
    }[platform]
    inventory = {
        "vlans": {"vlan": [{"vlan-id": 101, "config": {"vlan-id": 101}}]},
        "interfaces": {
            "interface": [
                {
                    "name": target,
                    "config": {
                        "name": target,
                        "routed": False,
                        "mode": "access",
                        "access-vlan": 101,
                    },
                }
            ]
        },
    }
    for tag, native, entry in (
        (
            "drop",
            "mac address-table static 0200.0000.0001 vlan 101 drop",
            {"vlan": 101, "mac-address": "0200.0000.0001", "drop": True},
        ),
        (
            "forward",
            f"mac address-table static 0200.0000.0002 vlan 101 interface {target}",
            {"vlan": 101, "mac-address": "0200.0000.0002", "interface": target},
        ),
    ):
        yield case(
            "bridge-static-fdb-" + tag,
            "vlan 101\n"
            + native
            + f"\ninterface {target}\n switchport\n switchport mode access\n switchport access vlan 101\n!",
            **inventory,
            **{"static-fdb": {"profile": platform, "entry": [entry]}},
        )


def policy_probe_vectors(platform, port, case):
    base = "ip icmp rate-limit unreachable"
    forms = []
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        forms.extend(
            [
                ("general", base + " 800", {"unreachable-rate-ms": 800}),
                ("disabled", "no " + base, {"unreachable-limit-enabled": False}),
            ]
        )
    if platform in {"ios", "iosxe"}:
        forms.extend(
            [
                ("logging-only", base + " log", {"unreachable-logging": {}}),
                (
                    "logging-packets",
                    base + " 700 log 900",
                    {"unreachable-rate-ms": 700, "unreachable-logging": {"packets": 900}},
                ),
                (
                    "df-logging",
                    base + " df 900 log 1200 120000",
                    {
                        "unreachable-df-rate-ms": 900,
                        "unreachable-df-logging": {"packets": 1200, "interval-ms": 120000},
                    },
                ),
                (
                    "independent",
                    base + " 800\n" + base + " df 1500",
                    {"unreachable-rate-ms": 800, "unreachable-df-rate-ms": 1500},
                ),
            ]
        )
    if platform == "iosxr":
        base = "icmp ipv4 rate-limit unreachable"
        forms = [
            ("df", base + " DF 1000", {"unreachable-df-rate-ms": 1000}),
            ("general", base + " 500", {"unreachable-rate-ms": 500}),
            (
                "independent",
                base + " DF 800\n" + base + " 600",
                {"unreachable-rate-ms": 600, "unreachable-df-rate-ms": 800},
            ),
        ]
    if platform == "nxos":
        forms = [("tcp-path", "ip tcp path-mtu-discovery", {"tcp-path-mtu-discovery": True})]
    if platform == "eos":
        forms = [("redirect-off", "no ip icmp redirect", {"redirects-enabled": False})]
    for name, native, settings in forms:
        yield case(
            "icmp-" + name, native, system={"config": {"icmp": {"profile": platform, **settings}}}
        )
    if platform in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
        for family, syntax, hop in [("ipv4", "ip", "192.0.2.9"), ("ipv6", "ipv6", "2001:db8::9")]:
            if family == "ipv6" and platform != "nxos":
                continue
            attachment = {"profile": platform, "family": family, "route-map": "RELAY"}
            yield case(
                "pbr-binding-" + family,
                f"interface {port}\n {syntax} policy route-map RELAY",
                interfaces={
                    "interface": [
                        {"name": port, "config": {"name": port, "pbr-attachment": [attachment]}}
                    ]
                },
            )
            if platform == "iosxe_sdwan":
                continue
            for tracked in [False, True] if platform == "iosxe" else [False]:
                values = [{"address": hop}]
                cmd = f"set {syntax} next-hop {hop}"
                if tracked:
                    values = [
                        {"address": "192.0.2.9", "preference": 10, "track": 7},
                        {"address": "192.0.2.10", "preference": 20, "track": 9},
                    ]
                    cmd = "set ip next-hop verify-availability 192.0.2.9 10 track 7\n set ip next-hop verify-availability 192.0.2.10 20 track 9"
                clause = {
                    "profile": platform,
                    "family": family,
                    "access-list": "PARTNERS",
                    "pbr-hop": values,
                }
                yield case(
                    "pbr-" + family + ("-tracked" if tracked else "-direct"),
                    f"route-map RELAY permit 10\n match {syntax} address PARTNERS\n {cmd}",
                    **{
                        "routing-policy": {
                            "route-map": [
                                {
                                    "name": "RELAY",
                                    "statement": [
                                        {"sequence": 10, "action": "permit", "pbr": clause}
                                    ],
                                }
                            ]
                        }
                    },
                )
    if platform == "vyos":
        for family, keyword, prefix in [
            ("ipv4", "route", "192.0.2.0/24"),
            ("ipv6", "route6", "2001:db8:12::/64"),
        ]:
            for table in (1, 200, "main"):
                key = f"set policy {keyword} PEERS"
                route = {
                    "name": "PEERS",
                    "family": family,
                    "interface": [port],
                    "rule": [{"sequence": 10, "source-prefix": prefix, "table": table}],
                }
                yield case(
                    f"pbr-{family}-{table}",
                    f"{key} rule 10 source address {prefix}\n{key} rule 10 set table {table}\n{key} interface {port}",
                    **{"pbr-policy": {"profile": platform, "route": [route]}},
                )


def eos_pbr_vectors(platform, case):
    """Independent expectations for fresh EOS policies and their numbered readbacks."""
    if platform != "eos":
        return
    for version, port, protocol, source, hop, address, global_cmd, key in [
        (
            4,
            "Ethernet2",
            "ip",
            "198.51.100.0/24",
            "192.0.2.2",
            "192.0.2.1/30",
            "ip routing",
            "ipv4-routing",
        ),
        (
            6,
            "Ethernet3",
            "ipv6",
            "2001:db8:123::/64",
            "2001:db8:aa::2",
            "2001:db8:aa::1/64",
            "ipv6 unicast-routing",
            "ipv6-unicast-routing",
        ),
    ]:
        family = f"ipv{version}"
        acl, cls, policy = (f"PBR{t}{version}" for t in "ACP")
        for label, match_seq, class_seq in [
            ("input", None, None),
            ("auto", 10, 10),
            ("explicit", 20, 30),
        ]:
            match = {"name": cls, "match-mode": "match-any", "family": family, "acl": acl}
            action = {"name": cls, "action": "nexthop", "value": hop}
            if match_seq:
                match["sequence"] = match_seq
                action["sequence"] = class_seq
            commands = [
                global_cmd,
                f"{protocol} access-list {acl}",
                f"   10 permit {protocol} {source} any",
                f"class-map type pbr match-any {cls}",
                "   "
                + (f"{match_seq} " if match_seq else "")
                + f"match {protocol} access-group {acl}",
                f"policy-map type pbr {policy}",
                "   " + (f"{class_seq} " if class_seq else "") + f"class {cls}",
                f"      set nexthop {hop}",
                f"interface {port}",
                "   no switchport",
                f"   {protocol} address {address}",
                f"   service-policy type pbr input {policy}",
            ]
            expected = {
                "pbr-policy": {
                    "profile": "eos",
                    "class-map": [match],
                    "policy-map": [{"name": policy, "class": [action]}],
                    "interface": [{"name": port, "policy": policy}],
                },
                "access-lists": {
                    "cli-acl": [
                        {
                            "platform": "eos",
                            "type": "extended",
                            "family": family,
                            "name": acl,
                            "access-entry": [
                                {
                                    "position": 1,
                                    "sequence": 10,
                                    "action": "permit",
                                    "protocol": protocol,
                                    "source": {"prefix": source},
                                    "destination": {"any": True},
                                }
                            ],
                        }
                    ]
                },
                "system": {"config": {key: True}},
                "interfaces": {
                    "interface": [
                        {
                            "name": port,
                            "config": {"name": port, "routed": True, "address": [address]},
                        }
                    ]
                },
            }
            yield case(f"pbr-{family}-{label}", "\n".join(commands), **expected)


def vpn_vectors(platform, case):
    if platform not in {"ios", "iosxe", "nxos", "iosxr", "eos", "vyos"}:
        return
    for family in ("ipv4", "ipv6"):
        if platform == "ios" and family == "ipv6":
            continue
        for variant, inbound, outbound in (
            ("symmetric", "64512:10", "64512:10"),
            ("split", "64512:20", "64512:30"),
        ):
            config = {"name": "OFFICE"}
            expected = {
                "network-instances": {"network-instance": [{"name": "OFFICE", "config": config}]}
            }
            rd = "192.0.2.10:77"
            pairs = [("import", inbound), ("export", outbound)]
            if platform == "vyos":
                config["table"] = 77
                root = f"set vrf name OFFICE protocols bgp address-family {family}-unicast"
                lines = [
                    "set vrf name OFFICE table 77",
                    f"{root} rd vpn export {rd}",
                    f"{root} import vpn",
                    f"{root} export vpn",
                    f"{root} label vpn export auto",
                ]
                lines.extend(f"{root} route-target vpn {k} {v}" for k, v in pairs)
                expected["vyos-vpn"] = {
                    "profile": platform,
                    "vpn-family": [
                        {
                            "vrf": "OFFICE",
                            "family": family + "-unicast",
                            "rd": rd,
                            "export-label": "auto",
                            "import-vpn": True,
                            "export-vpn": True,
                            "route-target-import": [inbound],
                            "route-target-export": [outbound],
                        }
                    ],
                }
            else:
                if platform == "nxos" and variant == "symmetric":
                    pairs = [("both", inbound)]
                policy = {
                    "profile": platform,
                    "target-set": [
                        {
                            "family": "vrf" if platform == "ios" else family,
                            "direction": k,
                            "value": [v],
                        }
                        for k, v in pairs
                    ],
                }
                if platform != "eos":
                    config["vpn-targets"] = policy
                if platform in {"ios", "iosxe", "nxos"}:
                    config["route-distinguisher"] = rd
                if platform in {"iosxe", "nxos", "iosxr"}:
                    config["address-family"] = [family]
                if platform in {"iosxr", "eos"}:
                    bgp_vrf = {"vrf": "OFFICE", "route-distinguisher": rd, "profile": platform}
                    expected["routing"] = {
                        "bgp": {"config": {"local-as": 64512}, "vpn-instance": [bgp_vrf]}
                    }
                    bgp = ["router bgp 64512", " vrf OFFICE", f"  rd {rd}"]
                    if platform == "eos":
                        bgp_vrf["vpn-targets"] = policy
                        lines = ["vrf instance OFFICE", *bgp]
                        lines.extend(f"  route-target {k} vpn-{family} {v}" for k, v in pairs)
                    else:
                        lines = ["vrf OFFICE", f" address-family {family} unicast"]
                        for k, v in pairs:
                            lines.extend([f"  {k} route-target", f"   {v}"])
                        lines.extend(bgp)
                elif platform == "ios":
                    lines = ["ip vrf OFFICE", f" rd {rd}"]
                    lines.extend(f" route-target {k} {v}" for k, v in pairs)
                else:
                    if platform == "nxos":
                        expected["system"] = {"config": {"nxos-feature": ["mpls l3vpn"]}}
                        lines = [
                            "feature mpls l3vpn",
                            "vrf context OFFICE",
                            f" rd {rd}",
                            f" address-family {family} unicast",
                        ]
                    else:
                        lines = ["vrf definition OFFICE", f" rd {rd}", f" address-family {family}"]
                    lines.extend(f"  route-target {k} {v}" for k, v in pairs)
                    if platform == "iosxe":
                        lines.append(" exit-address-family")
            yield case(f"l3vpn-{family}-{variant}", "\n".join(lines), **expected)


def redistribution_vectors(platform, case):
    if platform == "sonic":
        yield case(
            "redistribute-static-bgp",
            {
                "ROUTE_MAP": {
                    "LAB-REDIST|10": {"match_protocol": "static", "route_operation": "permit"}
                },
                "ROUTE_MAP_SET": {"LAB-REDIST": {"name": "LAB-REDIST"}},
                "ROUTE_REDISTRIBUTE": {"default|static|bgp|ipv4": {"route_map": ["LAB-REDIST"]}},
            },
            **{
                "sonic-redistribution": {
                    "profile": "sonic",
                    "redistribution": [
                        {
                            "address-family": "ipv4",
                            "destination-protocol": "bgp",
                            "route-map": "LAB-REDIST",
                            "source-protocol": "static",
                            "vrf": "default",
                        }
                    ],
                    "route-map-set": [{"name": "LAB-REDIST"}],
                    "route-map-statement": [
                        {
                            "action": "permit",
                            "match-protocol": "static",
                            "name": "LAB-REDIST",
                            "sequence": 10,
                        }
                    ],
                }
            },
        )
        for family in ("ipv4", "ipv6"):
            policy = {
                "vrf": "default",
                "source-protocol": "connected",
                "destination-protocol": "bgp",
                "address-family": family,
                "metric": 120,
            }
            yield case(
                "redistribute-connected-" + family,
                {"ROUTE_REDISTRIBUTE": {f"default|connected|bgp|{family}": {"metric": "120"}}},
                **{"sonic-redistribution": {"profile": "sonic", "redistribution": [policy]}},
            )
    if platform not in {"ios", "iosxe", "nxos", "iosxr", "vyos", "eos"}:
        return
    process = {"ios": "10", "iosxe": "10", "vyos": "default"}.get(platform, "LAB")
    for protocol in ("connected", "static"):
        export = {"protocol": protocol}
        binding = "route-policy" if platform == "iosxr" else "route-map"
        export[binding] = "LAB-REDIST"
        if platform in {"ios", "iosxe"}:
            export["subnets"] = True
        instance = {
            "id": process,
            "igp-redistribution": {"profile": platform, "source-protocol": [export]},
        }
        command = "direct" if protocol == "connected" and platform == "nxos" else protocol
        native = f"redistribute {command} {binding} LAB-REDIST"
        if platform == "eos":
            instance.update(
                {
                    "net": ["49.0001.0000.0000.0001.00"],
                    "profile": "eos",
                    "address-family": ["ipv4-unicast"],
                }
            )
            text = (
                "router isis LAB\n net 49.0001.0000.0000.0001.00\n "
                + native
                + "\n address-family ipv4 unicast"
            )
            key = "isis-process"
        else:
            key = "ospfv2-process"
            if platform == "vyos":
                text = "set protocols ospf " + native
            else:
                text = f"router ospf {process}\n " + native
                if platform in {"ios", "iosxe"}:
                    text += " subnets"
        yield case("redistribute-igp-" + protocol, text, routing={key: [instance]})
        if platform == "nxos":
            for family in ["ipv4", "ipv6"]:
                text = f"router rip LAB\n address-family {family} unicast\n  " + native
                opts = {
                    "id": "LAB",
                    "family": family,
                    "vrf": "default",
                    "syntax": "nxos",
                    f"redistribute-{command}-map": "LAB-REDIST",
                }
                yield case(
                    f"redistribute-rip-{family}-{protocol}",
                    text,
                    rip={"profile": "nxos", "rip-process": [opts]},
                )


def sonic_header_vectors(platform, case):
    if platform != "sonic":
        return
    for label, number, action, fields, extra in (
        ("hop-options", 0, "DROP", {}, []),
        ("tcp", 6, "FORWARD", {"L4_DST_PORT": "443"}, [("destination-port", "443")]),
        (
            "udp",
            17,
            "FORWARD",
            {"L4_SRC_PORT_RANGE": "5000-5010"},
            [("source-port-range", "5000-5010")],
        ),
        ("routing", 43, "DROP", {}, []),
        ("fragment", 44, "DROP", {}, []),
        ("esp", 50, "FORWARD", {}, []),
        ("control", 58, "FORWARD", {"ICMPV6_TYPE": "128"}, [("icmpv6-type", "128")]),
        ("none", 59, "DROP", {}, []),
        ("destination-options", 60, "DROP", {}, []),
        ("ospf", 89, "FORWARD", {}, []),
        ("sctp", 132, "FORWARD", {}, []),
        ("upper-bound", 255, "DROP", {}, []),
    ):
        native = {
            "ACL_TABLE": {"PARTNER6": {"type": "L3V6", "stage": "INGRESS", "ports": ["Ethernet0"]}},
            "ACL_RULE": {
                "PARTNER6|CHECK": {
                    "priority": "123",
                    "PACKET_ACTION": action,
                    "NEXT_HEADER": str(number),
                    "SRC_IPV6": "2001:db8:10::/48",
                    **fields,
                }
            },
        }
        row = {
            "name": "PARTNER6",
            "native-platform": "sonic",
            "family": "ipv6",
            "style": "ipv6",
            "stage": "INGRESS",
            "ports": ["Ethernet0"],
            "rule": [
                {
                    "sequence": 1,
                    "native-key": "PARTNER6|CHECK",
                    "priority": 123,
                    "action": "accept" if action == "FORWARD" else "drop",
                    "match": [
                        {"kind": k, "value": v}
                        for k, v in [
                            ("source-prefix", "2001:db8:10::/48"),
                            ("next-header", str(number)),
                            *extra,
                        ]
                    ],
                }
            ],
        }
        yield case(
            f"acl6-sonic-next-header-{label}", native, **{"packet-filters": {"access-list": [row]}}
        )


def sonic_address_vectors(platform, case):
    if platform != "sonic":
        return
    yield case(
        "dhcp-sonic-target",
        {"DHCP_SERVER": {"192.0.2.1": {}}},
        **{"sonic-dhcp": {"profile": "sonic", "relay-target": [{"address": "192.0.2.1"}]}},
    )
    yield case(
        "dhcpserver-vlan-pool",
        {
            "DHCP_SERVER_IPV4": {
                "Vlan100": {
                    "gateway": "192.0.2.1",
                    "lease_time": "3600",
                    "mode": "PORT",
                    "netmask": "255.255.255.0",
                    "state": "enabled",
                }
            }
        },
        **{
            "sonic-dhcp": {
                "profile": "sonic",
                "vlan-server": [
                    {
                        "gateway": "192.0.2.1",
                        "lease-time": 3600,
                        "mode": "PORT",
                        "name": "Vlan100",
                        "netmask": "255.255.255.0",
                        "state": "enabled",
                    }
                ],
            }
        },
    )
    yield case(
        "dhcpserver-range",
        {"DHCP_SERVER_IPV4_RANGE": {"LAB_RANGE": {"range": ["192.0.2.100", "192.0.2.199"]}}},
        **{
            "sonic-dhcp": {
                "profile": "sonic",
                "range": [{"addresses": ["192.0.2.100", "192.0.2.199"], "name": "LAB_RANGE"}],
            }
        },
    )
    yield case(
        "dhcpserver-port-ranges",
        {"DHCP_SERVER_IPV4_PORT": {"Vlan100|Ethernet0": {"ranges": ["LAB_RANGE"]}}},
        **{
            "sonic-dhcp": {
                "port-binding": [{"name": "Vlan100", "port": "Ethernet0", "ranges": ["LAB_RANGE"]}],
                "profile": "sonic",
            }
        },
    )
    yield case(
        "dhcpserver-option60-match",
        {"DHCP_SERVER_IPV4_MATCH": {"LAB-OPTION60": {"type": "option60", "value": "lab-client"}}},
        **{
            "sonic-dhcp": {
                "match-condition": [
                    {"name": "LAB-OPTION60", "type": "option60", "value": "lab-client"}
                ],
                "profile": "sonic",
            }
        },
    )
    yield case(
        "dhcpserver-custom-option",
        {
            "DHCP_SERVER_IPV4_CUSTOMIZED_OPTIONS": {
                "LAB-OPT": {
                    "always_send": "false",
                    "id": "224",
                    "type": "string",
                    "value": "lab-value",
                }
            }
        },
        **{
            "sonic-dhcp": {
                "custom-option": [
                    {
                        "always-send": False,
                        "id": 224,
                        "name": "LAB-OPT",
                        "type": "string",
                        "value": "lab-value",
                    }
                ],
                "profile": "sonic",
            }
        },
    )
    for leaf, items in (("ips", ["192.0.2.50", "192.0.2.51"]), ("ranges", ["GUEST", "VOICE"])):
        db = {
            "DHCP_SERVER_IPV4_BINDING": {
                "Vlan100|PARTNER": {"matches": ["CLASS", "CIRCUIT"], leaf: items}
            }
        }
        expected = {
            "name": "Vlan100",
            "binding": "PARTNER",
            "matches": ["CLASS", "CIRCUIT"],
            leaf: items,
        }
        yield case(
            "dhcpserver-match-" + leaf,
            db,
            **{"sonic-dhcp": {"profile": "sonic", "match-binding": [expected]}},
        )


def sonic_arp_control_vectors(platform, case):
    """Independent candidate expectations for SONiC ARP CONFIG_DB fields."""
    if platform != "sonic":
        return

    def physical(state):
        return {
            "interfaces": {
                "interface": [
                    {
                        "name": "Ethernet8",
                        "config": {"name": "Ethernet8", "sonic-proxy-arp": state},
                    }
                ]
            }
        }

    def svi(fields, *, address=False):
        config = {"name": "Vlan214", **fields}
        if address:
            config["address"] = ["192.0.2.1/24"]
        return {
            "interfaces": {"interface": [{"name": "Vlan214", "config": config}]},
            **(
                {"vlans": {"vlan": [{"vlan-id": 214, "config": {"vlan-id": 214}}]}}
                if address
                else {}
            ),
        }

    for state in ("enabled", "disabled"):
        name = state
        yield case(
            f"arpcontrol-sonic-arp-physical-{name}",
            {"INTERFACE": {"Ethernet8": {"proxy_arp": state}}},
            **physical(state),
        )
        yield case(
            f"arpcontrol-sonic-arp-svi-proxy-{name}",
            {"VLAN_INTERFACE": {"Vlan214": {"proxy_arp": state}}},
            **svi({"sonic-proxy-arp": state}),
        )
        yield case(
            f"arpcontrol-sonic-arp-svi-grat-{name}",
            {"VLAN_INTERFACE": {"Vlan214": {"grat_arp": state}}},
            **svi({"sonic-grat-arp": state}),
        )

    for proxy, grat in (
        ("enabled", "enabled"),
        ("enabled", "disabled"),
        ("disabled", "enabled"),
        ("disabled", "disabled"),
    ):
        yield case(
            f"arpcontrol-sonic-arp-svi-{proxy}-{grat}",
            {
                "VLAN": {"Vlan214": {"vlanid": "214"}},
                "VLAN_INTERFACE": {
                    "Vlan214": {"proxy_arp": proxy, "grat_arp": grat},
                    "Vlan214|192.0.2.1/24": {},
                },
            },
            **svi(
                {"sonic-proxy-arp": proxy, "sonic-grat-arp": grat},
                address=True,
            ),
        )

    for suffix, physical_state, proxy_state, grat_state in (
        ("enabled", "enabled", "disabled", "enabled"),
        ("disabled", "disabled", "enabled", "disabled"),
    ):
        yield case(
            f"arpcontrol-sonic-arp-scoped-{suffix}",
            {
                "PORT": {"Ethernet8": {"admin_status": "up", "description": "LAB-EXTRANET"}},
                "VLAN": {"Vlan214": {"vlanid": "214"}},
                "VRF": {"VrfTenant": {"vni": "50214"}},
                "INTERFACE": {
                    "Ethernet8": {"vrf_name": "VrfTenant", "proxy_arp": physical_state},
                    "Ethernet8|198.51.100.1/24": {},
                },
                "VLAN_INTERFACE": {
                    "Vlan214": {
                        "vrf_name": "VrfTenant",
                        "proxy_arp": proxy_state,
                        "grat_arp": grat_state,
                    },
                    "Vlan214|192.0.2.1/24": {},
                },
            },
            interfaces={
                "interface": [
                    {
                        "name": "Ethernet8",
                        "config": {
                            "name": "Ethernet8",
                            "enabled": True,
                            "description": "LAB-EXTRANET",
                            "vrf": "VrfTenant",
                            "address": ["198.51.100.1/24"],
                            "sonic-proxy-arp": physical_state,
                        },
                    },
                    {
                        "name": "Vlan214",
                        "config": {
                            "name": "Vlan214",
                            "vrf": "VrfTenant",
                            "address": ["192.0.2.1/24"],
                            "sonic-proxy-arp": proxy_state,
                            "sonic-grat-arp": grat_state,
                        },
                    },
                ]
            },
            vlans={"vlan": [{"vlan-id": 214, "config": {"vlan-id": 214}}]},
            **{
                "network-instances": {
                    "network-instance": [
                        {"name": "VrfTenant", "config": {"name": "VrfTenant", "vni": 50214}}
                    ]
                }
            },
        )


def server_vectors(platform, case):
    """Expected BGP parents and address scopes independent of the parser."""
    if platform == "iosxe":
        yield case(
            "rpki-iosxe-basic",
            "router bgp 64512\n bgp rpki server tcp 192.0.2.90 port 323 refresh 600",
            **{
                "rpki": {
                    "profile": "iosxe",
                    "cache": [
                        {"id": "192.0.2.90", "address": "192.0.2.90", "port": 323, "refresh": 600}
                    ],
                },
                "routing": {"bgp": {"config": {"local-as": 64512}}},
            },
        )
        yield case(
            "dhcpserver-pool",
            "ip dhcp pool LAB-VOICE\n"
            " network 198.51.100.0 255.255.255.0\n"
            " default-router 198.51.100.1\n"
            " option 150 ip 198.51.100.10 198.51.100.11",
            **{
                "cisco-dhcp": {
                    "profile": "iosxe",
                    "pool": [
                        {
                            "name": "LAB-VOICE",
                            "network": "198.51.100.0/24",
                            "default-router": ["198.51.100.1"],
                            "option-150": ["198.51.100.10", "198.51.100.11"],
                        }
                    ],
                }
            },
        )
    if platform == "iosxr":
        yield case(
            "rpki-iosxr-basic",
            "router bgp 64512\n rpki server 192.0.2.50\n  transport tcp port 3323\n  preference 1",
            **{
                "rpki": {
                    "profile": "iosxr",
                    "cache": [
                        {
                            "id": "192.0.2.50",
                            "address": "192.0.2.50",
                            "port": 3323,
                            "transport": "tcp",
                            "preference": 1,
                        }
                    ],
                },
                "routing": {"bgp": {"config": {"local-as": 64512}}},
            },
        )
        yield case(
            "dhcpserver-daps",
            "pool vrf default ipv4 LAB-POOL\n"
            " network 192.0.2.0/24 default-router 192.0.2.1\n"
            " !\n"
            "dhcp ipv4\n"
            " profile LAB-SERVER server\n"
            "  lease 1 0 0\n"
            "  dns-server 198.51.100.53\n"
            "  pool LAB-POOL\n"
            " !",
            **{
                "cisco-dhcp": {
                    "profile": "iosxr",
                    "enabled": True,
                    "daps-pool": [
                        {
                            "name": "LAB-POOL",
                            "vrf": "default",
                            "network": "192.0.2.0/24",
                            "default-router": "192.0.2.1",
                        }
                    ],
                    "server-profile": [
                        {
                            "name": "LAB-SERVER",
                            "lease": "1 0 0",
                            "dns-server": ["198.51.100.53"],
                            "pool": ["LAB-POOL"],
                        }
                    ],
                }
            },
        )
    if platform == "nxos":
        yield case(
            "rpki-nxos-basic",
            "router bgp 64512\n rpki cache 192.0.2.32\n  description rosetta-synthetic-rtr-cache",
            **{
                "rpki": {
                    "profile": "nxos",
                    "cache": [
                        {
                            "id": "192.0.2.32",
                            "address": "192.0.2.32",
                            "description": "rosetta-synthetic-rtr-cache",
                        }
                    ],
                },
                "routing": {"bgp": {"config": {"local-as": 64512}}},
            },
        )
    if platform == "eos":
        yield case(
            "rpki-eos-basic",
            "router bgp 64512\n   rpki cache LAB-RPKI\n      host 192.0.2.60",
            **{
                "rpki": {"profile": "eos", "cache": [{"id": "LAB-RPKI", "address": "192.0.2.60"}]},
                "routing": {"bgp": {"config": {"local-as": 64512}}},
            },
        )
        yield case(
            "dhcpserver-subnet",
            "dhcp server\n"
            "   subnet 192.0.2.0/24\n"
            "      range 192.0.2.100 192.0.2.199\n"
            "      dns server 192.0.2.53 192.0.2.54\n"
            "      default-gateway 192.0.2.1",
            **{
                "dhcp-scopes": {
                    "profile": "eos",
                    "subnet": [
                        {
                            "prefix": "192.0.2.0/24",
                            "range": [{"start": "192.0.2.100", "stop": "192.0.2.199"}],
                            "dns-server": ["192.0.2.53", "192.0.2.54"],
                            "default-gateway": "192.0.2.1",
                        }
                    ],
                }
            },
        )
    if platform == "vyos":
        yield case(
            "rpki-vyos-basic",
            "set protocols rpki cache '192.0.2.20' port '3323'\n"
            "set protocols rpki cache '192.0.2.20' preference '100'\n"
            "set protocols rpki polling-period '600'",
            **{
                "rpki": {
                    "profile": "vyos",
                    "cache": [
                        {
                            "id": "192.0.2.20",
                            "address": "192.0.2.20",
                            "port": 3323,
                            "preference": 100,
                        }
                    ],
                    "polling-period": 600,
                }
            },
        )
        yield case(
            "dhcpserver-options",
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 subnet-id 41\n"
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 range 1 start 198.51.100.100\n"
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 range 1 stop 198.51.100.180\n"
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 option name-server 192.0.2.53\n"
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 option name-server 192.0.2.54\n"
            "set service dhcp-server shared-network-name LAB subnet 198.51.100.0/24 option domain-name lab.example.invalid",
            **{
                "dhcp-scopes": {
                    "profile": "vyos",
                    "shared-network": [
                        {
                            "name": "LAB",
                            "subnet": [
                                {
                                    "prefix": "198.51.100.0/24",
                                    "range": [
                                        {
                                            "id": 1,
                                            "start": "198.51.100.100",
                                            "stop": "198.51.100.180",
                                        }
                                    ],
                                    "subnet-id": 41,
                                    "option": [
                                        {
                                            "position": 1,
                                            "name": "name-server",
                                            "value": "192.0.2.53",
                                        },
                                        {
                                            "position": 2,
                                            "name": "name-server",
                                            "value": "192.0.2.54",
                                        },
                                        {
                                            "position": 3,
                                            "name": "domain-name",
                                            "value": "lab.example.invalid",
                                        },
                                    ],
                                }
                            ],
                        }
                    ],
                }
            },
        )
    if platform == "ios":
        yield case(
            "dhcpserver-exclusion",
            "ip dhcp excluded-address 192.0.2.1 192.0.2.20\n"
            "ip dhcp pool LAB-USERS\n"
            " network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n"
            " dns-server 198.51.100.53\n"
            " lease 0 8",
            **{
                "cisco-dhcp": {
                    "profile": "ios",
                    "excluded-address": [{"start": "192.0.2.1", "end": "192.0.2.20"}],
                    "pool": [
                        {
                            "name": "LAB-USERS",
                            "network": "192.0.2.0/24",
                            "default-router": ["192.0.2.1"],
                            "dns-server": ["198.51.100.53"],
                            "lease": "0 8",
                        }
                    ],
                }
            },
        )
    if platform == "iosxe_sdwan":
        yield case(
            "dhcpserver-service-vpn",
            "ip dhcp pool LAB-SERVICE\n"
            " vrf 25\n"
            " network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n"
            " redundancy 2",
            **{
                "cisco-dhcp": {
                    "profile": "iosxe_sdwan",
                    "pool": [
                        {
                            "name": "LAB-SERVICE",
                            "vrf": "25",
                            "network": "192.0.2.0/24",
                            "default-router": ["192.0.2.1"],
                            "redundancy": "2",
                        }
                    ],
                }
            },
        )

    if platform == "nxos":
        for state, action in (("invalid", "deny"), ("valid", "permit"), ("not-found", "permit")):
            yield case(
                "rpki-policy-" + state,
                f"route-map ORIGIN-IN {action} 10\n match rpki {state}",
                **{
                    "routing-policy": {
                        "route-map": [
                            {
                                "name": "ORIGIN-IN",
                                "statement": [
                                    {"sequence": 10, "action": action, "nxos-match-rpki": state}
                                ],
                            }
                        ]
                    }
                },
            )


def fabric_vectors(platform, case):
    """Independent input and expected trees for EVPN and Ethernet encapsulation."""
    if platform in {"iosxe", "nxos", "iosxr", "eos"}:
        flat = platform in {"iosxe", "eos"}
        family = "address-family evpn" if platform == "eos" else "address-family l2vpn evpn"
        for variation in ("activate", "source", "policy", "ipv6-peer", "two-peers"):
            lines = ["router bgp 64512"]
            neighbors, peers, activations = [], [], []
            addresses = ["2001:db8::2" if variation == "ipv6-peer" else "192.0.2.2"]
            if variation == "two-peers":
                addresses.append("192.0.2.3")
            if not flat:
                lines.append(" " + family)
            for address in addresses:
                session = {"remote-as": 64512}
                neighbor = {"address": address, "config": session}
                row = {"address": address, "activate": True}
                neighbors.append(neighbor)
                peers.append(row)
                if flat:
                    lines.append(f" neighbor {address} remote-as 64512")
                    lead = f" neighbor {address} "
                    option = " " + lead
                    activations.append(option + "activate")
                else:
                    lines.extend([f" neighbor {address}", "  remote-as 64512"])
                    lead, option = "  ", "   "
                if variation == "source":
                    lines.append(lead + "update-source Loopback0")
                    session["update-source"] = {"profile": platform, "interface": "Loopback0"}
                if not flat:
                    lines.append("  " + family)
                settings = activations if flat else lines
                if variation == "source" and platform in {"iosxe", "nxos"}:
                    settings.append(option + "send-community both")
                    row["send-community"] = "both"
                if variation == "policy":
                    keyword = "route-policy" if platform == "iosxr" else "route-map"
                    for direction, name in (("in", "EVPN-IN"), ("out", "EVPN-OUT")):
                        settings.append(f"{option}{keyword} {name} {direction}")
                        row[f"{keyword}-{direction}"] = name
            if flat:
                lines.extend([" " + family, *activations])
                if platform == "iosxe":
                    lines.append(" exit-address-family")
            bgp = {
                "config": {"local-as": 64512},
                "neighbor": neighbors,
                "evpn": {"profile": platform, "global-family": True, "evpn-peer": peers},
            }
            yield case("evpn-" + variation, "\n".join(lines), routing={"bgp": bgp})
    if platform == "eos":
        for vni in (1, 10120, 16777215):
            vti = {
                "name": "Vxlan1",
                "source-interface": "Loopback0",
                "vlan-map": [{"vlan": 120, "vni": vni}],
            }
            lines = [
                "interface Vxlan1",
                " vxlan source-interface Loopback0",
                f" vxlan vlan 120 vni {vni}",
            ]
            if vni == 10120:
                vti["vlan-flood"] = [{"vlan": 120, "vtep": ["192.0.2.21", "192.0.2.22"]}]
                lines.append(" vxlan vlan 120 flood vtep 192.0.2.21 192.0.2.22")
            yield case(
                "vxlan-vni-" + str(vni),
                "\n".join(lines),
                interfaces={"interface": [{"name": "Vxlan1", "config": {"name": "Vxlan1"}}]},
                **{"eos-vxlan": {"profile": platform, "vxlan-interface": [vti]}},
            )
        for explicit in (False, True):
            row = {
                "interface": "Ethernet1",
                "identifier": "00aa:bbbb:cccc:dddd:eeee",
                "route-target-import": "12:23:34:45:56:67",
            }
            commands = [
                "interface Ethernet1",
                " evpn ethernet-segment",
                "  identifier 00aa:bbbb:cccc:dddd:eeee",
                "  route-target import 12:23:34:45:56:67",
            ]
            if explicit:
                row["redundancy"] = "single-active"
                commands.append("  redundancy single-active")
            yield case(
                "esi-single-active" if explicit else "esi-default",
                "\n".join(commands),
                interfaces={"interface": [{"name": "Ethernet1", "config": {"name": "Ethernet1"}}]},
                **{"eos-vxlan": {"profile": platform, "ethernet-segment": [row]}},
            )
        for mac in ("001c.7300.0001", "00:1c:73:00:00:01"):
            yield case(
                "anycast-dotted" if "." in mac else "anycast-colon",
                f"ip virtual-router mac-address {mac}\ninterface Vlan120\n ip virtual-router address 198.51.100.1",
                interfaces={"interface": [{"name": "Vlan120", "config": {"name": "Vlan120"}}]},
                **{
                    "eos-vxlan": {
                        "profile": platform,
                        "virtual-router-mac": "00:1c:73:00:00:01",
                        "virtual-router-address": [
                            {"interface": "Vlan120", "address": "198.51.100.1"}
                        ],
                    }
                },
            )
    if platform == "sonic":
        for mode in ("uniform", "pipe", "nvo", "ipv6"):
            ip = "2001:db8::20" if mode == "ipv6" else "192.0.2.20"
            tunnel = {"name": "vtep1", "source-ip": ip}
            native = {
                "VLAN": {"Vlan120": {"vlanid": "120"}},
                "VXLAN_TUNNEL": {"vtep1": {"src_ip": ip}},
                "VXLAN_TUNNEL_MAP": {
                    "vtep1|map_10120_Vlan120": {"vlan": "Vlan120", "vni": "10120"}
                },
            }
            overlay = {
                "tunnel": [tunnel],
                "vlan-vni": [
                    {"tunnel": "vtep1", "map-name": "map_10120_Vlan120", "vlan": 120, "vni": 10120}
                ],
            }
            if mode in {"pipe", "uniform"}:
                native["VXLAN_TUNNEL"]["vtep1"]["ttl_mode"] = mode
                tunnel["ttl-mode"] = mode
                key = "vxlan-"
            else:
                native["VXLAN_EVPN_NVO"] = {"nvo1": {"source_vtep": "vtep1"}}
                overlay["nvo"] = [{"name": "nvo1", "source-vtep": "vtep1"}]
                key = "evpn-"
            yield case(
                key + mode,
                native,
                vlans={"vlan": [{"vlan-id": 120, "config": {"vlan-id": 120}}]},
                overlays={"vxlan": overlay},
            )
    if platform == "vyos":
        for vni in (10120, 10220):
            tag = vni - 10000
            vxlan = {
                "name": "vxlan10",
                "external": True,
                "source-address": "192.0.2.20",
                "vlan-to-vni": [{"vlan": tag, "vni": vni}],
            }
            yield case(
                "vxlan-external-" + str(vni),
                f"set interfaces vxlan vxlan10 parameters external\nset interfaces vxlan vxlan10 source-address 192.0.2.20\nset interfaces vxlan vxlan10 vlan-to-vni {tag} vni {vni}",
                **{"vyos-vxlan": {"profile": platform, "vxlan": [vxlan]}},
            )
            vni_row = {
                "id": vni,
                "rd": f"192.0.2.20:{tag}",
                "route-target-import": [f"64512:{vni}"],
                "route-target-export": [f"64513:{vni}"],
            }
            prefix = f"set protocols bgp address-family l2vpn-evpn vni {vni}"
            yield case(
                "evpn-distinct-targets-" + str(vni),
                f"set protocols bgp system-as 64512\n{prefix} rd 192.0.2.20:{tag}\n{prefix} route-target import 64512:{vni}\n{prefix} route-target export 64513:{vni}",
                routing={"bgp": {"config": {"local-as": 64512}}},
                **{"vyos-vxlan": {"profile": platform, "evpn": {"vni": [vni_row]}}},
            )


def eos_interconnect_vectors(case):
    """Model a second tenant and a four-byte ASN independently of the renderer."""
    yield case(
        "eosmvpn-four-byte-asn",
        """mpls rsvp
   p2mp
!
router traffic-engineering
   rsvp
      tree SITE-MVPN-TREE dynamic
      tunnel profile SITE-MVPN-P2MP p2mp
         tree SITE-MVPN-TREE
!
router bgp 4200000001
   neighbor 192.0.2.8 remote-as 4200000001
   neighbor 192.0.2.8 update-source Loopback0
   neighbor 192.0.2.8 send-community extended
   address-family mvpn-ipv4
      neighbor 192.0.2.8 activate
      neighbor default encapsulation mpls protocol rsvp p2mp
   !
   address-family vpn-ipv4
      neighbor 192.0.2.8 activate
   !
   vrf SITE-MVPN
      rd 4200000001:100
      route-target import vpn-ipv4 4200000001:100
      route-target export vpn-ipv4 4200000001:100
      network 203.0.113.0/25
      mvpn-ipv4
         rsvp p2mp tunnel profile SITE-MVPN-P2MP""",
        **{
            "eos-interconnect": {
                "profile": "eos",
                "vpn-multicast": {
                    "bgp-as": 4200000001,
                    "peer": [
                        {
                            "address": "192.0.2.8",
                            "remote-as": 4200000001,
                            "update-source": "Loopback0",
                            "send-community-extended": True,
                            "mvpn-active": True,
                            "vpn-ipv4-active": True,
                        }
                    ],
                    "tree": "SITE-MVPN-TREE",
                    "tunnel-profile": "SITE-MVPN-P2MP",
                    "vrf": {
                        "name": "SITE-MVPN",
                        "rd": "4200000001:100",
                        "route-target-import": ["4200000001:100"],
                        "route-target-export": ["4200000001:100"],
                        "network": ["203.0.113.0/25"],
                        "tunnel-profile": "SITE-MVPN-P2MP",
                    },
                },
            }
        },
    )
    yield case(
        "eosdci-four-byte-asn",
        """router bgp 4200000001
   address-family evpn
      neighbor SITE_LOCAL_LEAFS activate
      neighbor SITE_REMOTE_GW domain remote
      domain identifier 4200000001:1
      domain identifier 4200000002:1 remote
   !
   vrf SITE-DCI
      rd 192.0.2.1:10
      rd evpn domain remote 192.0.2.8:1010
      route-target import evpn domain all 4200000001:1000
      route-target export evpn domain all 4200000001:1000
      address-family ipv4
         route-target import evpn 4200000001:1000
         route-target export evpn 4200000001:1000
         route-target import evpn domain remote 4200000002:1000
         route-target export evpn domain remote 4200000002:1000""",
        **{
            "eos-interconnect": {
                "profile": "eos",
                "evpn-dci": {
                    "bgp-as": 4200000001,
                    "domain-identifier": [
                        {"value": "4200000001:1", "remote": False},
                        {"value": "4200000002:1", "remote": True},
                    ],
                    "dci-neighbor": [
                        {"name": "SITE_LOCAL_LEAFS", "activate": True},
                        {"name": "SITE_REMOTE_GW", "domain": "remote"},
                    ],
                    "dci-vrf": [
                        {
                            "name": "SITE-DCI",
                            "rd": "192.0.2.1:10",
                            "remote-rd": "192.0.2.8:1010",
                            "dci-route-target": [
                                {
                                    "context": "vrf",
                                    "direction": "import",
                                    "domain": "all",
                                    "value": "4200000001:1000",
                                },
                                {
                                    "context": "vrf",
                                    "direction": "export",
                                    "domain": "all",
                                    "value": "4200000001:1000",
                                },
                                {
                                    "context": "ipv4",
                                    "direction": "import",
                                    "domain": "local",
                                    "value": "4200000001:1000",
                                },
                                {
                                    "context": "ipv4",
                                    "direction": "export",
                                    "domain": "local",
                                    "value": "4200000001:1000",
                                },
                                {
                                    "context": "ipv4",
                                    "direction": "import",
                                    "domain": "remote",
                                    "value": "4200000002:1000",
                                },
                                {
                                    "context": "ipv4",
                                    "direction": "export",
                                    "domain": "remote",
                                    "value": "4200000002:1000",
                                },
                            ],
                        }
                    ],
                },
            }
        },
    )


def vyos_subscriber_vectors(case):
    """Exercise distinct address sources, independent client limits and pool shapes."""
    for variant in ("client-subnet", "fixed", "multi-range", "dynamic-prefix"):
        service = "set service ipoe-server"
        iface = {"name": "eth0", "mode": "l2", "network": "shared", "start-session": "dhcp"}
        client = {"interface": "eth0", "mac": "02:00:00:00:00:10"}
        expected = {
            "profile": "vyos",
            "authentication-mode": "local",
            "interface": [iface],
            "ipoe-client": [client],
        }
        lines = [
            "authentication mode local",
            "interface eth0 mode l2",
            "interface eth0 network shared",
            "interface eth0 start-session dhcp",
        ]
        if variant == "client-subnet":
            lines.append("interface eth0 client-subnet 192.0.2.0/24")
            iface["client-subnet"] = "192.0.2.0/24"
        else:
            ranges = {
                "fixed": ["192.0.2.100-192.0.2.199"],
                "multi-range": ["192.0.2.100-192.0.2.110", "192.0.2.120-192.0.2.150"],
                "dynamic-prefix": ["192.0.2.128/26"],
            }[variant]
            expected["client-ip-pool"] = [{"name": "IPOE-LAB", "range": ranges}]
            expected["default-pool"] = "IPOE-LAB"
            expected["gateway-address"] = ["192.0.2.1/24"]
            lines.extend(f"client-ip-pool IPOE-LAB range {item}" for item in ranges)
            lines.extend(["default-pool IPOE-LAB", "gateway-address 192.0.2.1/24"])
        base = "authentication interface eth0 mac 02:00:00:00:00:10"
        if variant == "dynamic-prefix":
            lines.append(base)
        else:
            lines.append(base + " ip-address 192.0.2.50")
            client["ip-address"] = "192.0.2.50"
        if variant in {"fixed", "multi-range"}:
            lines.extend([base + " rate-limit download 50000", base + " rate-limit upload 10000"])
            client["rate-limit"] = {"download": 50000, "upload": 10000}
        if variant == "multi-range":
            lines.append(
                "authentication interface eth0 mac 02:00:00:00:00:12 ip-address 192.0.2.51"
            )
            expected["ipoe-client"].append(
                {
                    "interface": "eth0",
                    "mac": "02:00:00:00:00:12",
                    "ip-address": "192.0.2.51",
                }
            )
        yield case(
            "ipoe-local-" + variant,
            "\n".join(f"{service} {line}" for line in lines),
            **{"vyos-ipoe": expected},
        )


def access_service_vectors(platform, case):
    """Exercise pool families, bridge trust, reservations and guest declarations."""
    if platform in {"ios", "iosxe"}:
        for index, state in enumerate((True, False)):
            name = f"GigabitEthernet0/{index + 2}"
            command = "ip nbar protocol-discovery" if state else "no ip nbar protocol-discovery"
            yield case(
                "nbar-enable" if state else "nbar-disable",
                f"interface {name}\n {command}",
                interfaces={
                    "interface": [
                        {"name": name, "config": {"name": name, "nbar-protocol-discovery": state}}
                    ]
                },
            )
    if platform == "iosxr":
        for label, dh, hashes, sizes in (
            ("single", [19], ["sha-384"], [192]),
            ("ordered", [20, 19], ["sha-256", "sha-384"], [256, 128]),
        ):
            algorithm = [f"aes-cbc-{size}" for size in sizes]
            group = ",".join(map(str, dh))
            digest = ",".join(hashes)
            suite = ",".join(algorithm)
            native = (
                f"ikev2 proposal SITE-A prf {digest}\n"
                f"ikev2 proposal SITE-A dh-group {group}\n"
                f"ikev2 proposal SITE-A integrity {digest}\n"
                f"ikev2 proposal SITE-A encryption {suite}\n"
                "ikev2 policy LOCAL match address local 192.0.2.9\n"
                "ikev2 policy LOCAL match fvrf any\n"
                "ikev2 policy LOCAL proposal SITE-A\n"
                "ipsec transform-set OUTER mode tunnel\n"
                "ipsec transform-set OUTER transform esp-256-aes esp-hmac-sha-256"
            )
            expected = {
                "profile": "iosxr",
                "ikev2-proposal": [
                    {
                        "name": "SITE-A",
                        "prf": hashes,
                        "dh-group": dh,
                        "integrity": hashes,
                        "encryption": algorithm,
                    },
                ],
                "ikev2-policy": [
                    {
                        "name": "LOCAL",
                        "local-address": "192.0.2.9",
                        "fvrf": "any",
                        "proposal": ["SITE-A"],
                    },
                ],
                "transform-set": [
                    {
                        "name": "OUTER",
                        "mode": "tunnel",
                        "transform": ["esp-256-aes", "esp-hmac-sha-256"],
                    },
                ],
            }
            yield case("xri-ncs540-" + label, native, **{"xr-ike": expected})
    if platform == "eos":
        yield from eos_interconnect_vectors(case)
    if platform == "vyos":
        yield from vyos_subscriber_vectors(case)
        for port, transparent in ((3128, False), (8080, True)):
            lines = [
                "set service webproxy listen-address 192.0.2.5 port " + str(port),
                "set service webproxy domain-block lab.example.invalid",
                "set service webproxy reply-block-mime application/pdf",
            ]
            listener = {"address": "192.0.2.5", "port": port}
            if not transparent:
                lines.append("set service webproxy listen-address 192.0.2.5 disable-transparent")
                listener["disable-transparent"] = True
            proxy = {
                "listen-address": [listener],
                "domain-block": ["lab.example.invalid"],
                "reply-block-mime": ["application/pdf"],
            }
            yield case(
                f"webproxy-listener-{port}",
                "\n".join(lines),
                **{"vyos-edge-services": {"profile": "vyos", "webproxy": proxy}},
            )
        for with_peer in (False, True):
            interface = {
                "name": "wg23",
                "address": ["198.51.100.23/32"],
                "disable": True,
                "private-key-reference": "LAB_WG_PRIVATE_KEY",
            }
            commands = [
                "address 198.51.100.23/32",
                "disable",
                "private-key '${LAB_WG_PRIVATE_KEY}'",
            ]
            if with_peer:
                interface["port"] = 51823
                interface["wireguard-peer"] = [
                    {
                        "name": "LAB",
                        "allowed-ips": ["192.0.2.0/25", "2001:db8:23::/64"],
                        "public-key-reference": "LAB_WG_PEER_PUBLIC_KEY",
                    }
                ]
                commands.extend(
                    [
                        "port 51823",
                        "peer LAB allowed-ips 192.0.2.0/25",
                        "peer LAB allowed-ips 2001:db8:23::/64",
                        "peer LAB public-key '${LAB_WG_PEER_PUBLIC_KEY}'",
                    ]
                )
            yield case(
                "wireguard-disabled-dual-peer" if with_peer else "wireguard-disabled",
                "\n".join("set interfaces wireguard wg23 " + part for part in commands),
                **{"vyos-wireguard": {"profile": platform, "interface": [interface]}},
            )
        for variant in ("certificate", "push", "role-auth"):
            interface = {
                "name": "vtun20",
                "mode": "server",
                "protocol": "udp",
                "local-port": 1194,
                "server-subnet": ["10.23.0.0/24"],
                "server-topology": "subnet",
                "tls": {"certificate": "lab-server-cert", "ca-certificate": ["lab-ca"]},
            }
            commands = [
                "mode server",
                "protocol udp",
                "local-port 1194",
                "server subnet 10.23.0.0/24",
                "server topology subnet",
                "tls certificate lab-server-cert",
                "tls ca-certificate lab-ca",
            ]
            if variant == "push":
                interface.update(
                    {"server-push-route": ["10.24.0.0/16"], "server-max-connections": 8}
                )
                commands.extend(["server push-route 10.24.0.0/16", "server max-connections 8"])
            elif variant == "role-auth":
                interface["tls"].update({"role": "passive", "auth-key": "lab-control"})
                commands.extend(["tls role passive", "tls auth-key lab-control"])
            yield case(
                f"openvpn-server-{variant}",
                "\n".join("set interfaces openvpn vtun20 " + part for part in commands),
                **{"vyos-openvpn": {"profile": platform, "interface": [interface]}},
            )
        for version, start, stop in (
            (4, "203.0.113.10", "203.0.113.40"),
            (6, "2001:db8:200::10", "2001:db8:200::40"),
        ):
            label = f"RANGE-{version}"
            path = f"set vpn ipsec remote-access pool {label} range"
            pool = {"name": label, "family": f"ipv{version}", "start": start, "stop": stop}
            yield case(
                f"x509vpn-range-ipv{version}",
                f"{path} stop '{stop}'\n{path} start '{start}'",
                **{
                    "vyos-edge-services": {
                        "profile": platform,
                        "ipsec-remote-access": {"pool": [pool]},
                    }
                },
            )
        for version, prefix, server in (
            (4, "198.51.100.0/25", "192.0.2.53"),
            (6, "2001:db8:100::/64", "2001:db8::53"),
        ):
            label = f"CLIENT-{version}"
            root = "set vpn ipsec remote-access"
            connection = root + " connection SITE"
            lines = [
                f"{root} pool {label} prefix '{prefix}'",
                f"{root} pool {label} name-server '{server}'",
                f"{connection} authentication client-mode 'x509'",
                f"{connection} authentication local-id 'vpn.example.invalid'",
                f"{connection} authentication server-mode 'x509'",
                f"{connection} authentication x509 ca-certificate 'lab-root'",
                f"{connection} authentication x509 certificate 'lab-endpoint'",
                f"{connection} esp-group 'REMOTE-ESP'",
                f"{connection} ike-group 'REMOTE-IKE'",
                f"{connection} local-address '192.0.2.10'",
                f"{connection} pool '{label}'",
            ]
            data = {
                "pool": [
                    {
                        "name": label,
                        "family": f"ipv{version}",
                        "prefix": prefix,
                        "name-server": [server],
                    }
                ],
                "connection": [
                    {
                        "name": "SITE",
                        "local-id": "vpn.example.invalid",
                        "local-address": "192.0.2.10",
                        "client-mode": "x509",
                        "server-mode": "x509",
                        "ca-certificate": ["lab-root"],
                        "certificate": "lab-endpoint",
                        "esp-group": "REMOTE-ESP",
                        "ike-group": "REMOTE-IKE",
                        "pool": [label],
                    }
                ],
            }
            yield case(
                f"x509vpn-pool-ipv{version}",
                "\n".join(lines[:2]),
                **{
                    "vyos-edge-services": {
                        "profile": platform,
                        "ipsec-remote-access": {"pool": data["pool"]},
                    }
                },
            )
            yield case(
                f"x509vpn-ipv{version}",
                "\n".join(lines),
                **{"vyos-edge-services": {"profile": platform, "ipsec-remote-access": data}},
            )
    if platform == "iosxe":
        for scope in ("global", "port"):
            for closed in (False, True):
                engine = {"mode": "standard"}
                service = {"profile": platform, "engine": engine}
                expected = {"xe-utd-service": service}
                lines = ["utd"]
                if scope == "global":
                    service["all-interfaces"] = True
                    lines.append(" all-interfaces")
                else:
                    service["redirect"] = {
                        "type": "VirtualPortGroup",
                        "number": 1,
                        "syntax": "spaced",
                    }
                    lines.append(" redirect interface VirtualPortGroup 1")
                lines.append(" engine standard")
                if closed:
                    lines.append("  fail close")
                    engine["fail-close"] = True
                if scope == "port":
                    name = "GigabitEthernet0/0/1"
                    lines.extend(["!", f"interface {name}", " utd enable"])
                    expected["interfaces"] = {
                        "interface": [
                            {"name": name, "config": {"name": name, "xe-utd-enabled": True}}
                        ]
                    }
                action = "close" if closed else "unspecified"
                yield case(f"insertion-utd-{scope}-{action}", "\n".join(lines), **expected)
        for spelling, syntax in (
            ("redirect interface", "spaced"),
            ("redirect-interface", "hyphenated"),
        ):
            yield case(
                f"insertion-utd-advanced-{syntax}",
                "utd engine advanced\n threat detection\n!\nutd\n all-interfaces\n"
                f" {spelling} BDI 10\n engine advanced\n  fail close\n  rate 1000",
                **{
                    "xe-utd-service": {
                        "profile": platform,
                        "advanced-detection": True,
                        "all-interfaces": True,
                        "redirect": {"type": "BDI", "number": 10, "syntax": syntax},
                        "engine": {"mode": "advanced", "fail-close": True, "rate-pps": 1000},
                    }
                },
            )
        for mode in ("protection", "detection"):
            for policy in ("balanced", "connectivity", "security"):
                body = (
                    f"utd engine standard\n threat-inspection\n  threat {mode}\n  policy {policy}"
                )
                data = {"profile": platform, "threat-inspection": {"mode": mode, "policy": policy}}
                yield case(f"utd-{mode}-{policy}", body, **{"utd-threat-inspection": data})
    if platform == "iosxe_sdwan":
        for defined in (False, True):
            data = {
                "profile": platform,
                "unified-policy": [
                    {"policy-name": "BRANCH", "threat-inspection-profile": "SITE-IPS"}
                ],
            }
            lines = ["utd engine standard unified-policy"]
            if defined:
                lines.extend(
                    (
                        " threat-inspection profile SITE-IPS",
                        "  threat protection",
                        "  policy security",
                    )
                )
                data["inspection-profile"] = [
                    {"name": "SITE-IPS", "mode": "protection", "policy": "security"}
                ]
            lines.extend((" policy BRANCH", "  threat-inspection profile SITE-IPS"))
            yield case(
                f"utd-unified-declared-{int(defined)}",
                "\n".join(lines),
                **{"utd-threat-inspection": data},
            )
    if platform in {"ios", "iosxe"}:
        for mode in ("ipv4", "ipv6-host", "dual", "split"):
            pools = []
            bindings = []
            lines = []
            if mode != "ipv6-host":
                pools.append(
                    {
                        "name": "LAB-RA",
                        "family": "ipv4",
                        "start": "192.0.2.65",
                        "end": "192.0.2.110",
                    }
                )
                lines.append("ip local pool LAB-RA 192.0.2.65 192.0.2.110")
                bindings.append({"name": "LAB-REMOTE", "ipv4-pool": "LAB-RA"})
            if mode != "ipv4":
                prefix, length = (
                    ("2001:db8:400::/56", 64) if mode == "dual" else ("2001:db8:400::/124", 128)
                )
                pools.append(
                    {
                        "name": "LAB-V6",
                        "family": "ipv6",
                        "prefix": prefix,
                        "assigned-prefix-length": length,
                    }
                )
                lines.append(f"ipv6 local pool LAB-V6 {prefix} {length}")
                if mode == "dual":
                    bindings[0]["ipv6-pool"] = "LAB-V6"
                else:
                    bindings.append({"name": "LAB-REMOTE6", "ipv6-pool": "LAB-V6"})
            if mode != "ipv6-host":
                lines.extend(("crypto ikev2 authorization policy LAB-REMOTE", " pool LAB-RA"))
            if mode in {"ipv6-host", "split"}:
                lines.append("crypto ikev2 authorization policy LAB-REMOTE6")
            if mode != "ipv4":
                lines.append(" ipv6 pool LAB-V6")
            yield case(
                "flexpool-" + mode,
                "\n".join(lines),
                flexvpn={"profile": platform, "pool": pools, "authorization-policy": bindings},
            )
    if platform == "iosxr":
        for count, configured in ((1, False), (1, True), (2, True)):
            lines = []
            addresses = []
            bridge = []
            for index in range(count):
                client = f"GigabitEthernet0/0/0/{index}"
                server = f"HundredGigE0/0/0/{index + 5}"
                for port in (client, server):
                    if configured:
                        lines.append(f"interface {port} l2transport")
                        addresses.append(
                            {"name": port, "config": {"name": port, "xr-l2transport": True}}
                        )
                bridge.append(
                    {
                        "name": f"USERS-{index}",
                        "snoop-profile": "CLIENT",
                        "attachment-circuit": [
                            {"interface": client, "snoop-profile": "CLIENT"},
                            {"interface": server, "snoop-profile": "SERVICE"},
                        ],
                    }
                )
            lines.extend(
                (
                    "dhcp ipv4",
                    " profile CLIENT snoop",
                    " profile SERVICE snoop",
                    "  trusted",
                    "l2vpn",
                    " bridge group CAMPUS",
                )
            )
            for index in range(count):
                lines.extend(
                    (
                        f"  bridge-domain USERS-{index}",
                        "   dhcp ipv4 snoop profile CLIENT",
                        f"   interface GigabitEthernet0/0/0/{index}",
                        "    dhcp ipv4 snoop profile CLIENT",
                        f"   interface HundredGigE0/0/0/{index + 5}",
                        "    dhcp ipv4 snoop profile SERVICE",
                    )
                )
            data = {
                "xr-snoop": {
                    "profile": platform,
                    "snoop-profile": [{"name": "CLIENT"}, {"name": "SERVICE", "trusted": True}],
                    "bridge-group": [{"name": "CAMPUS", "bridge-domain": bridge}],
                }
            }
            if configured:
                data["interfaces"] = {"interface": addresses}
            yield case(
                f"dhcptrust-domains-{count}-ports-{len(addresses)}", "\n".join(lines), **data
            )
    if platform == "nxos":
        for number, bandwidth, preferences, autoroute, enabled in (
            (0, None, [1000], False, False),
            (101, 5000, [10, 20], True, True),
            (65503, 250, [1], False, True),
        ):
            lines = [
                "feature mpls traffic-engineering",
                f"interface tunnel-te {number}",
                " ip unnumbered loopback 7",
                " destination 198.51.100.7",
            ]
            if bandwidth is not None:
                lines.append(f" bandwidth {bandwidth}")
            lines.extend(f" path-option {preference} dynamic" for preference in preferences)
            if autoroute:
                lines.append(" autoroute announce")
            lines.append(" no shutdown" if enabled else " shutdown")
            tunnel = {
                "id": number,
                "unnumbered": "Loopback7",
                "destination": "198.51.100.7",
                **({"bandwidth": bandwidth} if bandwidth is not None else {}),
                "path-option": [{"preference": value} for value in preferences],
                **({"autoroute-announce": True} if autoroute else {}),
                "enabled": enabled,
            }
            typed = {
                "profile": "nxos",
                "mpls-te-enabled": True,
                "ospf-te": [],
                "te-interface": [],
                "te-dynamic-tunnel": [tunnel],
            }
            yield case(f"n7kte-dynamic-{number}", "\n".join(lines), **{"nx-te": typed})
    if platform == "eos":
        for name, path, memory in (
            ("LAB-MONITOR", "flash:lab-monitor.qcow2", "536870912"),
            ("LAB-TOOLS", "file:/mnt/flash/tools.img", "4294967296"),
        ):
            yield case(
                "hosting-kvm-" + name.lower(),
                f"virtual-machine {name}\n   disk-image {path} image-format qcow2\n   memory-size {memory}",
                **{
                    "eos-packages": {
                        "profile": "eos",
                        "virtual-machine": [
                            {
                                "name": name,
                                "disk-image": path,
                                "image-format": "qcow2",
                                "memory-size": memory,
                            },
                        ],
                    }
                },
            )
        for with_description in (False, True):
            url = "https://repo.example.invalid:8443/eos/approved/"
            desc = ' description "Site extensions"' if with_description else ""
            yield case(
                f"eosrepo-port-{int(with_description)}",
                f"management package repository lab-ext{desc} type url {url}",
                **{
                    "eos-packages": {
                        "profile": "eos",
                        "repository": [
                            {
                                "name": "lab-ext",
                                "url": url,
                                **({"description": "Site extensions"} if with_description else {}),
                            },
                        ],
                    }
                },
            )


def platform_service_vectors(platform, case):
    """Independent expectations for command omission, references and profile ownership."""

    def bound(key, block, tag, commands):
        return case(tag, commands, **{key: {"profile": platform, **block}})

    if platform == "iosxe":
        for tag, block, commands in (
            (
                "enrolled",
                {
                    "enrollment": {
                        "enabled": True,
                        "system-ip": "192.0.2.51",
                        "site-id": 51,
                        "vbond-name": "validator.example.test",
                        "wan-interface": "GigabitEthernet1",
                    },
                    "ssl-proxy": {"enabled": True, "minimum-tls-version": "tlsv1.2"},
                },
                "sd-routing\n enable\n system-ip 192.0.2.51\n site-id 51\n"
                " vbond name validator.example.test\n wan-interface GigabitEthernet1\n!\n"
                "sslproxy\n enable\n settings minimum-tls-ver TLSv1.2",
            ),
            (
                "signer",
                {
                    "ssl-proxy": {
                        "ca-cert-bundle": "/bootflash/vmanage-admin/lab-root.pem",
                        "ca-tp-label": "LAB-SIGNER",
                        "eckey-type": "P384",
                        "rsa-key-modulus": 4096,
                        "certificate-lifetime": 7,
                    }
                },
                "sslproxy\n ca-tp-label LAB-SIGNER\n ca-cert-bundle /bootflash/vmanage-admin/lab-root.pem\n"
                " eckey-type P384\n rsa-key-modulus 4096\n certificate-lifetime 7",
            ),
            (
                "validation",
                {
                    "ssl-proxy": {
                        "expired-certificate": "drop",
                        "untrusted-certificate": "drop",
                        "certificate-revocation-check": "ocsp",
                        "unknown-status": "drop",
                    }
                },
                "sslproxy\n settings expired-certificate drop\n settings untrusted-certificate drop\n"
                " settings certificate-revocation-check ocsp\n settings unknown-status drop",
            ),
            (
                "protocols",
                {
                    "ssl-proxy": {
                        "unsupported-protocol-versions": "drop",
                        "unsupported-cipher-suites": "drop",
                        "failure-mode": "close",
                    }
                },
                "sslproxy\n settings unsupported-protocol-versions drop\n"
                " settings unsupported-cipher-suites drop\n settings failure-mode close",
            ),
            (
                "open",
                {"ssl-proxy": {"failure-mode": "open", "certificate-revocation-check": "none"}},
                "sslproxy\n settings failure-mode open\n settings certificate-revocation-check none",
            ),
        ):
            yield bound("xe-sd-routing", block, "tlsproxy-sdr-" + tag, commands)

    if platform == "nxos":
        for afi, token in [("ipv4", "ip"), ("ipv6", "ipv6")]:
            yield bound(
                "lisp-itr",
                {"lisp-address-family": [{"afi": afi, "itr": True}]},
                f"lisp-{afi}-itr",
                f"{token} lisp itr",
            )
            yield bound(
                "lisp-itr",
                {"lisp-address-family": [{"afi": afi, "map-resolver": ["192.0.2.53"]}]},
                f"lisp-{afi}-resolver-only",
                f"{token} lisp itr map-resolver 192.0.2.53",
            )
    if platform in {"ios", "iosxe"}:
        for afi, resolver in [("ipv4", "2001:db8:4::43"), ("ipv6", "192.0.2.66")]:
            yield bound(
                "lisp-itr",
                {"lisp-address-family": [{"afi": afi, "map-resolver": [resolver]}]},
                f"lisp-{afi}-resolver-only",
                f"router lisp\n {afi} itr map-resolver {resolver}",
            )
    if platform == "ios":
        yield bound(
            "cisco-licensing",
            {"control": "boot-level", "level": "ipbase", "switch": 6},
            "licensing-boot-member",
            "license boot level ipbase switch 6",
        )
    for transport in {
        "iosxe": ["automatic", "cslu"],
        "iosxe_sdwan": ["off", "smart"],
        "nxos": ["callhome", "off"],
        "iosxr": ["cslu", "smart"],
    }.get(platform, []):
        yield bound(
            "cisco-licensing",
            {"control": "smart-transport", "transport": transport},
            f"licensing-transport-{transport}",
            f"license smart transport {transport}",
        )
    if platform in {"iosxe", "iosxe_sdwan"}:
        yield bound("iox", {"enabled": True}, "hosting-iox-enable", "iox")
    if platform == "vyos":
        for name, driver in [("metrics", "none"), ("alerts", "journald"), ("audit", "k8s-file")]:
            yield bound(
                "vyos-platform",
                {"container": [{"name": name, "log-driver": driver}]},
                f"hosting-log-{name}",
                f"set container name {name} log-driver {driver}",
            )
        yield bound(
            "vyos-platform",
            {"https-api": {"strict": True}},
            "vendorapi-strict-only",
            "set service https api rest strict",
        )
        yield bound(
            "vyos-platform",
            {"https-api": {"rest": True, "strict": True}},
            "vendorapi-explicit-parent",
            "set service https api rest\nset service https api rest strict",
        )
        yield bound(
            "vyos-platform",
            {
                "update-check": {
                    "auto-check": True,
                    "url": "https://updates.example.invalid/status.json",
                }
            },
            "updates-metadata",
            "set system update-check url 'https://updates.example.invalid/status.json'\nset system update-check auto-check",
        )
    if platform == "iosxe_sdwan":
        for vrf, prefix, tag in [
            ("1", "0.0.0.0/0", "default"),
            ("40", "203.0.113.0/24", "network"),
            ("513", "192.0.2.5/32", "host"),
        ]:
            yield bound(
                "managed-sig",
                {"sig-route": [{"vrf": vrf, "prefix": prefix}]},
                f"sig-route-{tag}",
                f"ip sdwan route vrf {vrf} {prefix} service sig",
            )
        for tag, vrf, options, pair in [
            ("omitted", "global", {}, "Tunnel601 Tunnel602"),
            (
                "explicit-one",
                "global",
                {"active-weight": 1, "backup-weight": 1},
                "Tunnel601 active-interface-weight 1 Tunnel602 backup-interface-weight 1",
            ),
            (
                "active-only",
                "40",
                {"active-weight": 255},
                "Tunnel601 active-interface-weight 255 Tunnel602",
            ),
            (
                "backup-only",
                "40",
                {"backup-weight": 100},
                "Tunnel601 Tunnel602 backup-interface-weight 100",
            ),
        ]:
            yield bound(
                "managed-sig",
                {
                    "sig-service": [
                        {
                            "vrf": vrf,
                            "interface-pair": [
                                {"active": "Tunnel601", "backup": "Tunnel602", **options}
                            ],
                        }
                    ]
                },
                f"sig-pair-{tag}",
                f"sdwan service sig vrf {vrf}\n ha-pairs\n  interface-pair {pair}",
            )
        for enabled in [True, False]:
            negation = "" if enabled else "no "
            yield bound(
                "managed-services",
                {"appqoe": {"tcp-optimization": enabled}},
                f"appqoe-tcpopt-{str(enabled).lower()}",
                f"sdwan\n {negation}appqoe tcpopt enable",
            )
        yield bound(
            "managed-services",
            {"ssl-proxy": {"minimum-tls-version": "tlsv1.2", "failure-mode": "close"}},
            "tlsproxy-settings-only",
            "sslproxy\n settings minimum-tls-ver tlsv1.2\n settings failure-mode close",
        )
        yield bound(
            "managed-services",
            {"ssl-proxy": {"enabled": False}},
            "tlsproxy-disabled",
            "sslproxy\n no enable",
        )
        yield bound(
            "managed-services",
            {
                "service-chain": [
                    {
                        "name": "SC5",
                        "vrf": "105",
                        "description": "branch",
                        "chain-service": [
                            {
                                "type": "firewall",
                                "sequence": 20,
                                "pair-count": 1,
                                "chain-endpoint": [
                                    {
                                        "role": "active",
                                        "direction": "tx",
                                        "family": "ipv4",
                                        "address": "192.0.2.24",
                                        "interface-type": "GigabitEthernet",
                                        "interface-name": "2",
                                    }
                                ],
                            }
                        ],
                    }
                ]
            },
            "insertion-firewall",
            "sdwan\n service-chain SC5\n  service-chain-description branch\n  service-chain-vrf 105\n  service firewall\n   sequence 20\n   service-transport-ha-pair 1\n    active tx ipv4 192.0.2.24 GigabitEthernet 2",
        )
        rate = {"name": "RATE", "rate": "4294967296", "burst": 18000, "exceed": "drop"}
        yield case(
            "policing-uint64",
            "policy\n policer RATE\n  burst 18000\n  rate 4294967296\n  exceed drop",
            **{"sd-wan": {"managed-policy": {"profile": platform, "policer": [rate]}}},
        )
        seq = {
            "number": 7,
            "match": {"source-ip": "192.0.2.4/32"},
            "action": {"type": "drop", "log": True},
        }
        yield case(
            "localpolicy-implicit",
            "policy\n access-list PARTNER\n  sequence 7\n   match\n    source-ip 192.0.2.4/32\n   action drop\n    log",
            **{
                "sd-wan": {
                    "managed-policy": {
                        "profile": platform,
                        "access-list": [{"name": "PARTNER", "policy-sequence": [seq]}],
                    }
                }
            },
        )
    if platform == "eos":
        yield bound(
            "control-plane-rates",
            {"eos-copp-class": [{"name": "copp-system-arp", "bandwidth": 2400, "shape": 5000}]},
            "punt-arp-limits",
            "policy-map type copp copp-system-policy\n class copp-system-arp\n  shape pps 5000\n  bandwidth pps 2400",
        )
    if platform == "iosxr":
        yield bound(
            "control-plane-rates",
            {
                "iosxr-lpts-flow": [
                    {"scope": "0/2/CPU0", "flow": "ospf-uc-default", "rate-pps": 3100}
                ]
            },
            "punt-node-ospf",
            "lpts pifib hardware police location 0/2/CPU0\n flow ospf unicast default rate 3100",
        )


def interface_icmp_vectors(platform, port, case):
    """Omitted, explicitly enabled and explicitly disabled are distinct."""
    if platform not in {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos"}:
        return
    xr = platform == "iosxr"
    for redirects in (None, False, True):
        unreachable_values = (None,) if platform == "iosxe_sdwan" else (None, False, True)
        for unreachables in unreachable_values:
            controls = {"profile": platform}
            lines = [f"interface {port}"]
            if redirects is not None:
                controls["redirects-enabled"] = redirects
                lines.append(
                    " " + ("" if redirects else "no ") + ("ipv4" if xr else "ip") + " redirects"
                )
            if unreachables is not None:
                controls["unreachables-enabled"] = unreachables
                if xr:
                    lines.append(
                        " " + ("no " if unreachables else "") + "ipv4 unreachables disable"
                    )
                else:
                    lines.append(" " + ("" if unreachables else "no ") + "ip unreachables")
            if len(lines) == 1:
                continue
            states = {None: "omitted", False: "off", True: "on"}
            key = (
                f"icmp-interface-redirects-{states[redirects]}-unreachables-{states[unreachables]}"
            )
            config = {"name": port, "ipv4-icmp": controls}
            yield case(
                key, "\n".join(lines), interfaces={"interface": [{"name": port, "config": config}]}
            )


def routing_platform_vectors(platform, case):
    if platform == "iosxe":
        for mode in ("cgn", "default"):
            yield case(
                "cgnmode-" + mode,
                "ip nat settings mode " + mode,
                **{"ios-cgn": {"profile": platform, "mode": mode}},
            )
        for count in (1, 2, 10):
            rows = [
                {"name": f"NODE{i}", "format": "usid-f3216", "prefix": f"2001:db8:{i:x}::/48"}
                for i in range(1, count + 1)
            ]
            lines = ["segment-routing srv6", " locators"]
            for i in range(1, count + 1):
                lines.extend(
                    [f"  locator NODE{i}", "   format usid-f3216", f"   prefix 2001:db8:{i:x}::/48"]
                )
            yield case(
                f"usidlocators-{count}",
                "\n".join(lines),
                **{"iosxe-srv6": {"profile": platform, "locator": rows}},
            )
    if platform == "iosxr":
        yield case(
            "classify-xr-dscp",
            "class-map match-any LAB-SIGNAL\n"
            " match dscp cs5\n"
            "end-class-map\n"
            "policy-map LAB-MARK\n"
            " class LAB-SIGNAL\n"
            "  set dscp cs4\n"
            " end-class\n"
            "end-policy-map",
            **{
                "qos": {
                    "profile": "iosxr",
                    "qos-class-map": [
                        {
                            "name": "LAB-SIGNAL",
                            "map-type": "standard",
                            "match-mode": "match-any",
                            "qos-match": [{"kind": "dscp", "value": "cs5"}],
                        }
                    ],
                    "qos-policy-map": [
                        {
                            "name": "LAB-MARK",
                            "policy-type": "class-based",
                            "qos-policy-class": [
                                {
                                    "name": "LAB-SIGNAL",
                                    "qos-action": [{"kind": "set-dscp", "value": "cs4"}],
                                }
                            ],
                        }
                    ],
                    "qos-service-policy-binding": [],
                    "qos-interface-setting": [],
                }
            },
        )
        yield case(
            "shaping-xr-percent",
            "policy-map LAB-EGRESS\n"
            " class class-default\n"
            "  shape average percent 20\n"
            " end-class\n"
            "end-policy-map\n"
            "interface TenGigE0/0/0/1\n"
            " service-policy output LAB-EGRESS\n"
            "!",
            **{
                "qos": {
                    "profile": "iosxr",
                    "qos-class-map": [],
                    "qos-policy-map": [
                        {
                            "name": "LAB-EGRESS",
                            "policy-type": "class-based",
                            "qos-policy-class": [
                                {
                                    "name": "class-default",
                                    "qos-action": [{"kind": "shape-percent", "value": "20"}],
                                }
                            ],
                        }
                    ],
                    "qos-service-policy-binding": [
                        {
                            "target-kind": "interface",
                            "target": "TenGigE0/0/0/1",
                            "direction": "output",
                            "policy-name": "LAB-EGRESS",
                            "policy-type": "class-based",
                        }
                    ],
                    "qos-interface-setting": [],
                },
                "interfaces": {
                    "interface": [{"name": "TenGigE0/0/0/1", "config": {"name": "TenGigE0/0/0/1"}}]
                },
            },
        )
        yield case(
            "policing-xr-ingress",
            "class-map match-any LAB-BULK\n"
            " match dscp af31\n"
            "end-class-map\n"
            "policy-map LAB-INGRESS\n"
            " class LAB-BULK\n"
            "  police rate 5 gbps\n"
            "   conform-action transmit\n"
            "   exceed-action drop\n"
            "  !\n"
            " end-class\n"
            "end-policy-map\n"
            "interface TenGigE0/0/0/1\n"
            " service-policy input LAB-INGRESS\n"
            "!",
            **{
                "qos": {
                    "profile": "iosxr",
                    "qos-class-map": [
                        {
                            "name": "LAB-BULK",
                            "map-type": "standard",
                            "match-mode": "match-any",
                            "qos-match": [{"kind": "dscp", "value": "af31"}],
                        }
                    ],
                    "qos-policy-map": [
                        {
                            "name": "LAB-INGRESS",
                            "policy-type": "class-based",
                            "qos-policy-class": [
                                {
                                    "name": "LAB-BULK",
                                    "qos-action": [
                                        {
                                            "kind": "police",
                                            "rate": "5",
                                            "unit": "gbps",
                                            "conform": "transmit",
                                            "exceed": "drop",
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                    "qos-service-policy-binding": [
                        {
                            "target-kind": "interface",
                            "target": "TenGigE0/0/0/1",
                            "direction": "input",
                            "policy-name": "LAB-INGRESS",
                            "policy-type": "class-based",
                        }
                    ],
                    "qos-interface-setting": [],
                },
                "interfaces": {
                    "interface": [{"name": "TenGigE0/0/0/1", "config": {"name": "TenGigE0/0/0/1"}}]
                },
            },
        )


def managed_group_vectors(case):
    # The peer groups must already exist. Do not synthesize membership.
    for label, suffix, modifiers in (
        ("bare", "", {}),
        ("threshold-low", " 1", {"threshold-percent": 1}),
        ("threshold-high", " 100", {"threshold-percent": 100}),
        ("restart-only", " restart 1", {"restart-minutes": 1}),
        ("timed", " 80 restart 10", {"threshold-percent": 80, "restart-minutes": 10}),
        ("restart-max", " 75 restart 65535", {"threshold-percent": 75, "restart-minutes": 65535}),
    ):
        family = {
            "name": "ipv4-unicast",
            "profile": "iosxe_sdwan",
            "peer-group-limit": [
                {"name": "PARTNER", "maximum-prefix": 250, **modifiers},
                {"name": "PARTNER-B", "maximum-prefix": 1000},
            ],
        }
        yield case(
            "grouplimit-" + label,
            "router bgp 64512\n address-family ipv4 unicast\n"
            f"  neighbor PARTNER maximum-prefix 250{suffix}\n"
            "  neighbor PARTNER-B maximum-prefix 1000\n exit-address-family",
            routing={"bgp": {"config": {"local-as": 64512}, "afi-safi": [family]}},
        )


def global_bgp_vectors(platform, case):
    """Specify the expected global policy separately from address-family cases."""
    if platform not in {"ios", "iosxe", "eos"}:
        return

    def peer(key, commands, controls, timers=None):
        neighbor = " neighbor 192.0.2.2 "
        config = {"remote-as": 64513, "peer-controls": {"profile": platform, **controls}}
        if timers:
            config.update({"keepalive": timers[0], "hold-time": timers[1]})
        text = "\n".join(
            ["router bgp 64512", neighbor + "remote-as 64513", *(neighbor + c for c in commands)]
        )
        bgp = {
            "config": {"local-as": 64512},
            "neighbor": [{"address": "192.0.2.2", "config": config}],
        }
        return case(key, text, routing={"bgp": bgp})

    maps = ["route-map EDGE-IN in", "route-map EDGE-OUT out"]
    directions = {"route-map-in": "EDGE-IN", "route-map-out": "EDGE-OUT"}
    if platform == "eos":
        yield peer("gtsm-zero", ["ttl maximum-hops 0"], {"ttl-security-hops": 0})
        yield peer("gtsm-maximum", ["ttl maximum-hops 254"], {"ttl-security-hops": 254})
        yield peer(
            "gtsm-policy", ["ttl maximum-hops 0", *maps], {"ttl-security-hops": 0, **directions}
        )
        yield peer(
            "gtsm-timers",
            ["ttl maximum-hops 254", "timers 15 45"],
            {"ttl-security-hops": 254},
            (15, 45),
        )
        return
    originate = {"default-originate": True}
    conditional = {**originate, "default-originate-route-map": "EDGE-DEFAULT"}
    inbound = {"soft-reconfiguration-inbound": True}
    soft = "soft-reconfiguration inbound"
    default = "default-originate route-map EDGE-DEFAULT"
    yield peer("origination-neighbor-default", ["default-originate"], originate)
    yield peer("origination-neighbor-conditional", [default], conditional)
    yield peer("policy-soft-inbound", [soft], inbound)
    yield peer("policy-soft-directional", [soft, *maps], {**inbound, **directions})
    yield peer("origination-default-soft", ["default-originate", soft], {**originate, **inbound})
    yield peer("gtsm-minimum", ["ttl-security hops 1"], {"ttl-security-hops": 1})
    yield peer(
        "gtsm-maximum-timers",
        ["ttl-security hops 254", "timers 10 30"],
        {"ttl-security-hops": 254},
        (10, 30),
    )
    yield peer(
        "policy-global-session",
        [default, soft, "ttl-security hops 5", *maps, "timers 15 45"],
        {**conditional, **inbound, "ttl-security-hops": 5, **directions},
        (15, 45),
    )


def ethernet_access_vectors(platform, case):
    if platform in {"ios", "iosxe"}:
        for unit, tag, enable in [(45, 701, True), (412, 412, False)]:
            name = f"{PORTS[platform]}.{unit}"
            config = {
                "name": name,
                "dot1q": {"outer-id": tag},
                "enabled": enable,
                "address": ["198.51.100.1/24"],
                "ip-subscriber": {
                    "profile": platform,
                    "access-type": "l2-connected",
                    "initiator": "dhcp",
                },
            }
            state = "no shutdown" if enable else "shutdown"
            yield case(
                f"ipoe-initiator-dhcp-{unit}",
                f"interface {name}\n encapsulation dot1Q {tag}\n ip address 198.51.100.1 255.255.255.0\n {state}\n ip subscriber l2-connected\n  initiator dhcp",
                interfaces={"interface": [{"name": name, "config": config}]},
            )
    if platform == "iosxr":
        for family, direction in [("ipv4", "import"), ("ipv6", "export")]:
            targets = {
                "profile": "iosxr",
                "target-set": [{"family": family, "direction": direction, "value": ["64512:170"]}],
                "stitching-target-set": [
                    {"family": family, "direction": direction, "value": ["64512:171"]}
                ],
            }
            yield case(
                f"stitching-{family}-{direction}",
                f"vrf DCI\n address-family {family} unicast\n  {direction} route-target\n   64512:170\n   64512:171 stitching",
                **{
                    "network-instances": {
                        "network-instance": [
                            {
                                "name": "DCI",
                                "config": {
                                    "name": "DCI",
                                    "address-family": [family],
                                    "vpn-targets": targets,
                                },
                            }
                        ]
                    }
                },
            )
    if platform == "nxos":
        for site in ("100", "4294967296"):
            member = {
                "vni": 50120,
                "replication": "ingress-bgp",
                "multisite-ingress-replication": True,
            }
            profile = {
                "profile": "nxos",
                "feature": ["nv-overlay"],
                "multisite-site-id": site,
                "nve-interface": [
                    {
                        "name": "nve1",
                        "source-interface": "Loopback1",
                        "host-reachability": "bgp",
                        "multisite-border-gateway-interface": "Loopback10",
                        "member-vni": [member],
                    }
                ],
            }
            yield case(
                "bgw-site-" + site,
                "feature nv overlay\nevpn multisite border-gateway "
                + site
                + "\ninterface nve1\n source-interface Loopback1\n host-reachability protocol bgp\n multisite border-gateway interface Loopback10\n member vni 50120\n  ingress-replication protocol bgp\n  multisite ingress-replication",
                interfaces={"interface": [{"name": "nve1", "config": {"name": "nve1"}}]},
                **{"cisco-nve": profile},
            )
        for vlan, vsan in ((1020, 20), (2200, 200)):
            yield case(
                f"fcoe-vlan-{vlan}",
                f"vlan {vlan}\n fcoe vsan {vsan}",
                vlans={
                    "vlan": [{"vlan-id": vlan, "config": {"vlan-id": vlan, "nxos-fcoe-vsan": vsan}}]
                },
            )
        for slot, port in ((2, 10), (3, 1)):
            name = f"Ethernet{slot}/{port}"
            yield case(
                f"fabricpath-port-{slot}-{port}",
                f"interface {name}\n switchport mode fabricpath",
                interfaces={
                    "interface": [{"name": name, "config": {"name": name, "nxos-fabricpath": True}}]
                },
            )
    if platform == "vyos":
        base = "set interfaces macsec macsec5 "
        for mode in ("mka", "static"):
            commands = ["source-interface eth5", "security cipher gcm-aes-128", "security encrypt"]
            settings = {"source-interface": "eth5", "cipher": "gcm-aes-128", "encrypt": True}
            if mode == "mka":
                commands.extend(
                    [
                        "security mka cak '${LAB_CAK_128_HEX}'",
                        "security mka ckn '${LAB_CKN_64_HEX}'",
                        "security mka priority 8",
                    ]
                )
                settings.update(
                    {"mka-cak-template": True, "mka-ckn-template": True, "mka-priority": 8}
                )
            else:
                commands.extend(
                    [
                        "security static key '${LAB_CAK_128_HEX}'",
                        "security static peer WEST mac 02:00:00:00:00:05",
                        "security static peer WEST key '${LAB_PEER_CAK_128_HEX}'",
                    ]
                )
                settings.update(
                    {
                        "static-tx-template": True,
                        "static-peer": [
                            {"name": "WEST", "mac": "02:00:00:00:00:05", "static-rx-template": True}
                        ],
                    }
                )
            yield case(
                f"macsec-template-{mode}",
                "\n".join(base + command for command in commands),
                interfaces={
                    "interface": [
                        {"name": "macsec5", "config": {"name": "macsec5", "vyos-macsec": settings}}
                    ]
                },
            )


def bgp_process_vectors(platform, case):
    """Independent expected vectors for process-wide BGP tuning."""
    if platform not in {"ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos"}:
        return
    if platform == "vyos":
        for seconds in (1, 360):
            yield case(
                f"bgp-process-stalepath-{seconds}",
                f"set protocols bgp system-as 64512\n"
                f"set protocols bgp parameters graceful-restart stalepath-time {seconds}",
                routing={
                    "bgp": {
                        "config": {
                            "local-as": 64512,
                            "process-tuning": {
                                "profile": "vyos",
                                "stale-path-time": seconds,
                            },
                        }
                    }
                },
            )
        return

    header = "router bgp 64512"
    global_gr = (
        "bgp graceful-restart"
        if platform in {"ios", "iosxe", "iosxe_sdwan"}
        else "graceful-restart"
    )
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        for minimum in (0, 45, 90):
            yield case(
                f"bgp-process-min-hold-{minimum}",
                header + f"\n timers bgp 30 90 {minimum}",
                routing={
                    "bgp": {
                        "config": {
                            "local-as": 64512,
                            "process-tuning": {
                                "profile": platform,
                                "keepalive-interval": 30,
                                "hold-time": 90,
                                "minimum-hold-time": minimum,
                            },
                        }
                    }
                },
            )
    if platform in {"ios", "iosxe"}:
        for explicit in (True, False):
            enable = " bgp graceful-restart\n" if explicit else ""
            yield case(
                "bgp-process-gr-timers-" + ("explicit" if explicit else "only"),
                header + "\n" + enable + " bgp graceful-restart restart-time 130\n"
                " bgp graceful-restart stalepath-time 350",
                routing={
                    "bgp": {
                        "config": {
                            "local-as": 64512,
                            "process-tuning": {
                                "profile": platform,
                                **({"graceful-restart": True} if explicit else {}),
                                "restart-time": 130,
                                "stale-path-time": 350,
                            },
                        }
                    }
                },
            )
    config_profile = platform
    for suffix, commands, tuning in (
        (
            "timers-30-90",
            ["timers bgp 30 90"],
            {"profile": config_profile, "keepalive-interval": 30, "hold-time": 90},
        ),
        (
            "timers-fast",
            ["timers bgp 15 45"],
            {"profile": config_profile, "keepalive-interval": 15, "hold-time": 45},
        ),
        (
            "graceful-restart",
            [global_gr],
            {"profile": config_profile, "graceful-restart": True},
        ),
        (
            "graceful-restart-stalepath",
            [
                ("bgp " if platform in {"ios", "iosxe", "iosxe_sdwan"} else "")
                + "graceful-restart stalepath-time 300"
            ],
            {
                "profile": config_profile,
                "stale-path-time": 300,
            },
        ),
    ):
        if platform == "iosxe_sdwan" and suffix == "graceful-restart-stalepath":
            suffix, commands, tuning = (
                "explicit-disable",
                ["no bgp graceful-restart"],
                {"profile": platform, "graceful-restart": False},
            )
        yield case(
            f"bgp-process-{suffix}",
            "\n".join([header, *(" " + command for command in commands)]),
            routing={"bgp": {"config": {"local-as": 64512, "process-tuning": tuning}}},
        )


def nxos_isis_process_vectors(platform, case):
    if platform != "nxos":
        return
    base = "feature isis\nrouter isis LAB\n net 49.0001.0000.0000.0002.00\n"
    for paths in (1, 64):
        yield case(
            f"isis-maximum-paths-{paths}",
            base + f" maximum-paths {paths}\n address-family ipv4 unicast",
            system={"config": {"nxos-feature": ["isis"]}},
            routing={
                "isis-process": [
                    {
                        "id": "LAB",
                        "profile": "nxos",
                        "net": ["49.0001.0000.0000.0002.00"],
                        "address-family": ["ipv4-unicast"],
                        "nxos-maximum-paths": paths,
                    }
                ]
            },
        )
    variants = (
        (
            "startup-wait-for-bgp",
            "set-overload-bit on-startup wait-for bgp 64512",
            {"overload-mode": "on-startup", "nxos-overload-wait-for-bgp-as": 64512},
        ),
        (
            "startup-suppress-all",
            "set-overload-bit on-startup wait-for bgp 64512 suppress",
            {
                "overload-mode": "on-startup",
                "nxos-overload-wait-for-bgp-as": 64512,
                "nxos-overload-suppress": "all",
            },
        ),
        (
            "startup-suppress-interlevel",
            "set-overload-bit on-startup wait-for bgp 64512 suppress interlevel",
            {
                "overload-mode": "on-startup",
                "nxos-overload-wait-for-bgp-as": 64512,
                "nxos-overload-suppress": "interlevel",
            },
        ),
        (
            "always-suppress-external",
            "set-overload-bit always suppress external",
            {"overload-mode": "always", "nxos-overload-suppress": "external"},
        ),
    )
    for name, command, fields in variants:
        yield case(
            "isis-overload-" + name,
            base + f" {command}\n address-family ipv4 unicast",
            system={"config": {"nxos-feature": ["isis"]}},
            routing={
                "isis-process": [
                    {
                        "id": "LAB",
                        "profile": "nxos",
                        "net": ["49.0001.0000.0000.0002.00"],
                        "address-family": ["ipv4-unicast"],
                        **fields,
                    }
                ]
            },
        )


def eos_isis_point_to_point_vectors(platform, case):
    if platform != "eos":
        return
    for name, extras, metric in (
        ("p2p", "", None),
        ("p2p-metric", " isis metric 25\n", 25),
    ):
        process_interface = {"name": "Ethernet5", "enabled": True, "network-type": "point-to-point"}
        commands = (
            "router isis CORE\n net 49.0001.0000.0000.0003.00\n"
            " address-family ipv4 unicast\n!\ninterface Ethernet5\n"
            " isis enable CORE\n isis network point-to-point\n" + extras + "!"
        )
        if metric is not None:
            process_interface["metric"] = metric
        yield case(
            "isis-interface-" + name,
            commands,
            interfaces={"interface": [{"name": "Ethernet5", "config": {"name": "Ethernet5"}}]},
            routing={
                "isis-process": [
                    {
                        "id": "CORE",
                        "profile": "eos",
                        "net": ["49.0001.0000.0000.0003.00"],
                        "address-family": ["ipv4-unicast"],
                        "interface": [process_interface],
                    }
                ]
            },
        )


def eos_vrrp_vectors(platform, case):
    if platform != "eos":
        return
    cases = (
        (
            "no-preempt-advertisement",
            "interface Ethernet1\n ip address 192.0.2.2/24\n"
            " no vrrp 42 preempt\n vrrp 42 priority-level 120\n"
            " vrrp 42 advertisement interval 5\n vrrp 42 ipv4 192.0.2.1",
            {
                "no-preempt": True,
                "priority": 120,
                "advertisement-seconds": 5,
                "ipv4-address": "192.0.2.1",
            },
        ),
        (
            "secondary-tracking",
            "interface Ethernet1\n ip address 192.0.2.2/24\n"
            " vrrp 42 tracked-object UPSTREAM decrement 20\n"
            " vrrp 42 tracked-object LINKDOWN shutdown\n"
            " vrrp 42 ipv4 192.0.2.1\n vrrp 42 ipv4 192.0.2.3 secondary",
            {
                "ipv4-address": "192.0.2.1",
                "ipv4-secondary-address": ["192.0.2.3"],
                "priority-track": [{"object": "UPSTREAM", "decrement": 20}],
                "shutdown-track": [{"object": "LINKDOWN"}],
            },
        ),
    )
    for name, native, fields in cases:
        yield case(
            "vrrp-" + name,
            native,
            interfaces={
                "interface": [
                    {
                        "name": "Ethernet1",
                        "config": {
                            "name": "Ethernet1",
                            "address": ["192.0.2.2/24"],
                            "gateway-group": [
                                {
                                    "protocol": "vrrp",
                                    "profile": "eos",
                                    "family": "shared",
                                    "group-id": 42,
                                    **fields,
                                }
                            ],
                        },
                    }
                ]
            },
        )


def directflow_vectors(case):
    """Expected EOS data independent of the production parser and renderer."""

    def example(label, native, **settings):
        return case(
            "directflow-" + label, native, **{"eos-directflow": {"profile": "eos", **settings}}
        )

    yield example("disabled", "directflow\n   shutdown", enabled=False)
    yield example("enabled", "directflow\n   no shutdown", enabled=True)
    yield example(
        "vlan-output",
        "directflow\n   shutdown\n   flow LAB-VLAN\n      persistent\n      priority 25\n"
        "      match input interface ethernet 3\n      match vlan 410 mask 4095\n"
        "      match cos 2\n      action output interface ethernet 4\n"
        "      action set vlan 420\n      action set cos 3",
        enabled=False,
        flow=[
            {
                "name": "LAB-VLAN",
                "persistent": True,
                "priority": 25,
                "match": {"input-interface": "Ethernet3", "vlan": 410, "vlan-mask": 4095, "cos": 2},
                "action": {"output-interface": "Ethernet4", "set-vlan": 420, "set-cos": 3},
            }
        ],
    )
    yield example(
        "transport",
        "directflow\n   no shutdown\n   flow LAB-TCP\n      priority 65535\n"
        "      timeout idle 90\n      timeout hard 300\n      match ip protocol tcp\n"
        "      match destination port 443\n      match tcp flag syn\n      action drop\n"
        "   flow LAB-UDP\n      priority 10\n      match ip protocol udp\n"
        "      match source port 123\n      action output interface port-channel 7",
        enabled=True,
        flow=[
            {
                "name": "LAB-TCP",
                "priority": 65535,
                "idle-timeout": 90,
                "hard-timeout": 300,
                "match": {"ip-protocol": "tcp", "destination-port": 443, "tcp-flag": "syn"},
                "action": {"drop": True},
            },
            {
                "name": "LAB-UDP",
                "priority": 10,
                "match": {"ip-protocol": "udp", "source-port": 123},
                "action": {"output-interface": "Port-Channel7"},
            },
        ],
    )
    yield example(
        "ip-mirror",
        "directflow\n   shutdown\n   flow LAB-ENDPOINT\n      match ethertype ip\n"
        "      match source ip 192.0.2.17\n      action egress mirror ethernet 7\n"
        "      action set destination mac 0200.0000.0041",
        enabled=False,
        flow=[
            {
                "name": "LAB-ENDPOINT",
                "match": {"ethertype": "ip", "source-ip": "192.0.2.17"},
                "action": {"egress-mirror": "Ethernet7", "set-destination-mac": "0200.0000.0041"},
            }
        ],
    )
    yield example(
        "next-hop",
        "directflow\n   flow LAB-VRF\n      match input interface port-channel 10\n"
        "      match ethertype ip\n      match destination ip 198.51.100.0/24\n"
        "      action output nexthop vrf PARTNER 192.0.2.1",
        flow=[
            {
                "name": "LAB-VRF",
                "match": {
                    "input-interface": "Port-Channel10",
                    "ethertype": "ip",
                    "destination-ip": "198.51.100.0/24",
                },
                "action": {"next-hop": "192.0.2.1", "next-hop-vrf": "PARTNER"},
            }
        ],
    )


def environment_vectors(platform, case):
    """Check each EOS reset spelling and both ends of the fixed-speed range."""
    if platform != "eos":
        return
    for condition in ("overheat", "insufficient-fans"):
        field = condition + "-action"
        prefix = f"environment {condition} action"
        for action, command in (
            ("shutdown", prefix + " shutdown"),
            ("ignore", prefix + " ignore"),
            ("no", "no " + prefix),
            ("default", "default " + prefix),
        ):
            yield case(
                f"cooling-{condition}-{action}",
                command,
                **{"eos-environment": {"profile": "eos", field: action}},
            )
    for name, command, setting in (
        ("auto", "environment fan-speed auto", {"mode": "auto"}),
        ("no", "no environment fan-speed", {"mode": "no"}),
        ("default", "default environment fan-speed", {"mode": "default"}),
        ("minimum", "environment fan-speed override 30", {"mode": "override", "percent": 30}),
        ("intermediate", "environment fan-speed override 73", {"mode": "override", "percent": 73}),
        ("maximum", "environment fan-speed override 100", {"mode": "override", "percent": 100}),
    ):
        yield case(
            "cooling-speed-" + name,
            command,
            **{"eos-environment": {"profile": "eos", "fan-speed": setting}},
        )


def dhcpv6_vectors(platform, case):
    """Independent expectations for client identity, lifetime pairs and relay scope."""
    if platform in {"ios", "iosxe"}:
        pool = {"profile": platform, "name": "SITE", "mode": "stateful", "dns-server": []}
        binding = {"prefix": "2001:db8:100::/56", "client-duid": "0003000102000000000a"}
        for tag, suffix, expected in (
            ("implicit", "", {}),
            ("zero", " iaid 0", {"iaid": 0}),
            ("max", " iaid FFFFFFFF", {"iaid": 4294967295}),
            ("hex-digits", " iaid 00000010", {"iaid": 16}),
            ("hex-mixed", " iaid 0012ab34", {"iaid": 0x12AB34}),
            ("high-bit", " iaid 80000000", {"iaid": 0x80000000}),
            (
                "finite",
                " iaid 7 lifetime 7200 1800",
                {"iaid": 7, "valid-lifetime": 7200, "preferred-lifetime": 1800},
            ),
            (
                "unlimited",
                " lifetime infinite infinite",
                {"valid-lifetime": "infinite", "preferred-lifetime": "infinite"},
            ),
            (
                "preferred",
                " lifetime infinite 900",
                {"valid-lifetime": "infinite", "preferred-lifetime": 900},
            ),
        ):
            yield case(
                "dhcpv6-static-" + tag,
                "ipv6 dhcp pool SITE\n prefix-delegation 2001:DB8:100::/56 0003000102000000000A"
                + suffix,
                dhcpv6={"server-pool": [{**pool, "static-delegation": [{**binding, **expected}]}]},
            )
        for name, length, suffix, expected in (
            ("0", 56, "", {}),
            (
                "DYNAMIC",
                60,
                " lifetime 7200 900",
                {"valid-lifetime": 7200, "preferred-lifetime": 900},
            ),
            (
                "SUBNETS",
                64,
                " lifetime infinite 3600",
                {"valid-lifetime": "infinite", "preferred-lifetime": 3600},
            ),
        ):
            yield case(
                f"dhcpv6-dynamic-{length}",
                f"ipv6 local pool {name} 2001:db8:200::/48 {length}\n"
                f"ipv6 dhcp pool SITE\n prefix-delegation pool {name}{suffix}",
                dhcpv6={
                    "local-pool": [
                        {"name": name, "prefix": "2001:db8:200::/48", "delegated-length": length}
                    ],
                    "server-pool": [
                        {**pool, "prefix-delegation": {"local-pool": name, **expected}}
                    ],
                },
            )
    if platform == "nxos":
        port = "Ethernet1/1"
        for name, default, override in (
            ("default", True, False),
            ("local", False, True),
            ("both", True, True),
        ):
            commands = ["feature dhcp"]
            config = {}
            if default:
                commands.append("ipv6 dhcp relay source-interface loopback 2")
                config["nxos-source-interface"] = "Loopback2"
            interfaces = []
            for number, enabled in ((2, default), (3, override)):
                if enabled:
                    source = f"Loopback{number}"
                    address = f"2001:db8:{number}::1/128"
                    commands.extend([f"interface {source}", f" ipv6 address {address}"])
                    interfaces.append(
                        {"name": source, "config": {"name": source, "address": [address]}}
                    )
            interfaces.append({"name": port, "config": {"name": port}})
            commands.append(f"interface {port}")
            relay = {"profile": platform, "interface": port, "servers": ["2001:db8::53"]}
            if override:
                commands.append(" ipv6 dhcp relay source-interface loopback 3")
                relay["source-interface"] = "Loopback3"
            commands.append(" ipv6 dhcp relay address 2001:db8::53")
            yield case(
                "dhcpv6-relay-source-" + name,
                "\n".join(commands),
                system={"config": {"nxos-feature": ["dhcp"]}},
                interfaces={"interface": interfaces},
                dhcpv6={**config, "relay": [relay]},
            )


def vectors(platform):
    port = PORTS[platform]
    xr = platform == "iosxr"
    managed = platform == "iosxe_sdwan"
    ios = platform in {"ios", "iosxe", "iosxe_sdwan"}

    def case(case_id, native, **expected):
        if isinstance(native, dict):
            native = json.dumps(native, sort_keys=True, indent=2)
        return {
            "id": case_id,
            "native": native + "\n",
            "expected": {"opennv-rosetta:device": expected},
        }

    def choose(cli, vyos, sonic):
        return {"vyos": vyos, "sonic": sonic}.get(platform, cli)

    def iface(case_id, body, y, db, **cfg):
        return case(
            case_id,
            choose(f"interface {port}\n {body}\n!", f"set interfaces ethernet eth0 {y}", db),
            interfaces={"interface": [{"name": port, "config": {"name": port, **cfg}}]},
        )

    if platform != "sonic":
        for version in (4, 6):
            family = f"ipv{version}"
            name = "LAB" + str(version)
            address = "192.0.2.80" if version == 4 else "2001:db8::80"
            for index, (protocol, selector, op, low, high) in enumerate(
                [
                    ("tcp", "permit", "eq", 443, None),
                    ("udp", "deny", "range", 5000, 5100),
                    ("tcp", "deny", "gt", 1023, None),
                    ("udp", "permit", "lt", 512, None),
                ]
            ):
                if platform == "vyos":
                    if op not in {"eq", "range"}:
                        continue
                    base = f"set firewall {family} name {name} rule 10 "
                    action = "accept" if selector == "permit" else "drop"
                    network = address + ("/32" if version == 4 else "/128")
                    service = str(low) if not high else f"{low}-{high}"
                    native = "\n".join(
                        [
                            base + c
                            for c in [
                                f"action {action}",
                                f"protocol {protocol}",
                                f"destination address {network}",
                                f"destination port {service}",
                            ]
                        ]
                    )
                    match = [
                        {"kind": "protocol", "value": protocol},
                        {"kind": "destination-prefix", "value": network},
                        {
                            "kind": "destination-port-range" if high else "destination-port",
                            "value": service,
                        },
                    ]
                    item = {
                        "family": family,
                        "name": name,
                        "native-platform": "vyos",
                        "style": "extended" if version == 4 else "ipv6",
                        "rule": [{"action": action, "sequence": 10, "match": match}],
                    }
                    expected = {"packet-filters": {"access-list": [item]}}
                else:
                    header = (
                        "ipv6 access-list"
                        if version == 6
                        else "ipv4 access-list"
                        if xr
                        else "ip access-list extended"
                        if ios
                        else "ip access-list"
                    )
                    service = f"{op} {low}" + (f" {high}" if high else "")
                    cmd = f"{selector} {protocol} any host {address} {service}"
                    numbered = (
                        ("sequence 10 " + cmd if managed else cmd + " sequence 10")
                        if version == 6 and ios
                        else "10 " + cmd
                    )
                    native = f"{header} {name}\n {numbered}"
                    port_match = {"operator": op, "first": low}
                    if high:
                        port_match["last"] = high
                    entry = {
                        "position": 1,
                        "sequence": 10,
                        "action": selector,
                        "protocol": protocol,
                        "source": {"any": True},
                        "destination": {"host": address},
                        "destination-port": port_match,
                    }
                    group = {
                        "platform": platform,
                        "type": "extended",
                        "family": family,
                        "name": name,
                        "access-entry": [entry],
                    }
                    expected = {"access-lists": {"cli-acl": [group]}}
                yield case(f"acl{version}-transport-{index}", native, **expected)
            if platform != "vyos":
                for direction in ("in", "out"):
                    native_dir = {"in": "ingress", "out": "egress"}[direction] if xr else direction
                    head = (
                        f"{family} access-group"
                        if xr
                        else "ip access-group"
                        if version == 4
                        else "ipv6 access-group"
                        if platform == "eos"
                        else "ipv6 traffic-filter"
                    )
                    yield iface(
                        f"aclbind-{family}-{direction}",
                        f"{head} {name} {native_dir}",
                        "",
                        {},
                        **{
                            "access-group": [
                                {
                                    "family": family,
                                    "direction": direction,
                                    "name": name,
                                    "platform": platform,
                                }
                            ]
                        },
                    )
    if platform == "vyos":
        base = "set interfaces macsec macsec5 "
        for bits in (128, 256):
            for window, priority, encrypt in (
                (0, 0, True),
                (64, 90, False),
                (4294967295, 255, True),
            ):
                cipher = f"gcm-aes-{bits}"
                commands = [
                    "source-interface eth5",
                    f"security cipher {cipher}",
                    f"security mka priority {priority}",
                    f"security replay-window {window}",
                ]
                fields = {
                    "source-interface": "eth5",
                    "cipher": cipher,
                    "mka-priority": priority,
                    "replay-window": window,
                }
                if encrypt:
                    commands.append("security encrypt")
                    fields["encrypt"] = True
                cfg = {"name": "macsec5", "vyos-macsec": fields}
                yield case(
                    f"macsec-logical-{bits}-{window}",
                    "\n".join(base + command for command in commands),
                    interfaces={"interface": [{"name": "macsec5", "config": cfg}]},
                )
        yield case(
            "macsec-static-disabled",
            base
            + "source-interface eth5\n"
            + base
            + "security static peer LAB-A mac 02:00:00:51:00:01\n"
            + base
            + "security static peer LAB-A disable",
            interfaces={
                "interface": [
                    {
                        "name": "macsec5",
                        "config": {
                            "name": "macsec5",
                            "vyos-macsec": {
                                "source-interface": "eth5",
                                "static-peer": [
                                    {"name": "LAB-A", "mac": "02:00:00:51:00:01", "disabled": True}
                                ],
                            },
                        },
                    }
                ]
            },
        )
    if platform == "eos":
        for action in ("protect", "protect log"):
            for limit in (2, 3):
                settings = {
                    "profile": "eos",
                    "enabled": True,
                    "violation": "protect",
                    "maximum": limit,
                    "maximum-form": "mac-address",
                    "command-order": ["violation", "maximum"],
                }
                if action == "protect log":
                    settings["violation-log"] = True
                yield iface(
                    f"portsecurity-{action.replace(' ', '-')}-{limit}",
                    f"switchport port-security violation {action}\n switchport port-security mac-address maximum {limit}",
                    "",
                    {},
                    **{"port-security": settings},
                )
    if platform in {"iosxe", "iosxr", "nxos", "sonic", "eos"}:
        binding = {"policy": "LAB-MACSEC"}
        if platform in {"iosxe", "iosxr", "nxos"}:
            binding["key-chain"] = "LAB-MKA"
        samples = {
            "iosxe": "mka policy LAB-MACSEC\n mka pre-shared-key key-chain LAB-MKA\n macsec network-link",
            "nxos": "macsec keychain LAB-MKA policy LAB-MACSEC",
            "iosxr": "macsec psk-keychain LAB-MKA policy LAB-MACSEC",
            "eos": "mac security profile LAB-MACSEC",
        }
        if platform == "iosxe":
            binding["network-link"] = True
        yield iface(
            "macsec-binding",
            samples.get(platform, ""),
            "",
            {"PORT": {port: {"macsec": "LAB-MACSEC"}}},
            macsec=binding,
        )
        if xr:
            yield iface(
                "macsec-fallback",
                "macsec psk-keychain LAB-MKA fallback-key-chain LAB-NEXT policy LAB-MACSEC",
                "",
                {},
                macsec={**binding, "fallback-key-chain": "LAB-NEXT"},
            )
    if platform in {"iosxe", "nxos", "iosxr", "eos"}:
        headers = {
            "iosxe": "mka policy LAB-ONE",
            "nxos": "macsec policy LAB-ONE",
            "iosxr": "macsec-policy LAB-ONE",
            "eos": "mac security\n profile LAB-ONE",
        }
        priority = {"iosxe": "key-server priority", "eos": "mka key-server priority"}.get(
            platform, "key-server-priority"
        )

        def policy(label, commands, **settings):
            indent = "  " if platform == "eos" else " "
            native = headers[platform] + "".join("\n" + indent + c for c in commands)
            cfg = {"name": "LAB-ONE", **settings}
            return case(
                "macsec-policy-" + label,
                native,
                macsec={"policy": [{"name": "LAB-ONE", "config": cfg}]},
            )

        for value in [0, 16, 255]:
            yield policy(
                f"priority-{value}", [f"{priority} {value}"], **{"key-server-priority": value}
            )
        for bits in ("128", "256"):
            for extended in (False, True):
                if platform == "eos" and not extended:
                    continue
                suite = ("GCM-AES-XPN-" if extended else "GCM-AES-") + bits
                cli = "cipher-suite " + suite
                if platform == "eos":
                    cli = f"cipher aes{bits}-gcm-xpn"
                elif platform == "iosxe":
                    cli = "macsec-cipher-suite " + suite.lower()
                yield policy(suite.lower(), [cli], **{"cipher-suite": suite})
        if platform == "eos":
            for size in (0, 1, 100, 4294967295):
                yield policy(
                    f"window-{size}",
                    [f"replay protection window {size}"],
                    **{"replay-window": size},
                )
            yield policy(
                "disabled-replay", ["replay protection disabled"], **{"eos-replay-disabled": True}
            )
            for seconds in (30, 600, 100000):
                yield policy(
                    f"rekey-{seconds}",
                    [f"mka session rekey-period {seconds}"],
                    **{"eos-mka-rekey-period": seconds},
                )
            for bits, priority_value, seconds, size in [(128, 32, 600, 100), (256, 7, 60, 200)]:
                yield policy(
                    f"mka-xpn-{bits}",
                    [
                        f"cipher aes{bits}-gcm-xpn",
                        f"mka key-server priority {priority_value}",
                        f"mka session rekey-period {seconds}",
                        f"replay protection window {size}",
                    ],
                    **{
                        "cipher-suite": f"GCM-AES-XPN-{bits}",
                        "key-server-priority": priority_value,
                        "eos-mka-rekey-period": seconds,
                        "replay-window": size,
                    },
                )
        if platform in {"nxos", "iosxr"}:
            for mode in ["should-secure", "must-secure"]:
                yield policy(mode, ["security-policy " + mode], **{"security-policy": mode})
            for size in (0, 64, 1024 if xr else 596000000):
                yield policy(f"window-{size}", [f"window-size {size}"], **{"replay-window": size})
        if platform == "nxos":
            yield policy("sci", ["include-sci"], **{"include-sci": True})
            yield policy(
                "enforce-order",
                ["cipher-suite enforce-peer GCM-AES-XPN-256 GCM-AES-XPN-128"],
                **{"allowed-peer-cipher": ["GCM-AES-XPN-256", "GCM-AES-XPN-128"]},
            )
        if platform == "iosxe":
            yield iface(
                "macsec-access-control",
                "mka policy LAB-ONE\n macsec access-control should-secure",
                "",
                {},
                macsec={"policy": "LAB-ONE", "access-control": "should-secure"},
            )
            yield iface(
                "macsec-must-secure",
                "mka policy LAB-ONE\n macsec access-control must-secure",
                "",
                {},
                macsec={"policy": "LAB-ONE", "access-control": "must-secure"},
            )
            yield iface(
                "macsec-fallback",
                "mka policy LAB-ONE\n mka pre-shared-key key-chain LAB-MKA fallback key-chain LAB-NEXT\n macsec network-link",
                "",
                {},
                macsec={
                    "policy": "LAB-ONE",
                    "key-chain": "LAB-MKA",
                    "fallback-key-chain": "LAB-NEXT",
                    "network-link": True,
                },
            )
    if platform == "sonic":
        for speed in [1000, 25000, 100000, 400000, 800000, 1600000]:
            yield iface(
                f"speed-{speed}",
                "",
                "",
                {"PORT": {port: {"speed": str(speed)}}},
                **{"speed-mbps": speed},
            )
        for fec in ("rs", "fc", "auto", "none"):
            yield iface(f"fec-{fec}", "", "", {"PORT": {port: {"fec": fec}}}, fec=fec)
        yield iface(
            "lanes-dual",
            "",
            "",
            {"PORT": {port: {"index": "0", "alias": "Eth1/1", "lanes": "0,1", "speed": "50000"}}},
            **{"port-index": 0, "alias": "Eth1/1", "lanes": "0,1", "speed-mbps": 50000},
        )
        for vni in [0, 1, 4096, 16777215]:
            name = "Vrf_A"
            yield case(
                "vrf-vni-" + str(vni),
                {"VRF": {name: {"vni": str(vni)}}},
                **{
                    "network-instances": {
                        "network-instance": [{"name": name, "config": {"name": name, "vni": vni}}]
                    }
                },
            )
        for tag in ["tagged", "untagged", "priority_tagged"]:
            yield case(
                "membership-" + tag,
                {"VLAN_MEMBER": {"Vlan20|Ethernet0": {"tagging_mode": tag}}},
                vlans={"member": [{"vlan-id": 20, "interface": "Ethernet0", "tagging-mode": tag}]},
            )
        for state in (True, False):
            yield case(
                f"vlan-state-{state}",
                {
                    "VLAN": {
                        "Vlan4094": {"vlanid": "4094", "admin_status": "up" if state else "down"}
                    }
                },
                vlans={"vlan": [{"vlan-id": 4094, "config": {"vlan-id": 4094, "enabled": state}}]},
            )
        for i, (table, name) in enumerate(
            [
                ("VLAN_INTERFACE", "Vlan23"),
                ("PORTCHANNEL_INTERFACE", "PortChannel0001"),
                ("VLAN_SUB_INTERFACE", "Ethernet8.4094"),
                ("VLAN_SUB_INTERFACE", "PortChannel1.123"),
            ]
        ):
            for addr in ["192.0.2.1/31", "2001:db8::1/127"]:
                yield case(
                    f"logical-{i}-v{6 if ':' in addr else 4}",
                    {table: {name: {}, name + "|" + addr: {}}},
                    interfaces={
                        "interface": [{"name": name, "config": {"name": name, "address": [addr]}}]
                    },
                )
        yield iface(
            "bundle-member",
            "",
            "",
            {"PORTCHANNEL_MEMBER": {"PortChannel123|Ethernet0": {}}},
            **{"aggregate-id": "PortChannel123"},
        )
        for minimum in (1, 2, 1024):
            name = "PortChannel10"
            yield case(
                f"bundle-minimum-{minimum}",
                {"PORTCHANNEL": {name: {"min_links": str(minimum)}}},
                interfaces={
                    "interface": [{"name": name, "config": {"name": name, "min-links": minimum}}]
                },
            )
        yield case(
            "static-ifname",
            {"STATIC_ROUTE": {"203.0.113.0/24": {"nexthop": "192.0.2.1", "ifname": "Ethernet0"}}},
            routing={
                "static-route": [
                    {
                        "prefix": "203.0.113.0/24",
                        "next-hop": "192.0.2.1",
                        "outgoing-interface": "Ethernet0",
                    }
                ]
            },
        )
    if managed:
        yield from app_route_vectors(case)

        def transport(label, body, tunnel, port="GigabitEthernet1"):
            native = f"sdwan\n interface {port}\n  tunnel-interface\n   " + "\n   ".join(body)
            return case(
                "transport-" + label,
                native,
                **{"sd-wan": {"transport": [{"name": port, "tunnel": tunnel}]}},
            )

        for name, bounds in {
            "hello-interval": (100, 600000),
            "hello-tolerance": (12, 6000),
            "max-control-connections": (0, 100),
            "vmanage-connection-preference": (0, 8),
            "nat-refresh-interval": (1, 60),
            "carrier": ("carrier1", "carrier8", "default"),
        }.items():
            for value in bounds:
                vector = transport(f"{name}-{value}", [f"{name} {value}"], {name: value})
                vector["id"] = vector["id"].replace(
                    "transport-",
                    "connection-" if name == "vmanage-connection-preference" else "underlay-",
                    1,
                )
                yield vector
        for key in ("low-bandwidth-link", "last-resort-circuit", "port-hop"):
            for enabled in (True, False):
                command = key if enabled else "no " + key
                vector = transport(f"{key}-{enabled}", [command], {key: enabled})
                vector["id"] = vector["id"].replace("transport-", "underlay-", 1)
                yield vector
        for name, bounds in {
            "port-offset": (0, 19),
            "overlay-id": (0, 4294967295),
            "control-session-pps": (1, 65535),
            "max-omp-sessions": (0, 100),
        }.items():
            for value in bounds:
                label = "identity" if name == "overlay-id" else "connection"
                yield case(
                    f"{label}-{name}-{value}",
                    f"system\n {name} {value}",
                    **{"sd-wan": {"config": {name: value}}},
                )
        for name, maximum in (("ecmp-limit", 16), ("send-path-limit", 32)):
            for value in (1, maximum):
                yield case(
                    f"omp-{name}-{value}",
                    f"sdwan\n omp\n  {name} {value}",
                    **{"sd-wan": {"omp": {name: value}}},
                )
        for color, interval, discover in (("mpls", 100, True), ("biz-internet", 310000, False)):
            text = "pmtu-discovery" if discover else "no pmtu-discovery"
            body = {"color": color, "hello-interval": interval, "pmtu-discovery": discover}
            yield case(
                f"colorbfd-{color}",
                f"bfd color {color}\n hello-interval {interval}\n {text}",
                **{"sd-wan": {"bfd-color": [body]}},
            )
        for name, transport_name, probe_port, interval, multiplier, threshold in (
            ("LAB-ECHO", None, None, 20, 1, 100),
            ("LAB-DNS", "udp", 53, 60, 3, 300),
            ("LAB-HTTPS", "tcp", 443, 600, 10, 1000),
        ):
            row = {
                "name": name,
                "tracker-type": "static-route",
                "endpoint-ip": "192.0.2.53",
                "threshold": threshold,
                "interval": interval,
                "multiplier": multiplier,
                "tracked": True,
            }
            target = "192.0.2.53"
            if transport_name:
                row.update(protocol=transport_name, port=probe_port)
                target += f" {transport_name} {probe_port}"
            body = f"endpoint-tracker {name}\n tracker-type static-route\n endpoint-ip {target}\n threshold {threshold}\n interval {interval}\n multiplier {multiplier}\ntrack {name} endpoint-tracker"
            yield case("tracker-" + name, body, **{"sd-wan": {"endpoint-tracker": [row]}})
        for host in ["192.0.2.1", "validator.lab.example"]:
            yield case(
                "system-validator-" + host.replace(".", "-"),
                "system\n vbond " + host,
                **{"sd-wan": {"config": {"validator": host}}},
            )
        for color in [
            "biz-internet",
            "public-internet",
            "mpls",
            "metro-ethernet",
            "red",
            "private1",
        ]:
            for restricted in [True, False]:
                tunnel = {"color": color, "encapsulation": "ipsec"}
                if restricted:
                    tunnel["restricted"] = True
                yield transport(
                    color + "-" + str(restricted),
                    ["encapsulation ipsec", "color " + color + (" restrict" if restricted else "")],
                    tunnel,
                )
        for svc in ["dhcp", "dns", "icmp", "sshd", "ntp", "netconf", "stun", "bgp"]:
            for enabled in [True, False]:
                yield transport(
                    "service-" + svc + "-" + str(enabled),
                    [("" if enabled else "no ") + "allow-service " + svc],
                    {"service": [{"name": svc, "enabled": enabled}]},
                )
        yield transport(
            "loopback-bind",
            ["encapsulation ipsec", "color red", "bind GigabitEthernet1"],
            {"encapsulation": "ipsec", "color": "red", "bind": "GigabitEthernet1"},
            "Loopback1",
        )
        yield case(
            "tloc-extension",
            "sdwan\n interface GigabitEthernet2\n  tloc-extension GigabitEthernet1",
            **{
                "sd-wan": {
                    "transport": [
                        {"name": "GigabitEthernet2", "tloc-extension": "GigabitEthernet1"}
                    ]
                }
            },
        )
        for family in ["ipv4", "ipv6"]:
            for protocol in ["connected", "static", "bgp"]:
                for value in [True, False]:
                    native = (
                        f"sdwan\n omp\n  address-family {family}\n   "
                        + ("" if value else "no ")
                        + "advertise "
                        + protocol
                    )
                    af = {"family": family, "advertise-" + protocol: value}
                    yield case(
                        f"omp-{family}-{protocol}-{value}",
                        native,
                        **{"sd-wan": {"omp": {"omp-family": [af]}}},
                    )
        for state in [True, False]:
            commands = (
                "no shutdown\n  graceful-restart" if state else "shutdown\n  no graceful-restart"
            )
            yield case(
                f"omp-state-{state}",
                "sdwan\n omp\n  " + commands,
                **{"sd-wan": {"omp": {"enabled": state, "graceful-restart": state}}},
            )
    if ios:
        for i, pattern in enumerate(("0071", "71..", "72T")):
            tag = 751 + i
            target = f"192.0.2.{71 + i}"
            session = " session protocol sipv2"
            if not managed:
                session += "\n session"
            yield case(
                f"voice-peer-{tag}",
                f"dial-peer voice {tag} voip\n destination-pattern {pattern}\n{session} target ipv4:{target}",
                voice={
                    "profile": platform,
                    "dial-peer": [
                        {
                            "tag": tag,
                            "config": {
                                "destination-pattern": pattern,
                                "session-protocol": "sipv2",
                                "target-ipv4": target,
                            },
                        }
                    ],
                },
            )
    if platform == "sonic":
        for i, prefix in enumerate(("0.0.0.0/0", "2001:db8:10::/48", "203.0.113.0/24", "::/0")):
            hops = (
                ("2001:db8:1::2", "2001:db8:2::2") if ":" in prefix else ("192.0.2.5", "192.0.2.9")
            )
            costs = (10, 20) if i > 1 else (100, 100)
            yield case(
                f"static-paired-{i}",
                {
                    "STATIC_ROUTE": {
                        prefix: {
                            "nexthop": ",".join(hops),
                            "ifname": "Ethernet4,Ethernet8",
                            "distance": f"{costs[0]},{costs[1]}",
                            "bfd": "true",
                            "advertise": "false",
                        }
                    }
                },
                routing={
                    "static-route": [
                        {
                            "prefix": prefix,
                            "next-hop": hop,
                            "outgoing-interface": f"Ethernet{4 * (idx + 1)}",
                            "sonic-options": {
                                "distance": costs[idx],
                                "bfd": True,
                                "advertise": False,
                            },
                        }
                        for idx, hop in enumerate(hops)
                    ]
                },
            )
    if platform != "sonic":
        legacy = platform in {"ios", "iosxe", "eos"}
        proc = (
            "default" if platform == "vyos" else "LAB6" if platform in ("nxos", "iosxr") else "31"
        )
        syntax = "set" if platform == "vyos" else "ipv6-router" if legacy else "router-ospfv3"
        header = ("ipv6 router ospf " if legacy else "router ospfv3 ") + proc
        proto = {"id": proc, "profile": platform, "syntax": syntax}
        for i, address in enumerate(("192.0.2.31", "203.0.113.74")):
            native = (
                f"set protocols ospfv3 parameters router-id {address}"
                if platform == "vyos"
                else f"{header}\n router-id {address}"
            )
            yield case(
                f"ospfv3-router-{i}",
                native,
                routing={"ospfv3-process": [{**proto, "router-id": address}]},
            )
        for i, (zone, wire) in enumerate(((0, "0"), (9, "0.0.0.9"), (256, "0.0.1.0"))):
            label = f"ospfv3-area-{i}"
            if xr:
                row = {
                    **proto,
                    "area": [{"id": zone, "area-interface": [{"name": port, "cost": 125}]}],
                }
                yield case(
                    label,
                    f"{header}\n area {wire}\n  interface {port}\n   cost 125",
                    routing={"ospfv3-process": [row]},
                )
            elif platform == "vyos":
                row = {**proto, "ospfv3-link": [{"name": port, "area": zone, "cost": 125}]}
                base = f"set protocols ospfv3 interface {port}"
                yield case(
                    label, f"{base} area {wire}\n{base} cost 125", routing={"ospfv3-process": [row]}
                )
            else:
                cfg = {"profile": platform, "area": zone, "process": proc}
                if managed:
                    cfg["explicit-ipv6"] = True
                    clause = f"ospfv3 {proc} ipv6 area {wire}"
                elif platform == "nxos":
                    clause = f"ipv6 router ospfv3 {proc} area {wire}"
                else:
                    clause = f"ipv6 ospf {proc} area {wire}"
                yield iface(label, clause, "", {}, ospfv3=cfg)

    if platform != "sonic":
        process = (
            "default" if platform == "vyos" else "LAB" if platform in {"nxos", "iosxr"} else "25"
        )

        def ospf(label, native, **values):
            return case(
                "ospf-" + label, native, routing={"ospfv2-process": [{"id": process, **values}]}
            )

        head = f"router ospf {process}"
        for i, address in enumerate(("192.0.2.1", "198.51.100.9")):
            native = (
                f"set protocols ospf parameters router-id {address}"
                if platform == "vyos"
                else f"{head}\n router-id {address}"
            )
            yield ospf(f"id-{i}", native, **{"router-id": address})
        if ios or platform == "vyos":
            for i, (network, mask, zone, length) in enumerate(
                [
                    ("0.0.0.0", "255.255.255.255", 0, 0),
                    ("192.0.2.0", "0.0.0.255", 1, 24),
                    ("198.51.100.1", "0.0.0.0", 42, 32),
                ]
            ):
                native = (
                    f"set protocols ospf area {zone} network {network}/{length}"
                    if platform == "vyos"
                    else f"{head}\n network {network} {mask} area {zone}"
                )
                yield ospf(
                    f"area-{i}",
                    native,
                    **{"network-match": [{"prefix": f"{network}/{length}", "area": zone}]},
                )
        if ios or platform in {"eos", "vyos"}:
            native = (
                "set protocols ospf passive-interface default\nset protocols ospf interface eth0 passive disable"
                if platform == "vyos"
                else f"{head}\n passive-interface default\n no passive-interface {port}"
            )
            yield ospf(
                "passive-exception",
                native,
                **{
                    "passive-default": True,
                    "passive-interface": [{"name": port, "passive": False}],
                },
            )
        if platform in {"eos", "nxos", "ios", "iosxe"}:
            section = {"area": 1}
            cmd = "ip ospf area 0.0.0.1"
            if platform != "eos":
                section["process"] = process
                cmd = (
                    f"ip router ospf {process} area 0.0.0.1"
                    if platform == "nxos"
                    else f"ip ospf {process} area 1"
                )
            yield iface("ospf-participation", cmd, "", {}, ospfv2=section)
        if xr:
            for value in (1, 100, 65535):
                link = {"name": port, "point-to-point": True, "cost": value}
                yield ospf(
                    f"cost-{value}",
                    f"{head}\n area 0\n  interface {port}\n   network point-to-point\n   cost {value}",
                    area=[{"id": 0, "area-interface": [link]}],
                )
    if managed:
        for kind in (
            "prefix-list",
            "ipv6-prefix-list",
            "data-prefix-list",
            "data-ipv6-prefix-list",
        ):
            v6 = "ipv6" in kind
            cidr = "2001:db8::/48" if v6 else "192.0.2.0/24"
            field = "ipv6-prefix" if v6 else "ip-prefix"
            item = {"kind": kind, "name": "SITE", "prefix-entry": [{"position": 1, "prefix": cidr}]}
            yield case(
                "managedprefix-" + kind,
                f"policy\n lists\n  {kind} SITE\n   {field} {cidr}",
                **{"sd-wan": {"prefix-object": [item]}},
            )
    if xr:
        for suffix, policy, window in (
            ("session", "address-and-port", None),
            ("zero", "address-only", 0),
            ("maximum", "address-and-port", 1073725440),
        ):
            check = {} if window is None else {"difference-window": window}
            entry = {
                "inside-vrf": "CUSTOMER",
                "filter-policy": policy,
                "tcp-sequence-check": check,
            }
            native = (
                "service cgn BORDER\n service-type nat44 EDGE\n  inside-vrf CUSTOMER\n"
                "   filter-policy"
                + (" ignore-port" if policy == "address-only" else "")
                + "\n   firewall protocol tcp\n    sequence-check"
                + (f" {window}" if window is not None else "")
            )
            service = {"name": "BORDER", "service-type-name": "EDGE", "vrf-map": [entry]}
            yield case(
                "cgnfw-" + suffix, native, nat44={"profile": "iosxr", "cgn-service": [service]}
            )
        for ref in (False, True):
            for value in (None, 100, 300):
                item = {"name": "LAB"}
                native = ["route-policy LAB"]
                if ref:
                    item["prefix-set-ref"] = "CUST"
                    native.append(" if destination in CUST then")
                indent = "  " if ref else " "
                if value:
                    item["local-preference"] = value
                    native.append(indent + f"set local-preference {value}")
                native.append(indent + "pass")
                if ref:
                    native.extend([" else", "  drop", " endif"])
                native.append("end-policy")
                yield case(
                    f"rpl-{int(ref)}-{value or 0}",
                    "\n".join(native),
                    **{"routing-policy": {"route-policy": [item]}},
                )
    else:
        actions = [
            ("deny", None, None, None),
            ("permit", None, 150, None),
            ("permit", None, 200, None),
        ]
        if platform != "sonic":
            actions.extend(
                [
                    ("permit", "ip", 150, None),
                    ("deny", "ipv6", None, None),
                    ("permit", "ipv6", None, "64512:20"),
                    ("permit", None, 100, "64512:10"),
                ]
            )
        for number, (disposition, af, pref, comm) in enumerate(actions, 1):
            seq = number * 10
            row = {"sequence": seq, "action": disposition}
            vy = f"set policy route-map LAB rule {seq} "
            lines = [
                vy + "action " + disposition
                if platform == "vyos"
                else f"route-map LAB {disposition} {seq}"
            ]
            body = vy if platform == "vyos" else " "
            db = {"route_operation": disposition}
            if af:
                lines.append(body + f"match {af} address prefix-list IN")
                row["match-ipv6-prefix-list" if af == "ipv6" else "match-ipv4-prefix-list"] = "IN"
            if pref:
                lines.append(body + f"set local-preference {pref}")
                row["local-preference"] = pref
                db["set_local_pref"] = str(pref)
            if comm:
                lines.append(
                    body
                    + (
                        f"set community add {comm}"
                        if platform == "vyos"
                        else f"set community {comm} additive"
                    )
                )
                row["add-community"] = comm
            native = {"ROUTE_MAP": {f"LAB|{seq}": db}} if platform == "sonic" else "\n".join(lines)
            yield case(
                "routemap-" + str(seq),
                native,
                **{"routing-policy": {"route-map": [{"name": "LAB", "statement": [row]}]}},
            )
    if platform in {"ios", "iosxe", "nxos", "eos", "vyos"}:
        high = 16777215 if platform == "eos" else 65535
        low = 65536 if platform == "eos" else 10

        def flow_case(tag, rows):
            lines = []
            for row in rows:
                seq = row["sequence"]
                if platform == "vyos":
                    head = f"set policy route-map FLOW rule {seq} "
                    lines.append(head + "action " + row["action"])
                    if "on-match" in row:
                        flow = row["on-match"]
                        suffix = "next" if "next" in flow else f"goto {flow['goto']}"
                        lines.append(head + "on-match " + suffix)
                else:
                    lines.append(f"route-map FLOW {row['action']} {seq}")
                    if "on-match" in row:
                        flow = row["on-match"]
                        lines.append(" continue" + (f" {flow['goto']}" if "goto" in flow else ""))
                        lines.append("!")
            return case(
                "routemap-" + tag,
                "\n".join(lines),
                **{"routing-policy": {"route-map": [{"name": "FLOW", "statement": rows}]}},
            )

        if platform != "nxos":
            yield flow_case(
                "continue-next-" + platform,
                [
                    {
                        "sequence": low,
                        "action": "permit",
                        "on-match": {"profile": platform, "next": True},
                    },
                    {"sequence": low + 10, "action": "permit"},
                ],
            )
        source = low
        yield flow_case(
            "continue-goto-bounds-" + platform,
            [
                {
                    "sequence": source,
                    "action": "permit",
                    "on-match": {"profile": platform, "goto": high},
                },
                {"sequence": high, "action": "permit"},
            ],
        )

    for index, (cidr, action, match) in enumerate(
        [
            ("0.0.0.0/0", "deny", {}),
            ("192.0.2.0/24", "permit", {"ge": 26, "le": 30}),
            ("198.51.100.1/32", "permit", {}),
            ("203.0.113.0/24", "deny", {"ge": 25}),
            ("::/0", "permit", {"le": 64}),
            ("2001:db8:1::/48", "deny", {"ge": 56, "le": 128}),
            ("2001:db8:2::1/128", "permit", {}),
        ]
    ):
        v6 = ":" in cidr
        version = "6" if v6 else "4"
        name = "LAB-OUT"
        entry = {"prefix": cidr, **match}
        details = cidr + "".join(f" {key} {value}" for key, value in match.items())
        if xr:
            native = f"prefix-set {name}\n {details}\nend-set"
            policy = {"prefix-set": [{"name": name, "prefix-entry": [{"position": 1, **entry}]}]}
        else:
            seq = (index + 1) * 10
            rule = {"sequence": seq, "action": action, **entry}
            policy = {"prefix-list": [{"family": "ipv" + version, "name": name, "rule": [rule]}]}
            if platform == "vyos":
                command = f"set policy {'prefix-list6' if v6 else 'prefix-list'} {name} rule {seq} "
                native = "\n".join(
                    command + key + " " + str(value)
                    for key, value in {"action": action, **entry}.items()
                )
            elif platform == "sonic":
                fields = {
                    "family": "IPv" + version,
                    "seq": str(seq),
                    "action": action,
                    **{k: str(v) for k, v in match.items()},
                }
                native = {"PREFIX_LIST": {name + "|" + cidr: fields}}
            elif platform == "eos" and v6:
                native = f"ipv6 prefix-list {name}\n   seq {seq} {action} {details}"
            else:
                native = f"{'ipv6' if v6 else 'ip'} prefix-list {name} seq {seq} {action} {details}"
        yield case(f"prefix-{index}", native, **{"routing-policy": policy})
    if platform in ("ios", "iosxe", "eos"):
        for version, command, key in (
            ("4", "ip routing", "ipv4-routing"),
            ("6", "ipv6 unicast-routing", "ipv6-unicast-routing"),
        ):
            for enabled in (True, False):
                yield case(
                    f"routing{version}-{int(enabled)}",
                    ("" if enabled else "no ") + command,
                    system={"config": {key: enabled}},
                )
    if platform != "sonic":
        for vlan, unit in ((1, 1), (120, 221), (4094, 4094)):
            tag = {"outer-id": vlan}
            name = port + "." + str(vlan if platform == "vyos" else unit)
            desc = "tenant-A"
            if platform == "vyos":
                cmd = f"set interfaces ethernet {port} vif {vlan} description {desc}"
            else:
                keyword = "encapsulation dot1q vlan" if platform == "eos" else "encapsulation dot1Q"
                cmd = f"interface {name}\n {keyword} {vlan}\n description {desc}"
            yield case(
                f"dot1q-{vlan}",
                cmd,
                interfaces={
                    "interface": [
                        {"name": name, "config": {"name": name, "dot1q": tag, "description": desc}}
                    ]
                },
            )
        if platform in ("ios", "iosxe"):
            name = port + ".23"
            yield case(
                "dot1q-native",
                f"interface {name}\n encapsulation dot1q 120 native",
                interfaces={
                    "interface": [
                        {
                            "name": name,
                            "config": {"name": name, "dot1q": {"outer-id": 120, "native": True}},
                        }
                    ]
                },
            )
        if platform == "iosxe":
            yield case(
                "qinq-specific",
                f"interface {name}\n encapsulation dot1q 120 second-dot1q 47",
                interfaces={
                    "interface": [
                        {
                            "name": name,
                            "config": {"name": name, "dot1q": {"outer-id": 120, "inner-id": 47}},
                        }
                    ]
                },
            )
    if platform in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
        for version, n in ((1, 0), (1, 255), (2, 300), (2, 4095)):
            name = "Vlan20" if platform == "nxos" else port
            if platform == "nxos":
                native = f"interface {name}\n hsrp version {version}\n hsrp {n}\n  priority 110\n  preempt\n  ip 192.0.2.1"
            else:
                native = f"interface {name}\n standby version {version}\n standby {n} priority 110\n standby {n} preempt\n standby {n} ip 192.0.2.1"
            group = {
                "protocol": "hsrp",
                "profile": platform,
                "family": "ipv4",
                "group-id": n,
                "priority": 110,
                "preempt": True,
                "ipv4-address": "192.0.2.1",
            }
            yield case(
                f"hsrp-v{version}-{n}",
                native,
                interfaces={
                    "interface": [
                        {
                            "name": name,
                            "config": {
                                "name": name,
                                "hsrp-version": version,
                                "gateway-group": [group],
                            },
                        }
                    ]
                },
            )
    if platform in {"ios", "iosxe"}:
        for balance in ("weighted", "host-dependent", "round-robin"):
            group = {
                "protocol": "glbp",
                "profile": platform,
                "family": "ipv4",
                "group-id": 15,
                "load-balancing": balance,
                "ipv4-address": "192.0.2.1",
            }
            yield case(
                "glbp-" + balance,
                f"interface {port}\n glbp 15 load-balancing {balance}\n glbp 15 ip 192.0.2.1",
                interfaces={
                    "interface": [
                        {"name": port, "config": {"name": port, "gateway-group": [group]}}
                    ]
                },
            )
    if platform not in ("sonic", "iosxr"):
        for vrid in (1, 255):
            name = "Vlan100" if platform in {"nxos", "eos"} else port
            if platform == "vyos":
                native = f"set high-availability vrrp group EDGE interface eth0\nset high-availability vrrp group EDGE vrid {vrid}\nset high-availability vrrp group EDGE address 192.0.2.1/24"
                yield case(
                    f"vrrp-{vrid}",
                    native,
                    system={
                        "config": {
                            "vrrp-group": [
                                {
                                    "name": "EDGE",
                                    "interface": "eth0",
                                    "vrid": vrid,
                                    "address": ["192.0.2.1/24"],
                                }
                            ]
                        }
                    },
                )
                continue
            group = {
                "protocol": "vrrp",
                "profile": platform,
                "family": "shared" if platform == "eos" else "ipv4",
                "group-id": vrid,
                "ipv4-address": "192.0.2.1",
            }
            if platform in ("ios", "iosxe"):
                command = f"vrrp {vrid} ip 192.0.2.1"
            elif platform == "eos":
                command = f"vrrp {vrid} ipv4 192.0.2.1"
            else:
                group["address-family-mode"] = True
                command = (
                    "vrrpv3" if platform == "nxos" else "vrrp"
                ) + f" {vrid} address-family ipv4\n  address 192.0.2.1 primary"
            yield case(
                f"vrrp-{vrid}",
                f"interface {name}\n {command}",
                interfaces={
                    "interface": [
                        {"name": name, "config": {"name": name, "gateway-group": [group]}}
                    ]
                },
            )
    for name in ("edge-01", "SITE2", "a9"):
        yield case(
            "hostname-" + name,
            choose(
                "system\n host-name " + name if managed else "hostname " + name,
                "set system host-name '" + name + "'",
                {"DEVICE_METADATA": {"localhost": {"hostname": name}}},
            ),
            system={"config": {"hostname": name}},
        )
    for ordinal, servers in enumerate([["192.0.2.53"], ["192.0.2.53", "192.0.2.54"]]):
        head = "domain name-server" if xr else "ip name-server"
        cli = "\n".join(head + " " + s for s in servers)
        vy = "\n".join("set system name-server " + s for s in servers)
        yield case(
            f"resolver-{ordinal}",
            choose(cli, vy, {"DNS_NAMESERVER": {s: {} for s in servers}}),
            system={"config": {"name-server": servers}},
        )
    for key, value in (("contact", "lab-operations@example.invalid"), ("location", "Lab Hall 7")):
        native = choose(
            f"snmp-server {key} {value}",
            f"set service snmp {key} '{value}'",
            {"SNMP": {key.upper(): {key.title(): value}}},
        )
        yield case("snmp-" + key, native, system={"config": {"snmp-" + key: value}})
    if platform in ("ios", "iosxe", "iosxr", "iosxe_sdwan", "eos", "nxos"):
        for kind in ("login", "motd"):
            value = "For lab use only."
            if platform == "eos":
                native = f"banner {kind}\n{value}\nEOF"
            elif managed:
                native = f"banner {kind} {value}"
            else:
                native = f"banner {kind} #{value}#"
            yield case("banner-" + kind, native, system={"config": {kind + "-banner": value}})
        if platform != "nxos":
            yield case(
                "discovery-global",
                "lldp" if xr else "lldp run",
                system={"config": {"lldp-enabled": True}},
            )
        if platform in {"ios", "iosxe", "eos"}:
            yield case(
                "discovery-global-off",
                "no lldp run",
                system={"config": {"lldp-enabled": False}},
            )
        if ios or platform == "eos":
            for direction in ("transmit", "receive"):
                for flag in (False, True):
                    yield iface(
                        f"discovery-{direction}-{int(flag)}",
                        ("" if flag else "no ") + "lldp " + direction,
                        "",
                        {},
                        **{"lldp-" + direction: flag},
                    )
        if ios or xr:
            yield case(
                "ssh-version",
                "ssh server v2" if xr else "ip ssh version 2",
                system={"config": {"ssh-version": 2}},
            )
    if platform == "iosxe":
        for seconds in (1, 45, 60, 120):
            yield case(
                f"ssh-timeout-{seconds}",
                f"ip ssh time-out {seconds}",
                system={"config": {"iosxe-ssh-timeout-seconds": seconds}},
            )
    if ios:
        for level in ("notifications", "informational", "errors"):
            yield case(
                "log-" + level,
                "logging trap " + level,
                system={"config": {"log-trap-level": level}},
            )
    if platform == "vyos":
        yield case(
            "discovery-interface",
            "set service lldp interface eth1",
            system={"config": {"lldp-interface": ["eth1"]}},
        )
        yield case("ssh-port", "set service ssh port 2222", system={"config": {"ssh-port": 2222}})
    if platform == "sonic":
        for state in (True, False):
            yield case(
                "discovery-" + str(int(state)),
                {"LLDP": {"GLOBAL": {"enabled": state}}},
                system={"config": {"lldp-enabled": state}},
            )
    for addr in ("192.0.2.123", "2001:db8::123"):
        yield case(
            "ntp-" + str(6 if ":" in addr else 4),
            choose(
                ("ntp\n server " if xr else "ntp server ") + addr,
                "set service ntp server '" + addr + "'",
                {"NTP_SERVER": {addr: {}}},
            ),
            system={"config": {"ntp-server": [addr]}},
        )
    server = "192.0.2.123"
    if not managed:
        options = []
        if platform != "sonic":
            options.append(("prefer", {"prefer": True}))
        if platform in {"ios", "iosxe", "iosxr", "nxos"}:
            options.extend(
                [
                    ("version 3", {"version": 3}),
                    ("version 4 prefer", {"version": 4, "prefer": True}),
                ]
            )
        if platform == "nxos":
            options.append(("use-vrf management", {"vrf": "management"}))
        if platform == "sonic":
            options.extend(
                [
                    ("enabled", {"admin-state": "up"}),
                    ("disabled", {"admin-state": "down"}),
                    ("version 4", {"version": 4}),
                ]
            )
        for suffix, attrs in options:
            fields = {key.replace("-", "_"): str(value) for key, value in attrs.items()}
            yield case(
                "ntp-" + suffix.replace(" ", "-"),
                choose(
                    ("ntp\n server " if xr else "ntp server ") + server + " " + suffix,
                    "set service ntp server '" + server + "' prefer",
                    {"NTP_SERVER": {server: fields}},
                ),
                system={
                    "config": {
                        "ntp-server": [server],
                        "ntp-options": [{"address": server, "config": attrs}],
                    }
                },
            )
    if platform == "eos":
        for up, down, native in [
            (10000, None, "10000"),
            (10000, 10000, "10000 10000"),
            (0, 12500, "0 12500"),
            (30000, 0, "30000 0"),
            (2300, 900, "2300 900"),
        ]:
            timer = {"up": up}
            if down is not None:
                timer["down"] = down
            yield iface(
                "linkstate-debounce-" + native.replace(" ", "-"),
                "link-debounce time " + native,
                None,
                None,
                ethernet={"profile": "eos", "link-debounce": timer},
            )
        for name, native, values in [
            (
                "flap-limit",
                "errdisable flap-setting cause link-flap max-flaps 15 time 30",
                {"link-flap": {"max-flaps": 15, "window": 30}},
            ),
            ("flap-recovery", "errdisable recovery cause link-flap", {"link-flap-recovery": True}),
            (
                "flap-manual",
                "no errdisable recovery cause link-flap",
                {"link-flap-recovery": False},
            ),
            ("recovery-timer", "errdisable recovery interval 600", {"recovery-interval": 600}),
            (
                "tracking-minimum",
                "link tracking group ROSETTA\n links minimum 2\n!",
                {
                    "tracking-group": ["ROSETTA"],
                    "tracking-threshold": [{"name": "ROSETTA", "minimum-links": 2}],
                },
            ),
        ]:
            yield case(
                "linkstate-" + name,
                native,
                system={"config": {"ethernet": {"profile": platform, **values}}},
            )
    for mtu in (
        (68, 1280, 1492, 1500, 9000, 9214, 9216) if platform == "eos" else (1500, 9000, 9216)
    ):
        yield iface(
            "mtu-" + str(mtu),
            f"mtu {mtu}",
            f"mtu '{mtu}'",
            {"PORT": {port: {"mtu": str(mtu)}}},
            **({"xr-frame-mtu": mtu} if platform == "iosxr" else {"mtu": mtu}),
        )
    for i, description in enumerate(
        ("Lab transit uplink", "EDGE_to_CORE-02", "Transit: rack A / patch 7")
    ):
        yield iface(
            "description-" + str(i),
            "description " + description,
            f"description '{description}'",
            {"PORT": {port: {"description": description}}},
            description=description,
        )
    for enabled in (False, True):
        if platform == "vyos" and enabled:
            continue
        yield iface(
            "enabled-" + str(enabled).lower(),
            "no shutdown" if enabled else "shutdown",
            "disable",
            {"PORT": {port: {"admin_status": "up" if enabled else "down"}}},
            enabled=enabled,
        )
    for address, mask in [
        ("192.0.2.1/24", "255.255.255.0"),
        ("198.51.100.0/31", "255.255.255.254"),
        ("203.0.113.8/32", "255.255.255.255"),
        ("2001:db8:1::1/64", ""),
        ("2001:db8::/127", ""),
    ]:
        prefix = address.split("/")[1]
        if not mask:
            cmd = f"ipv6 address {address}"
        elif ios or xr:
            cmd = ("ipv4" if xr else "ip") + " address " + address.split("/")[0] + " " + mask
        else:
            cmd = "ip address " + address
        yield iface(
            "address-" + prefix,
            cmd,
            f"address '{address}'",
            {"INTERFACE": {port: {}, port + "|" + address: {}}},
            address=[address],
        )
    vrf = "10" if managed else "VrfBlue"
    op = {
        "ios": "ip vrf forwarding",
        "iosxe": "vrf forwarding",
        "iosxe_sdwan": "vrf forwarding",
        "nxos": "vrf member",
    }.get(platform, "vrf")
    yield iface(
        "vrf", op + " " + vrf, "vrf " + vrf, {"INTERFACE": {port: {"vrf_name": vrf}}}, vrf=vrf
    )
    if platform != "sonic":
        instance_header = {
            "ios": "ip vrf",
            "iosxe": "vrf definition",
            "iosxe_sdwan": "vrf definition",
            "nxos": "vrf context",
            "iosxr": "vrf",
            "eos": "vrf instance",
            "vyos": "set vrf name",
        }[platform]
        options = {"name": vrf}
        tail = ""
        if platform == "vyos":
            options["table"] = 1001
            tail = " table 1001"
        yield case(
            "vrf-declaration",
            f"{instance_header} {vrf}{tail}",
            **{"network-instances": {"network-instance": [{"name": vrf, "config": options}]}},
        )
        if platform in {"ios", "iosxe", "nxos"}:
            for idx, rd in enumerate(("64512:65536", "65536:65535", "192.0.2.2:301")):
                yield case(
                    f"vrf-rd-{idx}",
                    f"{instance_header} {vrf}\n rd {rd}",
                    **{
                        "network-instances": {
                            "network-instance": [
                                {"name": vrf, "config": {"name": vrf, "route-distinguisher": rd}}
                            ]
                        }
                    },
                )
        if platform in {"iosxe", "iosxe_sdwan"}:
            for family in (["ipv4"], ["ipv6"], ["ipv4", "ipv6"]):
                sections = "".join(f"\n address-family {af}\n exit-address-family" for af in family)
                yield case(
                    "vrf-af-" + "-".join(family),
                    f"{instance_header} {vrf}{sections}",
                    **{
                        "network-instances": {
                            "network-instance": [
                                {"name": vrf, "config": {"name": vrf, "address-family": family}}
                            ]
                        }
                    },
                )
        if ios:
            for idx, (command, prefix, hop) in enumerate(
                (
                    (
                        f"ip route vrf {vrf} 198.51.100.0 255.255.255.0",
                        "198.51.100.0/24",
                        "192.0.2.1",
                    ),
                    (f"ip route vrf {vrf} 198.51.100.0 255.255.255.0", "198.51.100.0/24", "Null0"),
                    (f"ipv6 route vrf {vrf} 2001:db8:120::/48", "2001:db8:120::/48", "2001:db8::1"),
                )
            ):
                yield case(
                    f"static-vrf-{idx}",
                    f"{command} {hop}",
                    routing={"vrf-static-route": [{"vrf": vrf, "prefix": prefix, "next-hop": hop}]},
                )
    if platform in {"ios", "iosxe", "eos", "nxos", "sonic"}:
        for vid in (10, 110, 4094):
            vlan_name = f"LAB_{vid}"
            yield case(
                f"vlan-{vid}",
                choose(
                    f"vlan {vid}\n name {vlan_name}",
                    "",
                    {"VLAN": {f"Vlan{vid}": {"vlanid": str(vid), "alias": vlan_name}}},
                ),
                vlans={"vlan": [{"vlan-id": vid, "config": {"vlan-id": vid, "name": vlan_name}}]},
            )
            if platform != "sonic":
                yield iface(
                    f"access-{vid}",
                    f"switchport mode access\n switchport access vlan {vid}",
                    "",
                    {},
                    mode="access",
                    **{"access-vlan": vid},
                )
        if platform != "sonic":
            yield iface("trunk", "switchport mode trunk", "", {}, mode="trunk")
            for scenario, commands, allowed in (
                ("all", "all", "all"),
                ("none", "none", "none"),
                ("range", "10-12,20,30-31", "10-12,20,30-31"),
                ("sort", "100,4,10,5-9", "4-10,100"),
                ("except", "except 2-3,5-4094", "1,4"),
                ("empty-add", "none\n switchport trunk allowed vlan add 120,130", "120,130"),
                ("all-remove", "all\n switchport trunk allowed vlan remove 2-4093", "1,4094"),
                (
                    "edits",
                    "5-10\n switchport trunk allowed vlan add 20-23\n switchport trunk allowed vlan remove 6,22",
                    "5,7-10,20-21,23",
                ),
            ):
                yield iface(
                    "trunk-" + scenario,
                    "switchport mode trunk\n switchport trunk native vlan 120\n switchport trunk allowed vlan "
                    + commands,
                    "",
                    {},
                    mode="trunk",
                    **{"native-vlan": 120, "trunk-allowed": allowed},
                )
            for mode in ("active", "passive", "on"):
                yield iface(
                    "bundle-" + mode,
                    "channel-group 7 mode " + mode,
                    "",
                    {},
                    **{"channel-group": {"id": 7, "mode": mode}},
                )
            if platform in {"ios", "iosxe", "nxos"}:
                yield iface(
                    "edge",
                    "spanning-tree port type edge"
                    if platform == "nxos"
                    else "spanning-tree portfast",
                    "",
                    "",
                    **{"edge-port": True},
                )
            if platform == "nxos":
                for feature in (
                    "lacp",
                    "interface-vlan",
                    "vpc",
                    "bgp",
                    "ospf",
                    "macsec",
                    "telemetry",
                    "dhcp",
                    "lldp",
                    "nxapi",
                    "isis",
                    "bfd",
                    "ospfv3",
                ):
                    yield case(
                        "feature-" + feature,
                        "feature " + feature,
                        system={"config": {"nxos-feature": [feature]}},
                    )

    for n, (prefix, mask, hop) in enumerate(
        [
            ("0.0.0.0/0", "0.0.0.0", "192.0.2.1"),
            ("203.0.113.0/24", "255.255.255.0", "198.51.100.254"),
            ("::/0", "", "2001:db8::1"),
            ("2001:db8:1::/64", "", "2001:db8::2"),
        ]
    ):
        version = 4 if mask else 6
        if xr:
            cmd = f"router static\n address-family ipv{version} unicast\n  {prefix} {hop}"
        elif mask and ios:
            cmd = f"ip route {prefix.split('/')[0]} {mask} {hop}"
        else:
            cmd = ("ip" if mask else "ipv6") + f" route {prefix} {hop}"
        yield case(
            "static-" + str(n),
            choose(
                cmd,
                "set protocols static "
                + ("route" if mask else "route6")
                + f" {prefix} next-hop {hop}",
                {"STATIC_ROUTE": {prefix: {"nexthop": hop}}},
            ),
            routing={"static-route": [{"prefix": prefix, "next-hop": hop}]},
        )
    if platform != "sonic":
        for version, network in [(4, "198.51.100.0/24"), (6, "2001:db8:1::/64")]:
            for action in ("blackhole", "reject") if platform == "vyos" else ("Null0",):
                if platform == "vyos":
                    command = (
                        "set protocols static "
                        + ("route" if version == 4 else "route6")
                        + f" {network} {action}"
                    )
                elif xr:
                    command = (
                        f"router static\n address-family ipv{version} unicast\n  {network} {action}"
                    )
                elif ios and version == 4:
                    command = "ip route 198.51.100.0 255.255.255.0 Null0"
                else:
                    command = ("ip" if version == 4 else "ipv6") + f" route {network} {action}"
                yield case(
                    f"static-{version}-{action.lower()}",
                    command,
                    routing={"static-route": [{"prefix": network, "next-hop": action}]},
                )
    for n, (local, peer, remote) in enumerate(
        [
            (64512, "192.0.2.2", 64513),
            (4200000000, "2001:db8::2", 4200000001),
            (64512, "203.0.113.99", 64512),
        ]
    ):
        cmd = (
            f"router bgp {local}\n "
            + ("bgp " if ios or xr else "")
            + "router-id 192.0.2.10\n neighbor "
            + peer
            + ("\n  " if xr or platform == "nxos" else " ")
            + f"remote-as {remote}"
        )
        vyos = f"set protocols bgp system-as {local}\nset protocols bgp parameters router-id '192.0.2.10'\nset protocols bgp neighbor {peer} remote-as '{remote}'"
        db = {
            "BGP_GLOBALS": {"default": {"local_asn": str(local), "router_id": "192.0.2.10"}},
            "BGP_NEIGHBOR": {"default|" + peer: {"asn": str(remote)}},
        }
        yield case(
            f"bgp-{n}",
            choose(cmd, vyos, db),
            routing={
                "bgp": {
                    "config": {"local-as": local, "router-id": "192.0.2.10"},
                    "neighbor": [{"address": peer, "config": {"remote-as": remote}}],
                }
            },
        )
    # Each representation is independent of the translator and parser.
    for number, (peer, keep, hold, hops) in enumerate(
        [
            ("192.0.2.2", 10, 30, None),
            ("192.0.2.18", 30, 90, 2),
            ("2001:db8:20::2", 20, 60, 8),
            ("203.0.113.2", 60, 180, 255),
        ]
    ):
        label = f"TRANSIT LAB {number}"
        config = {"remote-as": 64513, "description": label, "keepalive": keep, "hold-time": hold}
        fields = {"asn": "64513", "name": label, "keepalive": str(keep), "holdtime": str(hold)}
        peer_cmd = f"set protocols bgp neighbor {peer} "
        vyos_lines = [
            "set protocols bgp system-as 64512",
            peer_cmd + f"description '{label}'",
            peer_cmd + "remote-as 64513",
            peer_cmd + f"timers keepalive {keep}",
            peer_cmd + f"timers holdtime {hold}",
        ]
        cli_lines = [f"description {label}", "remote-as 64513", f"timers {keep} {hold}"]
        if hops is not None:
            cli_lines.append(f"ebgp-multihop {hops}")
            vyos_lines.append(peer_cmd + f"ebgp-multihop {hops}")
            fields.update(ebgp_multihop="true", ebgp_multihop_ttl=str(hops))
            config["ebgp-multihop"] = hops
        if xr or platform == "nxos":
            cli = [f" neighbor {peer}"] + ["  " + line for line in cli_lines]
        else:
            cli = [f" neighbor {peer} " + line for line in cli_lines]
        db = {
            "BGP_GLOBALS": {"default": {"local_asn": "64512"}},
            "BGP_NEIGHBOR": {"default|" + peer: fields},
        }
        yield case(
            ("peertimers" if hops is None else "multihop") + f"-{number}",
            choose("router bgp 64512\n" + "\n".join(cli), "\n".join(vyos_lines), db),
            routing={
                "bgp": {
                    "config": {"local-as": 64512},
                    "neighbor": [{"address": peer, "config": config}],
                }
            },
        )
    if platform != "sonic":
        for version, prefix in [(4, "192.0.2.0/24"), (6, "2001:db8:1::/48")]:
            family = f"ipv{version}-unicast"
            if platform == "vyos":
                body = f"set protocols bgp system-as 64512\nset protocols bgp address-family {family} network {prefix}"
            else:
                suffix = " unicast" if platform in {"nxos", "iosxr"} else ""
                net = "192.0.2.0 mask 255.255.255.0" if ios and version == 4 else prefix
                body = f"router bgp 64512\n address-family ipv{version}{suffix}\n  network {net}"
                if ios:
                    body += "\n exit-address-family"
            yield case(
                f"origination-ipv{version}",
                body,
                routing={
                    "bgp": {
                        "config": {"local-as": 64512},
                        "afi-safi": [{"name": family, "network": [prefix]}],
                    }
                },
            )
    if platform in {"ios", "iosxe", "eos"}:
        body = "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n address-family ipv4\n  neighbor 192.0.2.1 activate\n  neighbor 192.0.2.1 route-map EXPORT out"
        if ios:
            body += "\n exit-address-family"
        yield case(
            "policy-out",
            body,
            routing={
                "bgp": {
                    "config": {"local-as": 64512},
                    "neighbor": [{"address": "192.0.2.1", "config": {"remote-as": 64513}}],
                    "afi-safi": [
                        {
                            "name": "ipv4-unicast",
                            "peer": [
                                {
                                    "address": "192.0.2.1",
                                    "config": {"activate": True, "route-map-out": "EXPORT"},
                                }
                            ],
                        }
                    ],
                }
            },
        )
        network = "192.0.2.1 mask 255.255.255.255" if ios else "192.0.2.1/32"
        yield case(
            "origination-implicit",
            f"router bgp 64512\n network {network}",
            routing={"bgp": {"config": {"local-as": 64512, "network": ["192.0.2.1/32"]}}},
        )
    if managed:
        yield case(
            "system-identity",
            "system\n host-name edge1\n system-ip 192.0.2.5\n site-id 202\n organization-name LAB-NET",
            system={"config": {"hostname": "edge1"}},
            **{
                "sd-wan": {
                    "config": {
                        "system-ip": "192.0.2.5",
                        "site-id": 202,
                        "organization-name": "LAB-NET",
                    }
                }
            },
        )
    relay_row = {
        "profile": platform,
        "kind": "udp-broadcast-helper"
        if ios
        else ("dhcp-relay-service" if platform == "vyos" else "dhcpv4-relay"),
        "interface": "service"
        if platform == "vyos"
        else ("Vlan120" if platform == "sonic" else port),
        "family": "ipv4",
        "servers": ["192.0.2.53", "192.0.2.54"],
    }
    if managed:
        relay_row["interface-vrf"] = "10"
    if platform == "iosxe":
        relay_row.update({"interface-vrf": "CLIENTS", "server-vrf": "SERVERS"})
    if platform == "eos":
        relay_row.update({"server-vrf": "SERVERS", "source-interface": "Loopback0"})
    if platform == "nxos":
        relay_row.update({"server-vrf": "SERVERS", "source-interface": "loopback0"})
    if platform == "vyos":
        relay_row.update(
            {
                "listen-interface": ["eth1"],
                "upstream-interface": ["eth2"],
                "hop-count": 8,
                "relay-agents-packets": "discard",
            }
        )
    if platform == "sonic":
        relay_row.update({"max-hop-count": 8, "agent-relay-mode": "discard"})
    relay_expected = {"dhcp-relay": {"relay": [relay_row]}}
    relay_native = ""
    if platform == "iosxe":
        relay_expected["dhcp-relay"]["global"] = {
            "profile": platform,
            "source-interface": "loopback 0",
        }
        relay_native = "ip dhcp-relay source-interface loopback 0\n"
    if platform == "nxos":
        relay_expected["system"] = {"config": {"nxos-feature": ["dhcp"]}}
        relay_native = "feature dhcp\n"
    if platform == "sonic":
        relay_native = {
            "DHCPV4_RELAY": {
                "Vlan120": {
                    "dhcpv4_servers": "192.0.2.53,192.0.2.54",
                    "max_hop_count": 8,
                    "agent_relay_mode": "discard",
                }
            }
        }
    elif platform == "vyos":
        relay_native = "\n".join(
            [
                "set service dhcp-relay listen-interface eth1",
                "set service dhcp-relay upstream-interface eth2",
                "set service dhcp-relay server 192.0.2.53",
                "set service dhcp-relay server 192.0.2.54",
                "set service dhcp-relay relay-options hop-count 8",
                "set service dhcp-relay relay-options relay-agents-packets discard",
            ]
        )
    else:
        interface = relay_row["interface"]
        vrf = (
            " vrf forwarding 10\n"
            if managed
            else (" vrf forwarding CLIENTS\n" if platform == "iosxe" else "")
        )
        if platform in {"ios", "iosxe", "iosxe_sdwan"}:
            server_vrf = "vrf SERVERS " if platform == "iosxe" else ""
            commands = [
                f" ip helper-address {server_vrf}{server}" for server in relay_row["servers"]
            ]
        elif platform == "eos":
            commands = [
                f" ip helper-address {server} vrf SERVERS source-interface Loopback0"
                for server in relay_row["servers"]
            ]
            vrf = ""
        else:
            commands = [
                f" ip dhcp relay address {server} use-vrf SERVERS"
                for server in relay_row["servers"]
            ]
            vrf = ""
            if platform == "nxos":
                commands.insert(0, " ip dhcp relay source-interface loopback0")
        relay_native += f"interface {interface}\n" + vrf + "\n".join(commands)
        interface_config = {"name": interface}
        if managed:
            interface_config["vrf"] = "10"
        elif platform == "iosxe":
            interface_config["vrf"] = "CLIENTS"
        relay_expected["interfaces"] = {
            "interface": [{"name": interface, "config": interface_config}]
        }
    if platform != "iosxr":
        yield case("dhcp-relay-profile", relay_native, **relay_expected)

    if platform == "ios":
        for suffix, options in [
            ("ssh", {}),
            ("limits", {"lock-time": 300, "max-sessions": 16, "max-message": 2147483}),
        ]:
            limits = "".join(f"\nnetconf {k} {v}" for k, v in options.items())
            yield case(
                "netconf-" + suffix,
                "ip ssh version 2\nnetconf ssh" + limits,
                system={"config": {"ssh-version": 2, "ios-netconf": options}},
            )
        for role in ("candidate", "protection"):
            for enabled in (True, False):
                yield iface(
                    f"lfa-{role}-{int(enabled)}",
                    f"ip ospf fast-reroute per-prefix {role}" + ("" if enabled else " disable"),
                    "",
                    {},
                    **{"ios-ospf-lfa": {role: enabled}},
                )
        for priority in ("high", "low"):
            for area in (None, 0, 4294967295):
                options = {"prefix-priority": priority, "remote-tunnel": "mpls-ldp"}
                scope = "" if area is None else f" area {area}"
                settings = (
                    options if area is None else {"ios-lfa-area": [{"area-id": area, **options}]}
                )
                yield case(
                    f"lfa-{priority}-{area if area is not None else 'all'}",
                    "router ospf 33\n"
                    f" fast-reroute per-prefix enable{scope} prefix-priority {priority}\n"
                    f" fast-reroute per-prefix remote-lfa{scope} tunnel mpls-ldp\n!",
                    routing={"ospfv2-process": [{"id": "33", "ios-lfa": settings}]},
                )

    yield from fabric_vectors(platform, case)
    yield from redistribution_vectors(platform, case)
    yield from sonic_header_vectors(platform, case)
    yield from sonic_address_vectors(platform, case)
    yield from sonic_arp_control_vectors(platform, case)
    yield from server_vectors(platform, case)
    yield from eos_pbr_vectors(platform, case)
    yield from vpn_vectors(platform, case)
    yield from policy_probe_vectors(platform, port, case)
    if platform == "sonic":
        for action in ("forward", "drop", "alert"):
            yield case(
                f"pfcwd-port-{action}",
                {
                    "PFC_WD": {
                        "Ethernet12": {
                            "action": action,
                            "detection_time": "450",
                            "restoration_time": "1000",
                        }
                    }
                },
                **{
                    "sonic-pfc-watchdog": {
                        "row": [
                            {
                                "interface": "Ethernet12",
                                "action": action,
                                "detection-time": 450,
                                "restoration-time": 1000,
                            }
                        ]
                    }
                },
            )
        yield case(
            "pfcwd-global-poll-and-history",
            {
                "PFC_WD": {
                    "GLOBAL": {"POLL_INTERVAL": "500", "BIG_RED_SWITCH": "disable"},
                    "Ethernet0": {"pfc_stat_history": "enable", "detection_time": "500"},
                }
            },
            **{
                "sonic-pfc-watchdog": {
                    "row": [
                        {
                            "interface": "Ethernet0",
                            "pfc-stat-history": "enable",
                            "detection-time": 500,
                        },
                        {"interface": "GLOBAL", "poll-interval": 500, "big-red-switch": "disable"},
                    ]
                }
            },
        )
    yield from bridge_vectors(platform, case)
    yield from switching_typed_vectors(platform, case)
    yield from access_vectors(platform, port, case)
    yield from rip_vectors(platform, port, case)
    yield from routing_platform_vectors(platform, case)
    yield from extension_vectors(platform, port, case)
    if platform == "iosxr":
        for afi, resolver in (("ipv4", "2001:db8::53"), ("ipv6", "192.0.2.53")):
            yield case(
                f"lisp-proxy-{afi}",
                f"router lisp\n address-family {afi} unicast\n"
                f"  itr map-resolver {resolver}\n  proxy-itr 192.0.2.11\n  proxy-etr\n !\n!",
                **{
                    "xr-lisp": {
                        "profile": platform,
                        "lisp-address-family": [
                            {
                                "afi": afi,
                                "map-resolver": [resolver],
                                "proxy-itr": "192.0.2.11",
                                "proxy-etr": True,
                            }
                        ],
                    }
                },
            )
        for action in ("add", "override"):
            yield case(
                f"lisp-members-{action}",
                "router lisp\n locator-set EDGE\n  2001:db8:1::7\n !\n"
                " eid-table vrf GREEN instance-id 101\n"
                f"  map-server rloc members modify-discovered {action} locator-set EDGE\n !\n"
                " map-server rloc members distribute\n!",
                **{
                    "xr-lisp": {
                        "profile": platform,
                        "lisp-locator-set": [{"name": "EDGE", "locator": ["2001:db8:1::7"]}],
                        "lisp-eid-table": [
                            {
                                "table": "GREEN",
                                "instance-id": 101,
                                "modify-discovered": {"action": action, "locator-set": "EDGE"},
                            }
                        ],
                        "distribute": True,
                    }
                },
            )
    yield from platform_service_vectors(platform, case)
    yield from access_service_vectors(platform, case)
    yield from global_bgp_vectors(platform, case)
    yield from ethernet_access_vectors(platform, case)
    yield from vyos_mka_vectors(platform, case)
    yield from vyos_qos_vectors(platform, case)
    yield from ios_reflector_vectors(platform, case)
    yield from managed_acl_vectors(platform, case)
    yield from managed_bgp_vectors(platform, case)
    yield from managed_dhcp_vectors(platform, case)
    yield from tracker_vectors(platform, case)
    yield from vyos_evpn_vectors(platform, case)

    if platform == "eos":
        for suffix, commands, values in (
            ("both", ["4096 informational"], {"messages": 4096, "severity": "informational"}),
            ("size", ["8192"], {"messages": 8192}),
            ("level", ["warnings"], {"severity": "warnings"}),
            ("split", ["2048", "alerts"], {"messages": 2048, "severity": "alerts"}),
            ("split-reversed", ["critical", "16384"], {"severity": "critical", "messages": 16384}),
            ("lower-limit", ["10 notifications"], {"messages": 10, "severity": "notifications"}),
            (
                "upper-limit",
                ["214748364 debugging"],
                {"messages": 214748364, "severity": "debugging"},
            ),
        ):
            yield case(
                "eoslog-" + suffix,
                "\n".join("logging buffered " + token for token in commands),
                system={"config": {"eos-log-buffer": values}},
            )
        yield case(
            "eoslog-collectors",
            "logging host 192.0.2.200\nlogging host 192.0.2.201",
            system={
                "config": {"log-server": [{"address": "192.0.2.200"}, {"address": "192.0.2.201"}]}
            },
        )
    yield from forwarding_vectors(platform, case)
    yield from isis_vectors(platform, case)
    yield from large_community_vectors(platform, case)
    yield from urpf_vectors(platform, case)
    yield from provisioning_vectors(platform, case)
    if platform == "iosxr":
        for interval, delay in [(1, 1), (456, 20), (65535, 30)]:
            yield case(
                f"ipoe-accounting-{interval}-{delay}",
                "dynamic-template\n type ipsubscriber LAB\n"
                f"  accounting aaa list default type session periodic-interval {interval} dual-stack-delay {delay}\n"
                "  ipv4 unnumbered Loopback1\n  ipv6 enable\n !\n!",
                **{
                    "xr-ipoe": {
                        "profile": "iosxr",
                        "template": [
                            {
                                "name": "LAB",
                                "accounting": {
                                    "list": "default",
                                    "periodic-interval": interval,
                                    "dual-stack-delay": delay,
                                },
                                "ipv4-unnumbered": "Loopback1",
                                "ipv6-enabled": True,
                            }
                        ],
                    }
                },
            )
    if platform == "nxos":
        for identifier, overlay, status in (("0x1", 0, False), ("0000.ffff.ffff", 65535, True)):
            yield case(
                f"nxotv-overlay-{overlay}",
                f"feature otv\notv site-vlan 100\notv site-identifier {identifier}\n"
                f"interface overlay {overlay}\n otv join-interface ethernet 2/1\n"
                " otv control-group 239.1.1.1\n otv data-group 232.1.1.0/28\n"
                " otv extend-vlan 3966-3967,4048,4093\n " + ("no " if status else "") + "shutdown",
                system={"config": {"nxos-feature": ["otv"]}},
                **{
                    "nxos-otv": {
                        "profile": "nxos",
                        "site-vlan": 100,
                        "site-identifier": identifier,
                        "overlay-interface": [
                            {
                                "id": overlay,
                                "join-interface": "ethernet 2/1",
                                "control-group": "239.1.1.1",
                                "data-group": ["232.1.1.0/28"],
                                "extend-vlan": [3966, 3967, 4048, 4093],
                                "enabled": status,
                            }
                        ],
                    }
                },
            )
    if platform == "iosxe":
        for source in ("connected", "static"):
            export = {"protocol": source, "subnets": True, "iosxe-unfiltered": True}
            group = {"profile": platform, "source-protocol": [export]}
            yield case(
                "redistribute-unfiltered-" + source,
                f"router ospf 10\n redistribute {source} subnets",
                routing={"ospfv2-process": [{"id": "10", "igp-redistribution": group}]},
            )
        for name, start, hold, maximum in (
            ("handoff", 50, 200, 5000),
            ("minimum", 1, 1, 1),
            ("ceiling", 100, 1000, 600000),
        ):
            timer = {"start": start, "hold": hold, "max-wait": maximum}
            yield case(
                "ospf-spf-throttle-" + name,
                f"router ospf 10\n timers throttle spf {start} {hold} {maximum}",
                routing={"ospfv2-process": [{"id": "10", "iosxe-spf-throttle": timer}]},
            )
    yield from bgp_process_vectors(platform, case)
    yield from nxos_isis_process_vectors(platform, case)
    yield from eos_isis_point_to_point_vectors(platform, case)
    yield from eos_vrrp_vectors(platform, case)
    if platform == "eos":
        yield from directflow_vectors(case)
    yield from interface_icmp_vectors(platform, port, case)
    yield from dhcpv6_vectors(platform, case)
    yield from environment_vectors(platform, case)
    if managed:
        yield from managed_group_vectors(case)
        for enabled in (True, False):
            yield case(
                f"routing6-managed-{int(enabled)}",
                ("" if enabled else "no ") + "ipv6 unicast-routing",
                **{"iosxe-sdwan-lan-ip": {"profile": platform, "ipv6-routing": enabled}},
            )

    if platform == "eos":
        # Independently exercise both explicit states and omission for each switch.
        for allow in (None, True, False):
            for sci in (None, True, False):
                if allow is None and sci is None:
                    continue
                fields = {"name": "LAB", "key-server-priority": 32}
                commands = ["mac security", " profile LAB", "  mka key-server priority 32"]
                if allow is not None:
                    fields["eos-allow-unprotected"] = allow
                    commands.append(
                        "  traffic unprotected allow" if allow else "  no traffic unprotected allow"
                    )
                if sci is not None:
                    fields["eos-include-sci"] = sci
                    commands.append("  sci" if sci else "  no sci")
                state = {None: "omitted", True: "on", False: "off"}
                yield case(
                    f"macsec-unprotected-{state[allow]}-sci-{state[sci]}",
                    "\n".join(commands),
                    macsec={"policy": [{"name": "LAB", "config": fields}]},
                )

    if platform == "nxos":
        yield from nxos_esi_vectors(case)
    if platform == "eos":
        yield from eos_esi_vectors(case)
    if managed:
        for label, body, fields in (
            ("dre-on", "sdwan appqoe dreopt enable", {"dre-optimization": True}),
            ("dre-off", "no sdwan appqoe dreopt enable", {"dre-optimization": False}),
            ("submode-off", "sdwan appqoe\n no dreopt", {"dre-optimization": False}),
            (
                "nested",
                "sdwan\n appqoe\n  tcpopt enable\n  dreopt enable",
                {
                    "tcp-optimization": True,
                    "dre-optimization": True,
                },
            ),
            (
                "http-port",
                "sdwan\n appqoe\n  http-connect enable server-port 8080",
                {
                    "http-connect": {"enabled": True, "server-port": [8080]},
                },
            ),
            (
                "http-three",
                "sdwan\n appqoe http-connect enable server-port 8088 80 8080",
                {
                    "http-connect": {"enabled": True, "server-port": [8088, 80, 8080]},
                },
            ),
            (
                "http-disabled",
                "sdwan\n no appqoe http-connect enable server-port 80",
                {
                    "http-connect": {"enabled": False, "server-port": [80]},
                },
            ),
            (
                "node-discovery",
                "service-insertion service-node-group appqoe SNG-APPQOE1\n node-discovery enable",
                {
                    "node-group": [{"name": "SNG-APPQOE1", "node-discovery": [None]}],
                },
            ),
            (
                "named-context",
                "service-insertion service-context appqoe EDGE\n cluster-type integrated-service-node",
                {
                    "service-context": {"name": "EDGE", "cluster-type": "integrated-service-node"},
                },
            ),
        ):
            yield case(
                "appqoe-" + label,
                body,
                **{"managed-services": {"profile": platform, "appqoe": fields}},
            )

    if platform == "vyos":
        for version, address, prefix, length in (
            (4, "192.0.2.42", "203.0.113.0/24", 25),
            (6, "2001:db8::42", "2001:db8:100::/48", 64),
        ):
            kind = "prefix-list6" if version == 6 else "prefix-list"
            family = f"ipv{version}"
            group = f"set policy {kind} BRANCH rule"
            endpoint = f"set protocols bgp neighbor {address}"
            commands = [
                "set protocols bgp system-as 64512",
                "set protocols bgp parameters ebgp-requires-policy",
                f"{endpoint} remote-as 64513",
                f"{group} 5 action deny",
                f"{group} 5 prefix {prefix}",
                f"{group} 20 action permit",
                f"{group} 20 prefix {prefix}",
                f"{group} 20 ge {length}",
                f"{group} 20 le {length}",
                f"{endpoint} address-family {family}-unicast prefix-list import BRANCH",
            ]
            rules = [
                {"sequence": 5, "action": "deny", "prefix": prefix},
                {"sequence": 20, "action": "permit", "prefix": prefix, "ge": length, "le": length},
            ]
            link = {
                "family": f"{family}-unicast",
                "kind": "prefix-list",
                "direction": "import",
                "name": "BRANCH",
            }
            tuning = {"profile": "vyos", "ebgp-requires-policy": [None]}
            yield case(
                f"policy-ebgp-required-{family}",
                "\n".join(commands),
                routing={
                    "bgp": {
                        "config": {"local-as": 64512, "process-tuning": tuning},
                        "neighbor": [{"address": address, "config": {"remote-as": 64513}}],
                    }
                },
                **{
                    "routing-policy": {
                        "prefix-list": [{"name": "BRANCH", "family": family, "rule": rules}]
                    },
                    "vyos-bgp-policy": {
                        "profile": "vyos",
                        "neighbor": [{"address": address, "vyos-af-policy": [link]}],
                    },
                },
            )


def eos_esi_vectors(case):
    """Keep derivation, static IDs and local election preferences distinct."""
    for label, automatic, preference, no_preempt in (
        ("manual-lacp", False, None, False),
        ("auto-lacp", True, None, False),
        ("df-low", False, 0, False),
        ("df-sticky", False, 10000, True),
        ("df-high", False, 65535, False),
    ):
        name = "Port-Channel10"
        identifier = "0000:0000:0000:0000:0010"
        segment = {"interface": name, "route-target-import": "02:00:00:00:00:10"}
        config = {"name": name}
        interfaces = [{"name": name, "config": config}]
        commands = [f"interface {name}"]
        if preference is None:
            interfaces.insert(
                0,
                {
                    "name": "Ethernet1",
                    "config": {
                        "name": "Ethernet1",
                        "channel-group": {"id": 10, "mode": "active"},
                    },
                },
            )
            commands[:0] = ["interface Ethernet1", " channel-group 10 mode active"]
            config["lacp"] = {"profile": "eos", "system-id": "0200.0000.0010"}
            commands.append(" lacp system-id 0200.0000.0010")
        commands.append(" evpn ethernet-segment")
        if automatic:
            segment["auto-lacp"] = [None]
            commands.append("  identifier auto lacp")
        else:
            segment["identifier"] = identifier
            commands.append(f"  identifier {identifier}")
        if preference is not None:
            segment["redundancy"] = "single-active"
            segment["df-preference"] = preference
            commands.append("  redundancy single-active")
            suffix = ""
            if no_preempt:
                segment["dont-preempt"] = [None]
                suffix = " dont-preempt"
            commands.append(
                f"  designated-forwarder election algorithm preference {preference}{suffix}"
            )
        commands.append("  route-target import 02:00:00:00:00:10")
        yield case(
            "esi-" + label,
            "\n".join(commands),
            interfaces={"interface": interfaces},
            **{"eos-vxlan": {"profile": "eos", "ethernet-segment": [segment]}},
        )


def nxos_esi_vectors(case):
    """Keep the CLI's inheritance decisions visible in the expected data."""
    mac = "0200.0000.ab01"
    manual = "0011.2233.4455.6677.8899"
    for label, suffix, global_mac, fields in (
        ("manual", manual, False, {"type-0": manual}),
        ("inherit-port", "system-mac", True, {"use-port-number": True}),
        ("inherit-zero", "system-mac 0", True, {"discriminator": 0}),
        ("inherit-max", "system-mac 16777215", True, {"discriminator": 16777215}),
        ("local-port", "system-mac " + mac, False, {"system-mac": mac, "use-port-number": True}),
        ("local-id", "system-mac " + mac + " 17", False, {"system-mac": mac, "discriminator": 17}),
        ("override", "system-mac " + mac + " 7", True, {"system-mac": mac, "discriminator": 7}),
    ):
        port = "port-channel52"
        fabric = {
            "profile": "nxos",
            "evpn-multihoming": [None],
            "cisco-esi-interface": [{"name": port, **fields}],
        }
        lines = ["evpn multihoming"]
        if global_mac:
            lines.append(" system-mac 0200.0000.000a")
            fabric["esi-system-mac"] = "0200.0000.000a"
        lines.extend(
            ["interface port-channel 52", " switchport", " ethernet-segment", "  esi " + suffix]
        )
        yield case(
            "esi-" + label,
            "\n".join(lines),
            interfaces={"interface": [{"name": port, "config": {"name": port, "routed": False}}]},
            **{"cisco-nve": fabric},
        )
    for label, election, restore in (
        ("minimum", "1.0", 30),
        ("default", "3.0", 180),
        ("maximum", "3", 1000),
    ):
        yield case(
            "esi-recovery-" + label,
            "evpn multihoming\n df-election mode modulo\n"
            f" df-election time {election}\n ead-evi route\n ethernet-segment delay-restore time {restore}\n"
            " frr anycast source-ip 203.0.113.17\ninterface Ethernet1/2\n no switchport\n evpn multihoming core-tracking",
            interfaces={
                "interface": [
                    {"name": "Ethernet1/2", "config": {"name": "Ethernet1/2", "routed": True}}
                ]
            },
            **{
                "cisco-nve": {
                    "profile": "nxos",
                    "evpn-multihoming": [None],
                    "esi-df-election-mode": "modulo",
                    "esi-df-election-time": election,
                    "esi-ead-evi-route": [None],
                    "esi-delay-restore": restore,
                    "esi-frr-source": "203.0.113.17",
                    "esi-core-interface": ["Ethernet1/2"],
                }
            },
        )


def write():
    folder = ROOT / "fixtures" / "typed"
    folder.mkdir(parents=True, exist_ok=True)
    for platform in PORTS:
        (folder / f"{platform}.json").write_text(
            json.dumps(list(vectors(platform)), indent=2) + "\n"
        )


if __name__ == "__main__":
    write()
