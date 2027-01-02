"""Literal VPN route-targets, preserving platform and address-family scope."""

from __future__ import annotations

import re

from .model import ConfigError


def require(condition):
    if not condition:
        raise ConfigError("Unresolved, conflicting or unsupported VPN target scope")


def group(config, platform, family, direction, *, create=False):
    targets = config.setdefault("vpn-targets", {"profile": platform, "target-set": []})
    sets = targets.setdefault("target-set", [])
    for item in sets:
        if (item["family"], item["direction"]) == (family, direction):
            require(not create)
            return item
    item = {"family": family, "direction": direction, "value": []}
    sets.append(item)
    return item


def add(config, platform, family, direction, value):
    values = group(config, platform, family, direction)["value"]
    require(value not in values)
    values.append(value)


def add_stitching(config, family, direction, value):
    targets = config["vpn-targets"]
    # Each XR direction header creates an empty regular group so that a header
    # with no values fails validation. Move it when the first value is stitched.
    ordinary = targets.get("target-set", [])
    key = (family, direction)
    for row in ordinary:
        if (row["family"], row["direction"]) == key and not row["value"]:
            ordinary.remove(row)
            if not ordinary:
                del targets["target-set"]
            break
    stitched = targets.setdefault("stitching-target-set", [])
    for item in stitched:
        if (item["family"], item["direction"]) == key:
            require(value not in item["value"])
            item["value"].append(value)
            return
    stitched.append({"family": family, "direction": direction, "value": [value]})


XE_VRF_FAMILY = re.compile(r"address-family (ipv4|ipv6)(?: unicast)?")


def consume_vrf(platform, config, parents, line):
    """Consume family-specific rows below an already declared VRF."""
    if (
        platform == "ios"
        and len(parents) == 1
        and (match := re.fullmatch(r"route-target (import|export|both) (\S+)", line))
    ):
        add(config, platform, "vrf", match[1], match[2])
        return True
    if platform not in {"iosxe", "iosxe_sdwan", "iosxr", "nxos"}:
        return False
    # The managed profile deliberately exposes only the documented IPv4 VRF
    # route-target form. IOS XE SD-WAN's qualified IPv6 VRF command table does
    # not list route-target under address-family ipv6. Let the shared parser
    # own address-family entry/exit state.
    if platform == "iosxe_sdwan":
        if (
            len(parents) == 2
            and parents[1] == "address-family ipv4"
            and (match := re.fullmatch(r"route-target (import|export) (\S+)", line))
        ):
            require("ipv4" in config.get("address-family", []))
            config["iosxe-sdwan-vrf"] = True
            add(config, platform, "ipv4", match[1], match[2])
            return True
        return False
    if (
        len(parents) == 1
        and platform != "iosxe"
        and (af := re.fullmatch(r"address-family (ipv4|ipv6) unicast", line))
    ):
        families = config.setdefault("address-family", [])
        require(af[1] not in families)
        families.append(af[1])
        config.setdefault("vpn-targets", {"profile": platform, "target-set": []})
        return True
    if len(parents) < 2:
        return False
    af = (
        XE_VRF_FAMILY.fullmatch(parents[1])
        if platform == "iosxe"
        else re.fullmatch(r"address-family (ipv4|ipv6) unicast", parents[1])
    )
    if not af:
        return False
    require(af[1] in config.get("address-family", []))
    if (
        platform == "iosxe"
        and len(parents) == 2
        and (match := re.fullmatch(r"route-target (import|export|both) (\S+) stitching", line))
    ):
        require(af[1] == "ipv4")
        targets = config.setdefault("vpn-targets", {"profile": platform, "target-set": []})
        targets["iosxe-evpn-dci-stitching"] = True
        add_stitching(config, af[1], match[1], match[2])
        return True
    if platform == "iosxr":
        if len(parents) == 2 and (header := re.fullmatch(r"(import|export) route-target", line)):
            require(
                not any(
                    row["family"] == af[1] and row["direction"] == header[1]
                    for row in config["vpn-targets"].get("stitching-target-set", [])
                )
            )
            group(config, platform, af[1], header[1], create=True)
            return True
        if len(parents) == 3 and (
            header := re.fullmatch(r"(import|export) route-target", parents[2])
        ):
            if value := re.fullmatch(r"(\S+) stitching", line):
                add_stitching(config, af[1], header[1], value[1])
            else:
                require(re.fullmatch(r"\S+", line))
                add(config, platform, af[1], header[1], line)
            return True
    elif len(parents) == 2 and (
        match := re.fullmatch(r"route-target (import|export|both) (\S+)", line)
    ):
        add(config, platform, af[1], match[1], match[2])
        return True
    return False


