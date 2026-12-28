"""IPv6 OSPF process and interface forms, with explicit platform and address-family scope."""

from __future__ import annotations

import re
from ipaddress import IPv4Address

from .model import ConfigError, ip
from .ospf import area, insert, process_name

LEGACY = {"ios", "iosxe", "eos"}
AF = {"iosxe", "iosxe_sdwan", "nxos", "iosxr"}
INTERFACE = {
    "ios": ("ipv6 ospf",),
    "iosxe": ("ipv6 ospf", "ospfv3"),
    "iosxe_sdwan": ("ospfv3",),
    "nxos": ("ipv6 router ospfv3",),
    "eos": ("ipv6 ospf",),
}


def interface_name(profile, value):
    """Normalize supported CLI forms at both headers and references."""
    if profile == "eos" and (m := re.fullmatch(r"(?i:vxlan)([1-9][0-9]{0,3})", value)):
        return "Vxlan" + m[1]
    if profile in {"nxos", "iosxe", "iosxe_sdwan"}:
        for prefix, pattern in (
            (
                "port-channel" if profile == "nxos" else "Port-channel",
                r"(?i:port-channel) ?([1-9][0-9]{0,4})",
            ),
            ("nve", r"(?i:nve) ?([1-9][0-9]{0,3})"),
            ("Loopback", r"(?i:loopback) (0|[1-9][0-9]{0,8})"),
        ):
            if m := re.fullmatch(pattern, value):
                return prefix + m[1]
    if profile in {"eos", "nxos", "ios", "iosxe", "iosxe_sdwan"} and (
        m := re.fullmatch(r"(?i:tunnel) ([0-9]+)", value)
    ):
        return "Tunnel" + m[1]
    if profile == "iosxr" and (m := re.fullmatch(r"tunnel-ip ([0-9]+)", value)):
        return "tunnel-ip" + m[1]
    if profile == "iosxr":
        from .xr_interfaces import normalize_name

        return normalize_name(value)
    if profile == "nxos" and (
        m := re.fullmatch(r"(?i:ethernet) ?([0-9]+(?:/[0-9]+){1,2}\.[0-9]+)", value)
    ):
        return "Ethernet" + m[1]
    if profile == "nxos" and (m := re.fullmatch(r"(?i:ethernet) ([0-9]+(?:/[0-9]+){1,2})", value)):
        return "Ethernet" + m[1]
    if profile in {"eos", "nxos"} and (
        m := re.fullmatch(r"(?i:ethernet) ([0-9]+(?:/[0-9]+){0,2})", value)
    ):
        return "Ethernet" + m[1]
    if profile == "eos" and (m := re.fullmatch(r"(?i:loopback) (0|[1-9][0-9]{0,8})", value)):
        return "Loopback" + m[1]
    if profile == "eos" and (m := re.fullmatch(r"(?i:port-channel) ([1-9][0-9]{0,4})", value)):
        return "Port-Channel" + m[1]
    if profile == "iosxe_sdwan" and (m := re.fullmatch(r"(?i:vlan) ?([0-9]+)", value)):
        if not re.fullmatch(r"[1-9][0-9]{0,3}", m[1]) or int(m[1]) > 4094:
            raise ConfigError("Invalid SVI number")
        return "Vlan" + m[1]
    if profile in {"eos", "nxos"} and (m := re.fullmatch(r"(?i:vlan) ([1-9][0-9]{0,3})", value)):
        if int(m[1]) > 4094:
            raise ConfigError("Invalid SVI number")
        return "Vlan" + m[1]
    if profile == "iosxe_sdwan" and (
        m := re.fullmatch(r"(?i:gigabitethernet) ([0-9]+(?:/[0-9]+){1,3})", value)
    ):
        return "GigabitEthernet" + m[1]
    return value


def interface(profile, cfg, line):
    if profile not in INTERFACE:
        return False
    if profile in {"nxos", "eos"} and (
        cost := re.fullmatch(r"ospfv3 cost ([1-9][0-9]{0,4})", line)
    ):
        block = cfg.setdefault("ospfv3", {"profile": profile})
        insert(block, "cost", int(cost[1]))
        return True
    if profile == "nxos" and (
        m := re.fullmatch(
            r"ospfv3 encryption ipsec spi ([1-9][0-9]{0,9}) esp key-chain (\S+) authentication key-chain (\S+)",
            line,
        )
    ):
        block = cfg.setdefault("ospfv3", {"profile": profile})
        insert(
            block,
            "ipsec-esp",
            {"spi": int(m[1]), "encryption-chain": m[2], "authentication-chain": m[3]},
        )
        return True
    for header in INTERFACE[profile]:
        suffix = " ipv6" if header == "ospfv3" else ""
        if m := re.fullmatch(header + r" (\S+)" + suffix + r" area (\S+)", line):
            block = cfg.setdefault("ospfv3", {"profile": profile})
            insert(block, "process", process_name(profile, m[1]))
            insert(block, "area", area(m[2]))
            if header == "ospfv3":
                insert(block, "explicit-ipv6", True)
            return True
    return False


