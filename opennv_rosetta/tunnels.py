"""Strict native GRE/IP tunnel subset with explicit platform boundaries."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError, ip, validate_data_interface_name

NATIVE_MODE = {
    "ios": "gre ip",
    "iosxe": "gre ip",
    "iosxe_sdwan": "gre ip",
    "nxos": "gre ip",
    "iosxr": "gre ipv4 encap",
    "eos": "gre",
}
CLI_PROFILES = set(NATIVE_MODE)
VYOS_SOURCE = re.compile(r"(?:lo|(?:eth|lan|bond|dum|tun|br)[0-9]+(?:\.[0-9]+)?)")
IDENTIFIER_PROFILES = {"ios", "iosxe", "vyos"}
VYOS_PROFILE = "vyos"
PROFILES = CLI_PROFILES | {VYOS_PROFILE}
IFACE_NAME = re.compile(
    r"(?:Loopback|GigabitEthernet|FastEthernet|TenGigabitEthernet|Ethernet|Port-Channel|Port-channel|Management|Tunnel)[0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?"
)


def _source(value: str) -> tuple[str, str]:
    try:
        return "source-address", ip(value, family=4)
    except ConfigError:
        try:
            return "source-address", ip(value, family=6)
        except ConfigError:
            if " " in value:
                value = re.sub(
                    r"^(Loopback|GigabitEthernet|FastEthernet|TenGigabitEthernet|Ethernet|Port-Channel|Port-channel|Management|Tunnel) (\d)",
                    r"\1\2",
                    value,
                )
            if not isinstance(value, str) or not IFACE_NAME.fullmatch(value):
                raise ConfigError("Invalid tunnel source") from None
            validate_data_interface_name(value)
            return "source-interface", value


def _set(cfg: dict, key: str, value) -> None:
    if key in cfg:
        raise ConfigError("Duplicate tunnel option")
    cfg[key] = value


def _nhrp_endpoint(value):
    addr = ip_address(ip(value, family=4))
    if (
        addr.is_multicast
        or addr.is_unspecified
        or addr.is_loopback
        or str(addr) == "255.255.255.255"
    ):
        raise ConfigError("Expected a unicast NHRP address")
    return str(addr)


def _add_nhs(
    nhrp: dict,
    protocol: str | None,
    nbma: str | None = None,
    multicast: bool = False,
    dynamic: bool = False,
) -> None:
    entry = {"protocol-address": "dynamic" if dynamic else ip(protocol, family=4)}
    if dynamic:
        entry["dynamic"] = True
    if nbma is not None:
        entry["nbma-address"] = ip(nbma, family=4)
    if multicast:
        entry["multicast"] = True
    servers = nhrp.setdefault("nhs", [])
    if entry in servers or any(
        protocol is not None and row.get("protocol-address") == entry.get("protocol-address")
        for row in servers
    ):
        raise ConfigError("Duplicate NHRP server")
    servers.append(entry)


def _add_static_map(nhrp: dict, protocol: str, nbma: str) -> None:
    entry = {"protocol-address": ip(protocol, family=4), "nbma-address": ip(nbma, family=4)}
    maps = nhrp.setdefault("static-map", [])
    if any(row["protocol-address"] == entry["protocol-address"] for row in maps):
        raise ConfigError("Duplicate NHRP map")
    maps.append(entry)


def _add_multicast_map(nhrp: dict, nbma: str) -> None:
    address = ip(nbma, family=4)
    mappings = nhrp.setdefault("multicast-map", [])
    if address in mappings:
        raise ConfigError("Duplicate NHRP multicast map")
    mappings.append(address)


def _identifier(value):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", value) or int(value) > 4294967295:
        raise ConfigError("Invalid GRE tunnel identifier")
    return int(value)


def _valid_interface(profile, name):
    if profile == "vyos":
        return re.fullmatch(r"tun[0-9]+", name)
    if profile == "iosxr":
        return re.fullmatch(r"tunnel-ip[0-9]+", name)
    return re.fullmatch(r"(?:Tunnel|tunnel)[0-9]+", name)


def cli(profile: str, interface: str, line: str, cfg: dict) -> bool:
    """Parse selected tunnel-interface CLI statements; reject keying material."""
    if profile not in CLI_PROFILES:
        return False
    if not _valid_interface(profile, interface):
        if re.match(r"tunnel (?:source|destination|mode|key|path-mtu-discovery)(?: |$)", line):
            raise ConfigError("Tunnel options require a tunnel interface")
        return False
    if profile in {"ios", "iosxe"} and (
        line in {"tunnel mode gre multipoint", "no ip nhrp map multicast dynamic"}
        or line.startswith("ip nhrp ")
    ):
        settings = cfg.setdefault("ip-tunnel", {"profile": profile})
        if settings.get("profile") != profile:
            raise ConfigError("Tunnel profile does not match native target")
        if line == "tunnel mode gre multipoint":
            _set(settings, "mode", "gre-ipv4-multipoint")
            return True
        nhrp = settings.setdefault("nhrp", {})
        if m := re.fullmatch(r"ip nhrp network-id ([1-9][0-9]{0,9})", line):
            value = int(m[1])
            if value > 4294967295:
                raise ConfigError("Invalid NHRP network identifier")
            _set(nhrp, "network-id", value)
            return True
        if line in {"ip nhrp map multicast dynamic", "no ip nhrp map multicast dynamic"}:
            _set(nhrp, "map-multicast-dynamic", not line.startswith("no "))
            return True
        if m := re.fullmatch(r"ip nhrp nhs ((?:[0-9]{1,3}\.){3}[0-9]{1,3})", line):
            _add_nhs(nhrp, m[1])
            return True
        if m := re.fullmatch(
            r"ip nhrp nhs ((?:[0-9]{1,3}\.){3}[0-9]{1,3}) nbma ((?:[0-9]{1,3}\.){3}[0-9]{1,3})( multicast)?",
            line,
        ):
            _add_nhs(nhrp, m[1], m[2], bool(m[3]))
            return True
        if m := re.fullmatch(
            r"ip nhrp map ((?:[0-9]{1,3}\.){3}[0-9]{1,3}) ((?:[0-9]{1,3}\.){3}[0-9]{1,3})", line
        ):
            _add_static_map(nhrp, m[1], m[2])
            return True
        if m := re.fullmatch(r"ip nhrp map multicast ((?:[0-9]{1,3}\.){3}[0-9]{1,3})", line):
            _add_multicast_map(nhrp, m[1])
            return True
        if m := re.fullmatch(r"ip nhrp holdtime ([1-9][0-9]{0,4})", line):
            value = int(m[1])
            if value > 65535:
                raise ConfigError("Invalid NHRP holdtime")
            _set(nhrp, "holdtime", value)
            return True
        if line in {"ip nhrp redirect", "ip nhrp shortcut"}:
            _set(nhrp, line.split()[-1], True)
            return True
        if line.startswith(
            ("ip nhrp authentication ", "ip nhrp map ", "ip nhrp redirect", "ip nhrp shortcut")
        ):
            raise ConfigError("Unsupported NHRP option")
        return False
    if not line.startswith(("tunnel ", "keepalive ")):
        return False
    settings = cfg.setdefault("ip-tunnel", {"profile": profile})
    if settings.get("profile") != profile:
        raise ConfigError("Tunnel profile does not match native target")
    if profile in IDENTIFIER_PROFILES and (m := re.fullmatch(r"tunnel key (\S+)", line)):
        _set(settings, "gre-identifier", _identifier(m[1]))
        return True
    if m := re.fullmatch(r"tunnel source (.+)", line):
        literal = m[1]
        qualifier = literal.startswith("interface ")
        if qualifier and profile != "eos":
            return False
        key, value = _source(literal.removeprefix("interface "))
        if qualifier and key != "source-interface":
            return False
        _set(settings, key, value)
        return True
    if m := re.fullmatch(r"tunnel destination (\S+)", line):
        _set(settings, "destination", ip(m[1]))
        return True
    if profile == "iosxr" and line in {"tunnel mode gre ipv4", "tunnel mode gre ipv6"}:
        _set(settings, "mode", "gre-" + line.split()[-1])
        return True
    if line == "tunnel mode " + NATIVE_MODE[profile]:
        _set(settings, "mode", "gre-ipv4-encap" if profile == "iosxr" else "gre-ipv4")
        return True
    if profile in {"ios", "iosxe", "eos"} and line == "tunnel path-mtu-discovery":
        _set(settings, "path-mtu-discovery", True)
        return True
    if profile in {"ios", "iosxe"} and (
        m := re.fullmatch(r"keepalive ([1-9][0-9]{0,4}) ([1-9][0-9]{0,2})", line)
    ):
        _set(settings, "keepalive", {"period": int(m[1]), "retries": int(m[2])})
        return True
    return False


def vyos(tokens: tuple[str, ...], cfg: dict) -> bool:
    """Parse selected `set interfaces tunnel` GRE statements."""
    if len(tokens) < 5 or tokens[:3] != ("set", "interfaces", "tunnel"):
        return False
    settings = cfg.setdefault("ip-tunnel", {"profile": VYOS_PROFILE})
    if settings.get("profile") != VYOS_PROFILE:
        raise ConfigError("Tunnel profile does not match native target")
    tail = tokens[4:]
    if tail == ("enable-multicast",):
        _set(settings, "enable-multicast", True)
        return True
    if len(tail) == 4 and tail[:3] == ("parameters", "ip", "key"):
        _set(settings, "gre-identifier", _identifier(tail[3]))
        return True
    if len(tail) == 2 and tail[0] in {"mtu", "description", "vrf"}:
        if tail[0] == "mtu":
            if not re.fullmatch(r"[1-9][0-9]{1,4}", tail[1]):
                return False
            value = int(tail[1])
        else:
            value = tail[1]
        _set(cfg, tail[0], value)
        return True
    if tail == ("disable",):
        _set(cfg, "enabled", False)
        return True
    if tail == ("encapsulation", "gre"):
        _set(settings, "mode", "gre-ipv4")
        return True
    if tail == ("encapsulation", "ip6gre"):
        _set(settings, "mode", "gre-ipv6")
        return True
    if len(tail) == 2 and tail[0] == "source-address":
        _set(settings, "source-address", ip(tail[1]))
        return True
    if len(tail) == 2 and tail[0] == "source-interface":
        if not VYOS_SOURCE.fullmatch(tail[1]):
            return False
        _set(settings, "source-interface", tail[1])
        return True
    if len(tail) == 2 and tail[0] == "remote":
        _set(settings, "destination", ip(tail[1]))
        return True
    if len(tail) == 2 and tail[0] == "address":
        address = ip(tail[1], "interface")
        addresses = cfg.setdefault("address", [])
        if address in addresses:
            raise ConfigError("Duplicate tunnel interface address")
        addresses.append(address)
        return True
    if tail and tail[0] == "parameters":
        raise ConfigError("Unmodeled tunnel parameters are not accepted")
    return False


def vyos_nhrp(tokens: tuple[str, ...], cfg: dict) -> bool:
    """Collect explicit hub or spoke settings independently of command order."""
    if len(tokens) < 6 or tokens[:3] != ("set", "protocols", "nhrp") or tokens[3] != "tunnel":
        return False
    interface, tail = tokens[4], tokens[5:]
    if not re.fullmatch(r"tun[0-9]+", interface):
        raise ConfigError("Invalid NHRP tunnel interface")
    settings = cfg.setdefault("ip-tunnel", {"profile": "vyos"})
    if settings.get("profile") != "vyos":
        raise ConfigError("Tunnel profile does not match native target")
    nhrp = settings.setdefault("nhrp", {})
    if len(tail) == 2 and tail[0] == "network-id" and re.fullmatch(r"[1-9][0-9]{0,9}", tail[1]):
        value = int(tail[1])
        if value > 4294967295:
            raise ConfigError("Invalid NHRP network identifier")
        _set(nhrp, "network-id", value)
        return True
    if tail == ("multicast", "dynamic"):
        _set(nhrp, "map-multicast-dynamic", True)
        return True
    if len(tail) == 2 and tail[0] == "multicast":
        _add_multicast_map(nhrp, tail[1])
        return True
    if len(tail) == 5 and tail[:3] == ("nhs", "tunnel-ip", "dynamic") and tail[3] == "nbma":
        _add_nhs(nhrp, None, tail[4], dynamic=True)
        return True
    if len(tail) == 5 and tail[:2] == ("nhs", "tunnel-ip") and tail[3] == "nbma":
        _add_nhs(nhrp, tail[2], tail[4])
        return True
    if len(tail) == 5 and tail[:2] == ("map", "tunnel-ip") and tail[3] == "nbma":
        _add_static_map(nhrp, tail[2], tail[4])
        return True
    if len(tail) == 2 and tail[0] == "holdtime" and re.fullmatch(r"[1-9][0-9]{0,4}", tail[1]):
        value = int(tail[1])
        if value > 65535:
            raise ConfigError("Invalid NHRP holdtime")
        _set(nhrp, "holdtime", value)
        return True
    if tail in {("redirect",), ("shortcut",)}:
        _set(nhrp, tail[0], True)
        return True
    if tail and tail[0] in {"authentication", "map", "holdtime", "redirect", "shortcut"}:
        raise ConfigError("Unsupported NHRP option")
    return False


def validate(profile: str, interface: str, settings: dict) -> None:
    if profile not in PROFILES:
        raise ConfigError("IP tunnel is not supported by this profile")
    if not _valid_interface(profile, interface):
        raise ConfigError("IP tunnel settings require a tunnel interface")
    allowed = {
        "gre-identifier",
        "profile",
        "mode",
        "source-address",
        "source-interface",
        "destination",
        "path-mtu-discovery",
        "keepalive",
        "nhrp",
        "enable-multicast",
    }
    if not isinstance(settings, dict) or set(settings) - allowed:
        raise ConfigError("Unsupported tunnel field")
    if settings.get("profile") != profile:
        raise ConfigError("Tunnel profile does not match candidate")
    if ("source-address" in settings) == ("source-interface" in settings):
        raise ConfigError("Tunnel requires exactly one typed source")
    mode = settings.get("mode")
    if mode == "gre-ipv4-multipoint":
        if (
            profile not in {"ios", "iosxe", "vyos"}
            or "source-interface" not in settings
            or "destination" in settings
        ):
            raise ConfigError("Invalid mGRE tunnel endpoints")
        nhrp = settings.get("nhrp")
        nhrp_fields = {
            "network-id",
            "map-multicast-dynamic",
            "multicast-map",
            "nhs",
            "static-map",
            "holdtime",
            "redirect",
            "shortcut",
        }
        if not isinstance(nhrp, dict) or set(nhrp) - nhrp_fields:
            raise ConfigError("Unsupported NHRP field")
        network_id = nhrp.get("network-id")
        if type(network_id) is not int or not 1 <= network_id <= 4294967295:
            raise ConfigError("Invalid NHRP network identifier")
        if "map-multicast-dynamic" in nhrp and (
            type(nhrp["map-multicast-dynamic"]) is not bool
            or (profile == "vyos" and not nhrp["map-multicast-dynamic"])
        ):
            raise ConfigError("Invalid dynamic NHRP multicast mapping")
        for field in ("nhs", "static-map", "multicast-map"):
            rows = nhrp.get(field, [])
            if not isinstance(rows, list):
                raise ConfigError("Invalid NHRP mappings")
        for server in nhrp.get("nhs", []):
            if not isinstance(server, dict) or set(server) - {
                "protocol-address",
                "nbma-address",
                "multicast",
                "dynamic",
            }:
                raise ConfigError("Invalid NHRP server")
            if profile == "vyos":
                if "nbma-address" not in server or "multicast" in server:
                    raise ConfigError("VyOS NHS requires an explicit NBMA endpoint")
            elif "dynamic" in server or ("multicast" in server and "nbma-address" not in server):
                raise ConfigError("Unsupported Cisco NHS options")
            if "dynamic" in server and server["dynamic"] is not True:
                raise ConfigError("Invalid dynamic NHS flag")
            if server.get("dynamic") is True:
                if server.get("protocol-address") != "dynamic" or "nbma-address" not in server:
                    raise ConfigError("Invalid dynamic NHRP server")
            elif _nhrp_endpoint(server.get("protocol-address")) != server["protocol-address"]:
                raise ConfigError("Invalid NHRP server")
            if (
                "nbma-address" in server
                and _nhrp_endpoint(server["nbma-address"]) != server["nbma-address"]
            ):
                raise ConfigError("Invalid NHRP server NBMA")
            if "multicast" in server and server["multicast"] is not True:
                raise ConfigError("Invalid NHRP server multicast flag")
        for mapping in nhrp.get("static-map", []):
            if not isinstance(mapping, dict) or set(mapping) != {
                "protocol-address",
                "nbma-address",
            }:
                raise ConfigError("Invalid NHRP map")
            if any(_nhrp_endpoint(mapping[k]) != mapping[k] for k in mapping):
                raise ConfigError("Invalid NHRP map address")
        if any(_nhrp_endpoint(address) != address for address in nhrp.get("multicast-map", [])):
            raise ConfigError("Invalid NHRP multicast map")
        if "holdtime" in nhrp and (
            type(nhrp["holdtime"]) is not int or not 1 <= nhrp["holdtime"] <= 65535
        ):
            raise ConfigError("Invalid NHRP holdtime")
        for flag in ("redirect", "shortcut"):
            if flag in nhrp and nhrp[flag] is not True:
                raise ConfigError("Invalid NHRP flag")
        source = settings["source-interface"]
        source_pattern = VYOS_SOURCE if profile == "vyos" else IFACE_NAME
        if not source_pattern.fullmatch(source) or source == interface:
            raise ConfigError("Invalid tunnel source interface")
        if (
            "gre-identifier" in settings
            or "path-mtu-discovery" in settings
            or "keepalive" in settings
        ):
            raise ConfigError("Unsupported mGRE option")
        if "enable-multicast" in settings and (
            profile != "vyos" or settings["enable-multicast"] is not True
        ):
            raise ConfigError("Invalid mGRE multicast setting")
        return
    if "nhrp" in settings or "enable-multicast" in settings:
        raise ConfigError("These options require an mGRE tunnel")
    destination = ip(settings.get("destination"))
    source_family = None
    if "source-address" in settings:
        source = ip(settings["source-address"])
        if source == destination:
            raise ConfigError("Identical GRE endpoints")
        source_family = 4 if "." in source else 6
    else:
        source = settings["source-interface"]
        source_pattern = VYOS_SOURCE if profile == "vyos" else IFACE_NAME
        if (
            not isinstance(source, str)
            or not source_pattern.fullmatch(source)
            or source == interface
        ):
            raise ConfigError("Invalid tunnel source interface")
    dest_family = 4 if "." in destination else 6
    if source_family and source_family != dest_family:
        raise ConfigError("Tunnel endpoint address families differ")
    if "gre-identifier" in settings:
        value = settings["gre-identifier"]
        if (
            profile not in IDENTIFIER_PROFILES
            or mode != "gre-ipv4"
            or type(value) is not int
            or not 0 <= value <= 4294967295
        ):
            raise ConfigError("Invalid GRE identifier")
    if profile == "iosxr" and "source-interface" in settings:
        raise ConfigError("This GRE profile requires an explicit source address")
    if profile == "iosxe_sdwan" and "source-interface" in settings:
        if not re.fullmatch(r"GigabitEthernet[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?", source):
            raise ConfigError("Managed GRE interface sources require a GigabitEthernet port")
    allowed_modes = (
        {"gre-ipv4-encap", "gre-ipv4", "gre-ipv6"} if profile == "iosxr" else {"gre-ipv4"}
    )
    if profile == "vyos":
        allowed_modes.add("gre-ipv6")
    if (
        mode not in allowed_modes
        or (mode != "gre-ipv6" and dest_family != 4)
        or (mode == "gre-ipv6" and dest_family != 6)
    ):
        raise ConfigError("Tunnel mode and endpoint family do not agree")
    if "path-mtu-discovery" in settings:
        if profile not in {"ios", "iosxe", "eos"} or settings["path-mtu-discovery"] is not True:
            raise ConfigError("Path MTU discovery is not supported in this profile")
    if "keepalive" in settings:
        keepalive = settings["keepalive"]
        if (
            profile not in {"ios", "iosxe"}
            or not isinstance(keepalive, dict)
            or set(keepalive) != {"period", "retries"}
        ):
            raise ConfigError("Tunnel keepalive is not supported in this profile")
        if type(keepalive["period"]) is not int or not 1 <= keepalive["period"] <= 32767:
            raise ConfigError("Invalid tunnel keepalive period")
        if type(keepalive["retries"]) is not int or not 1 <= keepalive["retries"] <= 255:
            raise ConfigError("Invalid tunnel keepalive retries")


def render_cli(profile: str, interface: str, settings: dict) -> list[str]:
    if settings.get("profile") != profile:
        raise ConfigError("Tunnel profile does not match render target")
    validate(profile, interface, settings)
    if settings["mode"] == "gre-ipv4-multipoint":
        nhrp = settings["nhrp"]
        lines = [" tunnel mode gre multipoint", " tunnel source " + settings["source-interface"]]
        if "network-id" in nhrp:
            lines.append(f" ip nhrp network-id {nhrp['network-id']}")
        if "map-multicast-dynamic" in nhrp:
            prefix = "" if nhrp["map-multicast-dynamic"] else "no "
            lines.append(f" {prefix}ip nhrp map multicast dynamic")
        lines.extend(
            " ip nhrp map multicast " + address for address in nhrp.get("multicast-map", [])
        )
        lines.extend(
            f" ip nhrp map {row['protocol-address']} {row['nbma-address']}"
            for row in nhrp.get("static-map", [])
        )
        for server in nhrp.get("nhs", []):
            command = " ip nhrp nhs " + server["protocol-address"]
            if "nbma-address" in server:
                command += " nbma " + server["nbma-address"]
            if server.get("multicast"):
                command += " multicast"
            lines.append(command)
        if "holdtime" in nhrp:
            lines.append(f" ip nhrp holdtime {nhrp['holdtime']}")
        for flag in ("redirect", "shortcut"):
            if nhrp.get(flag):
                lines.append(" ip nhrp " + flag)
        return lines
    source = settings.get("source-address", settings.get("source-interface"))
    native_mode = NATIVE_MODE[profile]
    if profile == "iosxr" and settings["mode"] in {"gre-ipv4", "gre-ipv6"}:
        native_mode = settings["mode"].replace("-", " ")
    lines = [" tunnel mode " + native_mode]
    if profile == "eos" and "source-interface" in settings:
        lines.append(" tunnel source interface " + source)
    else:
        lines.append(" tunnel source " + source)
    lines.append(" tunnel destination " + settings["destination"])
    if "gre-identifier" in settings:
        lines.append(f" tunnel key {settings['gre-identifier']}")
    if settings.get("path-mtu-discovery"):
        lines.append(" tunnel path-mtu-discovery")
    if "keepalive" in settings:
        k = settings["keepalive"]
        lines.append(f" keepalive {k['period']} {k['retries']}")
    return lines


def render_vyos(interface: str, settings: dict) -> list[str]:
    if settings.get("profile") != VYOS_PROFILE:
        raise ConfigError("Tunnel profile does not match render target")
    validate("vyos", interface, settings)
    base = f"set interfaces tunnel {interface}"
    if settings["mode"] == "gre-ipv4-multipoint":
        tunnel = f"set interfaces tunnel {interface}"
        lines = [
            f"{tunnel} encapsulation gre",
            f"{tunnel} source-interface {settings['source-interface']}",
        ]
        if settings.get("enable-multicast"):
            lines.insert(1, f"{tunnel} enable-multicast")
        base = f"set protocols nhrp tunnel {interface}"
        nhrp = settings["nhrp"]
        if "network-id" in nhrp:
            lines.append(f"{base} network-id {nhrp['network-id']}")
        if nhrp.get("map-multicast-dynamic"):
            lines.append(f"{base} multicast dynamic")
        lines.extend(f"{base} multicast {address}" for address in nhrp.get("multicast-map", []))
        lines.extend(
            f"{base} map tunnel-ip {m['protocol-address']} nbma {m['nbma-address']}"
            for m in nhrp.get("static-map", [])
        )
        for server in nhrp.get("nhs", []):
            tunnel_ip = "dynamic" if server.get("dynamic") else server["protocol-address"]
            lines.append(f"{base} nhs tunnel-ip {tunnel_ip} nbma {server['nbma-address']}")
        if "holdtime" in nhrp:
            lines.append(f"{base} holdtime {nhrp['holdtime']}")
        for flag in ("redirect", "shortcut"):
            if nhrp.get(flag):
                lines.append(f"{base} {flag}")
        return lines
    encapsulation = "ip6gre" if settings["mode"] == "gre-ipv6" else "gre"
    lines = [f"{base} encapsulation {encapsulation}"]
    source_key = "source-address" if "source-address" in settings else "source-interface"
    lines.append(f"{base} {source_key} {settings[source_key]}")
    lines.append(f"{base} remote {settings['destination']}")
    if "gre-identifier" in settings:
        lines.append(f"{base} parameters ip key {settings['gre-identifier']}")
    return lines


def nvgre_row(overlay, table, key, fields):
    """SONiC maps are separate from point-to-point CLI GRE interfaces."""
    if table == "NVGRE_TUNNEL":
        if set(fields) != {"src_ip"}:
            raise ConfigError("Invalid NVGRE endpoint")
        overlay.setdefault("nvgre-endpoint", []).append(
            {"name": key, "source": ip(fields["src_ip"])}
        )
        return True
    if table != "NVGRE_TUNNEL_MAP":
        return False
    names = key.split("|")
    if (
        len(names) != 2
        or set(fields) != {"vlan_id", "vsid"}
        or not all(
            isinstance(v, str) and re.fullmatch(r"0|[1-9][0-9]{0,7}", v) for v in fields.values()
        )
    ):
        raise ConfigError("Invalid NVGRE mapping")
    overlay.setdefault("nvgre-map", []).append(
        {
            "endpoint": names[0],
            "name": names[1],
            "vlan-id": int(fields["vlan_id"]),
            "vsid": int(fields["vsid"]),
        }
    )
    return True


def nvgre_tables(data):
    result = {"NVGRE_TUNNEL": {}}
    for row in data.get("nvgre-endpoint", []):
        if ip(row["source"]) != row["source"]:
            raise ConfigError("Noncanonical NVGRE endpoint")
        result["NVGRE_TUNNEL"][row["name"]] = {"src_ip": row["source"]}
    if not result["NVGRE_TUNNEL"]:
        raise ConfigError("Missing NVGRE endpoint")
    used_vlans, used_ids = set(), set()
    for row in data.get("nvgre-map", []):
        key = row["endpoint"]
        if (
            key not in result["NVGRE_TUNNEL"]
            or (key, row["vlan-id"]) in used_vlans
            or (key, row["vsid"]) in used_ids
        ):
            raise ConfigError("Unknown or ambiguous NVGRE mapping")
        used_vlans.add((key, row["vlan-id"]))
        used_ids.add((key, row["vsid"]))
        result.setdefault("NVGRE_TUNNEL_MAP", {})[key + "|" + row["name"]] = {
            "vlan_id": str(row["vlan-id"]),
            "vsid": str(row["vsid"]),
        }
    return result
