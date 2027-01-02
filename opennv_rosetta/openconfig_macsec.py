"""Explicit MKA policies and physical IOS XE WAN and EOS attachments, without key material."""

import re

from . import macsec
from .model import ConfigError

ROOT = "openconfig-macsec:macsec"
_COMMON = (
    "name",
    "key-server-priority",
    "delay-protection",
    "include-icv-indicator",
    "use-updated-eth-header",
    "include-sci",
    "sak-rekey-interval",
)
_XE = {"iosxe", "iosxe_sdwan"}
_EOS_PORT = re.compile(r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}")
_WAN = {"profile": "iosxe", "wan-enabled": True}


def _export_policy(row):
    settings = dict(row["config"])
    cfg = {field: settings.pop(field) for field in _COMMON if field in settings}
    if "cipher-suite" in settings:
        cfg["macsec-cipher-suite"] = [settings.pop("cipher-suite").replace("-", "_")]
    if "security-policy" in settings:
        cfg["security-policy"] = settings.pop("security-policy").upper().replace("-", "_")
    if "confidentiality-offset-bytes" in settings:
        cfg["confidentiality-offset"] = f"{settings.pop('confidentiality-offset-bytes')}_BYTES"
    if "eos-mka-rekey-period" in settings:
        seconds = settings.pop("eos-mka-rekey-period")
        if seconds > 65535 or "sak-rekey-interval" in cfg:
            raise ConfigError("Cannot represent this EOS rekey period in OpenConfig")
        cfg["sak-rekey-interval"] = seconds
    if settings.get("eos-include-sci") is True:
        cfg["include-sci"] = settings.pop("eos-include-sci")
    if settings:
        # A peer allow list is not a local cipher. A policy window is not a port window.
        raise ConfigError("Cannot preserve all MACsec policy settings in OpenConfig")
    return {"name": row["name"], "config": cfg}


def _read_policy(row, platform):
    settings = dict(row["config"])
    cfg = {field: settings.pop(field) for field in _COMMON if field in settings}
    if "macsec-cipher-suite" in settings:
        suites = settings.pop("macsec-cipher-suite")
        if len(suites) != 1:
            raise ConfigError("Expected one explicit MACsec cipher suite")
        cfg["cipher-suite"] = suites[0].replace("_", "-")
    if "security-policy" in settings:
        cfg["security-policy"] = settings.pop("security-policy").lower().replace("_", "-")
    if "confidentiality-offset" in settings:
        cfg["confidentiality-offset-bytes"] = int(
            settings.pop("confidentiality-offset").split("_")[0]
        )
    if settings:
        raise ConfigError("Unsupported OpenConfig MACsec policy option")
    if platform == "eos":
        if "sak-rekey-interval" in cfg:
            cfg["eos-mka-rekey-period"] = cfg.pop("sak-rekey-interval")
        if "include-sci" in cfg:
            if cfg["include-sci"] is not True:
                raise ConfigError("Removing the EOS SCI setting cannot guarantee an explicit false")
            cfg["eos-include-sci"] = cfg.pop("include-sci")
    return {"name": row["name"], "config": cfg}


def take_ports(device, platform):
    """Remove only explicit activation plus a policy and optional per-port window."""
    ports = {}
    for row in device.get("interfaces", {}).get("interface", []):
        cfg = row["config"]
        if platform == "eos" and "macsec" in cfg:
            binding = cfg.pop("macsec")
            if not _EOS_PORT.fullmatch(row["name"]) or binding.keys() != {"policy"}:
                raise ConfigError("Expected only an EOS MACsec profile on a physical Ethernet port")
            ports[row["name"]] = binding
            continue
        if "managed-macsec" in cfg:
            source = "iosxe_sdwan"
            binding = cfg.pop("managed-macsec")
            if binding.pop("enabled", None) is not True:
                raise ConfigError("Expected explicit managed XE MACsec activation")
        elif cfg.get("macsec-transport") == _WAN:
            source = "iosxe"
            del cfg["macsec-transport"]
            binding = cfg.pop("macsec", {})
        else:
            continue
        if (
            platform != source
            or not macsec.MANAGED_PORT.fullmatch(row["name"])
            or "policy" not in binding
            or binding.keys() - {"policy", "replay-window"}
        ):
            raise ConfigError("Expected an explicit IOS XE MACsec WAN policy attachment")
        ports[row["name"]] = binding
    return ports


def export(native, ports, platform):
    if native.keys() != {"policy"} or not native["policy"]:
        raise ConfigError("Include the MACsec policies without switch-wide settings")
    rows = native["policy"]
    if platform is not None:
        macsec.policy_lines(platform, rows)
    policies = [_export_policy(row) for row in rows]
    result = {"mka": {"policies": {"policy": policies}}}
    if ports:
        names = {row["name"] for row in policies}
        interfaces = []
        for name, binding in ports.items():
            if binding["policy"] not in names:
                raise ConfigError("Include the referenced MACsec policy")
            cfg = {"name": name, "enable": True}
            if "replay-window" in binding:
                cfg["replay-protection"] = binding["replay-window"]
            interfaces.append(
                {"name": name, "config": cfg, "mka": {"config": {"mka-policy": binding["policy"]}}}
            )
        result["interfaces"] = {"interface": interfaces}
    return result


def read(data, platform):
    """Remaining fields must also pass the caller's exact export comparison."""
    rows = [_read_policy(row, platform) for row in data["mka"]["policies"]["policy"]]
    if platform is not None:
        macsec.policy_lines(platform, rows)
    ports = {}
    for row in data.get("interfaces", {}).get("interface", []):
        if platform not in _XE | {"eos"} or row["config"].get("enable") is not True:
            raise ConfigError("Active MACsec attachments require an IOS XE WAN or EOS target")
        binding = {"policy": row["mka"]["config"]["mka-policy"]}
        if "replay-protection" in row["config"]:
            if platform == "eos":
                raise ConfigError("Cannot move a port replay window to an EOS MACsec profile")
            binding["replay-window"] = row["config"]["replay-protection"]
        ports[row["name"]] = binding
    return {"policy": rows}, ports


def bind(device, ports, platform, interface_map):
    if not ports:
        return
    rows = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    for source, binding in ports.items():
        target = interface_map.get(source, source)
        if platform == "eos":
            if (
                target not in rows
                or not _EOS_PORT.fullmatch(target)
                or binding.keys() != {"policy"}
            ):
                raise ConfigError("Map each MACsec profile to a physical EOS Ethernet port")
            rows[target]["macsec"] = binding
            continue
        if target not in rows or not macsec.MANAGED_PORT.fullmatch(target):
            raise ConfigError("Map each MACsec attachment to an IOS XE Ethernet port")
        cfg = rows[target]
        if platform == "iosxe_sdwan":
            cfg["managed-macsec"] = {"enabled": True, **binding}
        else:
            cfg["macsec-transport"] = _WAN.copy()
            cfg["macsec"] = binding
