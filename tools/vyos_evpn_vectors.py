"""Ethernet segment declarations with independent model expectations."""


def vectors(platform, case):
    if platform != "vyos":
        return

    def bond(label, name, native, expected):
        values = {
            "mode": "802.3ad",
            "bond-member": [{"interface": "eth1"}],
            "evpn-mh": expected,
        }
        return case(
            "vyos-evpn-mh-bond-" + label,
            "\n".join(
                f"set interfaces bonding {name} {command}"
                for command in ("mode 802.3ad", "member interface eth1", *native)
            ),
            interfaces={
                "interface": [{"name": name, "config": {"name": name, "vyos-bonding": values}}]
            },
        )

    yield bond(
        "numeric-esi",
        "bond0",
        ["evpn es-id 42", "evpn es-sys-mac 02:01:01:01:01:01", "evpn es-df-pref 10"],
        {"es-id": 42, "es-sys-mac": "02:01:01:01:01:01", "es-df-pref": 10},
    )
    yield bond(
        "explicit-esi",
        "bond42",
        ["evpn es-id 00:11:22:33:44:55:66:77:88:99"],
        {"es-id": "00:11:22:33:44:55:66:77:88:99"},
    )
    yield bond("uplink", "bond7", ["evpn uplink"], {"uplink": True})
    yield bond(
        "df-high",
        "bond42",
        ["evpn es-df-pref 65535", "evpn es-sys-mac 02:ab:00:00:00:01", "evpn es-id 1"],
        {"es-id": 1, "es-sys-mac": "02:ab:00:00:00:01", "es-df-pref": 65535},
    )
    yield bond(
        "df-low",
        "bond42",
        ["evpn es-id 65535", "evpn es-sys-mac 02:00:00:00:00:fe", "evpn es-df-pref 1"],
        {"es-id": 65535, "es-sys-mac": "02:00:00:00:00:fe", "es-df-pref": 1},
    )
    yield bond(
        "explicit-df",
        "bond3",
        ["evpn es-id 00:11:22:33:44:55:66:77:88:a9", "evpn es-df-pref 120"],
        {"es-id": "00:11:22:33:44:55:66:77:88:a9", "es-df-pref": 120},
    )