def _summary(process, zone, prefix, option):
    row = {"area": area(zone), "prefix": ip(prefix, "network", 6)}
    if option:
        row["advertise"] = option == "advertise"
    process.setdefault("ospfv3-range", []).append(row)


def cli(profile, processes, statement):
    head, *tail = (*statement.parents, statement.command)
    m = re.fullmatch(r"(ipv6 router ospf|router ospfv3) (\S+)", head)
    if not m:
        return False
    legacy = m[1] == "ipv6 router ospf"
    if profile not in (LEGACY if legacy else AF):
        return False
    name = process_name(profile, m[2])
    if not tail:
        insert(
            processes,
            name,
            {
                "id": name,
                "profile": profile,
                "syntax": "ipv6-router" if legacy else "router-ospfv3",
            },
        )
        return True
    row = processes[name]
    if len(tail) == 1 and (m := re.fullmatch(r"router-id (\S+)", tail[0])):
        insert(row, "router-id", ip(m[1], family=4))
        return True
    if profile == "iosxr" and (m := re.fullmatch(r"area (\S+)", tail[0])):
        zone = area(m[1])
        if len(tail) == 1:
            row.setdefault("area", []).append({"id": zone})
            return True
        if not (name := re.fullmatch(r"interface (\S+)", tail[1])):
            return False
        block = row["area"][-1]
        if len(tail) == 2:
            block.setdefault("area-interface", []).append({"name": name[1]})
            return True
        if len(tail) == 3 and (cost := re.fullmatch(r"cost ([1-9][0-9]{0,4})", tail[2])):
            insert(block["area-interface"][-1], "cost", int(cost[1]))
            return True
        return False
    if profile == "nxos" and tail[0] == "address-family ipv6 unicast":
        if len(tail) == 1:
            insert(row, "ipv6-unicast", True)
            return True
        tail = tail[1:]
    elif profile != "eos":
        return False
    if len(tail) != 1:
        return False
    line = tail[0]
    if profile == "eos" and (m := re.fullmatch(r"(no )?passive-interface (.+)", line)):
        row.setdefault("passive-interface", []).append(
            {"name": interface_name(profile, m[2]), "passive": not m[1]}
        )
    elif m := re.fullmatch(r"area (\S+) stub", line):
        row.setdefault("area", []).append({"id": area(m[1]), "stub": True})
    elif m := re.fullmatch(r"area (\S+) range (\S+)(?: (advertise|not-advertise))?", line):
        _summary(row, *m.groups())
    elif profile == "nxos" and (m := re.fullmatch(r"redistribute static route-map (\S+)", line)):
        insert(row, "static-route-map", m[1])
    else:
        return False
    return True


def vyos(processes, fields):
    row = processes.setdefault("default", {"id": "default", "profile": "vyos", "syntax": "set"})
    match fields:
        case ("parameters", "router-id", addr):
            insert(row, "router-id", ip(addr, family=4))
        case ("interface", name, "area", zone):
            _vy_link(row, name, "area", area(zone))
        case ("interface", name, "cost", number) if re.fullmatch(r"[1-9][0-9]{0,4}", number):
            _vy_link(row, name, "cost", int(number))
        case ("area", zone, "range", prefix):
            _summary(row, zone, prefix, None)
        case ("area", zone, "range", prefix, "not-advertise"):
            _summary(row, zone, prefix, "not-advertise")
        case _:
            return False
    return True


def _vy_link(row, name, key, value):
    links = row.setdefault("ospfv3-link", [])
    for link in links:
        if link["name"] == name:
            insert(link, key, value)
            return
    links.append({"name": name, key: value})


def validate_attachment(block):
    profile = block["profile"]
    keywords = INTERFACE.get(profile, ())
    active = "area" in block
    explicit = block.get("explicit-ipv6")
    if (
        not keywords
        or active != ("process" in block)
        or (not active and not {"cost", "ipsec-esp"}.intersection(block))
    ):
        raise ConfigError("Missing OSPFv3 interface fields")
    if explicit is False or (explicit and (not active or "ospfv3" not in keywords)):
        raise ConfigError("Unexpected OSPFv3 address family")
    if active:
        process_name(profile, block["process"])
        if profile == "iosxe_sdwan" and not explicit:
            raise ConfigError("A managed attachment must identify IPv6")
    if "ipsec-esp" in block and profile != "nxos":
        raise ConfigError("Unsupported OSPFv3 IPsec profile")
    if "cost" in block and profile not in {"eos", "nxos"}:
        raise ConfigError("Unsupported OSPFv3 metric syntax")


