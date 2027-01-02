"""A version-pinned IPv4 VRRP profile for the bundled OpenConfig address model."""

from ipaddress import IPv4Address, ip_interface

from .model import ConfigError

IPV4 = "openconfig-if-ip:ipv4"
SWITCHES = {"nxos", "eos"}
TIMERS = {"ios", "iosxe", "iosxr", "eos", "sonic"}
ERROR = "Expected an active IPv4 VRRPv2 group on a numbered Ethernet port"


def _ports(device):
    return {p["name"]: p["config"] for p in device.get("interfaces", {}).get("interface", [])}


def _local(port, ethernet):
    addresses = [ip_interface(a) for a in port.get("address", []) if ":" not in a]
    if (
        len(addresses) != 1
        or not ethernet.fullmatch(port["name"])
        or port.get("address-client")
        or port.get("enabled") is False
        or port.get("vrf")
        or port.get("mode")
        or port.get("routed") is False
    ):
        raise ConfigError(ERROR)
    return addresses[0]


def _native(platform, port, local, cfg, group_name):
    number = cfg["virtual-router-id"]
    addresses = cfg["virtual-address"]
    if len(addresses) != 1:
        raise ConfigError("Supply one IPv4 virtual address per group")
    try:
        vip = IPv4Address(addresses[0])
    except ValueError:
        raise ConfigError(ERROR) from None
    net = local.network
    if (
        vip not in net
        or vip == local.ip
        or any(
            addr in (net.network_address, net.broadcast_address)
            or addr.is_multicast
            or addr.is_unspecified
            or addr.is_loopback
            or addr.is_reserved
            for addr in (vip, local.ip)
        )
    ):
        raise ConfigError("Expected distinct usable VRRP addresses in the same IPv4 subnet")
    prefix = f"{vip}/{net.prefixlen}"
    if platform == "vyos":
        row = {"name": group_name, "interface": port, "vrid": number, "address": [prefix]}
    elif platform == "sonic":
        row = {
            "interface": port,
            "vrid": number,
            "family": "ipv4",
            "version": 2,
            "virtual-address": [prefix],
        }
    elif platform == "iosxr":
        row = {
            "interface": port,
            "protocol": "vrrp",
            "family": "ipv4",
            "version": 2,
            "group-id": number,
            "address": str(vip),
        }
    elif platform in {"ios", "iosxe", "iosxe_sdwan", "nxos", "eos"}:
        row = {
            "profile": platform,
            "protocol": "vrrp",
            "group-id": number,
            "family": "shared" if platform == "eos" else "ipv4",
            "ipv4-address": str(vip),
        }
        if platform == "nxos":
            row["enabled"] = True
        if platform == "iosxe_sdwan":
            row.update({"address-family-mode": True, "vrrp-v2-compatibility": True})
    else:
        raise ConfigError("Specify a supported VRRP platform")
    if "priority" in cfg:
        row["priority"] = cfg["priority"]
    if "advertisement-interval" in cfg:
        seconds, remainder = divmod(cfg["advertisement-interval"], 100)
        if remainder or platform not in TIMERS:
            raise ConfigError("Expected whole-second VRRP advertisements on a supported target")
        row["advertisement-seconds"] = seconds
    if "preempt" in cfg:
        if platform == "sonic" or cfg["preempt"] and platform in {"eos", "ios", "iosxe"}:
            row["preempt"] = cfg["preempt"]
        elif not cfg["preempt"] and platform in {"vyos", "eos"}:
            row["no-preempt"] = True
        else:
            raise ConfigError("Cannot preserve the explicit VRRP preemption setting on this target")
    if "preempt-delay" in cfg:
        if platform not in {"iosxr", "vyos"} and not (
            platform in {"ios", "iosxe"} and cfg.get("preempt")
        ):
            raise ConfigError("Unsupported VRRP preemption delay on this target")
        row["preempt-delay"] = cfg["preempt-delay"]
    return row


def _groups(container, key):
    if key in container and not container[key]:
        raise ConfigError(ERROR)
    return container.pop(key, [])


def _version(platform, version):
    if platform == "iosxe_sdwan":
        if version != "2+3":
            raise ConfigError(
                "Managed XE uses v2 and v3 simultaneously. Confirm --vrrp-version 2+3"
            )
    elif not platform or type(version) is not int or version != 2:
        raise ConfigError("OpenConfig omits the VRRP version. Supply a target and --vrrp-version 2")


