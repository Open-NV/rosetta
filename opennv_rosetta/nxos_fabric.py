"""Small NX-OS FCoE and FabricPath switching projection."""

from __future__ import annotations

import re

from .model import ConfigError

_FABRICPATH_INTERFACE = re.compile(r"(?i)(?:Ethernet[0-9]+/[0-9]+(?:/[0-9]+)?|port-channel[0-9]+)")


def _fail(message="Invalid legacy NX-OS switching configuration"):
    raise ConfigError(message)


def validate_device(device):
    """Validate the represented statements and contradictions within the candidate."""
    fcoe_vsans = {}
    for row in device.get("vlans", {}).get("vlan", []):
        config = row.get("config", {})
        if "nxos-fcoe-vsan" not in config:
            continue
        vlan = row["vlan-id"]
        vsan = config["nxos-fcoe-vsan"]
        if vlan == 1:
            _fail("FCoE cannot use VLAN 1")
        if isinstance(vsan, bool) or not isinstance(vsan, int) or not 1 <= vsan <= 4093:
            _fail("Invalid NX-OS FCoE VSAN mapping")
        if vsan in fcoe_vsans:
            _fail("An FCoE VSAN cannot map to multiple VLANs")
        fcoe_vsans[vsan] = vlan

    private_vlans = set()
    private = device.get("private-vlan", {})
    for domain in private.get("pvlan-domain", []):
        private_vlans.add(domain["primary-vlan"])
        private_vlans.update(row["vlan-id"] for row in domain.get("pvlan-secondary", []))
    if any(vlan in private_vlans for vlan in fcoe_vsans.values()):
        _fail("FCoE VLAN cannot participate in a private VLAN")

    for row in device.get("interfaces", {}).get("interface", []):
        config = row.get("config", {})
        if "nxos-fabricpath" not in config:
            continue
        if config["nxos-fabricpath"] is not True:
            _fail("NX-OS FabricPath port mode is a presence flag")
        if not _FABRICPATH_INTERFACE.fullmatch(row["name"]):
            _fail("FabricPath mode requires an Ethernet or port-channel interface")
        if config.get("routed") is True or {
            "mode",
            "access-vlan",
            "native-vlan",
            "trunk-allowed",
            "dtp-mode",
            "dtp-nonegotiate",
            "vlan-mapping",
            "channel-group",
            "address",
            "vrf",
        }.intersection(config):
            _fail("FabricPath port mode conflicts with routed or ordinary switchport settings")


def require_profile(profile, device):
    has_fcoe = any(
        "nxos-fcoe-vsan" in row.get("config", {}) for row in device.get("vlans", {}).get("vlan", [])
    )
    has_fabricpath = any(
        "nxos-fabricpath" in row.get("config", {})
        for row in device.get("interfaces", {}).get("interface", [])
    )
    if profile != "nxos" and (has_fcoe or has_fabricpath):
        raise ConfigError("Legacy FCoE and FabricPath settings require the NX-OS profile")


def vlan_lines(profile, vlan_config):
    if "nxos-fcoe-vsan" not in vlan_config:
        return []
    if profile != "nxos":
        raise ConfigError("FCoE VLAN-to-VSAN mapping requires the NX-OS profile")
    return [f" fcoe vsan {vlan_config['nxos-fcoe-vsan']}"]


def interface_lines(profile, interface_config):
    if "nxos-fabricpath" not in interface_config:
        return []
    if profile != "nxos":
        raise ConfigError("FabricPath interface mode requires the NX-OS profile")
    return [" switchport mode fabricpath"]
