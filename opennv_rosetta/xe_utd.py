"""Traffic selection and engine failure settings for autonomous IOS XE UTD."""

import re

from .model import ConfigError

PROFILES = {"iosxe"}
ROOT = "xe-utd-service"
PORT = "xe-utd-enabled"
_ETHERNET = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TwoGigabitEthernet|FiveGigabitEthernet|"
    r"TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)"
    r"[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?"
)
_ADVANCED = "utd engine advanced"


def _require(ok):
    if not ok:
        raise ConfigError("Invalid autonomous IOS XE UTD service insertion")


def _put(row, name, value):
    _require(name not in row)
    row[name] = value


def validate(data):
    _require(isinstance(data, dict) and data.get("profile") == "iosxe" and len(data) > 1)
    _require(
        not data.keys() - {"profile", "advanced-detection", "all-interfaces", "redirect", "engine"}
    )
    for key in ("advanced-detection", "all-interfaces"):
        if key in data:
            _require(data[key] is True)
    engine = data.get("engine", {})
    if "engine" in data:
        _require(isinstance(engine, dict) and engine.get("mode") in ("standard", "advanced"))
        _require(not engine.keys() - {"mode", "fail-close", "rate-pps"})
        if "fail-close" in engine:
            _require(engine["fail-close"] is True)
        if "rate-pps" in engine:
            rate = engine["rate-pps"]
            _require(engine["mode"] == "advanced" and type(rate) is int and 1000 <= rate <= 4000000)
    if "advanced-detection" in data:
        _require(engine.get("mode", "advanced") == "advanced")
    if "redirect" in data:
        target = data["redirect"]
        _require(isinstance(target, dict) and set(target) == {"type", "number", "syntax"})
        _require(type(target["number"]) is int and target["syntax"] in ("spaced", "hyphenated"))
        if target["type"] == "VirtualPortGroup":
            _require(0 <= target["number"] <= 31 and target["syntax"] == "spaced")
            _require(
                engine.get("mode", "standard") == "standard" and "advanced-detection" not in data
            )
        else:
            _require(target["type"] == "BDI" and 1 <= target["number"] <= 4094)
            _require(engine.get("mode", "advanced") == "advanced")
    return data


def validate_device(device):
    data = device.get(ROOT, {})
    ports = [
        row for row in device.get("interfaces", {}).get("interface", []) if PORT in row["config"]
    ]
    if not ports and ROOT not in device:
        return
    for port in ports:
        name = port["name"]
        vlan = re.fullmatch(r"Vlan([1-9][0-9]{0,3})", name)
        _require(port["config"][PORT] is True)
        _require(_ETHERNET.fullmatch(name) or (vlan and int(vlan[1]) <= 4094))
    # Combining individual bindings with a global scope can silently expand a merge.
    _require(not (ports and data.get("all-interfaces")))
    if policy := device.get("utd-threat-inspection"):
        _require(policy["profile"] == "iosxe" and "advanced-detection" not in data)
        _require(data.get("engine", {}).get("mode", "standard") == "standard")
        _require(data.get("redirect", {}).get("type", "VirtualPortGroup") == "VirtualPortGroup")


class Projection:
    def __init__(self, platform):
        _require(platform in PROFILES)
        self.value = {"profile": platform}
        self.headers = set()

    def consume(self, stmt):
        line, parents = stmt.command, stmt.parents
        if not parents:
            if line not in {"utd", _ADVANCED}:
                return False
            _require(line not in self.headers)
            self.headers.add(line)
        elif parents == (_ADVANCED,):
            _require(line == "threat detection")
            _put(self.value, "advanced-detection", True)
        elif parents == ("utd",):
            if line == "all-interfaces":
                _put(self.value, "all-interfaces", True)
            elif line in ("engine standard", "engine advanced"):
                _put(self.value, "engine", {"mode": line.split()[1]})
            elif match := re.fullmatch(
                r"redirect( |-)interface ((?i:VirtualPortGroup|BDI)) ?(0|[1-9][0-9]{0,3})", line
            ):
                _put(
                    self.value,
                    "redirect",
                    {
                        "type": "BDI" if match[2].upper() == "BDI" else "VirtualPortGroup",
                        "number": int(match[3]),
                        "syntax": "hyphenated" if match[1] == "-" else "spaced",
                    },
                )
            else:
                _require(False)
        elif parents in (("utd", "engine standard"), ("utd", "engine advanced")):
            engine = self.value["engine"]
            if line == "fail close":
                _put(engine, "fail-close", True)
            elif match := re.fullmatch(r"rate ([1-9][0-9]{3,6})", line):
                _put(engine, "rate-pps", int(match[1]))
            else:
                _require(False)
        elif parents[0] in {"utd", _ADVANCED}:
            _require(False)
        else:
            return False
        return True

    def data(self):
        if not self.headers:
            return None
        if _ADVANCED in self.headers:
            _require("advanced-detection" in self.value)
        if "utd" in self.headers:
            _require(self.value.keys() & {"all-interfaces", "engine", "redirect"})
        return validate(self.value)


def render(profile, data):
    _require(profile in PROFILES)
    validate(data)
    lines = []
    if data.get("advanced-detection"):
        lines.extend([_ADVANCED, " threat detection", "!"])
    if data.keys() & {"all-interfaces", "engine", "redirect"}:
        lines.append("utd")
        if target := data.get("redirect"):
            separator = "-" if target["syntax"] == "hyphenated" else " "
            lines.append(f" redirect{separator}interface {target['type']} {target['number']}")
        if data.get("all-interfaces"):
            lines.append(" all-interfaces")
        if engine := data.get("engine"):
            lines.append(" engine " + engine["mode"])
            if engine.get("fail-close"):
                lines.append("  fail close")
            if "rate-pps" in engine:
                lines.append(f"  rate {engine['rate-pps']}")
        lines.append("!")
    return "\n".join(lines) + "\n"


def review(device, ports):
    data = device.get(ROOT, {})
    selected = [cfg for cfg in ports if PORT in cfg]
    if not data and not selected:
        return set()
    issues = {"utd-service-image-interface-and-traffic-path-review-required"}
    if selected or data.get("engine", {}).get("mode") == "standard" or data.get("all-interfaces"):
        issues.add("utd-c8000v-17-18-5-lab-rejection-review-required")
    if data.get("all-interfaces"):
        issues.add("utd-all-routed-interfaces-review-required")
    elif not selected:
        issues.add("utd-traffic-selection-not-shown")
    if any(cfg.get("enabled") is False for cfg in selected):
        issues.add("utd-selected-interface-shutdown")
    engine = data.get("engine", {})
    if not engine:
        issues.add("utd-service-engine-not-shown")
    elif engine.get("fail-close"):
        issues.add("utd-engine-failure-may-drop-traffic")
    else:
        issues.add("utd-engine-failure-may-bypass-inspection")
    if engine.get("mode") == "standard" and "utd-threat-inspection" not in device:
        issues.add("utd-standard-threat-policy-not-shown")
    if engine.get("mode") == "advanced" or data.get("advanced-detection"):
        issues.add("utd-advanced-sensor-release-and-rate-review-required")
    if data.get("redirect"):
        issues.add("utd-confirm-redirect-target-and-return-path")
    return issues
