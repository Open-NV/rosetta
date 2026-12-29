"""Synthetic IOS 15S FlowSpec iBGP route-reflector vectors."""


def vectors(platform, case):
    if platform != "ios":
        return

    for family, peer in (("ipv4", "192.0.2.2"), ("ipv6", "2001:db8::2")):
        native = (
            "router bgp 64512\n"
            f" neighbor {peer} remote-as 64512\n"
            f" address-family {family} flowspec\n"
            f"  neighbor {peer} activate\n"
            f"  neighbor {peer} route-reflector-client\n"
        )
        yield case(
            f"iosrr-{family}-ibgp-client",
            native,
            routing={
                "bgp": {
                    "config": {"local-as": 64512},
                    "neighbor": [{"address": peer, "config": {"remote-as": 64512}}],
                }
            },
            flowspec={
                "profile": "ios",
                "address-family": [
                    {"family": family, "neighbor": "global"},
                    {
                        "family": family,
                        "neighbor": peer,
                        "route-reflector-client": True,
                    },
                ],
            },
        )

    peers = ("192.0.2.2", "192.0.2.3")
    lines = ["router bgp 64512"] + [f" neighbor {p} remote-as 64512" for p in peers]
    families = []
    for af in ("ipv4", "ipv6"):
        lines.append(f" address-family {af} flowspec")
        families.append({"family": af, "neighbor": "global"})
        for peer in peers:
            lines.extend(
                [f"  neighbor {peer} activate", f"  neighbor {peer} route-reflector-client"]
            )
            families.append({"family": af, "neighbor": peer, "route-reflector-client": True})
        lines.append(" exit-address-family")
    yield case(
        "iosrr-dual-stack-two-clients",
        "\n".join(lines),
        routing={
            "bgp": {
                "config": {"local-as": 64512},
                "neighbor": [{"address": p, "config": {"remote-as": 64512}} for p in peers],
            }
        },
        flowspec={"profile": "ios", "address-family": families},
    )
