"""Independent expected data for local Catalyst SD-WAN rules and Ethernet bindings."""


def vectors(platform, case):
    if platform != "iosxe_sdwan":
        return
    for family in ("ipv4", "ipv6"):
        v6 = family == "ipv6"
        table = "ipv6-access-list" if v6 else "access-list"
        keyword = "ipv6 access-list" if v6 else "access-list"
        protocol = "next-header" if v6 else "protocol"
        priority = "traffic-class" if v6 else "dscp"
        cidr = "2001:db8:1::/64" if v6 else "198.51.100.0/24"
        server = "2001:db8:2::53/128" if v6 else "192.0.2.53/32"
        port = "GigabitEthernet5"
        for direction in ("in", "out"):
            for part, suffix in (("parent", ""), ("tagged", ".310")):
                binding = {"name": "EDGE", "family": family, "direction": direction}
                interface = {"name": port + suffix, "local-access-group": [binding]}
                yield case(
                    f"localpolicy-{family}-{part}-{direction}",
                    f"sdwan\n interface {port}{suffix}\n  {keyword} EDGE {direction}",
                    **{"sd-wan": {"transport": [interface]}},
                )

        for label, native, match in [
            (
                "prefixes",
                f"source-ip {cidr}\n    destination-ip {server}",
                {"source-ip": cidr, "destination-ip": server},
            ),
            (
                "service-ports",
                f"{protocol} 6\n    source-port 1024-65535\n    destination-port 80 443 8443\n    tcp syn",
                {
                    protocol: 6,
                    "source-port": [{"first": 1024, "last": 65535}],
                    "destination-port": [{"first": 80}, {"first": 443}, {"first": 8443}],
                    "tcp": "syn",
                },
            ),
            (
                "datagram",
                f"{protocol} 17\n    destination-port 53\n    packet-length 128-1500",
                {
                    protocol: 17,
                    "destination-port": [{"first": 53}],
                    "packet-length": [{"first": 128, "last": 1500}],
                },
            ),
            ("minimum-values", f"{protocol} 0\n    {priority} 0", {protocol: 0, priority: 0}),
            ("maximum-values", f"{protocol} 255\n    {priority} 63", {protocol: 255, priority: 63}),
            (
                "packet-sizes",
                "packet-length 128 512 1500",
                {"packet-length": [{"first": 128}, {"first": 512}, {"first": 1500}]},
            ),
            ("priority", f"{priority} 10\n    plp low", {priority: 10, "plp": "low"}),
            ("tag-source", "source-tag-instance PARTNERS", {"source-tag-instance": "PARTNERS"}),
            (
                "tag-destination",
                "destination-tag-instance ORDERS",
                {"destination-tag-instance": "ORDERS"},
            ),
            (
                "tag-both",
                "source-tag-instance PARTNERS\n    destination-tag-instance ORDERS",
                {"source-tag-instance": "PARTNERS", "destination-tag-instance": "ORDERS"},
            ),
        ]:
            sequence = {
                "number": 10,
                "match": match,
                "action": {"type": "accept", "count": "PERMITTED", "log": True},
            }
            rule = {"name": "EDGE", "policy-sequence": [sequence], "default-action": "drop"}
            yield case(
                f"localpolicy-{family}-{label}",
                f"policy\n {keyword} EDGE\n  sequence 10\n   match\n    {native}\n   action accept\n    count PERMITTED\n    log\n  default-action drop",
                **{"sd-wan": {"managed-policy": {"profile": platform, table: [rule]}}},
            )

        kind = "data-ipv6-prefix-list" if v6 else "data-prefix-list"
        prefix = "ipv6-prefix" if v6 else "ip-prefix"
        entry = {"kind": kind, "name": "PARTNER", "prefix-entry": [{"position": 1, "prefix": cidr}]}
        seq = {
            "number": 20,
            "match": {"source-data-prefix-list": "PARTNER"},
            "action": {"type": "drop", "count": "FILTERED"},
        }
        rule = {"name": "EDGE", "policy-sequence": [seq], "default-action": "accept"}
        binding = {"name": "EDGE", "family": family, "direction": "in"}
        yield case(
            f"localpolicy-{family}-source-list",
            f"policy\n lists\n  {kind} PARTNER\n   {prefix} {cidr}\n {keyword} EDGE\n  sequence 20\n   match source-data-prefix-list PARTNER\n   action drop count FILTERED\n  default-action accept\nsdwan\n interface {port}\n  {keyword} EDGE in",
            **{
                "sd-wan": {
                    "prefix-object": [entry],
                    "managed-policy": {"profile": platform, table: [rule]},
                    "transport": [{"name": port, "local-access-group": [binding]}],
                }
            },
        )

    # Cisco's IPv6 add-on example uses a separate ipv6 mode and aligned fields.
    conditions = {
        "source-ip": "2001:db8:10::64/128",
        "destination-ip": "2001:db8:30::64/128",
        "source-port": [{"first": 4000}],
        "destination-port": [{"first": 3000}],
        "traffic-class": 6,
        "next-header": 6,
        "packet-length": [{"first": 1000}],
    }
    rule = {
        "name": "V6-EDGE",
        "policy-sequence": [{"number": 11, "match": conditions, "action": {"type": "accept"}}],
    }
    interface = {
        "name": "GigabitEthernet6",
        "local-access-group": [{"name": "V6-EDGE", "family": "ipv6", "direction": "in"}],
    }
    yield case(
        "localpolicy-ipv6-addon",
        "policy\n ipv6\n  access-list V6-EDGE\n   sequence 11\n    match\n"
        "     source-ip 2001:db8:10::64/128\n     destination-ip 2001:db8:30::64/128\n"
        "     source-port      4000\n     destination-port 3000\n     traffic-class    6\n"
        "     next-header      6\n     packet-length    1000\n    action accept\n"
        "sdwan interface GigabitEthernet6 ipv6 access-list V6-EDGE in",
        **{
            "sd-wan": {
                "managed-policy": {"profile": platform, "ipv6-access-list": [rule]},
                "transport": [interface],
            }
        },
    )
