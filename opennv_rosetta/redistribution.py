"""Process-level export of connected and static routes into selected IGPs."""

from __future__ import annotations

import re

from .model import ConfigError

OSPF = {"ios", "iosxe", "nxos", "iosxr", "vyos"}
SOURCES = {"static", "connected"}
NAME = r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,62}"


def consume(profile, process, command, *, isis=False):
    if profile not in ({"eos"} if isis else OSPF):
        return False
    clause = "route-policy" if profile == "iosxr" else "route-map"
    sources = "direct|static" if profile == "nxos" else "connected|static"
    match = re.fullmatch(
        rf"redistribute ({sources})( subnets)?(?: {clause} ({NAME}))?( subnets)?", command
    )
    if not match:
        return False
    source, subnets, policy, trailing = match.groups()
    if subnets and trailing:
        raise ConfigError("Duplicate subnets modifier")
    subnets = subnets or trailing
    if source == "direct":
        source = "connected"
    row = {"protocol": source}
    if subnets:
        row["subnets"] = True
    if policy:
        row[clause] = policy
    elif profile == "iosxe":
        # A missing policy in a hand-edited model must never enable export.
        row["iosxe-unfiltered"] = True
    group = process.setdefault("igp-redistribution", {"profile": profile, "source-protocol": []})
    group["source-protocol"].append(row)
    validate(process, isis=isis)
    return True


def validate(process, *, isis=False):
    if "igp-redistribution" not in process:
        return
    group = process["igp-redistribution"]
    profile = group["profile"]
    if profile not in ({"eos"} if isis else OSPF) or (isis and profile != process["profile"]):
        raise ConfigError("Unsupported IGP redistribution profile")
    if ("ios-lfa" in process and profile != "ios") or (
        process.keys() & {"area", "iosxr-mpls-te-router-id"} and profile != "iosxr"
    ):
        raise ConfigError("Conflicting redistribution and OSPF process profiles")
    if profile == "vyos" and process["id"] != "default":
        raise ConfigError("VyOS redistribution requires the default OSPF instance")
    if profile in {"ios", "iosxe"} and not (
        re.fullmatch(r"[1-9][0-9]{0,4}", process["id"]) and int(process["id"]) <= 65535
    ):
        raise ConfigError("Expected numeric OSPF instance")
    if "vrf" in process:
        raise ConfigError("VRF-specific IGP redistribution requires separate review")
    seen = set()
    for row in group["source-protocol"]:
        source = row["protocol"]
        if source in seen or source not in SOURCES:
            raise ConfigError("Duplicate or unsupported IGP redistribution source")
        seen.add(source)
        key = "route-policy" if profile == "iosxr" else "route-map"
        if profile == "iosxe" and "iosxe-unfiltered" in row:
            if (
                row["iosxe-unfiltered"] is not True
                or key in row
                or row.keys() - {"protocol", "subnets", "iosxe-unfiltered"}
            ):
                raise ConfigError("Invalid explicit unfiltered IOS XE export")
        elif row.keys() - {"protocol", key, "subnets"} or (
            (profile != "vyos" or key in row) and not re.fullmatch(NAME, row.get(key, ""))
        ):
            raise ConfigError("Redistribution requires a supported policy binding")
        if profile in {"ios", "iosxe"}:
            if row.get("subnets") is not True:
                raise ConfigError("IOS redistribution requires explicit subnets")
        elif "subnets" in row:
            raise ConfigError("Unsupported subnets modifier for this profile")
    if not seen:
        raise ConfigError("Empty IGP redistribution policy")


def lines(profile, process, *, isis=False):
    if "igp-redistribution" not in process:
        return
    validate(process, isis=isis)
    group = process["igp-redistribution"]
    if profile != group["profile"]:
        raise ConfigError("Review IGP redistribution before changing platform")
    for row in group["source-protocol"]:
        source = row["protocol"]
        if profile == "nxos" and source == "connected":
            source = "direct"
        prefix = "set protocols ospf " if profile == "vyos" else "  " if isis else " "
        body = f"{prefix}redistribute {source}"
        for key in ("route-map", "route-policy"):
            if key in row:
                body += f" {key} {row[key]}"
        if row.get("subnets"):
            body += " subnets"
        yield body
