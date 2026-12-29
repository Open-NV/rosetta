"""Preserve the native kind of a route-map metric without guessing its effect."""

import re

from .model import ConfigError
from .policy import decimal

MAX = 4294967295
PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "vyos"}
SIGNS = {"replace": "", "increase": "+", "decrease": "-"}
COMPONENTS = ("bandwidth-kbps", "delay-tens-us", "reliability", "loading", "mtu")


def _bounds(profile):
    if profile not in {"ios", "iosxe", "nxos"}:
        raise ConfigError("EIGRP vector metric requires an eligible route-map profile")
    # IOS documents zero for loading and MTU. The XE native model and
    # Nexus command guide both exclude zero for these two components.
    low = 0 if profile == "ios" else 1
    mtu_max = 16777215 if profile == "nxos" else MAX
    return ((0, MAX), (0, MAX), (0, 255), (low, 255), (low, mtu_max))


def _check(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ConfigError("Invalid route-map metric component")


def validate(metric, target=None):
    if not isinstance(metric, dict) or not isinstance(metric.get("profile"), str):
        raise ConfigError("Expected a profiled route-map metric")
    profile = metric["profile"]
    if profile not in PROFILES or (target is not None and profile != target):
        raise ConfigError("Incompatible route-map metric profile")
    if set(metric) == {"profile", "eigrp"}:
        vector = metric["eigrp"]
        if not isinstance(vector, dict) or set(vector) != set(COMPONENTS):
            raise ConfigError("Expected all five EIGRP metric components")
        for key, bounds in zip(COMPONENTS, _bounds(profile), strict=True):
            _check(vector[key], *bounds)
    else:
        op = metric.get("operation")
        if (
            not isinstance(op, str)
            or op not in SIGNS
            or (profile == "iosxe_sdwan" and op != "replace")
        ):
            raise ConfigError("Unsupported route-map metric operation")
        if set(metric) == {"profile", "operation", "value"}:
            _check(metric["value"], int(profile == "eos"), 294967295 if profile == "ios" else MAX)
        elif not (
            set(metric) == {"profile", "operation", "rtt"}
            and profile == "vyos"
            and metric["rtt"] is True
        ):
            raise ConfigError("Expected one supported metric operand")
    return profile


def parse(profile, text):
    result = {"profile": profile}
    if re.fullmatch(r"[0-9]+(?: [0-9]+){4}", text):
        result["eigrp"] = {
            key: decimal(value, MAX) for key, value in zip(COMPONENTS, text.split(), strict=True)
        }
    else:
        syntax = r"(?:([+-]) )?([0-9]+)" if profile == "eos" else r"([+-])?([0-9]+|rtt)"
        if not (m := re.fullmatch(syntax, text)):
            raise ConfigError("Unsupported route-map metric expression")
        result["operation"] = {"+": "increase", "-": "decrease", None: "replace"}[m[1]]
        if m[2] == "rtt":
            result["rtt"] = True
        else:
            result["value"] = decimal(m[2], MAX)
    validate(result)
    return result


def render(profile, metric):
    validate(metric, profile)
    if "eigrp" in metric:
        return " ".join(str(metric["eigrp"][key]) for key in COMPONENTS)
    sign = SIGNS[metric["operation"]]
    if sign and profile == "eos":
        sign += " "
    return sign + ("rtt" if "rtt" in metric else str(metric["value"]))


def parse_xr(text):
    if text in ("igp-cost", "max-reachable"):
        return {"source": text}
    if match := re.fullmatch(r"(?:([+-]) )?([0-9]+)", text):
        key = {None: "value", "+": "increase", "-": "decrease"}[match[1]]
        return {key: decimal(match[2], MAX)}
    raise ConfigError("Unsupported IOS XR MED expression")


def render_xr(med):
    if not isinstance(med, dict) or len(med) != 1:
        raise ConfigError("Expected exactly one IOS XR MED expression")
    key, amount = next(iter(med.items()))
    if key == "source" and amount in ("igp-cost", "max-reachable"):
        return amount
    if key not in ("value", "increase", "decrease"):
        raise ConfigError("Invalid IOS XR MED operation")
    _check(amount, 0, MAX)
    return {"value": "", "increase": "+ ", "decrease": "- "}[key] + str(amount)


def validate_bindings(device):
    """Check metric forms against the explicit protocol and direction."""
    med_policies = {
        row["name"]: row["set-med"].get("source")
        for row in device.get("routing-policy", {}).get("route-policy", [])
        if "set-med" in row
    }
    kinds = {}
    for group in device.get("routing-policy", {}).get("route-map", []):
        for row in group["statement"]:
            if "set-metric" in row:
                kinds[group["name"]] = "eigrp" in row["set-metric"]
    if not kinds and not med_policies:
        return

    def visit(value, path):
        if isinstance(value, list):
            for child in value:
                visit(child, path)
        elif isinstance(value, dict):
            for key, child in value.items():
                if isinstance(child, (list, dict)):
                    visit(child, (*path, key))
                elif (
                    key in ("route-policy", "route-policy-in", "route-policy-out")
                    and isinstance(child, str)
                    and child in med_policies
                ):
                    if path[:2] != ("routing", "bgp"):
                        raise ConfigError("An IOS XR MED requires a BGP policy")
                    if med_policies[child] == "igp-cost" and key != "route-policy-out":
                        raise ConfigError("An IGP-derived MED requires outbound BGP")
                elif (
                    isinstance(child, str)
                    and child in kinds
                    and (
                        "route-map" in key
                        or key in {"redistribute-static-map", "redistribute-direct-map"}
                    )
                ):
                    eigrp = (
                        path == ("routing", "eigrp-process", "eigrp-family", "config")
                        and key == "redistribute-static-map"
                    )
                    if kinds[child] != eigrp:
                        raise ConfigError("Metric form incompatible with route-map attachment")

    visit(device, ())
