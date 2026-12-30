"""Unicast BGP address-family syntax for default and selected VRF routing contexts."""

import re
from ipaddress import ip_network

from . import bgp_controls, bgp_paths, bgp_process, bgp_templates, evpn
from .model import ConfigError, ip, text_value

IOS = {"ios", "iosxe", "iosxe_sdwan"}
PEER_ACTIVATION = IOS | {"eos"}
VRF_AFI_PROFILES = {"ios", "iosxe", "iosxe_sdwan"}
VPN_FAMILIES = {"vpnv4-unicast", "vpnv6-unicast"}


def parse_process_setting(platform, command):
    """Parse explicit IOS XR BGP NSR process-level state."""
    if platform != "iosxr":
        return None
    if command == "nsr disable":
        return {"iosxr-nsr-disabled": True}
    if command == "no nsr disable":
        return {"iosxr-nsr-disabled": False}
    return None


def process_lines(platform, config):
    """Render explicitly configured IOS XR BGP NSR state."""
    if "iosxr-nsr-disabled" not in config:
        return []
    if platform != "iosxr" or type(config["iosxr-nsr-disabled"]) is not bool:
        raise ConfigError("BGP NSR disable state requires an IOS XR boolean")
    return [" nsr disable" if config["iosxr-nsr-disabled"] else " no nsr disable"]


def update_source(platform, command):
    """Session setting shared across unicast and EVPN address families."""
    if not command.startswith("update-source ") or platform not in evpn.FLAT | evpn.NESTED:
        return None
    name = command.removeprefix("update-source ")
    if loopback := re.fullmatch(r"(?i:loopback) ?(0|[1-9][0-9]{0,8})", name):
        name = "Loopback" + loopback[1]
    elif platform != "iosxe" or not re.fullmatch(
        r"(?:Ten)?GigabitEthernet[0-9]{1,4}(?:/[0-9]{1,4}){0,3}(?:\.[1-9][0-9]{0,3})?", name
    ):
        raise ConfigError("Unsupported BGP session source interface")
    return {"update-source": {"profile": platform, "interface": name}}


def session_options(command):
    """Commands shared by supported flat and hierarchical CLI neighbors."""
    if m := re.fullmatch(r"timers ([0-9]{1,5}) ([0-9]{1,5})", command):
        return {"keepalive": int(m[1]), "hold-time": int(m[2])}
    if m := re.fullmatch(r"ebgp-multihop ([0-9]{1,3})", command):
        return {"ebgp-multihop": int(m[1])}
    if m := re.fullmatch(r"description (.+)", command):
        return {"description": text_value(m[1])}
    return {}


def session_lines(config, lead):
    if "description" in config:
        yield lead + "description " + config["description"]
    if "ebgp-multihop" in config:
        yield lead + f"ebgp-multihop {config['ebgp-multihop']}"
    if ("hold-time" in config) != ("keepalive" in config):
        raise ConfigError("CLI neighbor timers require an explicit pair")
    if "keepalive" in config:
        yield lead + f"timers {config['keepalive']} {config['hold-time']}"


