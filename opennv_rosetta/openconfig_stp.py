"""Preserve explicitly configured spanning-tree modes, instances and port protections."""

from __future__ import annotations

from copy import deepcopy

from . import managed_switching, openconfig_switching, switching
from .model import ConfigError

ROOT = "openconfig-spanning-tree:stp"
TYPES = "openconfig-spanning-tree-types:"
CAMPUS = {"ios", "iosxe", "nxos"}
MANAGED = managed_switching.PROFILE
SWITCHES = CAMPUS | {MANAGED, "eos"}
PROTOCOLS = {"rapid-pvst": "RAPID_PVST", "mst": "MSTP", "rstp": "RSTP"}
TIMERS = {"hello-time": "hello-time", "max-age": "max-age", "forward-delay": "forwarding-delay"}


def _require(condition, message="Outside the supported OpenConfig spanning-tree subset"):
    if not condition:
        raise ConfigError(message)


def _entry(key, value, fields):
    return {key: value, "config": {key: value, **fields}}


def _mst(campus, priorities, timers):
    options = dict(timers)
    if "mst-region" in campus:
        options["name"] = campus.pop("mst-region")
    if "mst-revision" in campus:
        options["revision"] = campus.pop("mst-revision")
    instances = {}
    for mapping in campus.pop("mst-vlan-map", []):
        values = switching.compact(mapping["vlans"])
        instances[mapping["instance"]] = {"vlan": openconfig_switching.trunk_list(values)}
    for row in priorities:
        index = row["id"] if "id" in row else row["instance"]
        _require(index != 0, "OpenConfig MST instances start at one. Keep instance zero native")
        instances.setdefault(index, {})["bridge-priority"] = row["priority"]
    tree = {"config": options} if options else {}
    if instances:
        tree["mst-instances"] = {
            "mst-instance": [_entry("mst-id", k, v) for k, v in sorted(instances.items())]
        }
    return tree


def _global(device, platform):
    cfg = device.get("system", {}).get("config", {})
    _require(
        not any(
            key.startswith(("bpduguard-", "recovery-interval")) for key in cfg.get("ethernet", {})
        ),
        "Keep error recovery and BPDU shutdown scope native",
    )
    _require(
        "stp-edge-defaults" not in cfg,
        "Keep global STP edge defaults native. Per-port settings cannot preserve inheritance",
    )
    campus = cfg.get("campus-switching", {})
    mode, priorities, timers = None, [], {}
    if (
        "spanning-tree-mode" in cfg
        or "vlan-priority" in cfg
        or any(key.startswith("mst-") for key in campus)
    ):
        _require(platform in CAMPUS)
        mode = cfg.pop("spanning-tree-mode", None)
        priorities = campus.pop("mst-instance", [])
    if "eos-spanning-tree" in cfg:
        _require(platform == "eos")
        data = cfg.pop("eos-spanning-tree")
        mode = data.get("mode")
        if mode == "mstp":
            mode = "mst"
        priorities = data.get("mst-priority", [])
    managed = cfg.get(managed_switching.KEY, {})
    if "spanning-tree-mode" in managed:
        _require(platform == MANAGED)
        mode = managed.pop("spanning-tree-mode")
        if managed.keys() == {"profile"}:
            del cfg[managed_switching.KEY]
    sonic = device.get("sonic-switching", {})
    if "global" in sonic:
        _require(platform == "sonic")
        data = sonic.pop("global")
        _require(
            data.get("mode") == "mst" and data.keys() <= {"mode", *TIMERS},
            "Keep SONiC PVST and common bridge priority native",
        )
        mode = "mst"
        timers = {v: data[k] for k, v in TIMERS.items() if k in data}
        if sonic.keys() == {"profile"}:
            del device["sonic-switching"]
    out = {}
    if mode is not None:
        _require(mode in PROTOCOLS, "Spanning-tree disablement has no portable protocol identity")
        out["global"] = {"config": {"enabled-protocol": [TYPES + PROTOCOLS[mode]]}}
    if "vlan-priority" in cfg:
        _require(mode == "rapid-pvst", "Supply the Rapid PVST mode with per-VLAN priorities")
        out["rapid-pvst"] = {
            "vlan": [
                _entry("vlan-id", row["vlan-id"], {"bridge-priority": row["priority"]})
                for row in cfg.pop("vlan-priority")
            ]
        }
    mst = _mst(campus, priorities, timers)
    if mst:
        _require(mode == "mst", "Supply the MST mode with its region and instance settings")
        out["mstp"] = mst
        if not campus:
            cfg.pop("campus-switching", None)
    if out and device.get("system") == {"config": {}}:
        del device["system"]
    return out


