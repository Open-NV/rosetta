"""Project SONiC VLAN membership rows onto OpenConfig-style port switching."""

import re
from collections import defaultdict

from .model import ConfigError
from .sonic import interface_table
from .switching import compact, expand

_PORT = re.compile(r"(?:Ethernet[0-9]+|PortChannel[0-9]{1,4})")
_SWITCH_FIELDS = {"mode", "routed", "access-vlan", "trunk-allowed", "native-vlan"}


def _require(condition, message="Invalid SONiC VLAN membership conversion"):
    if not condition:
        raise ConfigError(message)


def _ports(device):
    interfaces = device.setdefault("interfaces", {}).setdefault("interface", [])
    _require(isinstance(interfaces, list))
    return interfaces


def _declared_vlans(device):
    rows = device.get("vlans", {}).get("vlan", [])
    ids = set()
    for row in rows:
        vid = row.get("vlan-id")
        _require(type(vid) is int and 1 <= vid <= 4094)
        _require(vid not in ids, "Duplicate VLAN declaration")
        ids.add(vid)
    return ids


def _native_port(name):
    if not isinstance(name, str) or not _PORT.fullmatch(name):
        return False
    return interface_table(name) in {"INTERFACE", "PORTCHANNEL_INTERFACE"}


def expand_members(device):
    """Convert declared SONiC L2 members into plain switched interface fields."""
    vlans = device.get("vlans", {})
    _require(isinstance(vlans, dict))
    members = vlans.get("member", [])
    _require(isinstance(members, list))
    declared = _declared_vlans(device)
    grouped = defaultdict(list)
    retained = []
    seen = set()
    for row in members:
        _require(isinstance(row, dict))
        name, vid, tagging = row.get("interface"), row.get("vlan-id"), row.get("tagging-mode")
        if not _native_port(name):
            _require(
                not (isinstance(name, str) and name.startswith(("Ethernet", "PortChannel"))),
                "Unsupported SONiC VLAN member interface",
            )
            retained.append(row)
            continue
        _require(
            type(vid) is int and vid in declared, "SONiC VLAN member references an undeclared VLAN"
        )
        _require(tagging in {"tagged", "untagged"})
        key = (name, vid)
        _require(key not in seen, "Duplicate SONiC VLAN membership")
        seen.add(key)
        grouped[name].append((vid, tagging))

    ports = {row["name"]: row for row in _ports(device)}
    _require(len(ports) == len(device["interfaces"]["interface"]), "Duplicate interface")
    for name, entries in grouped.items():
        untagged = [vid for vid, mode in entries if mode == "untagged"]
        tagged = sorted(vid for vid, mode in entries if mode == "tagged")
        _require(len(untagged) <= 1, "Multiple untagged VLANs on one interface")
        if untagged and not tagged:
            fields = {"mode": "access", "routed": False, "access-vlan": untagged[0]}
        else:
            allowed = tagged + untagged
            _require(
                untagged or 1 not in tagged, "Tagged VLAN 1 needs explicit native VLAN semantics"
            )
            _require(
                len(allowed) < 4094, "A full VLAN set cannot round-trip as explicit memberships"
            )
            fields = {"mode": "trunk", "routed": False, "trunk-allowed": compact(set(allowed))}
            if untagged:
                fields["native-vlan"] = untagged[0]
        row = ports.get(name)
        if row is None:
            row = {"name": name, "config": {}}
            device["interfaces"]["interface"].append(row)
            ports[name] = row
        cfg = row.setdefault("config", {})
        _require(isinstance(cfg, dict))
        _require(cfg.get("name", name) == name, "Interface config name does not match its row")
        cfg.setdefault("name", name)
        _require(
            not (_SWITCH_FIELDS & cfg.keys()),
            "SONiC membership conflicts with interface switching fields",
        )
        sonic_mode = (
            cfg.get("sonic-portchannel", {}).get("mode") if name.startswith("PortChannel") else None
        )
        _require(
            sonic_mode is None or sonic_mode == fields["mode"],
            "VLAN membership conflicts with native port role",
        )
        _require(
            not (cfg.keys() & {"address", "vrf", "ospfv2", "ospfv3", "eigrp", "isis"}),
            "VLAN membership conflicts with Layer 3 port role",
        )
        cfg.update(fields)
    if retained:
        vlans["member"] = retained
    else:
        vlans.pop("member", None)
    return device


def collapse_members(device):
    """Convert plain switching fields back to SONiC members and drop empty synthetic ports."""
    vlans = device.setdefault("vlans", {})
    _require(isinstance(vlans, dict))
    declared = _declared_vlans(device)
    existing = vlans.setdefault("member", [])
    _require(isinstance(existing, list))
    members = list(existing)
    seen = {(row.get("interface"), row.get("vlan-id")) for row in existing if isinstance(row, dict)}
    interfaces = _ports(device)
    retained_ports = []
    for row in interfaces:
        name, cfg = row.get("name"), row.get("config", {})
        _require(isinstance(cfg, dict))
        if not _native_port(name) or not (_SWITCH_FIELDS & cfg.keys()):
            retained_ports.append(row)
            continue
        _require(cfg.get("routed") is False, "SONiC VLAN member cannot be routed")
        mode = cfg.get("mode")
        if mode == "access":
            vid = cfg.get("access-vlan")
            _require(
                type(vid) is int and vid in declared, "Access port requires a declared VLAN ID"
            )
            _require(
                not ({"trunk-allowed", "native-vlan"} & cfg.keys()),
                "Access port has trunk attributes",
            )
            candidates = [(vid, "untagged")]
        elif mode == "trunk":
            _require("access-vlan" not in cfg, "Trunk port has an access VLAN")
            _require("trunk-allowed" in cfg, "Trunk port requires an explicit allow list")
            allowed = expand(cfg["trunk-allowed"])
            _require(
                allowed and allowed != expand("all"),
                "SONiC requires a finite nonempty trunk allow list",
            )
            native = cfg.get("native-vlan")
            _require(
                native is not None or 1 not in allowed,
                "VLAN 1 needs explicit native VLAN semantics",
            )
            _require(
                native is None or (type(native) is int and native in allowed),
                "Native VLAN must be in the trunk allow list",
            )
            _require(allowed != {native}, "A native-only trunk would become a SONiC access port")
            _require(allowed <= declared, "Trunk allow list references an undeclared VLAN")
            candidates = [
                (vid, "untagged" if vid == native else "tagged") for vid in sorted(allowed)
            ]
        else:
            raise ConfigError("SONiC VLAN member requires access or trunk mode")
        for vid, tagging in candidates:
            key = (name, vid)
            _require(key not in seen, "Duplicate SONiC VLAN membership")
            seen.add(key)
            members.append({"vlan-id": vid, "interface": name, "tagging-mode": tagging})
        for field in _SWITCH_FIELDS:
            cfg.pop(field, None)
        if set(cfg) == {"name"}:
            cfg.pop("name")
        elif cfg:
            cfg["name"] = name
        if cfg or row.keys() - {"name", "config"}:
            retained_ports.append(row)
    interfaces[:] = retained_ports
    if not retained_ports:
        device.get("interfaces", {}).pop("interface", None)
        if not device.get("interfaces"):
            device.pop("interfaces", None)
    if members:
        vlans["member"] = members
    else:
        vlans.pop("member", None)
    return device
