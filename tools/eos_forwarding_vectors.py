"""Independent synthetic vectors for EOS MACsec L2 protocol forwarding."""


def vectors(platform, case):
    if platform != "eos":
        return
    for label, interface in (("ethernet", "Ethernet1/1"), ("subinterface", "Ethernet2/1.100")):
        name = "LAB-MACSEC-FWD"
        native = (
            "l2-protocol\n"
            f"   forwarding profile {name}\n"
            "      macsec tagged forward\n"
            f"interface {interface}\n"
            f"   l2-protocol forwarding profile {name}"
        )
        model = {
            "profile": "eos",
            "forwarding-profile": {
                "name": name,
                "macsec-frame": {"tagging": "tagged", "action": "forward"},
            },
            "attachment": {"interface": interface, "profile": name},
        }
        yield case(
            "l2fwd-" + label,
            native,
            interfaces={"interface": [{"name": interface, "config": {"name": interface}}]},
            **{"eos-l2-forwarding": model},
        )
