"""Independent complete-context IS-IS vectors for EOS and NX-OS."""

from __future__ import annotations


def vectors(platform, case):
    if platform == "eos":
        yield case(
            "isis-eos-dual-stack-multi-topology-ethernet",
            "router isis CORE\n"
            " net 49.0001.0000.0000.0003.00\n"
            " address-family ipv4 unicast\n"
            " address-family ipv6 unicast\n"
            "  multi-topology\n"
            "interface Ethernet5\n"
            " no switchport\n"
            " ip address 192.0.2.5/31\n"
            " ipv6 address 2001:db8:5::1/64\n"
            " isis enable CORE\n"
            " isis metric 30\n"
            " isis multi-topology address-family ipv4 unicast\n"
            "interface Ethernet6\n"
            " no switchport\n"
            " ip address 192.0.2.7/31\n"
            " ipv6 address 2001:db8:6::1/64\n"
            " isis enable CORE\n"
            " isis ipv6 metric 70\n"
            " isis multi-topology address-family ipv6 unicast",
            interfaces={
                "interface": [
                    {
                        "name": "Ethernet5",
                        "config": {
                            "name": "Ethernet5",
                            "routed": True,
                            "address": ["192.0.2.5/31", "2001:db8:5::1/64"],
                        },
                    },
                    {
                        "name": "Ethernet6",
                        "config": {
                            "name": "Ethernet6",
                            "routed": True,
                            "address": ["192.0.2.7/31", "2001:db8:6::1/64"],
                        },
                    },
                ]
            },
            routing={
                "isis-process": [
                    {
                        "id": "CORE",
                        "profile": "eos",
                        "net": ["49.0001.0000.0000.0003.00"],
                        "address-family": ["ipv4-unicast", "ipv6-unicast"],
                        "eos-multi-topology": ["ipv6-unicast"],
                        "interface": [
                            {
                                "name": "Ethernet5",
                                "enabled": True,
                                "metric": 30,
                                "multi-topology-family": ["ipv4-unicast"],
                            },
                            {
                                "name": "Ethernet6",
                                "enabled": True,
                                "ipv6-metric": 70,
                                "multi-topology-family": ["ipv6-unicast"],
                            },
                        ],
                    }
                ]
            },
        )

    if platform != "nxos":
        return

    feature = {"config": {"nxos-feature": ["isis"]}}
    net = "49.0001.0000.0000.0002.00"

    yield case(
        "isis-nxos-level-instance-complete",
        "feature isis\n"
        "router isis LAB\n"
        f" net {net}\n"
        " is-type level-2\n"
        " address-family ipv4 unicast",
        system=feature,
        routing={
            "isis-process": [
                {
                    "id": "LAB",
                    "profile": "nxos",
                    "net": [net],
                    "level": "level-2-only",
                    "address-family": ["ipv4-unicast"],
                }
            ]
        },
    )

    yield case(
        "isis-nxos-interface-attach-complete",
        "feature isis\n"
        "router isis LAB\n"
        f" net {net}\n"
        " address-family ipv4 unicast\n"
        "interface Ethernet1/24\n"
        " ip router isis LAB",
        interfaces={"interface": [{"name": "Ethernet1/24", "config": {"name": "Ethernet1/24"}}]},
        system=feature,
        routing={
            "isis-process": [
                {
                    "id": "LAB",
                    "profile": "nxos",
                    "net": [net],
                    "address-family": ["ipv4-unicast"],
                    "interface": [
                        {"name": "Ethernet1/24", "enabled": True, "activation-family": ["ipv4"]}
                    ],
                }
            ]
        },
    )

    yield case(
        "isis-nxos-ecmp-path-limit-complete",
        "feature isis\n"
        "router isis LAB\n"
        f" net {net}\n"
        " address-family ipv4 unicast\n"
        " maximum-paths 4",
        system=feature,
        routing={
            "isis-process": [
                {
                    "id": "LAB",
                    "profile": "nxos",
                    "net": [net],
                    "address-family": ["ipv4-unicast"],
                    "nxos-maximum-paths": 4,
                }
            ]
        },
    )

    yield case(
        "isis-nxos-interface-metric-complete",
        "feature isis\n"
        "router isis LAB\n"
        f" net {net}\n"
        " address-family ipv4 unicast\n"
        "interface Ethernet1/31\n"
        " ip router isis LAB\n"
        " isis metric 20 level-2",
        interfaces={"interface": [{"name": "Ethernet1/31", "config": {"name": "Ethernet1/31"}}]},
        system=feature,
        routing={
            "isis-process": [
                {
                    "id": "LAB",
                    "profile": "nxos",
                    "net": [net],
                    "address-family": ["ipv4-unicast"],
                    "interface": [
                        {
                            "name": "Ethernet1/31",
                            "enabled": True,
                            "activation-family": ["ipv4"],
                            "metric-level-2": 20,
                        }
                    ],
                }
            ]
        },
    )

    for name, command, fields in (
        ("always", "set-overload-bit always", {"overload-mode": "always"}),
        (
            "startup-timer",
            "set-overload-bit on-startup 30",
            {"overload-mode": "on-startup", "overload-seconds": 30},
        ),
        (
            "startup-wait-for-bgp",
            "set-overload-bit on-startup wait-for bgp 64512",
            {"overload-mode": "on-startup", "nxos-overload-wait-for-bgp-as": 64512},
        ),
    ):
        yield case(
            f"isis-nxos-overload-{name}-complete",
            f"feature isis\nrouter isis LAB\n net {net}\n address-family ipv4 unicast\n {command}",
            system=feature,
            routing={
                "isis-process": [
                    {
                        "id": "LAB",
                        "profile": "nxos",
                        "net": [net],
                        "address-family": ["ipv4-unicast"],
                        **fields,
                    }
                ]
            },
        )
