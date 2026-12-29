"""Independent expected data for reverse-path validation and VyOS MAC controls."""

from __future__ import annotations

from itertools import product


def vectors(platform, case):
    def interface(label, name, commands, settings, **extra):
        cfg = {"name": name, **extra}
        if settings:
            cfg["urpf"] = {"profile": platform, **settings}
        return case(label, commands, interfaces={"interface": [{"name": name, "config": cfg}]})

    if platform == "vyos":
        for seconds in (0, 10, 300, 600, 1_000_000):
            yield interface(
                f"bridgeage-vyos-{seconds}",
                "br50",
                f"set interfaces bridge br50 aging {seconds}",
                {},
                **{"vyos-bridge": {"aging": seconds}},
            )
        for limit in (1, 65536, 4194304, 4294967295):
            yield case(
                f"vppmac-vyos-{limit}",
                f"set vpp settings resource-allocation mac-limit {limit}",
                **{"vyos-vpp": {"profile": "vyos", "mac-limit": limit}},
            )
        modes = {"strict": "strict", "loose": "loose", "disable": "disabled"}
        for a, b in product(modes, repeat=2):
            names = {"ipv4": modes[a], "ipv6": modes[b]}
            yield case(
                f"urpf-vyos-global-{a}-{b}",
                f"set firewall global-options source-validation {a}\nset firewall global-options ipv6-source-validation {b}",
                **{"vyos-source-validation": {"profile": "vyos", **names}},
            )
            for tagged in (False, True):
                suffix = " vif 101" if tagged else ""
                name = "eth0.101" if tagged else "eth0"
                port = "set interfaces ethernet eth0" + suffix
                yield interface(
                    f"urpf-vyos-{name}-{a}-{b}",
                    name,
                    f"{port} ip source-validation {a}\n{port} ipv6 source-validation {b}",
                    {family: {"mode": mode} for family, mode in names.items()},
                    **({"dot1q": {"outer-id": 101}} if tagged else {}),
                )
        return

    ports = {
        "ios": "GigabitEthernet0/1",
        "iosxe": "GigabitEthernet1",
        "iosxr": "GigabitEthernet0/0/0/0",
        "nxos": "Ethernet1/1",
        "eos": "Ethernet1",
    }
    if platform not in ports:
        return
    name = ports[platform]
    for af in ("ipv4", "ipv6"):
        prefix = "ip" if af == "ipv4" and platform != "iosxr" else af
        cmd = f"interface {name}\n {prefix} verify unicast source reachable-via "
        for keyword, mode in (("rx", "strict"), ("any", "loose")):
            forms = [("base", "", {})]
            if (
                platform == "ios"
                or platform == "iosxe"
                and af == "ipv6"
                or platform == "eos"
                and mode == "strict"
                or platform != "eos"
                and mode == "loose"
            ):
                forms.append(("default", " allow-default", {"allow-default": True}))
            if af == "ipv6" and platform in {"ios", "iosxe"}:
                forms.append(("name", " RPF-V6", {"access-list": "RPF-V6"}))
            if platform == "ios":
                forms.append(("self", " allow-self-ping", {"allow-self-ping": True}))
                if af == "ipv4":
                    forms.append(("acl", " 2010", {"access-list": "2010"}))
                    if mode == "strict":
                        forms.append(
                            (
                                "mac",
                                " l2-src allow-default 10",
                                {"l2-src": True, "allow-default": True, "access-list": "10"},
                            )
                        )
            for label, suffix, opts in forms:
                yield interface(
                    f"urpf-{platform}-{af}-{mode}-{label}",
                    name,
                    cmd + keyword + suffix,
                    {af: {"mode": mode, **opts}},
                )