def render_peer_families(platform, peer):
    for row in peer.get("neighbor-afi-safi", []):
        if platform not in {"iosxr", "nxos"} or row["profile"] != platform:
            raise ConfigError("BGP neighbor address family is bound to another native profile")
        if row["name"] == "link-state-link-state":
            if platform != "iosxr":
                raise ConfigError("Nested link-state link-state requires IOS XR")
            if row["config"] != {"activate": True}:
                raise ConfigError("BGP Link-State peer family only supports activation")
            yield "  address-family link-state link-state"
            yield "  !"
            continue
        if row["name"] == "link-state":
            if platform != "nxos" or row["config"] != {"activate": True}:
                raise ConfigError("Nexus Link-State family requires activation only")
            yield "  address-family link-state"
            continue
        family = row["name"].split("-")[0]
        lines = [f"  address-family {family} unicast"]
        cfg = row["config"]
        route_key = "route-policy-" if platform == "iosxr" else "route-map-"
        other_key = "route-map-" if platform == "iosxr" else "route-policy-"
        if any(key.startswith(other_key) for key in cfg):
            raise ConfigError("BGP neighbor policy type does not match native profile")
        for direction in ("in", "out"):
            if name := cfg.get(route_key + direction):
                lines.append(f"   {route_key[:-1]} {name} {direction}")
        if state := cfg.get("iosxr-send-community-ebgp"):
            lines.append(
                "   send-community-ebgp"
                + (" inheritance-disable" if state == "inheritance-disable" else "")
            )
        if value := cfg.get("send-community"):
            if platform != "nxos" or row["name"] not in bgp_controls.FAMILIES:
                raise ConfigError("Expected Nexus unicast community setting")
            lines.append("   send-community" + ("" if value == "bare" else " " + value))
        lines.extend(bgp_controls.lines(platform, cfg, "   "))
        yield from lines


def validate_session(peer, local_as):
    cfg = peer.get("config", {})
    if not cfg.get("remote-as"):
        raise ConfigError("BGP neighbor requires a remote AS")
    if "description" in cfg:
        text_value(cfg["description"])
    if "ebgp-multihop" in cfg and cfg["remote-as"] == local_as:
        raise ConfigError("eBGP multihop requires a distinct remote AS")


def family_header(platform, command):
    if platform in {"iosxr", "iosxe"} and (
        match := re.fullmatch(r"address-family (vpnv[46])( unicast)?", command)
    ):
        if platform == "iosxr" and not match[2]:
            return None
        return match[1] + "-unicast"
    if platform == "nxos" and command == "address-family link-state":
        return "link-state"
    if platform in {"iosxe", "iosxr"} and command == "address-family link-state link-state":
        return "link-state-link-state"
    match = re.fullmatch(r"address-family ipv([46])( unicast)?", command)
    if not match or (platform in {"nxos", "iosxr"} and not match[2]):
        return None
    if platform == "eos" and match[2]:
        return None
    return f"ipv{match[1]}-unicast"


def vrf_family_header(platform, command):
    if platform not in VRF_AFI_PROFILES:
        return None
    match = re.fullmatch(r"address-family ipv([46])( unicast)? vrf (\S+)", command)
    if not match:
        return None
    return f"ipv{match[1]}-unicast", match[3]


def network_prefix(platform, command, version):
    if version == 4 and platform in IOS:
        match = re.fullmatch(r"network (\S+) mask (\d+\.\d+\.\d+\.\d+)", command)
        if match:
            return ip(f"{match[1]}/{match[2]}", "network", 4)
    elif match := re.fullmatch(r"network (\S+/[0-9]+)", command):
        return ip(match[1], "network", version)
    return None


def network_line(platform, prefix):
    address = ip_network(prefix)
    if platform in IOS and address.version == 4:
        return f"network {address.network_address} mask {address.netmask}"
    return f"network {prefix}"


