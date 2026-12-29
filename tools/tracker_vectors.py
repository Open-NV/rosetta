"""Independent IOS XE SD-WAN endpoint tracker configuration vectors."""


def vectors(platform, case):
    if platform != "iosxe_sdwan":
        return
    rows = (
        ("metrack-endpoint-ip", "ICMP", "192.0.2.53", 100, 20, 1),
        ("metrack-endpoint-tcp-443", "HTTPS", "192.0.2.54 tcp 443", 250, 30, 2),
        ("metrack-endpoint-tcp-10001", "APP", "198.51.100.20 tcp 10001", 1000, 600, 10),
        ("metrack-endpoint-udp-53", "DNS", "192.0.2.55 udp 53", 300, 60, 3),
    )
    for identifier, name, endpoint, threshold, interval, multiplier in rows:
        native = (
            f"endpoint-tracker {name}\n"
            " tracker-type static-route\n"
            f" endpoint-ip {endpoint}\n"
            f" threshold {threshold}\n"
            f" interval {interval}\n"
            f" multiplier {multiplier}\n"
            f"track {name} endpoint-tracker\n"
        )
        parts = endpoint.split()
        model = {
            "name": name,
            "tracker-type": "static-route",
            "endpoint-ip": parts[0],
            "threshold": threshold,
            "interval": interval,
            "multiplier": multiplier,
            "tracked": True,
        }
        if len(parts) == 3:
            model.update({"protocol": parts[1], "port": int(parts[2])})
        yield case(
            identifier,
            native,
            **{"sd-wan": {"endpoint-tracker": [model]}},
        )

    name = "ROUTE-TCP"
    native = (
        f"endpoint-tracker {name}\n"
        " tracker-type static-route\n"
        " endpoint-ip 192.0.2.66 tcp 443\n"
        " threshold 200\n interval 20\n multiplier 3\n"
        f"track {name} endpoint-tracker\n"
        "ip route vrf 101 198.51.100.0 255.255.255.0 192.0.2.1 10 track name ROUTE-TCP\n"
    )
    yield case(
        "metrack-route-tcp-vpn-101",
        native,
        **{
            "sd-wan": {
                "endpoint-tracker": [
                    {
                        "name": name,
                        "tracker-type": "static-route",
                        "endpoint-ip": "192.0.2.66",
                        "protocol": "tcp",
                        "port": 443,
                        "threshold": 200,
                        "interval": 20,
                        "multiplier": 3,
                        "tracked": True,
                    }
                ]
            },
            "routing": {
                "vrf-static-route": [
                    {
                        "vrf": "101",
                        "prefix": "198.51.100.0/24",
                        "next-hop": "192.0.2.1",
                        "distance": 10,
                        "tracker": name,
                        "profile": "iosxe_sdwan",
                    }
                ]
            },
        },
    )