def take_native(device, platform, ethernet, version):
    ports = _ports(device)
    groups = {}
    routing = device.get("routing", {})
    system = device.get("system", {}).get("config", {})
    native = [(name, row) for name, port in ports.items() for row in _groups(port, "gateway-group")]
    if native and platform == "nxos":
        if "vrrp" not in system.get("nxos-feature", []):
            raise ConfigError("Include feature vrrp for classic NX-OS VRRP")
        system["nxos-feature"].remove("vrrp")
        if not system["nxos-feature"]:
            del system["nxos-feature"]
        if not system:
            del device["system"]["config"]
            if not device["system"]:
                del device["system"]
    for key, container, profile in (
        ("xr-gateway", routing, "iosxr"),
        ("sonic-vrrp", routing, "sonic"),
        ("vrrp-group", system, "vyos"),
    ):
        if key in container:
            if platform != profile:
                raise ConfigError(ERROR)
            native.extend((row["interface"], row) for row in _groups(container, key))
            if container is routing and not routing:
                del device["routing"]
            if container is system and not system:
                del device["system"]["config"]
                if not device["system"]:
                    del device["system"]
    if version is not None and not native:
        raise ConfigError("VRRP options require a supported VRRP group")
    if native and (platform == "iosxe_sdwan" or version is not None):
        _version(platform, version)
    if platform == "vyos" and len(native) > 1:
        raise ConfigError("Export one named VyOS VRRP group at a time")
    for name, row in native:
        if name not in ports or system.get("vrrp-version-3"):
            raise ConfigError(ERROR)
        port = ports[name]
        local = _local(port, ethernet)
        if platform in SWITCHES and name not in groups and port.pop("routed", None) is not True:
            raise ConfigError("Include no switchport for the VRRP port")
        if platform in {"vyos", "sonic"}:
            addresses = row.get("address" if platform == "vyos" else "virtual-address", [])
            vips = [a.partition("/")[0] for a in addresses]
        else:
            vips = [row.get("address" if platform == "iosxr" else "ipv4-address", "")]
        cfg = {"virtual-router-id": row.get("group-id", row.get("vrid")), "virtual-address": vips}
        for field in ("priority", "preempt", "preempt-delay"):
            if field in row:
                cfg[field] = row[field]
        if "no-preempt" in row:
            cfg["preempt"] = False
        if "advertisement-seconds" in row:
            cfg["advertisement-interval"] = row["advertisement-seconds"] * 100
        if _native(platform, name, local, cfg, row.get("name")) != row:
            raise ConfigError("VRRP version or options cannot be preserved by the selected profile")
        _add(groups, name, cfg)
    return groups


def _add(groups, name, cfg):
    rows = groups.setdefault(name, [])
    if any(
        g["virtual-router-id"] == cfg["virtual-router-id"]
        or g["virtual-address"] == cfg["virtual-address"]
        for g in rows
    ):
        raise ConfigError("Duplicate virtual address or VRID on the same port")
    rows.append(cfg)


def _addresses(port):
    for unit in port.get("subinterfaces", {}).get("subinterface", []):
        if unit["index"] == 0:
            yield from unit.get(IPV4, {}).get("addresses", {}).get("address", [])


def emit(groups, ports):
    for port in ports:
        if port["name"] not in groups:
            continue
        addresses = list(_addresses(port))
        if len(addresses) != 1:
            raise ConfigError(ERROR)
        addresses[0]["vrrp"] = {
            "vrrp-group": [
                {"virtual-router-id": cfg["virtual-router-id"], "config": cfg}
                for cfg in groups[port["name"]]
            ]
        }


def read(ports, platform, version, group_name):
    groups = {}
    for port in ports:
        for address in _addresses(port):
            for row in address.get("vrrp", {}).get("vrrp-group", []):
                cfg = row["config"]
                if not {"virtual-router-id", "virtual-address"} <= cfg.keys() or cfg.keys() - {
                    "virtual-router-id",
                    "virtual-address",
                    "priority",
                    "preempt",
                    "preempt-delay",
                    "advertisement-interval",
                }:
                    raise ConfigError(ERROR)
                _add(groups, port["name"], cfg)
    if groups:
        _version(platform, version)
        if platform == "vyos":
            if (
                not isinstance(group_name, str)
                or not group_name
                or sum(map(len, groups.values())) != 1
            ):
                raise ConfigError("VyOS needs one VRRP group and its local --vrrp-group name")
        elif group_name is not None:
            raise ConfigError("--vrrp-group requires a VyOS target")
    elif version is not None or group_name is not None:
        raise ConfigError("VRRP options require a supported VRRP group")
    return groups


def bind(device, groups, platform, mapping, ethernet, group_name):
    ports = _ports(device)
    if groups and platform == "nxos":
        system = device.setdefault("system", {}).setdefault("config", {})
        system.setdefault("nxos-feature", []).append("vrrp")
    for name, configs in groups.items():
        target = mapping.get(name, name)
        port = ports[target]
        local = _local(port, ethernet)
        if platform in SWITCHES:
            port["routed"] = True
        for cfg in configs:
            row = _native(platform, target, local, cfg, group_name)
            if platform == "vyos":
                device.setdefault("system", {}).setdefault("config", {})["vrrp-group"] = [row]
            elif platform in {"iosxr", "sonic"}:
                key = "xr-gateway" if platform == "iosxr" else "sonic-vrrp"
                device.setdefault("routing", {}).setdefault(key, []).append(row)
            else:
                port.setdefault("gateway-group", []).append(row)
