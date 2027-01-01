"""Scope IOS XR Ethernet Tree leaf settings to their native service or attachment."""

from collections import Counter

from .model import ConfigError


def consume(row, command, *, nested=False, evi=False):
    """Accept compact CLI and nested readback without inferring an explicit root."""
    if nested:
        if row.get("etree-role", "") is not None:
            raise ConfigError("Unexpected or repeated IOS XR E-Tree subcommand")
        role = command
    else:
        if command != "etree" and not command.startswith("etree "):
            return False
        if "etree-role" in row:
            raise ConfigError("Repeated IOS XR E-Tree setting")
        if command == "etree":
            # The validator rejects an empty section if its child never arrives.
            row["etree-role"] = None
            return True
        role = command[6:]
    if role != "leaf" and not (evi and role == "rt-leaf"):
        raise ConfigError("Unsupported IOS XR E-Tree role or scope")
    row["etree-role"] = role
    return True


def lines(row, depth):
    if "etree-role" not in row:
        return []
    prefix = " " * depth
    return [prefix + "etree", prefix + " " + row["etree-role"]]


def _domains(device):
    services = device.get("xr-services", {})
    evpn = device.get("xr-evpn", {})
    evis = {row["id"]: row for row in evpn.get("evi", [])}
    bridges = {
        (row["group"], row["bridge-domain"]): row for row in evpn.get("bridge-association", [])
    }
    settings = {
        (row["group"], row["bridge-domain"]): row for row in services.get("xr-bridge-settings", [])
    }
    ports = {}
    for row in services.get("ethernet-service", []):
        if row["kind"] == "bridge":
            ports.setdefault((row["group"], row["name"]), []).append(row)
    for key in bridges.keys() | ports.keys():
        bridge = bridges.get(key, {})
        yield bridge, evis.get(bridge.get("evi"), {}), settings.get(key, {}), ports.get(key, [])


def _segments(device):
    return {
        row["interface"].lower(): row
        for row in device.get("xr-evpn", {}).get("ethernet-segment", [])
    }


def _bound_segments(ports, segments):
    for port in ports:
        name = port["interface"].split(".", 1)[0].lower()
        if name in segments:
            yield segments[name]


def validate_device(device):
    """Keep incompatible isolation mechanisms out of a combined bridge."""
    segments = _segments(device)
    for bridge, evi, settings, ports in _domains(device):
        if evi.get("etree-role") == "rt-leaf" and any(
            segment.get("load-balancing-mode") == "single-active"
            for segment in _bound_segments(ports, segments)
        ):
            raise ConfigError("E-Tree RT leaf requires all-active multihoming")
        if bridge.get("etree-role") and "routed-interface" in settings:
            raise ConfigError("Use EVI scope for IOS XR E-Tree with a routed BVI")
        port_leaf = any("etree-role" in port for port in ports)
        if port_leaf and ("etree-role" in bridge or "etree-role" in evi):
            raise ConfigError("Ambiguous per-port and inherited E-Tree roles")
        if bridge.get("etree-role") and evi.get("etree-role") == "rt-leaf":
            raise ConfigError("Cannot combine label and route-target E-Tree modes")


def review(device):
    """Report missing topology checks even when a candidate matches its readback."""
    issues = set()
    for evi in device.get("xr-evpn", {}).get("evi", []):
        if "control-word-disable" in evi:
            issues.add("xr-evpn-peer-control-word-review-required")
        if "etree-role" in evi:
            issues.add("xr-etree-root-and-leaf-forwarding-review-required")
        if evi.get("etree-role") == "rt-leaf":
            issues.add("xr-etree-all-active-and-route-target-review-required")
            if not (evi.get("route-target-import") and evi.get("route-target-export")):
                issues.add("xr-etree-route-target-policy-incomplete")
    segments = _segments(device)
    grouped_pws = Counter(
        (pw["group"], pw["bridge-domain"])
        for pw in device.get("xr-services", {}).get("vpls-access-pw", [])
        if pw.get("split-horizon")
    )
    for bridge, evi, settings, ports in _domains(device):
        if evi.get("etree-role") == "rt-leaf" and not any(_bound_segments(ports, segments)):
            issues.add("xr-etree-all-active-segment-unresolved")
        membership = Counter("leaf" if p.get("etree-role") else "ordinary" for p in ports)
        if membership["leaf"] or "etree-role" in bridge or "etree-role" in evi:
            issues.add("xr-etree-root-and-leaf-forwarding-review-required")
            if "routed-interface" in settings:
                issues.add("xr-etree-bvi-root-and-irb-review-required")
            if membership["leaf"] and membership["ordinary"] and "flooding" not in settings:
                issues.add("xr-etree-mixed-ports-unknown-unicast-review-required")
        protected = sum(1 for port in ports if port.get("split-horizon"))
        if protected:
            issues.add("xr-bridge-local-isolation-and-uplink-review-required")
        if protected == 1 and len(ports) > 1:
            domain = ports[0]["group"], ports[0]["name"]
            if not grouped_pws[domain]:
                issues.add("xr-single-split-horizon-attachment-in-bridge")
    return issues
