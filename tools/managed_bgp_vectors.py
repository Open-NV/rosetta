"""cEdge service-VRF BGP redistribution vectors for typed-case generation."""


def vectors(platform, case):
    if platform != "iosxe_sdwan":
        return

    def vector(case_id, commands, **fields):
        native = (
            "router bgp 64520\n"
            " address-family ipv4 unicast vrf 10\n"
            + "".join(f"  redistribute {command}\n" for command in commands)
            + " exit-address-family"
        )
        family = {
            "profile": "iosxe_sdwan",
            "vrf": "10",
            "name": "ipv4-unicast",
            **fields,
        }
        return case(
            case_id,
            native,
            routing={
                "bgp": {
                    "config": {"local-as": 64520},
                    "vrf-afi-safi": [family],
                }
            },
        )

    yield vector(
        "mebgp-service-vrf-redistribution-all",
        ["connected", "omp", "static"],
        **{
            "redistribute-connected": True,
            "redistribute-omp": True,
            "redistribute-static": True,
        },
    )
    yield vector(
        "mebgp-service-vrf-redistribution-connected",
        ["connected"],
        **{"redistribute-connected": True},
    )
    yield vector(
        "mebgp-service-vrf-redistribution-static",
        ["static"],
        **{"redistribute-static": True},
    )