def validate(process):
    profile = process["profile"]
    name = process_name(profile, process["id"])
    syntax = process["syntax"]
    valid_profiles = {"ipv6-router": LEGACY, "router-ospfv3": AF, "set": {"vyos"}}
    if profile not in valid_profiles[syntax]:
        raise ConfigError("OSPFv3 command and profile do not agree")
    if profile == "vyos" and (name != "default" or len(process) == 3):
        raise ConfigError("Expected populated default VyOS OSPFv3 process")
    if "router-id" in process:
        ip(process["router-id"], family=4)
    if "ipv6-unicast" in process and (not process["ipv6-unicast"] or profile != "nxos"):
        raise ConfigError("Unexpected OSPFv3 address family mode")
    if "static-route-map" in process and profile != "nxos":
        raise ConfigError("Unsupported OSPFv3 redistribution scope")
    if (
        profile == "nxos"
        and {"area", "ospfv3-range", "static-route-map"} & process.keys()
        and not process.get("ipv6-unicast")
    ):
        raise ConfigError("OSPFv3 commands require an IPv6 address family")
    for link in process.get("ospfv3-link", []):
        if profile != "vyos" or len(link) == 1:
            raise ConfigError("Unsupported OSPFv3 interface scope")
    for item in process.get("passive-interface", []):
        if profile != "eos" or item["name"] == "default":
            raise ConfigError("Unsupported OSPFv3 passive interface")
    for summary in process.get("ospfv3-range", []):
        if (
            profile not in {"nxos", "eos", "vyos"}
            or ip(summary["prefix"], "network", 6) != summary["prefix"]
        ):
            raise ConfigError("Unsupported OSPFv3 area summary")
        if profile == "vyos" and summary.get("advertise"):
            raise ConfigError("Explicit advertise unsupported by VyOS")
    interfaces = set()
    for block in process.get("area", []):
        if profile == "iosxr":
            if "stub" in block:
                raise ConfigError("Unsupported XR OSPFv3 area setting")
            for link in block.get("area-interface", []):
                if link["name"] in interfaces:
                    raise ConfigError("Ambiguous XR OSPFv3 interface participation")
                interfaces.add(link["name"])
        elif (
            profile not in {"nxos", "eos"}
            or not block.get("stub")
            or not block["id"]
            or "area-interface" in block
        ):
            raise ConfigError("Invalid OSPFv3 stub area")


def interface_lines(profile, block):
    if block["profile"] != profile:
        raise ConfigError("OSPFv3 interface requires its source profile")
    if "process" in block:
        keyword = "ospfv3" if block.get("explicit-ipv6") else INTERFACE[profile][0]
        af = " ipv6" if block.get("explicit-ipv6") else ""
        zone = IPv4Address(block["area"]) if profile in {"nxos", "eos"} else block["area"]
        yield f" {keyword} {block['process']}{af} area {zone}"
    if esp := block.get("ipsec-esp"):
        yield (
            f" ospfv3 encryption ipsec spi {esp['spi']} esp key-chain {esp['encryption-chain']} "
            f"authentication key-chain {esp['authentication-chain']}"
        )
    if "cost" in block:
        yield f" ospfv3 cost {block['cost']}"


def settings(profile, processes):
    for row in processes:
        if row["profile"] != profile:
            raise ConfigError("OSPFv3 requires its original profile")
        vy = profile == "vyos"
        if not vy:
            head = "ipv6 router ospf" if row["syntax"] == "ipv6-router" else "router ospfv3"
            yield head + " " + row["id"]
        if "router-id" in row:
            yield ("set protocols ospfv3 parameters router-id " if vy else " router-id ") + row[
                "router-id"
            ]
        prefix = "set protocols ospfv3 " if vy else " "
        if row.get("ipv6-unicast"):
            yield " address-family ipv6 unicast"
            prefix = "  "
        for block in row.get("area", []):
            if profile == "iosxr":
                yield f" area {block['id']}"
                for link in block.get("area-interface", []):
                    yield "  interface " + link["name"]
                    if "cost" in link:
                        yield f"   cost {link['cost']}"
                    yield "  !"
                yield " !"
            else:
                yield f"{prefix}area {IPv4Address(block['id'])} stub"
        for item in row.get("ospfv3-range", []):
            action = ""
            if "advertise" in item:
                action = " advertise" if item["advertise"] else " not-advertise"
            yield f"{prefix}area {IPv4Address(item['area'])} range {item['prefix']}{action}"
        for item in row.get("passive-interface", []):
            yield (" " if item["passive"] else " no ") + "passive-interface " + item["name"]
        if "static-route-map" in row:
            yield prefix + "redistribute static route-map " + row["static-route-map"]
        for link in row.get("ospfv3-link", []):
            base = prefix + "interface " + link["name"]
            if "area" in link:
                yield f"{base} area {link['area']}"
            if "cost" in link:
                yield f"{base} cost {link['cost']}"
        if not vy:
            yield "!"
