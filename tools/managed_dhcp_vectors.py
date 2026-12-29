"""Hand-derived typed cases for managed IOS XE SD-WAN DHCPv6 server pools."""


def vectors(platform, case):
    if platform != "iosxe_sdwan":
        return
    relay_port = "GigabitEthernet3"
    for label, vpn, servers in (
        ("vpn-1", "1", ["192.0.2.53"]),
        ("vpn-25-multiple", "25", ["192.0.2.53", "192.0.2.54"]),
        ("vpn-511", "511", ["198.51.100.53"]),
        ("vpn-513", "513", ["198.51.100.54"]),
        ("vpn-65530", "65530", ["203.0.113.53"]),
    ):
        native = (
            f"interface {relay_port}\n vrf forwarding {vpn}\n"
            " ip address 192.0.2.1 255.255.255.0\n"
            + "".join(f" ip helper-address {server}\n" for server in servers)
        )
        yield case(
            "medhcp4-helper-" + label,
            native,
            interfaces={
                "interface": [
                    {
                        "name": relay_port,
                        "config": {
                            "name": relay_port,
                            "vrf": vpn,
                            "address": ["192.0.2.1/24"],
                        },
                    }
                ]
            },
            **{
                "dhcp-relay": {
                    "relay": [
                        {
                            "profile": platform,
                            "kind": "udp-broadcast-helper",
                            "interface": relay_port,
                            "family": "ipv4",
                            "servers": servers,
                            "interface-vrf": vpn,
                        }
                    ]
                }
            },
        )
    port = "GigabitEthernet2"
    for name, pool, vpn, options in (
        (
            "stateless-options",
            "MEDHCP6-25",
            "25",
            " dns-server 2001:db8::53\n domain-name example.com",
        ),
        (
            "stateful-address",
            "MEDHCP6-26",
            "26",
            " address prefix 2001:db8:26::/64 lifetime 3600 1800\n dns-server 2001:db8::54",
        ),
    ):
        addr = f"2001:db8:{vpn}::1/64"
        native = (
            f"interface {port}\n vrf forwarding {vpn}\n ipv6 address {addr}\n"
            f" ipv6 dhcp server {pool}\nipv6 dhcp pool {pool}\n{options}\n"
        )
        row = {
            "profile": platform,
            "name": pool,
            "dns-server": ["2001:db8::53" if vpn == "25" else "2001:db8::54"],
            "interfaces": [port],
            "service-vpn": vpn,
        }
        if vpn == "25":
            row["domain-name"] = "example.com"
        else:
            row["mode"] = "stateful"
            row["address-prefix"] = [
                {
                    "prefix": f"2001:db8:{vpn}::/64",
                    "valid-lifetime": 3600,
                    "preferred-lifetime": 1800,
                }
            ]
        yield case(
            "medhcp6-" + name,
            native,
            interfaces={
                "interface": [
                    {"name": port, "config": {"name": port, "vrf": vpn, "address": [addr]}}
                ]
            },
            dhcpv6={"server-pool": [row]},
        )
