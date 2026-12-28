"""Arista Ethernet pseudowires, patch panel and BGP VPLS family signaling."""

import re
from ipaddress import IPv4Address

from .model import ConfigError, ip

NAME = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}"
PORT = r"Ethernet[1-9][0-9]{0,3}(?:/[1-9][0-9]{0,3}){0,2}"
LDP = ("mpls ldp", "pseudowire")
PATCH = ("patch panel",)
PW = "eos-pseudowire"
PANEL = "eos-patch"
AF = "eos-vpls"


def require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting EOS Ethernet service")


def once(row, key, value):
    require(key not in row)
    row[key] = value


def peer(value):
    address = IPv4Address(ip(value, family=4))
    require(
        not (
            address.is_unspecified
            or address.is_multicast
            or address.is_loopback
            or address.is_reserved
        )
    )
    return str(address)


def consume(data, parents, line):
    if parents == LDP[:-1] and line in {"pseudowire", "pseudowires"}:
        once(data, PW, [])
    elif parents in (LDP, ("mpls ldp", "pseudowires")) and (
        m := re.fullmatch(rf"pseudowire ({NAME})", line)
    ):
        data[PW].append({"name": m[1]})
    elif (
        len(parents) == 3
        and parents[:2] in (LDP, ("mpls ldp", "pseudowires"))
        and parents[2].startswith("pseudowire ")
    ):
        row = data[PW][-1]
        require(parents[-1] == "pseudowire " + row["name"])
        if m := re.fullmatch(r"neighbor ([0-9.]+)", line):
            once(row, "neighbor", peer(m[1]))
        elif m := re.fullmatch(r"(pseudowire-id|mtu) ([1-9][0-9]{0,9})", line):
            once(row, m[1], int(m[2]))
        else:
            return False
    elif not parents and line == PATCH[0]:
        once(data, PANEL, [])
    elif parents == PATCH and (m := re.fullmatch(rf"patch ({NAME})", line)):
        data[PANEL].append({"name": m[1], "patch-connector": []})
    elif len(parents) == 2 and parents[:1] == PATCH and parents[-1].startswith("patch "):
        row = data[PANEL][-1]
        require(parents[-1] == "patch " + row["name"])
        if line == "shutdown":
            once(row, "shutdown", True)
        elif m := re.fullmatch(rf"connector (?:({NAME}) )?pseudowire ldp ({NAME})", line):
            once(row, "pseudowire", m[2])
            once(row, "pseudowire-connector", m[1] or str(1 + len(row["patch-connector"])))
        elif m := re.fullmatch(
            rf"connector (?:({NAME}) )?(?:interface )?({PORT})(?: dot1q vlan ([1-9][0-9]{{0,3}}))?",
            line,
            re.I,
        ):
            require(m[1] or line.startswith("connector interface "))
            label = m[1]
            if label == "interface":
                label = str(1 + len(row["patch-connector"]) + int("pseudowire" in row))
            item = {"name": label, "port": "Ethernet" + m[2][8:]}
            if m[3]:
                item["vlan"] = int(m[3])
            row["patch-connector"].append(item)
        else:
            return False
    else:
        return False
    return True


def validate(data):
    names = set()
    remote = set()
    if PW in data:
        require(data.get("ldp-enabled") is True and data[PW])
    for row in data.get(PW, []):
        require(re.fullmatch(NAME, row["name"]) and row["name"] not in names)
        names.add(row["name"])
        if "neighbor" in row:
            peer(row["neighbor"])
        for key, limit in (("pseudowire-id", 4294967295), ("mtu", 65535)):
            if key in row:
                require(type(row[key]) is int and 1 <= row[key] <= limit)
        if {"neighbor", "pseudowire-id"} <= row.keys():
            endpoint = (row["neighbor"], row["pseudowire-id"])
            require(endpoint not in remote)
            remote.add(endpoint)

    if PANEL in data:
        require(data[PANEL])
    wired = set()
    patches = set()
    classifiers = {}
    for patch in data.get(PANEL, []):
        require(re.fullmatch(NAME, patch["name"]) and patch["name"] not in patches)
        patches.add(patch["name"])
        if "shutdown" in patch:
            require(patch["shutdown"] is True)
        ports = patch.get("patch-connector", [])
        require(len(ports) + (1 if "pseudowire" in patch else 0) == 2)
        require(("pseudowire" in patch) == ("pseudowire-connector" in patch))
        if "pseudowire" in patch:
            require(
                re.fullmatch(NAME, patch["pseudowire-connector"])
                and patch["pseudowire-connector"] not in {i["name"] for i in ports}
            )
            require(re.fullmatch(NAME, patch["pseudowire"]) and patch["pseudowire"] not in wired)
            wired.add(patch["pseudowire"])
        require(len({i["name"] for i in ports}) == len(ports))
        require(len({"vlan" in i for i in ports}) == 1)
        for item in ports:
            require(
                re.fullmatch(NAME, item["name"]) and item["name"] not in {"interface", "pseudowire"}
            )
            require(re.fullmatch(PORT, item["port"]))
            tag = item.get("vlan")
            if "vlan" in item:
                require(type(tag) is int and 1 <= tag <= 4094)
            tags = classifiers.setdefault(item["port"], set())
            require(tag not in tags and None not in tags and (tag is not None or not tags))
            tags.add(tag)