def render_families(platform, bgp):
    lines = []
    for af in bgp.get("afi-safi", []):
        if af.get("profile") and af["profile"] != platform:
            raise ConfigError("BGP address family is bound to another native profile")
        name = af["name"]
        origination = {row["prefix"]: row["route-map"] for row in af.get("eos-network-policy", [])}
        if origination and platform != "eos":
            raise ConfigError("Per-network policy requires EOS")
        if name in VPN_FAMILIES:
            if platform == "iosxr" and af.get("profile") == "iosxr":
                lines.extend([" address-family " + name.replace("-", " "), " !"])
                continue
            if platform != "iosxe" or af.get("profile") != "iosxe":
                raise ConfigError("Provider VPN family requires its original Cisco profile")
            header = (
                name.replace("-", " ") if af.get("iosxe-explicit-unicast") else name.split("-")[0]
            )
            lines.append(" address-family " + header)
            for peer in af.get("peer", []):
                prefix = f"  neighbor {peer['address']} "
                cfg = peer["config"]
                if cfg.get("activate"):
                    lines.append(prefix + "activate")
                if selector := cfg.get("send-community"):
                    suffix = "" if selector == "bare" else " " + selector
                    lines.append(prefix + "send-community" + suffix)
            lines.append(" exit-address-family")
            continue
        if name == "link-state":
            if platform != "nxos" or af.get("profile") != "nxos":
                raise ConfigError("Nexus global BGP-LS requires NX-OS")
            # The global family precedes all Nexus neighbor stanzas.
            continue
        if name == "link-state-link-state":
            if platform != "iosxe" or af.get("profile") != "iosxe":
                raise ConfigError("Global BGP Link-State AF requires autonomous IOS XE")
            lines.append(" address-family link-state link-state")
            for peer in af.get("peer", []):
                if peer.get("config") != {"activate": True}:
                    raise ConfigError("BGP Link-State peer AF only supports activation")
                lines.append(f"  neighbor {peer['address']} activate")
            lines.append(" exit-address-family")
            continue
        if platform == "vyos":
            lines.extend(bgp_paths.family_lines(af, platform))
            for prefix in af.get("network", []):
                lines.append(f"set protocols bgp address-family {name} network {prefix}")
            if af.get("profile") not in (None, "vyos"):
                raise ConfigError("BGP address family is bound to another native profile")
            for source in ("connected", "static"):
                field = "redistribute-" + source
                if af.get(field):
                    command = f"set protocols bgp address-family {name} redistribute {source}"
                    if route_map := af.get(field + "-route-map"):
                        command += " route-map " + route_map
                    lines.append(command)
            continue
        family = name.split("-")[0]
        explicit = platform in {"nxos", "iosxr"} or "peer-group-limit" in af
        suffix = " unicast" if explicit else ""
        lines.append(f" address-family {family}{suffix}")
        lines.extend(bgp_paths.family_lines(af, platform))
        for prefix in af.get("network", []):
            suffix = " route-map " + origination[prefix] if prefix in origination else ""
            lines.append("  " + network_line(platform, prefix) + suffix)
        for peer in af.get("peer", []):
            if platform not in PEER_ACTIVATION:
                raise ConfigError("No peer activation mapping in this address family")
            neighbor = f"  neighbor {peer['address']}"
            cfg = peer["config"]
            lines.extend(bgp_controls.lines(platform, cfg, neighbor + " "))
            if cfg.get("activate"):
                lines.append(neighbor + " activate")
            lines.extend(bgp_paths.peer_lines(cfg, neighbor))
            if "inherit-policy" in cfg:
                lines.append(neighbor + " inherit peer-policy " + cfg["inherit-policy"])
            if selector := cfg.get("send-community"):
                lines.append(
                    neighbor + " send-community" + ("" if selector == "bare" else " " + selector)
                )
            for direction in ("in", "out"):
                if route_map := cfg.get("route-map-" + direction):
                    lines.append(f"{neighbor} route-map {route_map} {direction}")
        for group in af.get("eos-activate-peer-group", []):
            if platform != "eos":
                raise ConfigError("Group activation requires EOS")
            lines.append(f"  neighbor {group} activate")
        for limit in af.get("peer-group-limit", []):
            lines.append(bgp_controls.prefix_line(platform, limit, f"  neighbor {limit['name']} "))
        if af.get("redistribute-omp"):
            command = "  redistribute omp"
            if route_map := af.get("redistribute-omp-route-map"):
                command += " route-map " + route_map
            lines.append(command)
        for source in af.get("redistribute-ospf", []):
            command = f"  redistribute ospf {source['process-id']}"
            for policy in ("route-map", "route-policy"):
                if name := source.get(policy):
                    command += f" {policy} {name}"
            lines.append(command)
        if platform in IOS:
            lines.append(" exit-address-family")
    return lines


