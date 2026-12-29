"""Hand-authored oracles for provisioning, guest networking, events and XR SID scopes."""


def vectors(platform, case):
    def provisioning(label, native, **details):
        return case(
            "provision-" + label, native, **{"cisco-provisioning": {"profile": platform, **details}}
        )

    def hosting(label, native, **details):
        return case(
            "hostapp-" + label, native, **{"cisco-app-hosting": {"profile": platform, **details}}
        )

    def events(label, native, **details):
        return case(
            "eventreg-" + label, native, **{"event-registration": {"profile": platform, **details}}
        )

    if platform == "iosxr":
        for name, user, seconds in [
            ("health.tcl", "lab.user", None),
            ("link-down.tcl", "operator", 900),
            ("monitor.tcl", "LAB-EEM", "infinite"),
        ]:
            row = {"basename": name, "username": user, "type": "user"}
            native = f"event manager policy {name} username {user}"
            if seconds is not None:
                native += f" persist-time {seconds}"
                row["persist-time"] = seconds
            yield events(name[:-4], native + " type user", **{"eem-policy": [row]})
    if platform == "eos":
        for label, native, targets in [
            (
                "crash",
                "management file-systems\n nfs crash:",
                {"crash": {"directory-reference": "unresolved"}},
            ),
            (
                "flash",
                "management file-systems nfs flash: /exports/flash",
                {"flash": {"directory": "/exports/flash"}},
            ),
            (
                "all",
                "management file-systems\n nfs crash: /exports/crash\n nfs file: /exports/files\n nfs flash: /exports/flash",
                {
                    "crash": {"directory": "/exports/crash"},
                    "file": {"directory": "/exports/files"},
                    "flash": {"directory": "/exports/flash"},
                },
            ),
        ]:
            yield case(
                "filesvc-" + label,
                native,
                **{"eos-file-systems": {"profile": "eos", "nfs": targets}},
            )
        for label, trigger, fields in [
            ("boot", "onboot", {"trigger": "onboot"}),
            (
                "link",
                "on-intf ethernet 4 operstatus",
                {"trigger": "interface-operstatus", "interface": 4, "delay": 60},
            ),
            (
                "immediate",
                "on-intf ethernet 1 operstatus",
                {"trigger": "interface-operstatus", "interface": 1, "delay": 0},
            ),
        ]:
            row = {"name": "LAB-EVENT", "action": "echo", "message": "LAB_EVENT", **fields}
            native = "event-handler LAB-EVENT\n action bash echo LAB_EVENT\n trigger " + trigger
            if "delay" in row:
                native += f"\n delay {row['delay']}"
            yield events(label, native, **{"event-handler": [row]})
    if platform == "ios":
        for label, file in [("network", "network-confg"), ("subdirectory", "branch/edge-01.cfg")]:
            yield provisioning(
                label,
                f"service config\nboot network tftp://192.0.2.201/{file}",
                autoinstall={
                    "service-config": True,
                    "tftp-server": "192.0.2.201",
                    "filename": file,
                },
            )
    if platform == "nxos":
        for mode in [True, False]:
            yield provisioning(
                "poap-" + ("enable" if mode else "remove"),
                ("" if mode else "no ") + "boot poap enable",
                **{"perpetual-poap": mode},
            )
        feature = {"feature-app-hosting": True}
        yield hosting(
            "management",
            "feature app-hosting\napp-hosting appid observer\n app-vnic management guest-interface 0",
            application=[{"id": "observer", "vnic": {"type": "management", "guest-interface": 0}}],
            **feature,
            **{"host-bridge": []},
        )
        for n, keyword in [(1, False), (8, True)]:
            bridge = {"id": n, "address": "192.0.2.1/30"}
            vnic = {
                "type": "bridge",
                "guest-interface": 0,
                "bridge": n,
                "guest-ip-address": "192.0.2.2/30",
                "default-gateway": "192.0.2.1",
            }
            if keyword:
                vnic["gateway-keyword"] = True
                bridge["vrf"] = "LAB"
            yield hosting(
                f"bridge-{n}",
                f"feature app-hosting\napp-hosting bridge {n}\n ip address 192.0.2.1/30"
                + ("\n vrf member LAB" if keyword else "")
                + "\napp-hosting appid observer\n app-vnic "
                + ("gateway " if keyword else "")
                + f"bridge {n} guest-interface 0"
                + "\n  guest-ipaddress 192.0.2.2/30\n app-default-gateway 192.0.2.1 guest-interface 0",
                application=[{"id": "observer", "vnic": vnic}],
                **feature,
                **{"host-bridge": [bridge]},
            )
    if platform == "iosxe":
        primary = {"role": "primary", "family": "host", "server": "enroll.example.net"}
        backup = {
            "role": "backup",
            "family": "ipv6",
            "server": "2001:db8:47::3",
            "port": 443,
            "source-interface": "GigabitEthernet1",
            "local-trustpoint": "LAB-SELF",
            "remote-trustpoint": "LAB-CA",
        }
        lines = "pnp profile EDGE\n transport https host enroll.example.net"
        for label, rows, text in [
            ("host", [primary], lines),
            (
                "backup",
                [primary, backup],
                lines
                + "\n backup transport https ipv6 2001:db8:47::3 port 443 source GigabitEthernet 1 localcert LAB-SELF remotecert LAB-CA",
            ),
            (
                "literal",
                [{"role": "primary", "family": "ipv4", "server": "192.0.2.44", "port": 8443}],
                "pnp profile EDGE\n transport https ipv4 192.0.2.44 port 8443",
            ),
        ]:
            yield provisioning(
                "pnp-" + label, text, **{"pnp-profile": [{"name": "EDGE", "https": rows}]}
            )
        yield provisioning(
            "cns-host",
            "cns config initial bootstrap.example.net encrypt 443 syntax-check no-persist",
            **{
                "cns-initial": {
                    "family": "host",
                    "server": "bootstrap.example.net",
                    "encrypt": True,
                    "port": 443,
                    "syntax-check": True,
                    "no-persist": True,
                }
            },
        )
        yield provisioning(
            "cns-ipv4",
            "cns config initial 192.0.2.20 syntax-check",
            **{"cns-initial": {"family": "ipv4", "server": "192.0.2.20", "syntax-check": True}},
        )
        for label, addr in [("management", False), ("address", True)]:
            vnic = {"guest-interface": 0}
            native = "app-hosting appid LAB-APP\n app-vnic management guest-interface 0"
            if addr:
                vnic.update({"ip-address": "192.0.2.10", "netmask": "255.255.255.0"})
                native += "\n  guest-ipaddress 192.0.2.10 netmask 255.255.255.0"
            yield hosting(label, native, application=[{"id": "LAB-APP", "management-vnic": vnic}])
    if platform == "iosxr":
        for limit in [None, 1, 25]:
            options = {"peer": {"active": "192.0.2.5/30", "standby": "192.0.2.6/30"}}
            lines = "appmgr\n peer active 192.0.2.5 255.255.255.252\n peer standby 192.0.2.6/30"
            if limit:
                options["memory-limit-percent"] = limit
                lines += f"\nappmgr resources containers limit memory {limit}"
            yield hosting(f"peer-{limit or 'pair'}", lines, **options)
        for first, last in [(15000, 15999), (30000, 32047)]:
            yield case(
                f"xrsid-srlb-{first}",
                f"segment-routing local-block {first} {last}",
                **{
                    "xr-segment": {
                        "profile": "iosxr",
                        "srgb": [],
                        "isis": [],
                        "locator": [],
                        "segment-list": [],
                        "policy": [],
                        "srlb": {"first": first, "last": last},
                    }
                },
            )
        for adjacency in (False, True):
            loop = "Loopback0"
            link = "TenGigE0/0/0/1"
            scope = {"instance": "CORE", "family": "ipv4"}
            ports = [{"name": loop, "config": {"name": loop, "address": ["192.0.2.1/32"]}}]
            bindings = [{"name": loop, "enabled": True, "address-family": ["ipv4-unicast"]}]
            sid = {
                "xr-prefix-sid": [
                    {
                        **scope,
                        "interface": loop,
                        "kind": "index",
                        "value": 101,
                        "algorithm": 0,
                        "algorithm-configured": False,
                        "n-flag-clear": False,
                        "explicit-null": False,
                        "php-disable": False,
                    }
                ],
                "adjacency-sid": [],
                "mapping-server": [],
                "mapping-advertisement": [],
            }
            native = (
                "segment-routing global-block 16000 23999\n"
                "interface Loopback0\n ipv4 address 192.0.2.1 255.255.255.255\n"
            )
            if adjacency:
                native = "segment-routing local-block 15000 15999\n" + native
                ports.append(
                    {"name": link, "config": {"name": link, "address": ["198.51.100.1/30"]}}
                )
                bindings.append(
                    {
                        "name": link,
                        "enabled": True,
                        "network-type": "point-to-point",
                        "address-family": ["ipv4-unicast"],
                    }
                )
                sid["adjacency-sid"].append(
                    {**scope, "interface": link, "kind": "index", "value": 32, "protected": True}
                )
                native += "interface TenGigE0/0/0/1\n ipv4 address 198.51.100.1 255.255.255.252\n"
            native += (
                "router isis CORE\n net 49.0001.0000.0000.0101.00\n"
                " address-family ipv4 unicast\n  metric-style wide\n  segment-routing mpls sr-prefer\n"
                " interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 101"
            )
            if adjacency:
                native += (
                    "\n interface TenGigE0/0/0/1\n  point-to-point\n"
                    "  address-family ipv4 unicast\n   adjacency-sid index 32 protected"
                )
            yield case(
                "xrsid-adjacency" if adjacency else "xrsid-loopback",
                native,
                interfaces={"interface": ports},
                routing={
                    "isis-process": [
                        {
                            "id": "CORE",
                            "profile": "iosxr",
                            "net": ["49.0001.0000.0000.0101.00"],
                            "address-family": ["ipv4-unicast"],
                            "metric-style": "wide",
                            "interface": bindings,
                        }
                    ]
                },
                **{
                    "xr-segment": {
                        "profile": "iosxr",
                        "isis": [{**scope, "sr-mpls": True, "sr-prefer": True}],
                        "srgb": [{"first": 16000, "last": 23999}],
                        **({"srlb": {"first": 15000, "last": 15999}} if adjacency else {}),
                        "locator": [],
                        "segment-list": [],
                        "policy": [],
                        "sid": sid,
                    }
                },
            )
        for family, prefix in [("ipv4", "198.51.100.0/32"), ("ipv6", "2001:db8:73::/128")]:
            mapped = {"family": family, "prefix": prefix, "first-sid": 4096, "range": 32}
            yield case(
                "xrsid-mapping-" + family,
                f"segment-routing\n mapping-server\n  prefix-sid-map\n   address-family {family}\n    {prefix} 4096 range 32",
                **{
                    "xr-segment": {
                        "profile": "iosxr",
                        "isis": [],
                        "locator": [],
                        "srgb": [],
                        "segment-list": [],
                        "policy": [],
                        "sid": {
                            "xr-prefix-sid": [],
                            "adjacency-sid": [],
                            "mapping-advertisement": [],
                            "mapping-server": [mapped],
                        },
                    }
                },
            )
