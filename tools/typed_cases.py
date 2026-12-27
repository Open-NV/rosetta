"""Generate deterministic test vectors independently of Rosetta's production renderer."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet2",
    "nxos": "Ethernet1/1",
    "iosxr": "GigabitEthernet0/0/0/0",
    "eos": "Ethernet1",
    "sonic": "Ethernet0",
    "vyos": "eth0",
}


def vectors(platform):
    port = PORTS[platform]
    xr = platform == "iosxr"
    managed = platform == "iosxe_sdwan"
    ios = platform in {"ios", "iosxe", "iosxe_sdwan"}

    def case(case_id, native, **expected):
        if isinstance(native, dict):
            native = json.dumps(native, sort_keys=True, indent=2)
        return {
            "id": case_id,
            "native": native + "\n",
            "expected": {"opennv-rosetta:device": expected},
        }

    def choose(cli, vyos, sonic):
        return {"vyos": vyos, "sonic": sonic}.get(platform, cli)

    def iface(case_id, body, y, db, **cfg):
        return case(
            case_id,
            choose(f"interface {port}\n {body}\n!", f"set interfaces ethernet eth0 {y}", db),
            interfaces={"interface": [{"name": port, "config": {"name": port, **cfg}}]},
        )

    if platform in {"iosxe", "iosxr", "nxos", "sonic", "eos"}:
        binding = {"policy": "LAB-MACSEC"}
        if platform in {"iosxe", "iosxr", "nxos"}:
            binding["key-chain"] = "LAB-MKA"
        samples = {
            "iosxe": "mka policy LAB-MACSEC\n mka pre-shared-key key-chain LAB-MKA\n macsec network-link",
            "nxos": "macsec keychain LAB-MKA policy LAB-MACSEC",
            "iosxr": "macsec psk-keychain LAB-MKA policy LAB-MACSEC",
            "eos": "mac security profile LAB-MACSEC",
        }
        if platform == "iosxe":
            binding["network-link"] = True
        yield iface(
            "macsec-binding",
            samples.get(platform, ""),
            "",
            {"PORT": {port: {"macsec": "LAB-MACSEC"}}},
            macsec=binding,
        )
        if xr:
            yield iface(
                "macsec-fallback",
                "macsec psk-keychain LAB-MKA fallback-key-chain LAB-NEXT policy LAB-MACSEC",
                "",
                {},
                macsec={**binding, "fallback-key-chain": "LAB-NEXT"},
            )
    for name in ("edge-01", "SITE2", "a9"):
        yield case(
            "hostname-" + name,
            choose(
                "system\n host-name " + name if managed else "hostname " + name,
                "set system host-name '" + name + "'",
                {"DEVICE_METADATA": {"localhost": {"hostname": name}}},
            ),
            system={"config": {"hostname": name}},
        )
    for addr in ("192.0.2.123", "2001:db8::123"):
        yield case(
            "ntp-" + str(6 if ":" in addr else 4),
            choose(
                ("ntp\n server " if xr else "ntp server ") + addr,
                "set service ntp server '" + addr + "'",
                {"NTP_SERVER": {addr: {}}},
            ),
            system={"config": {"ntp-server": [addr]}},
        )
    for mtu in (1500, 9000, 9216):
        yield iface(
            "mtu-" + str(mtu),
            f"mtu {mtu}",
            f"mtu '{mtu}'",
            {"PORT": {port: {"mtu": str(mtu)}}},
            mtu=mtu,
        )
    for i, description in enumerate(
        ("Lab transit uplink", "EDGE_to_CORE-02", "Transit: rack A / patch 7")
    ):
        yield iface(
            "description-" + str(i),
            "description " + description,
            f"description '{description}'",
            {"PORT": {port: {"description": description}}},
            description=description,
        )
    for enabled in (False, True):
        if platform == "vyos" and enabled:
            continue
        yield iface(
            "enabled-" + str(enabled).lower(),
            "no shutdown" if enabled else "shutdown",
            "disable",
            {"PORT": {port: {"admin_status": "up" if enabled else "down"}}},
            enabled=enabled,
        )
    for address, mask in [
        ("192.0.2.1/24", "255.255.255.0"),
        ("198.51.100.0/31", "255.255.255.254"),
        ("203.0.113.8/32", "255.255.255.255"),
        ("2001:db8:1::1/64", ""),
        ("2001:db8::/127", ""),
    ]:
        prefix = address.split("/")[1]
        if not mask:
            cmd = f"ipv6 address {address}"
        elif ios or xr:
            cmd = ("ipv4" if xr else "ip") + " address " + address.split("/")[0] + " " + mask
        else:
            cmd = "ip address " + address
        yield iface(
            "address-" + prefix,
            cmd,
            f"address '{address}'",
            {"INTERFACE": {port: {}, port + "|" + address: {}}},
            address=[address],
        )
    vrf = "10" if managed else "VrfBlue"
    op = {
        "ios": "ip vrf forwarding",
        "iosxe": "vrf forwarding",
        "iosxe_sdwan": "vrf forwarding",
        "nxos": "vrf member",
    }.get(platform, "vrf")
    yield iface(
        "vrf", op + " " + vrf, "vrf " + vrf, {"INTERFACE": {port: {"vrf_name": vrf}}}, vrf=vrf
    )
    if platform in {"ios", "iosxe", "eos", "nxos", "sonic"}:
        for vid in (10, 110, 4094):
            vlan_name = f"LAB_{vid}"
            yield case(
                f"vlan-{vid}",
                choose(
                    f"vlan {vid}\n name {vlan_name}",
                    "",
                    {"VLAN": {f"Vlan{vid}": {"vlanid": str(vid), "alias": vlan_name}}},
                ),
                vlans={"vlan": [{"vlan-id": vid, "config": {"vlan-id": vid, "name": vlan_name}}]},
            )
            if platform != "sonic":
                yield iface(
                    f"access-{vid}",
                    f"switchport mode access\n switchport access vlan {vid}",
                    "",
                    {},
                    mode="access",
                    **{"access-vlan": vid},
                )
        if platform != "sonic":
            yield iface("trunk", "switchport mode trunk", "", {}, mode="trunk")
            for scenario, commands, allowed in (
                ("all", "all", "all"),
                ("none", "none", "none"),
                ("range", "10-12,20,30-31", "10-12,20,30-31"),
                ("sort", "100,4,10,5-9", "4-10,100"),
                ("except", "except 2-3,5-4094", "1,4"),
                ("empty-add", "none\n switchport trunk allowed vlan add 120,130", "120,130"),
                ("all-remove", "all\n switchport trunk allowed vlan remove 2-4093", "1,4094"),
                (
                    "edits",
                    "5-10\n switchport trunk allowed vlan add 20-23\n switchport trunk allowed vlan remove 6,22",
                    "5,7-10,20-21,23",
                ),
            ):
                yield iface(
                    "trunk-" + scenario,
                    "switchport mode trunk\n switchport trunk native vlan 120\n switchport trunk allowed vlan "
                    + commands,
                    "",
                    {},
                    mode="trunk",
                    **{"native-vlan": 120, "trunk-allowed": allowed},
                )
            for mode in ("active", "passive", "on"):
                yield iface(
                    "bundle-" + mode,
                    "channel-group 7 mode " + mode,
                    "",
                    {},
                    **{"channel-group": {"id": 7, "mode": mode}},
                )
            if platform in {"ios", "iosxe", "nxos"}:
                yield iface(
                    "edge",
                    "spanning-tree port type edge"
                    if platform == "nxos"
                    else "spanning-tree portfast",
                    "",
                    "",
                    **{"edge-port": True},
                )
            if platform == "nxos":
                for feature in (
                    "lacp",
                    "interface-vlan",
                    "vpc",
                    "bgp",
                    "ospf",
                    "macsec",
                    "telemetry",
                    "dhcp",
                    "lldp",
                    "nxapi",
                    "isis",
                    "bfd",
                    "ospfv3",
                ):
                    yield case(
                        "feature-" + feature,
                        "feature " + feature,
                        system={"config": {"nxos-feature": [feature]}},
                    )

    for n, (prefix, mask, hop) in enumerate(
        [
            ("0.0.0.0/0", "0.0.0.0", "192.0.2.1"),
            ("203.0.113.0/24", "255.255.255.0", "198.51.100.254"),
            ("::/0", "", "2001:db8::1"),
            ("2001:db8:1::/64", "", "2001:db8::2"),
        ]
    ):
        version = 4 if mask else 6
        if xr:
            cmd = f"router static\n address-family ipv{version} unicast\n  {prefix} {hop}"
        elif mask and ios:
            cmd = f"ip route {prefix.split('/')[0]} {mask} {hop}"
        else:
            cmd = ("ip" if mask else "ipv6") + f" route {prefix} {hop}"
        yield case(
            "static-" + str(n),
            choose(
                cmd,
                "set protocols static "
                + ("route" if mask else "route6")
                + f" {prefix} next-hop {hop}",
                {"STATIC_ROUTE": {prefix: {"nexthop": hop}}},
            ),
            routing={"static-route": [{"prefix": prefix, "next-hop": hop}]},
        )
    for n, (local, peer, remote) in enumerate(
        [
            (64512, "192.0.2.2", 64513),
            (4200000000, "2001:db8::2", 4200000001),
            (64512, "203.0.113.99", 64512),
        ]
    ):
        cmd = (
            f"router bgp {local}\n "
            + ("bgp " if ios or xr else "")
            + "router-id 192.0.2.10\n neighbor "
            + peer
            + ("\n  " if xr or platform == "nxos" else " ")
            + f"remote-as {remote}"
        )
        vyos = f"set protocols bgp system-as {local}\nset protocols bgp parameters router-id '192.0.2.10'\nset protocols bgp neighbor {peer} remote-as '{remote}'"
        db = {
            "BGP_GLOBALS": {"default": {"local_asn": str(local), "router_id": "192.0.2.10"}},
            "BGP_NEIGHBOR": {"default|" + peer: {"asn": str(remote)}},
        }
        yield case(
            f"bgp-{n}",
            choose(cmd, vyos, db),
            routing={
                "bgp": {
                    "config": {"local-as": local, "router-id": "192.0.2.10"},
                    "neighbor": [{"address": peer, "config": {"remote-as": remote}}],
                }
            },
        )
    if managed:
        yield case(
            "system-identity",
            "system\n host-name edge1\n system-ip 192.0.2.5\n site-id 202\n organization-name LAB-NET",
            system={"config": {"hostname": "edge1"}},
            **{
                "sd-wan": {
                    "config": {
                        "system-ip": "192.0.2.5",
                        "site-id": 202,
                        "organization-name": "LAB-NET",
                    }
                }
            },
        )


def write():
    folder = ROOT / "fixtures" / "typed"
    folder.mkdir(parents=True, exist_ok=True)
    for platform in PORTS:
        (folder / f"{platform}.json").write_text(
            json.dumps(list(vectors(platform)), indent=2) + "\n"
        )


if __name__ == "__main__":
    write()
