"""Move a complete set of static Layer 2 VXLAN bindings between NX-OS and EOS."""

from copy import deepcopy
from ipaddress import ip_interface

from .cisco_nve import _is_vtep
from .model import ConfigError

FEATURES = ("nv-overlay", "vn-segment-vlan-based")


def _nexus(overlay):
    if (
        overlay.keys() != {"profile", "feature", "cisco-vlan-vni", "nve-interface"}
        or overlay["profile"] != "nxos"
        or set(overlay["feature"]) != set(FEATURES)
        or len(overlay["nve-interface"]) != 1
    ):
        raise ConfigError("Expected one static NX-OS NVE and both VXLAN features")
    vti = overlay["nve-interface"][0]
    if (
        vti["name"] != "nve1"
        or vti.keys() != {"name", "source-interface", "member-vni"}
        or any(row["replication"] != "ingress-static" for row in vti["member-vni"])
    ):
        raise ConfigError("Only static Layer 2 members of nve1 can use this conversion")
    mappings = overlay["cisco-vlan-vni"]
    peers = {row["vni"]: row["peer-ip"] for row in vti["member-vni"]}
    if set(peers) != {row["vni"] for row in mappings}:
        raise ConfigError("Each static VNI needs a VLAN and a peer list")
    return vti, mappings, {row["vlan"]: peers[row["vni"]] for row in mappings}


def _arista(overlay):
    if overlay.keys() != {"profile", "vxlan-interface"} or len(overlay["vxlan-interface"]) != 1:
        raise ConfigError("Expected one static EOS VXLAN interface without EVPN or VARP")
    vti = overlay["vxlan-interface"][0]
    if vti["name"] != "Vxlan1" or vti.get("udp-port", 4789) != 4789:
        raise ConfigError("NX-OS requires UDP port 4789 and this conversion expects Vxlan1")
    mappings = vti.get("vlan-map", [])
    peers = {row["vlan"]: row["vtep"] for row in vti.get("vlan-flood", [])}
    # An EOS per-VLAN list replaces the default. Freeze the effective list on
    # each current VNI because NX-OS has no equivalent default in this profile.
    for row in mappings:
        peers.setdefault(row["vlan"], vti.get("flood-vtep", []))
    return vti, mappings, peers


def convert(device, target):
    """Translate only the overlay and its loopback. Access and underlay ports are site-specific."""
    source = "eos-vxlan" if target == "nxos" else "cisco-nve"
    if device.keys() != {source, "vlans", "interfaces"}:
        raise ConfigError(
            "Supply the static tunnel, loopback and mapped VLANs as a separate configuration"
        )
    result = deepcopy(device)
    overlay = result.pop(source)
    vti, mappings, peers = (_arista if target == "nxos" else _nexus)(overlay)
    vlans = {row["vlan-id"] for row in device["vlans"].get("vlan", [])}
    if (
        not mappings
        or len(mappings) != len(vlans)
        or set(peers) != vlans
        or not all(peers.values())
    ):
        raise ConfigError("Each declared VLAN needs exactly one VNI and at least one remote VTEP")
    source_port = vti["source-interface"]
    ports = {row["name"]: row for row in result["interfaces"].get("interface", [])}
    if set(ports) != {source_port, vti["name"]}:
        raise ConfigError("Supply the source loopback and the tunnel interface only")
    loop = ports[source_port]["config"]
    tunnel = ports[vti["name"]]
    if (
        loop.keys() - {"name", "address", "description", "enabled"}
        or len(loop.get("address", [])) != 1
        or "enabled" not in tunnel["config"]
        or tunnel["config"].keys() - {"name", "description", "enabled"}
    ):
        raise ConfigError(
            "Set the tunnel admin state explicitly and provide one source loopback address"
        )
    address = ip_interface(loop["address"][0])
    endpoints = {ip for values in peers.values() for ip in values}
    if (
        address.network.prefixlen != 32
        or not _is_vtep(str(address.ip))
        or str(address.ip) in endpoints
        or not all(_is_vtep(ip) for ip in endpoints)
    ):
        raise ConfigError("Use a unicast IPv4 /32 for the local VTEP and separate remote peers")
    name = "nve1" if target == "nxos" else "Vxlan1"
    tunnel["name"] = tunnel["config"]["name"] = name
    base = {"source-interface": source_port, "name": name}
    if target == "nxos":
        members = [
            {
                "vni": row["vni"],
                "replication": "ingress-static",
                "peer-ip": list(peers[row["vlan"]]),
            }
            for row in mappings
        ]
        result["cisco-nve"] = {
            "profile": "nxos",
            "feature": list(FEATURES),
            "cisco-vlan-vni": mappings,
            "nve-interface": [{**base, "member-vni": members}],
        }
    else:
        floods = [{"vlan": row["vlan"], "vtep": peers[row["vlan"]]} for row in mappings]
        result["eos-vxlan"] = {
            "profile": "eos",
            "vxlan-interface": [
                {**base, "udp-port": 4789, "vlan-map": mappings, "vlan-flood": floods}
            ],
        }
    return result