def render_vrf_families(platform, bgp):
    lines = []
    for row in bgp.get("vrf-afi-safi", []):
        if row["profile"] != platform:
            raise ConfigError("VRF BGP address family is bound to another native profile")
        family = row["name"].split("-")[0]
        suffix = " unicast" if platform == "iosxe_sdwan" else ""
        lines.append(f" address-family {family}{suffix} vrf {row['vrf']}")
        for prefix in row.get("network", []):
            lines.append("  " + network_line(platform, prefix))
        for source in ("connected", "static"):
            field = "redistribute-" + source
            if row.get(field):
                command = f"  redistribute {source}"
                if route_map := row.get(field + "-route-map"):
                    command += " route-map " + route_map
                lines.append(command)
        for peer in row.get("neighbor", []):
            lead = f"  neighbor {peer['address']} "
            cfg = peer["config"]
            lines.append(lead + f"remote-as {cfg['remote-as']}")
            lines.extend(session_lines(cfg, lead))
            lines.extend(bgp_controls.lines(platform, cfg, lead))
            for switch in ("activate", "next-hop-self"):
                if cfg.get(switch):
                    lines.append(lead + switch)
            if cfg.get("send-community"):
                lines.append(lead + "send-community " + cfg["send-community"])
            for direction in ("in", "out"):
                if route_map := cfg.get("route-map-" + direction):
                    lines.append(lead + f"route-map {route_map} {direction}")
        if row.get("redistribute-omp"):
            command = "  redistribute omp"
            if route_map := row.get("redistribute-omp-route-map"):
                command += " route-map " + route_map
            lines.append(command)
        if platform in IOS:
            lines.append(" exit-address-family")
    return lines