def _take_port(cfg, platform):
    fields = {}
    if "edge-port" in cfg:
        _require(
            platform in CAMPUS | {MANAGED}
            and cfg.pop("edge-port") is True
            and cfg.get("mode") == "access"
        )
        fields["edge-port"] = TYPES + "EDGE_ENABLE"
    if "stp-edge-mode" in cfg:
        role = cfg.pop("stp-edge-mode")
        _require(role["profile"] == platform)
        fields["edge-port"] = TYPES + (
            "EDGE_DISABLE" if role["form"] == "disable" else "EDGE_ENABLE"
        )
    if "eos-portfast" in cfg:
        _require(cfg.get("mode") == "access")
        edge = cfg.pop("eos-portfast")
        _require(
            platform == "eos" and edge in {"edge", "enabled", "auto"},
            "EOS normal and network port roles require native review",
        )
        fields["edge-port"] = TYPES + ("EDGE_AUTO" if edge == "auto" else "EDGE_ENABLE")
    if "stp-bpdu-filter" in cfg:
        override = cfg.pop("stp-bpdu-filter")
        _require(override["profile"] == platform)
        fields["bpdu-filter"] = override["enabled"]
    if "stp-guard" in cfg:
        guard = cfg.pop("stp-guard")
        _require(guard["profile"] == platform)
        fields["guard"] = guard["mode"].upper()
    if "ios-bpdu-guard" in cfg:
        guard = cfg.pop("ios-bpdu-guard")
        _require(guard["profile"] == platform)
        fields["bpdu-guard"] = guard["enabled"]
    for os in ("nxos", "eos"):
        if os + "-bpdu-guard" in cfg:
            _require(platform == os)
            fields["bpdu-guard"] = cfg.pop(os + "-bpdu-guard")
    managed = cfg.get(managed_switching.KEY, {})
    if "root-guard" in managed:
        _require(platform == MANAGED and managed.pop("root-guard") is True)
        fields["guard"] = "ROOT"
    if "bpdu-guard" in managed:
        _require(platform == MANAGED and managed.pop("bpdu-guard") is True)
        fields["bpdu-guard"] = True
    if fields and managed.keys() == {"profile"}:
        _require(platform == MANAGED)
        del cfg[managed_switching.KEY]
    return fields


def take_native(device, platform, ethernet):
    """Consume only settings that can be represented without guessing the port role."""
    out = _global(device, platform)
    ports = []
    for row in device.get("interfaces", {}).get("interface", []):
        cfg = row["config"]
        fields = _take_port(cfg, platform)
        if not fields:
            continue
        _require(
            platform in SWITCHES
            and ethernet.fullmatch(row["name"])
            and cfg.get("mode") in {"access", "trunk"}
            and not cfg.get("routed")
            and not cfg.keys()
            & {"channel-group", "aggregate-id", "address", "vrf", "dot1q", "address-client"},
            "Supply an explicit standalone switched Ethernet port for STP",
        )
        if "edge-port" in fields:
            _require(
                fields.get("guard") != "LOOP",
                "An edge mapping requires a port without loop guard",
            )
        ports.append(_entry("name", row["name"], fields))
    if ports:
        out["interfaces"] = {"interface": ports}
    return out


def _bind_mst(mst, system, platform):
    settings = mst.get("config", {})
    campus = {}
    if "name" in settings:
        campus["mst-region"] = settings["name"]
    if "revision" in settings:
        campus["mst-revision"] = settings["revision"]
    for row in mst.get("mst-instances", {}).get("mst-instance", []):
        cfg = row["config"]
        if "vlan" in cfg:
            expression = openconfig_switching.trunk_expression(cfg["vlan"])
            campus.setdefault("mst-vlan-map", []).append(
                {"instance": row["mst-id"], "vlans": sorted(switching.expand(expression))}
            )
        if "bridge-priority" in cfg:
            if platform == "eos":
                system["eos-spanning-tree"].setdefault("mst-priority", []).append(
                    {"instance": row["mst-id"], "priority": cfg["bridge-priority"]}
                )
            else:
                campus.setdefault("mst-instance", []).append(
                    {"id": row["mst-id"], "priority": cfg["bridge-priority"]}
                )
    if campus:
        _require(platform in CAMPUS, "This mapping requires a Cisco MST region")
        system["campus-switching"] = campus


