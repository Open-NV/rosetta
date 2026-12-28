"""Routed subinterface tags. The interface number is distinct from the wire VLAN."""

import re

from .model import ConfigError

IOS = {"ios", "iosxe", "iosxe_sdwan"}
CISCO = IOS | {"nxos", "iosxr"}
VIF = re.compile(r"((?:eth|lan)[0-9]+)\.([1-9][0-9]{0,3})")
PHYSICAL = re.compile(
    r"(?:[A-Za-z0-9-]*Ethernet|[A-Za-z0-9-]*GigE|[Pp]ort-[Cc]hannel|Bundle-Ether|eth|lan)"
    r"[0-9]+(?:/[0-9]+)*\.([1-9][0-9]{0,9})"
)


def cli(platform, line):
    if platform == "iosxr" and (match := re.fullmatch(r"dot1q vlan ([0-9]{1,4})", line)):
        return {"outer-id": int(match[1]), "xr-legacy": True}
    if platform == "iosxr" and (
        pair := re.fullmatch(
            r"encapsulation (dot1q|dot1ad) ([1-9][0-9]{0,3}) second-dot1q ([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3}))?",
            line,
        )
    ):
        result = {"xr-outer-tag": pair[1], "outer-id": int(pair[2]), "inner-id": int(pair[3])}
        if pair[4]:
            result["xr-inner-end"] = int(pair[4])
        return result
    if platform == "eos":
        match = re.fullmatch(r"encapsulation dot1[qQ] vlan ([0-9]{1,4})", line)
        return {"outer-id": int(match[1])} if match else None
    if platform not in CISCO:
        return None
    match = re.fullmatch(
        r"encapsulation dot1[qQ] ([0-9]{1,4})(?: (native)| second-dot1[qQ] ([0-9]{1,4}))?", line
    )
    if not match:
        return None
    tags = {"outer-id": int(match[1])}
    if match[2]:
        if platform not in {"ios", "iosxe"}:
            return None
        tags["native"] = True
    if match[3]:
        if platform != "iosxe":
            return None
        tags["inner-id"] = int(match[3])
    return tags


def validate(cfg):
    if "dot1q" not in cfg:
        return
    tags = cfg["dot1q"]
    if not PHYSICAL.fullmatch(cfg["name"]):
        raise ConfigError("Expected a numbered Ethernet or bundle subinterface")
    if any(option in tags and not tags[option] for option in ("native", "xr-legacy")):
        raise ConfigError("Omit inactive subinterface options")
    if len(tags.keys() & {"native", "xr-legacy", "inner-id"}) > 1:
        raise ConfigError("Conflicting subinterface encapsulation options")
    if "xr-outer-tag" in tags or "xr-inner-end" in tags:
        from .xr_services import PORT

        if (
            not PORT.fullmatch(cfg["name"])
            or "vrf" in cfg
            or "inner-id" not in tags
            or "xr-outer-tag" not in tags
        ):
            raise ConfigError(
                "XR routed QinQ needs a default VRF Ethernet subinterface and two tags"
            )
        if "xr-inner-end" in tags and (
            tags["xr-outer-tag"] != "dot1q" or tags["xr-inner-end"] <= tags["inner-id"]
        ):
            raise ConfigError("Invalid XR routed QinQ inner range")
    if cfg.keys() & {
        "routed",
        "mode",
        "native-vlan",
        "trunk-allowed",
        "access-vlan",
        "channel-group",
        "aggregate-id",
        "lanes",
        "edge-port",
        "eos-portfast",
        "eos-bpdu-guard",
    }:
        raise ConfigError("Routed subinterface tags conflict with parent port settings")


def render(platform, cfg):
    tags = cfg["dot1q"]
    outer = tags["outer-id"]
    if tags.get("xr-legacy"):
        if platform != "iosxr":
            raise ConfigError("Legacy dot1q vlan syntax requires an explicit XR profile")
        return f" dot1q vlan {outer}"
    if "native" in tags and platform not in {"ios", "iosxe"}:
        raise ConfigError("No native subinterface mapping for this target")
    if "xr-outer-tag" in tags:
        if platform != "iosxr":
            raise ConfigError("Routed XR QinQ requires an XR target")
        suffix = f"-{tags['xr-inner-end']}" if "xr-inner-end" in tags else ""
        return (
            f" encapsulation {tags['xr-outer-tag']} {outer} second-dot1q {tags['inner-id']}{suffix}"
        )
    if "inner-id" in tags and platform != "iosxe":
        raise ConfigError("No single inner tag mapping for this target")
    if platform == "eos":
        return f" encapsulation dot1q vlan {outer}"
    suffix = " native" if tags.get("native") else ""
    if "inner-id" in tags:
        suffix = f" second-dot1q {tags['inner-id']}"
    return f" encapsulation dot1q {outer}{suffix}"


def vyos_base(name, cfg):
    match = VIF.fullmatch(name)
    if not match or cfg["dot1q"] != {"outer-id": int(match[2])}:
        raise ConfigError("VyOS vif name and wire tag must agree")
    return f"set interfaces ethernet {match[1]} vif {match[2]}"
