"""Independent complete-context vectors for documented VyOS QoS variants."""


def vectors(platform, case):
    if platform != "vyos":
        return

    yield case(
        "vyqueue-cake-complete-options",
        "set qos policy cake WAN bandwidth 70%\n"
        "set qos policy cake WAN flow-isolation dual-src-host\n"
        "set qos policy cake WAN flow-isolation-nat\n"
        "set qos policy cake WAN rtt 75\n"
        "set qos policy cake WAN ack-filter aggressive\n"
        "set qos interface eth0 egress WAN",
        **{
            "vyos-qos": {
                "profile": "vyos",
                "policy": [
                    {
                        "name": "WAN",
                        "kind": "cake",
                        "bandwidth": "70%",
                        "flow-isolation": "dual-src-host",
                        "flow-isolation-nat": True,
                        "rtt-ms": 75,
                        "ack-filter": "aggressive",
                    }
                ],
                "vyos-qos-binding": [{"interface": "eth0", "direction": "egress", "policy": "WAN"}],
            }
        },
    )
    yield case(
        "vyqueue-fair-queue-default-policy",
        "set qos policy fair-queue SFQ\nset qos interface eth2 egress SFQ",
        **{
            "vyos-qos": {
                "profile": "vyos",
                "policy": [{"name": "SFQ", "kind": "fair-queue"}],
                "vyos-qos-binding": [{"interface": "eth2", "direction": "egress", "policy": "SFQ"}],
            }
        },
    )
    yield case(
        "vyqueue-priority-class-seven-dscp",
        "set qos policy priority-queue OUT default queue-type drop-tail\n"
        "set qos policy priority-queue OUT class 7 match VOICE ipv6 dscp EF\n"
        "set qos policy priority-queue OUT class 7 queue-type fair-queue\n"
        "set qos interface eth1 egress OUT",
        **{
            "vyos-qos": {
                "profile": "vyos",
                "policy": [
                    {
                        "name": "OUT",
                        "kind": "priority-queue",
                        "default-queue-type": "drop-tail",
                        "vyos-qos-class": [
                            {
                                "id": 7,
                                "vyos-qos-match": [
                                    {
                                        "name": "VOICE",
                                        "family": "ipv6",
                                        "field": "dscp",
                                        "value": "EF",
                                    }
                                ],
                                "queue-type": "fair-queue",
                            }
                        ],
                    }
                ],
                "vyos-qos-binding": [{"interface": "eth1", "direction": "egress", "policy": "OUT"}],
            }
        },
    )
