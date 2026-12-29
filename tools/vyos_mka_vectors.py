"""Secret-free VyOS MACsec AES-256 vectors with independent model oracles."""


def vectors(platform, case):
    if platform != "vyos":
        return

    prefix = "set interfaces macsec macsec9 "

    yield case(
        "vymka-mka-256",
        "\n".join(
            prefix + command
            for command in (
                "source-interface eth9",
                "security cipher gcm-aes-256",
                "security encrypt",
                "security mka cak '${LAB_CAK_256_HEX}'",
                "security mka ckn '${LAB_CKN_64_HEX}'",
                "security mka priority 32",
                "security replay-window 64",
            )
        ),
        interfaces={
            "interface": [
                {
                    "name": "macsec9",
                    "config": {
                        "name": "macsec9",
                        "vyos-macsec": {
                            "source-interface": "eth9",
                            "cipher": "gcm-aes-256",
                            "encrypt": True,
                            "mka-cak-256-template": True,
                            "mka-ckn-template": True,
                            "mka-priority": 32,
                            "replay-window": 64,
                        },
                    },
                }
            ]
        },
    )

    yield case(
        "vymka-static-256",
        "\n".join(
            prefix + command
            for command in (
                "source-interface eth9",
                "security cipher gcm-aes-256",
                "security static key '${LAB_SAK_256_HEX}'",
                "security static peer PEER mac 02:00:00:00:00:09",
                "security static peer PEER key '${LAB_PEER_SAK_256_HEX}'",
            )
        ),
        interfaces={
            "interface": [
                {
                    "name": "macsec9",
                    "config": {
                        "name": "macsec9",
                        "vyos-macsec": {
                            "source-interface": "eth9",
                            "cipher": "gcm-aes-256",
                            "static-tx-256-template": True,
                            "static-peer": [
                                {
                                    "name": "PEER",
                                    "mac": "02:00:00:00:00:09",
                                    "static-rx-256-template": True,
                                }
                            ],
                        },
                    },
                }
            ]
        },
    )
