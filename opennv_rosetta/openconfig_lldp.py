"""Lossless mappings for the OpenConfig LLDP configuration subset."""

from . import lldp
from .model import ConfigError

LLDP = "openconfig-lldp:lldp"
SUPPRESS = "suppress-tlv-advertisement"
TLVS = {
    "management-address": "openconfig-lldp-types:MANAGEMENT_ADDRESS",
    "port-description": "openconfig-lldp-types:PORT_DESCRIPTION",
}
SONIC_TLV_FLAGS = {
    "lldp-suppress-mgmt-address-tlv": TLVS["management-address"],
    "lldp-suppress-system-capabilities-tlv": "openconfig-lldp-types:SYSTEM_CAPABILITIES",
}
ERROR = "Outside the supported OpenConfig LLDP subset"


def _require(ok, message=ERROR):
    if not ok:
        raise ConfigError(message)


def take_native(device, platform):
    """Remove native LLDP leaves from a private candidate and return portable controls."""
    system = device.get("system", {}).get("config", {})
    global_cfg = {}
    if platform is not None:
        lldp.require_profile(platform, system)
    if SONIC_TLV_FLAGS.keys() & system.keys():
        _require("lldp-tlv" not in system, "LLDP controls from different profiles")
        for native, tlv in SONIC_TLV_FLAGS.items():
            if native in system:
                _require(
                    system.pop(native) is True,
                    "OpenConfig cannot preserve an explicit LLDP advertisement",
                )
                global_cfg.setdefault(SUPPRESS, []).append(tlv)
    if platform == "nxos":
        features = system.get("nxos-feature", [])
        if "lldp" in features:
            features.remove("lldp")
            if not features:
                del system["nxos-feature"]
            global_cfg["enabled"] = True
    for native, portable in (("lldp-enabled", "enabled"), ("lldp-timer", "hello-timer")):
        if native in system:
            global_cfg[portable] = system.pop(native)
    if "lldp-tlv" in system:
        disabled = system.pop("lldp-tlv")
        _require(
            all(not entry["enabled"] and entry["name"] in TLVS for entry in disabled),
            "LLDP suppressions cannot represent these advertisement settings",
        )
        global_cfg[SUPPRESS] = [TLVS[entry["name"]] for entry in disabled]
    if platform == "vyos" and system.pop("vyos-lldp-service", None):
        global_cfg["enabled"] = True
    ports = {}
    rows = device.get("interfaces", {}).get("interface", [])
    for row in rows:
        cfg = row["config"]
        if platform == "iosxr" and lldp.PORT_KEYS & cfg.keys():
            lldp.require_xr_port(row["name"], cfg)
        tx, rx = cfg.pop("lldp-transmit", None), cfg.pop("lldp-receive", None)
        if tx is not None or rx is not None:
            _require(
                type(tx) is bool and type(rx) is bool, "LLDP transmit and receive must be paired"
            )
            _require(tx == rx, "OpenConfig LLDP has one interface enable switch")
            ports[row["name"]] = tx
    if platform == "sonic":
        for item in system.pop("lldp-port", []):
            _require(item.keys() == {"name", "enabled"} and type(item["enabled"]) is bool)
            _require(item["name"] not in ports, "Duplicate LLDP port")
            ports[item["name"]] = item["enabled"]
    if platform == "vyos":
        _require(not ports, "VyOS LLDP supports only the global service switch")
    if not system and (global_cfg or ports):
        device.get("system", {}).pop("config", None)
        if not device.get("system"):
            device.pop("system", None)
    return {"global": global_cfg, "ports": ports}


def export(controls, interfaces):
    global_cfg, ports = controls["global"], controls["ports"]
    result = {}
    if global_cfg:
        cfg = {}
        for key, value in global_cfg.items():
            if key == SUPPRESS:
                cfg[key] = value
            elif key == "hello-timer":
                _require(type(value) is int and value >= 0, ERROR)
                cfg[key] = str(value)
            else:
                _require(type(value) is bool, ERROR)
                cfg[key] = value
        result["config"] = cfg
    if ports:
        declared = {item["name"] for item in interfaces.get("interface", [])}
        _require(ports.keys() <= declared, "LLDP interfaces must be declared base interfaces")
        result["interfaces"] = {
            "interface": [
                {"name": name, "config": {"name": name, "enabled": enabled}}
                for name, enabled in sorted(ports.items())
            ]
        }
    return {LLDP: result} if result else {}


def import_lldp(obj, platform=None):
    cfg = obj.get("config", {})
    global_cfg = {}
    if SUPPRESS in cfg:
        suppressions = cfg[SUPPRESS]
        _require(isinstance(suppressions, list) and suppressions)
        mapping = SONIC_TLV_FLAGS if platform == "sonic" else TLVS
        names = {v: k for k, v in mapping.items()}
        _require(all(isinstance(tlv, str) and tlv in names for tlv in suppressions))
        _require(len(suppressions) == len(set(suppressions)))
        if platform == "sonic":
            global_cfg.update({names[tlv]: True for tlv in suppressions})
        else:
            global_cfg["lldp-tlv"] = [
                {"name": names[tlv], "enabled": False} for tlv in suppressions
            ]
    if "enabled" in cfg:
        _require(type(cfg["enabled"]) is bool)
        global_cfg["lldp-enabled"] = cfg["enabled"]
    if "hello-timer" in cfg:
        # The caller applies the platform-specific native mapping after the
        # source configuration has passed the portable exact-reexport check.
        value = cfg["hello-timer"]
        _require(
            isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 5,
            "Expected an LLDP timer as a uint64 string",
        )
        global_cfg["lldp-timer"] = int(value)
    ports = {}
    for item in obj.get("interfaces", {}).get("interface", []):
        name, enabled = item["name"], item["config"]["enabled"]
        _require(type(enabled) is bool and item["config"].get("name") == name)
        _require(name not in ports, "Duplicate LLDP interface")
        ports[name] = enabled
    return global_cfg, ports


def bind(device, platform, physical_port):
    """Adapt the losslessly imported controls after remapping Ethernet names."""
    cfg = device.get("system", {}).get("config", {})
    if cfg.get("lldp-enabled") is True:
        if platform == "vyos":
            cfg["vyos-lldp-service"] = cfg.pop("lldp-enabled")
        elif platform == "nxos":
            del cfg["lldp-enabled"]
            cfg.setdefault("nxos-feature", []).append("lldp")
    if platform is not None:
        lldp.require_profile(platform, cfg)
    for row in device.get("interfaces", {}).get("interface", []):
        port = row["config"]
        if "lldp-transmit" not in port:
            continue
        name = row["name"]
        _require(physical_port.fullmatch(name), "Expected a physical LLDP interface")
        _require(platform != "vyos", "A VyOS interface list would change the service scope")
        if platform == "iosxr":
            lldp.require_xr_port(name, port)
        elif platform == "sonic":
            enabled = port.pop("lldp-transmit")
            del port["lldp-receive"]
            system = device.setdefault("system", {}).setdefault("config", {})
            system.setdefault("lldp-port", []).append({"name": name, "enabled": enabled})