def _bind_global(tree, device, platform):
    protocols = tree.get("global", {}).get("config", {}).get("enabled-protocol", [])
    if not protocols:
        _require("mstp" not in tree and "rapid-pvst" not in tree)
        return
    names = {TYPES + v: k for k, v in PROTOCOLS.items()}
    _require(
        len(protocols) == 1 and protocols[0] in names, "Select one supported spanning-tree protocol"
    )
    mode = names[protocols[0]]
    _require("mstp" not in tree or mode == "mst")
    _require("rapid-pvst" not in tree or mode == "rapid-pvst")
    if platform == "sonic":
        _require(mode == "mst", "SONiC PVST cannot preserve Rapid PVST")
        cfg = tree.get("mstp", {}).get("config", {})
        device["sonic-switching"] = {
            "profile": "sonic",
            "global": {"mode": "mst", **{k: cfg[v] for k, v in TIMERS.items() if v in cfg}},
        }
        return
    system = device.setdefault("system", {}).setdefault("config", {})
    if platform == "eos":
        system["eos-spanning-tree"] = {"mode": "mstp" if mode == "mst" else mode}
    elif platform == MANAGED:
        _require(mode == "rapid-pvst")
        managed_switching.put(system, "spanning-tree-mode", mode)
    else:
        _require(platform in CAMPUS and mode in {"mst", "rapid-pvst"})
        system["spanning-tree-mode"] = mode
    if "mstp" in tree:
        _bind_mst(tree["mstp"], system, platform)
    if "rapid-pvst" in tree:
        _require(platform in CAMPUS)
        system["vlan-priority"] = [
            {"vlan-id": row["vlan-id"], "priority": row["config"]["bridge-priority"]}
            for row in tree["rapid-pvst"]["vlan"]
        ]


def _bind_port(cfg, fields, platform):
    _require(platform in SWITCHES)
    if "edge-port" in fields:
        edge = fields["edge-port"]
        if cfg.get("mode") == "trunk":
            _require(
                platform in CAMPUS and edge == TYPES + "EDGE_ENABLE",
                "Explicit edge trunks require a supported Cisco switch",
            )
            cfg["stp-edge-mode"] = {
                "profile": platform,
                "form": "edge-trunk" if platform == "iosxe" else "trunk",
            }
        elif platform == "ios" and edge == TYPES + "EDGE_DISABLE":
            cfg["stp-edge-mode"] = {"profile": platform, "form": "disable"}
        elif platform == "eos":
            _require(edge in {TYPES + "EDGE_ENABLE", TYPES + "EDGE_AUTO"})
            cfg["eos-portfast"] = "edge" if edge == TYPES + "EDGE_ENABLE" else "auto"
        else:
            _require(edge == TYPES + "EDGE_ENABLE")
            cfg["edge-port"] = True
            if platform == MANAGED:
                managed_switching.bind(cfg)
    if "bpdu-guard" in fields:
        value = fields["bpdu-guard"]
        if platform == MANAGED:
            _require(value is True, "Managed XE only qualifies explicit BPDU Guard enablement")
            managed_switching.put(cfg, "bpdu-guard", True)
        elif platform in {"nxos", "eos"}:
            cfg[platform + "-bpdu-guard"] = value
        else:
            cfg["ios-bpdu-guard"] = {"profile": platform, "enabled": value}
    if "bpdu-filter" in fields:
        _require(platform != MANAGED, "BPDU filtering lacks a qualified managed XE mapping")
        cfg["stp-bpdu-filter"] = {"profile": platform, "enabled": fields["bpdu-filter"]}
    if "guard" in fields:
        if platform == MANAGED:
            _require(fields["guard"] == "ROOT")
            managed_switching.put(cfg, "root-guard", True)
        else:
            cfg["stp-guard"] = {"profile": platform, "mode": fields["guard"].lower()}


def _sort(tree):
    for parent, key, field in (
        ("interfaces", "interface", "name"),
        ("rapid-pvst", "vlan", "vlan-id"),
    ):
        tree.get(parent, {}).get(key, []).sort(key=lambda row: row[field])
    instances = tree.get("mstp", {}).get("mst-instances", {}).get("mst-instance", [])
    instances.sort(key=lambda row: row["mst-id"])
    return tree


def bind(tree, device, platform, names, ethernet):
    """Re-export the target before accepting it, including every renamed reference."""
    _require(platform in SWITCHES | {"sonic"}, "Specify a supported target for spanning tree")
    wanted = deepcopy(tree)
    ports = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    try:
        _bind_global(wanted, device, platform)
        for row in wanted.get("interfaces", {}).get("interface", []):
            source = row["name"]
            fields = row["config"]
            _require(fields["name"] == source and ethernet.fullmatch(source))
            name = names.get(source, source)
            _require(name in ports, "Missing spanning-tree Ethernet interface")
            row["name"] = fields["name"] = name
            _bind_port(ports[name], fields, platform)
        actual = take_native(deepcopy(device), platform, ethernet)
        _require(
            actual and _sort(actual) == _sort(wanted),
            "Target cannot preserve these spanning-tree settings",
        )
    except (KeyError, TypeError, AttributeError, IndexError):
        raise ConfigError("Incomplete OpenConfig spanning-tree configuration") from None