def consume_bgp(platform, rows, parents, line):
    if platform not in {"iosxr", "eos", "nxos"}:
        return False
    if len(parents) == 1 and (vrf := re.fullmatch(r"vrf (\S+)", line)):
        require(vrf[1] not in rows)
        rows[vrf[1]] = {"profile": platform, "vrf": vrf[1]}
        return True
    if len(parents) < 2 or not (vrf := re.fullmatch(r"vrf (\S+)", parents[1])):
        return False
    require(vrf[1] in rows)
    row = rows[vrf[1]]
    if platform == "nxos":
        from .nxos_bgp_vrf import consume

        return consume(row, parents[2:], line)
    if platform == "iosxr":
        from .xr_l3vpn import consume

        if consume(row, parents[2:], line):
            return True
    if len(parents) != 2:
        return False
    if rd := re.fullmatch(r"rd (\S+)", line):
        require("route-distinguisher" not in row)
        row["route-distinguisher"] = rd[1]
        return True
    if platform == "eos" and (
        target := re.fullmatch(r"route-target (import|export) vpn-(ipv4|ipv6) (\S+)", line)
    ):
        add(row, platform, target[2], target[1], target[3])
        return True
    return False


def validate_targets(config, *, bgp=False):
    from .instances import validate_rd

    if "vpn-targets" not in config:
        return
    data = config["vpn-targets"]
    platform = data["profile"]
    require((platform == "eos") == bgp)
    families = set()
    seen = set()
    regular_rows = data.get("target-set", [])
    stitching_rows = data.get("stitching-target-set", [])
    require(regular_rows or stitching_rows)
    dci_stitching = data.get("iosxe-evpn-dci-stitching", False)
    require(type(dci_stitching) is bool)
    require("iosxe-evpn-dci-stitching" not in data or dci_stitching)
    if dci_stitching:
        require(platform == "iosxe" and bool(stitching_rows))
    else:
        require(platform != "iosxe" or not stitching_rows)
    if stitching_rows:
        require(
            (platform == "iosxr" and not bgp) or (platform == "iosxe" and not bgp and dci_stitching)
        )
    for row in regular_rows:
        family = row["family"]
        direction = row["direction"]
        require((platform == "ios") == (family == "vrf"))
        require(direction != "both" or platform in {"ios", "iosxe", "nxos"})
        families.add(family)
        for value in row["value"]:
            validate_rd(value)
            # ASDOT shorthand and automatic derivation are outside this literal subset.
            for key in ("import", "export") if direction == "both" else (direction,):
                item = (False, family, key, value)
                require(item not in seen)
                seen.add(item)
    for row in stitching_rows:
        family = row["family"]
        direction = row["direction"]
        if platform == "iosxe":
            require(family == "ipv4" and direction in {"import", "export", "both"})
        else:
            require(family in {"ipv4", "ipv6"} and direction in {"import", "export"})
        require(family in config.get("address-family", []))
        families.add(family)
        for value in row["value"]:
            validate_rd(value)
            for key in ("import", "export") if direction == "both" else (direction,):
                # Only the XE DCI example establishes that an identical
                # value can serve both roles in the same direction.
                item = (dci_stitching, family, key, value)
                require(item not in seen)
                seen.add(item)
    if platform in {"iosxr", "nxos"}:
        require(families == set(config.get("address-family", [])))
    if platform == "iosxe":
        require(families <= set(config.get("address-family", [])))
        if dci_stitching:
            require(families <= {"ipv4"})
    if platform == "iosxe_sdwan":
        require(families <= {"ipv4"} and families <= set(config.get("address-family", [])))
    if platform == "ios":
        require("address-family" not in config)
    if platform == "iosxr":
        require("route-distinguisher" not in config)


