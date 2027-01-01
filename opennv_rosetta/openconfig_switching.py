"""OpenConfig switched VLANs on physical Ethernet ports and port channels."""

import re

from . import managed_switching, switching
from .model import ConfigError

DEFAULT_TYPE = "openconfig-network-instance-types:DEFAULT_INSTANCE"
LAG = "iana-if-type:ieee8023adLag"
ETH = "iana-if-type:ethernetCsmacd"
ETHERNET = "openconfig-if-ethernet:ethernet"
AGGREGATION = "openconfig-if-aggregate:aggregation"
SWITCHED = "openconfig-vlan:switched-vlan"
PORT_CHANNEL = re.compile(
    r"(?:[Pp]ort-[Cc]hannel[1-9][0-9]{0,4}|PortChannel(?=[0-9]*[1-9])[0-9]{1,4})"
)
FIELDS = {"mode", "routed", "access-vlan", "native-vlan", "trunk-allowed"}
PROFILES = switching.SWITCHES | {managed_switching.PROFILE, "sonic"}
DEFAULT = {"name": "default", "type": DEFAULT_TYPE}


def _vlan(value):
    if type(value) is not int or not 1 <= value <= 4094:
        raise ConfigError("Expected an integer VLAN ID from 1 to 4094")
    return value


def trunk_list(expression):
    """Convert canonical CLI intervals to the OpenConfig integer/range union."""
    if expression == "none":
        raise ConfigError("An absent OpenConfig trunk list allows all VLANs")
    if expression == "all":
        return ["1..4094"]
    return [v.replace("-", "..") if "-" in v else int(v) for v in expression.split(",")]