def validate_bgp(bgp):
    config = bgp.get("config", {})
    if "iosxr-nsr-disabled" in config and type(config["iosxr-nsr-disabled"]) is not bool:
        raise ConfigError("IOS XR BGP NSR disable state requires a strict boolean")
    bgp_process.validate(bgp)
    bgp_templates.validate(bgp)
    bgp_controls.validate(bgp)
    bgp_paths.validate(bgp)
    evpn.validate(bgp)
    if "eos-vpls" in bgp:
        from .eos_carrier import peer as service_peer

        for address in bgp["eos-vpls"].get("active-peer", []):
            service_peer(address)
    local_as = bgp.get("config", {}).get("local-as")
    profiles = set()
    for peer in bgp.get("neighbor", []):
        if "inherit-session" not in peer.get("config", {}):
            validate_session(peer, local_as)
        if source := peer["config"].get("update-source"):
            expected = update_source(source["profile"], "update-source " + source["interface"])
            if "remote-as" not in peer["config"] or expected != {"update-source": source}:
                raise ConfigError("Expected an explicit BGP neighbor and canonical update source")
        families = set()
        for row in peer.get("neighbor-afi-safi", []):
            profiles.add(row["profile"])
            if len(profiles) > 1:
                raise ConfigError("Cannot mix native BGP neighbor address-family profiles")
            key = (row["profile"], row["name"])
            if key in families:
                raise ConfigError("Duplicate BGP neighbor address family")
            families.add(key)
            cfg = row["config"]
            if row["name"] in VPN_FAMILIES and (
                row["profile"] != "iosxr"
                or set(cfg) - {"activate", "route-policy-in", "route-policy-out"}
            ):
                raise ConfigError("Unsupported IOS XR provider VPN family option")
            if cfg.get("activate") is not True:
                raise ConfigError("BGP neighbor address family must be activated")
            if "iosxr-send-community-ebgp" in cfg and (
                row["profile"] != "iosxr"
                or row["name"] not in bgp_controls.FAMILIES
                or not local_as
                or not peer["config"].get("remote-as")
                or peer["config"]["remote-as"] == local_as
            ):
                raise ConfigError("Expected an explicit external IOS XR unicast peer")
            if "send-community" in cfg and (
                row["profile"] != "nxos" or row["name"] not in bgp_controls.FAMILIES
            ):
                raise ConfigError("Expected a Nexus unicast peer for send-community")
            if row["profile"] == "iosxr" and any(k.startswith("route-map-") for k in cfg):
                raise ConfigError("IOS XR neighbor address family requires route-policy")
            if row["profile"] == "nxos" and any(k.startswith("route-policy-") for k in cfg):
                raise ConfigError("NX-OS neighbor address family requires route-map")
    neighbors = {r["address"] for r in bgp.get("neighbor", [])}
    if any(
        af["profile"] == "nxos" and af["name"] == "link-state"
        for peer in bgp.get("neighbor", [])
        for af in peer.get("neighbor-afi-safi", [])
    ):
        if not any(
            af["name"] == "link-state" and af.get("profile") == "nxos"
            for af in bgp.get("afi-safi", [])
        ):
            raise ConfigError("A Nexus link-state peer requires global family activation")
    nested_families = {
        (peer["address"], row["name"])
        for peer in bgp.get("neighbor", [])
        for row in peer.get("neighbor-afi-safi", [])
    }
    for prefix in bgp.get("config", {}).get("network", []):
        if ip(prefix, "network", 4) != prefix:
            raise ConfigError("Implicit BGP networks must be canonical IPv4 prefixes")
    for family in bgp.get("afi-safi", []):
        if family["name"] in VPN_FAMILIES:
            if family == {"name": family["name"], "profile": "iosxr"}:
                continue
            if family.get("profile") != "iosxe" or set(family) - {
                "name",
                "profile",
                "iosxe-explicit-unicast",
                "peer",
            }:
                raise ConfigError("Unexpected provider VPN family settings")
            for peer in family.get("peer", []):
                cfg = peer.get("config", {})
                if (
                    peer["address"] not in neighbors
                    or (peer["address"], family["name"]) in nested_families
                    or not cfg
                    or set(cfg) - {"activate", "send-community"}
                    or cfg.get("activate", True) is not True
                ):
                    raise ConfigError("Invalid IOS XE provider VPN peer settings")
            continue
        if family["name"] == "link-state":
            if family != {"name": "link-state", "profile": "nxos"}:
                raise ConfigError("Nexus topology family only supports activation")
            continue
        if family["name"] == "link-state-link-state":
            if set(family) - {"name", "profile", "peer"}:
                raise ConfigError("Unsupported IOS XE topology export option")
            if family.get("profile") != "iosxe":
                raise ConfigError("Global BGP Link-State AF requires autonomous IOS XE")
            for peer in family.get("peer", []):
                if peer.get("config") != {"activate": True} or peer["address"] not in neighbors:
                    raise ConfigError("BGP Link-State activation requires a configured neighbor")
            continue
        if "eos-network-policy" in family:
            bound = [row["prefix"] for row in family["eos-network-policy"]]
            prefixes = set(bound)
            if (
                not bound
                or "profile" in family
                or family["name"] not in bgp_controls.FAMILIES
                or [prefix for prefix in family.get("network", []) if prefix in prefixes] != bound
            ):
                raise ConfigError(
                    "EOS origination policies must follow the networks in this family"
                )
        if family.get("redistribute-omp") or family.get("redistribute-omp-route-map"):
            if family.get("profile") != "iosxe_sdwan" or family["name"] != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only in cEdge IPv4 BGP")
            if family.get("redistribute-omp-route-map") and not family.get("redistribute-omp"):
                raise ConfigError("OMP route-map requires OMP redistribution")
        if "redistribute-ospf" in family:
            profile = family.get("profile")
            if profile not in {"iosxe", "iosxr"} or family["name"] != "ipv4-unicast":
                raise ConfigError(
                    "OSPF redistribution is supported only in autonomous IOS XE or IOS XR IPv4 BGP"
                )
            if not isinstance(family["redistribute-ospf"], list) or not family["redistribute-ospf"]:
                raise ConfigError("OSPF BGP redistribution requires at least one source")
            seen_processes = set()
            for source in family["redistribute-ospf"]:
                policy_key = "route-map" if profile == "iosxe" else "route-policy"
                if not isinstance(source, dict) or source.keys() - {"process-id", policy_key}:
                    raise ConfigError("Invalid OSPF BGP redistribution source")
                process_id = source.get("process-id")
                if profile == "iosxe":
                    if type(process_id) is not int or not 1 <= process_id <= 65535:
                        raise ConfigError("Invalid OSPF redistribution process ID")
                elif not isinstance(process_id, str) or not re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", process_id
                ):
                    raise ConfigError("Invalid IOS XR OSPF redistribution process name")
                if process_id in seen_processes:
                    raise ConfigError("Duplicate OSPF BGP redistribution source")
                seen_processes.add(process_id)
                if policy_key in source:
                    policy_name = source[policy_key]
                    if not isinstance(policy_name, str) or not re.fullmatch(
                        r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", policy_name
                    ):
                        raise ConfigError("Invalid OSPF BGP redistribution policy name")
        version = 4 if family["name"] == "ipv4-unicast" else 6
        for prefix in family.get("network", []):
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Invalid BGP address-family prefix")
        for peer in family.get("peer", []):
            if "iosxe-add-paths" in peer.get("config", {}):
                controls = peer["config"]["iosxe-add-paths"]
                if (
                    family.get("profile") != "iosxe"
                    or family["name"] not in bgp_controls.FAMILIES
                    or not controls
                    or any(v is not True for key, v in controls.items() if key != "advertise-best")
                ):
                    raise ConfigError("Expected explicit autonomous XE neighbor Add-Path controls")
            if selector := peer.get("config", {}).get("send-community"):
                profile = family.get("profile")
                if family["name"] not in bgp_controls.FAMILIES or (
                    profile != "iosxe" and not (profile == "iosxe_sdwan" and selector == "both")
                ):
                    raise ConfigError("Expected a qualified XE unicast community selector")
            if peer["address"] not in neighbors or not peer.get("config"):
                raise ConfigError("Address-family peer has no matching neighbor or settings")
            if (peer["address"], family["name"]) in nested_families:
                raise ConfigError("Conflicting BGP neighbor address-family representations")
    for family in bgp.get("vrf-afi-safi", []):
        if family["profile"] not in VRF_AFI_PROFILES:
            raise ConfigError("VRF BGP address family requires an IOS XE or IOS profile")
        if family["profile"] == "iosxe_sdwan":
            from .sdwan import is_service_vpn

            if not is_service_vpn(family["vrf"]):
                raise ConfigError("cEdge BGP VRF must identify a service VPN")
        if family.get("redistribute-omp") or family.get("redistribute-omp-route-map"):
            if family["profile"] != "iosxe_sdwan" or family["name"] != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only in cEdge IPv4 VRF BGP")
            if family.get("redistribute-omp-route-map") and not family.get("redistribute-omp"):
                raise ConfigError("OMP route-map requires OMP redistribution")
        for source in ("connected", "static"):
            enabled = family.get("redistribute-" + source)
            route_map = family.get("redistribute-" + source + "-route-map")
            if enabled is not None or route_map is not None:
                if family["profile"] != "iosxe_sdwan" or family["name"] != "ipv4-unicast":
                    raise ConfigError(
                        "Connected/static redistribution is supported only in cEdge IPv4 service BGP"
                    )
                if enabled is not True:
                    raise ConfigError("Connected/static redistribution must be explicitly enabled")
        version = 4 if family["name"] == "ipv4-unicast" else 6
        for prefix in family.get("network", []):
            if ip(prefix, "network", version) != prefix:
                raise ConfigError("Invalid VRF BGP address-family prefix")
        for peer in family.get("neighbor", []):
            validate_session(peer, local_as)
            cfg = peer.get("config", {})
            if not cfg.get("remote-as") or any(
                cfg.get(k) is False for k in ("activate", "next-hop-self")
            ):
                raise ConfigError(
                    "A VRF neighbor requires its own remote AS and supported switches"
                )
            if ip(peer["address"]) != peer["address"]:
                raise ConfigError("Invalid VRF BGP neighbor address")