def links(device):
    return {
        p["name"].casefold(): p["config"] for p in device.get("interfaces", {}).get("interface", [])
    }


def validate_device(device):
    ports = links(device)
    used = {}
    for name, cfg in ports.items():
        if "dot1q" in cfg:
            used.setdefault(name.split(".")[0], set()).add(cfg["dot1q"]["outer-id"])
    for patch in device.get("mpls", {}).get(PANEL, []):
        for link in patch["patch-connector"]:
            port = link["port"].casefold()
            cfg = ports.get(port, {})
            require(cfg.get("routed", True) is True)
            require(
                not {"mode", "access-vlan", "trunk-allowed", "native-vlan", "switchport"}
                & cfg.keys()
            )
            if "vlan" not in link:
                require(not cfg.get("address"))
            if port in used:
                require("vlan" in link and link["vlan"] not in used[port])


def references(device, ref):
    data = device.get("mpls", {})
    labels = {r["name"]: r for r in data.get(PW, [])}
    ports = links(device)
    for i, row in enumerate(data.get(PW, []), 1):
        ref("eos-pseudowire-endpoint", i, {"neighbor", "pseudowire-id"} <= row.keys())
    for i, patch in enumerate(data.get(PANEL, []), 1):
        ref(
            "eos-patch-ip-routing",
            i,
            device.get("system", {}).get("config", {}).get("ipv4-routing") is True,
        )
        for n, link in enumerate(patch["patch-connector"], 1):
            ref(
                "eos-patch-routed-port-" + str(n),
                i,
                ports.get(link["port"].casefold(), {}).get("routed") is True,
            )
        if "pseudowire" in patch:
            target = labels.get(patch["pseudowire"], {})
            ref("eos-patch-pseudowire", i, {"neighbor", "pseudowire-id"} <= target.keys())
    bgp = device.get("routing", {}).get("bgp", {})
    peers = {p["address"] for p in bgp.get("neighbor", []) if "remote-as" in p["config"]}
    for index, address in enumerate(bgp.get(AF, {}).get("active-peer", []), 1):
        ref("eos-vpls-peer", index, address in peers)


def lines(data):
    result = []
    if PW in data:
        result.append(" pseudowires")
        for row in data[PW]:
            result.append("  pseudowire " + row["name"])
            for key in ("neighbor", "pseudowire-id", "mtu"):
                if key in row:
                    result.append(f"   {key} {row[key]}")
    if PANEL in data:
        result.append("patch panel")
        for patch in data[PANEL]:
            result.append(" patch " + patch["name"])
            if patch.get("shutdown"):
                result.append("  shutdown")
            for link in patch["patch-connector"]:
                suffix = f" dot1q vlan {link['vlan']}" if "vlan" in link else ""
                result.append(f"  connector {link['name']} interface {link['port']}" + suffix)
            if "pseudowire" in patch:
                result.append(
                    f"  connector {patch['pseudowire-connector']} pseudowire ldp {patch['pseudowire']}"
                )
    return result


def consume_bgp(state, parents, line):
    if len(parents) == 1 and line == "address-family vpls":
        once(state, "profile", "eos")
    elif (
        len(parents) == 2
        and parents[1] == "address-family vpls"
        and (m := re.fullmatch(r"neighbor ([0-9.]+) activate", line))
    ):
        require(state.get("profile") == "eos")
        addresses = state.setdefault("active-peer", [])
        addr = peer(m[1])
        require(addr not in addresses)
        addresses.append(addr)
    else:
        return False
    return True