def trunk_expression(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 4094:
        raise ConfigError("Expected a nonempty list of trunk VLANs")
    intervals = []
    for value in items:
        if type(value) is int:
            intervals.append(str(_vlan(value)))
        elif (
            isinstance(value, str)
            and (m := re.fullmatch(r"([1-9][0-9]{0,3})\.\.([1-9][0-9]{0,3})", value))
            and int(m[1]) < int(m[2])
        ):
            intervals.append(m[1] + "-" + m[2])
        else:
            raise ConfigError("Expected an integer VLAN or an ascending x..y range")
    return switching.compact(switching.expand(",".join(intervals)))


def export_vlans(vlans):
    if vlans.keys() != {"vlan"} or not vlans["vlan"]:
        raise ConfigError("Only explicit VLAN declarations are supported")
    for row in vlans["vlan"]:
        cfg = row["config"]
        if row.keys() != {"vlan-id", "config"} or cfg.keys() - {"vlan-id", "name", "enabled"}:
            raise ConfigError("Unsupported VLAN options")
        if "enabled" in cfg:
            cfg["status"] = "ACTIVE" if cfg.pop("enabled") else "SUSPENDED"
    return {"name": "default", "config": dict(DEFAULT), "vlans": vlans}


def import_vlans(instance):
    if instance.keys() != {"name", "config", "vlans"} or instance["config"] != DEFAULT:
        raise ConfigError("Expected VLANs in the default network instance")
    vlans = instance["vlans"]
    for row in vlans["vlan"]:
        if _vlan(row["vlan-id"]) != _vlan(row["config"]["vlan-id"]):
            raise ConfigError("VLAN key and configuration disagree")
        cfg = row["config"]
        if cfg.keys() - {"vlan-id", "name", "status"}:
            raise ConfigError("Unsupported VLAN options")
        if "status" in cfg:
            cfg["enabled"] = cfg.pop("status") == "ACTIVE"
    return vlans


def export_port(cfg, port_type):
    mode = cfg.get("mode")
    if (
        port_type not in (ETH, LAG)
        or mode not in ("access", "trunk")
        or cfg.get("routed") is True
        or {"address", "dot1q", "vrf"} & cfg.keys()
    ):
        raise ConfigError("Expected an explicit access or trunk port without routed settings")
    settings = {"interface-mode": mode.upper()}
    if mode == "access":
        if "access-vlan" not in cfg:
            raise ConfigError("Specify the access VLAN explicitly")
        settings["access-vlan"] = _vlan(cfg["access-vlan"])
    else:
        if "native-vlan" in cfg:
            settings["native-vlan"] = _vlan(cfg["native-vlan"])
        if "trunk-allowed" in cfg:
            settings["trunk-vlans"] = trunk_list(cfg["trunk-allowed"])
    return {AGGREGATION if port_type == LAG else ETHERNET: {SWITCHED: {"config": settings}}}


def import_port(port):
    kind = AGGREGATION if port["config"]["type"] == LAG else ETHERNET
    cfg = port[kind][SWITCHED]["config"]
    mode = cfg["interface-mode"]
    if mode == "ACCESS" and cfg.keys() == {"interface-mode", "access-vlan"}:
        return {"routed": False, "mode": "access", "access-vlan": _vlan(cfg["access-vlan"])}
    if mode != "TRUNK" or cfg.keys() - {"interface-mode", "native-vlan", "trunk-vlans"}:
        raise ConfigError("Conflicting or incomplete switched VLAN data")
    result = {"routed": False, "mode": "trunk"}
    if "native-vlan" in cfg:
        result["native-vlan"] = _vlan(cfg["native-vlan"])
    if "trunk-vlans" in cfg:
        result["trunk-allowed"] = trunk_expression(cfg["trunk-vlans"])
    return result


def _switched(device):
    return [
        row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
        if FIELDS.intersection(row["config"])
    ]


def _status_vlan(text):
    if not isinstance(text, str) or not (
        match := re.fullmatch(r"([1-9][0-9]{0,3})(?: \([^()\r\n]{1,64}\))?", text)
    ):
        raise ConfigError("Expected a VLAN number from EOS switchport status")
    return _vlan(int(match[1]))


def confirm_eos_ports(device, observations):
    """Fill an omitted EOS mode only when two switchport status fields agree."""
    if not isinstance(observations, dict) or not observations:
        raise ConfigError("Expected selected EOS switchport observations")
    selected = {"show interfaces " + cfg["name"] + " switchport": cfg for cfg in _switched(device)}
    if observations.keys() != selected.keys():
        raise ConfigError("EOS observations must cover exactly the selected switched ports")
    for key, cfg in selected.items():
        values = observations[key]
        if (
            not isinstance(values, dict)
            or values.keys()
            - {
                "Administrative Mode",
                "Operational Mode",
                "Access Mode VLAN",
                "Trunking Native Mode VLAN",
                "Trunking VLANs Enabled",
            }
            or not all(isinstance(v, str) for v in values.values())
        ):
            raise ConfigError("Unexpected EOS switchport status fields")
        mode = values.get("Administrative Mode", "").lower()
        if (
            mode not in {"static access", "access", "trunk"}
            or mode != values.get("Operational Mode", "").lower()
        ):
            raise ConfigError("Require matching administrative and operational switchport modes")
        mode = mode.removeprefix("static ")
        if cfg.get("mode", mode) != mode or cfg.get("routed") or cfg.get("enabled") is False:
            raise ConfigError("Switchport state conflicts with the saved configuration")
        if mode == "access":
            if cfg.get("access-vlan") != _status_vlan(values.get("Access Mode VLAN")) or (
                {"native-vlan", "trunk-allowed"} & cfg.keys()
            ):
                raise ConfigError("Access VLAN does not match the EOS readback")
        else:
            if (
                "access-vlan" in cfg
                or cfg.get("native-vlan") != _status_vlan(values.get("Trunking Native Mode VLAN"))
                or "trunk-allowed" not in cfg
                or switching.expand(values.get("Trunking VLANs Enabled"))
                != switching.expand(cfg["trunk-allowed"])
            ):
                raise ConfigError("Trunk VLANs do not match the EOS readback")
        cfg["mode"] = mode
        cfg["routed"] = False


def prepare_source(device, platform):
    """Normalize only bindings fully represented by the selected source profile."""
    vlans = device.get("vlans", {})
    if "member" in vlans:
        if platform != "sonic":
            raise ConfigError("Supply the SONiC source profile for VLAN membership")
        from .openconfig_sonic_vlan import expand_members

        expand_members(device)
    ports = _switched(device)
    if platform is not None and platform not in PROFILES and (ports or vlans):
        raise ConfigError("No OpenConfig switched VLAN mapping for this source")
    if platform == managed_switching.PROFILE:
        for cfg in [device.get("system", {}).get("config", {}), *ports]:
            if cfg.get(managed_switching.KEY) == {"profile": platform}:
                del cfg[managed_switching.KEY]
        if device.get("system") == {"config": {}}:
            del device["system"]


def prepare_target(device, platform):
    ports = _switched(device)
    if not ports and "vlans" not in device:
        return
    if platform is not None and platform not in PROFILES:
        raise ConfigError("No OpenConfig switched VLAN mapping for this target")
    if platform not in (None, "sonic") and any(
        "enabled" in row["config"] for row in device.get("vlans", {}).get("vlan", [])
    ):
        raise ConfigError("This target cannot preserve explicit VLAN administrative state")
    if platform == managed_switching.PROFILE:
        if "vlans" in device:
            managed_switching.bind(device.setdefault("system", {}).setdefault("config", {}))
        for cfg in ports:
            if managed_switching.SWITCH_FIELDS.intersection(cfg):
                managed_switching.bind(cfg)
    elif platform == "sonic":
        from .openconfig_sonic_vlan import collapse_members

        collapse_members(device)