def materialize(row):
    """Convert keyed parser state to the ordered rows in the YANG candidate."""
    result = dict(row)
    if "afi-safi" in row:
        result["afi-safi"] = list(row["afi-safi"].values())
    if "neighbor" in row:
        result["neighbor"] = [
            {**peer, "neighbor-afi-safi": list(peer.get("neighbor-afi-safi", {}).values())}
            for peer in row["neighbor"].values()
        ]
    return result


def validate_bgp(bgp):
    from .instances import validate_rd

    for row in bgp.get("vpn-instance", []):
        if "route-distinguisher" in row:
            validate_rd(row["route-distinguisher"])
        if row["profile"] == "nxos":
            from .nxos_bgp_vrf import validate as validate_nexus

            validate_nexus(row, bgp["config"]["local-as"])
        elif row["profile"] == "iosxr":
            from .xr_l3vpn import validate

            require("vpn-targets" not in row)
            validate(row, bgp["config"]["local-as"])
        else:
            require("route-distinguisher" in row and "vpn-targets" in row)
            require("afi-safi" not in row and "neighbor" not in row)
            validate_targets(row, bgp=True)


def lines(profile, config, family):
    data = config.get("vpn-targets")
    if not data:
        return []
    require(profile == data["profile"])
    result = []
    regular_rows = data.get("target-set", [])
    stitching_rows = data.get("stitching-target-set", [])
    if profile == "iosxr":
        # Keep the order of complete XR import/export groups, including
        # export-first configurations and groups with only stitched values.
        groups = [
            [row for row in rows if not family or row["family"] == family]
            for rows in (regular_rows, stitching_rows)
        ]
        directions = dict.fromkeys(
            row["direction"] for group in sorted(groups, key=len, reverse=True) for row in group
        )
        for direction in directions:
            regular = [
                row
                for row in regular_rows
                if row["direction"] == direction and (not family or row["family"] == family)
            ]
            stitching = [
                row
                for row in stitching_rows
                if row["direction"] == direction and (not family or row["family"] == family)
            ]
            values = [value for row in regular for value in row["value"]]
            values.extend(value + " stitching" for row in stitching for value in row["value"])
            if values:
                result.append(f"  {direction} route-target")
                result.extend("   " + value for value in values)
        return result
    for row in regular_rows:
        if family and row["family"] != family:
            continue
        direction = row["direction"]
        padding = " " if profile == "ios" else "  "
        selector = "vpn-" + row["family"] + " " if profile == "eos" else ""
        result.extend(f"{padding}route-target {direction} {selector}{v}" for v in row["value"])
    if profile == "iosxe":
        for row in stitching_rows:
            if family and row["family"] != family:
                continue
            result.extend(
                f"  route-target {row['direction']} {value} stitching" for value in row["value"]
            )
    return result


def bgp_lines(platform, bgp):
    result = []
    for row in bgp.get("vpn-instance", []):
        require(platform == row["profile"])
        result.append(" vrf " + row["vrf"])
        if "route-distinguisher" in row:
            result.append("  rd " + row["route-distinguisher"])
        if platform == "nxos":
            from .nxos_bgp_vrf import lines as nexus_lines

            result.extend(nexus_lines(row))
        if platform == "iosxr":
            from .xr_l3vpn import lines as customer_lines

            result.extend(customer_lines(row))
        result.extend(lines(platform, row, None))
        result.append(" !")
    return result
