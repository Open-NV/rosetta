"""Compare a private ACL6 projection with the fixed input, never printing console text."""

import hashlib
import json
import re
import sys
from pathlib import Path

from opennv_rosetta import ConfigError, parse, translate

PLAN = Path(__file__).with_name("acl6.psv")
PLAN_SHA = "0a9b2f239cc28c328af4d0a4483e2de87404a382816c6ffafe60131cbd4e6dc8"
MESSAGES = PLAN.with_name("acl6-messages.psv")
MESSAGES_SHA = "85d047a80346483034eab9b002052da6c619dc399a857a72207310f87ab1630b"
PHASES = ("unbound", "inbound", "outbound", "restored")
VIEWS = ("full", "section", "display")
BINDINGS = {
    "unbound": [],
    "inbound": [("1", " ipv6 traffic-filter LAB6 in")],
    "outbound": [("2", " ipv6 traffic-filter LAB6 out")],
    "restored": [],
}
PORTS = ("4999", "5000", "5050", "5100", "5101")
POLICY = (
    "ipv6 access-list LAB6\n"
    " deny udp any host 2001:db8::80 range 5000 5100 sequence 10\n"
    " permit ipv6 any any sequence 30\n"
)
RULES = (("10", "deny udp any host 2001:db8::80 range 5000 5100"), ("30", "permit ipv6 any any"))


def require(condition):
    if not condition:
        raise ValueError("Unexpected ACL6 evidence")


def canonical(text):
    return " ".join(text.lower().split())


def allowed_rule(line):
    text = canonical(line)
    return any(
        text in (rule, f"{rule} sequence {n}", f"{n} {rule}", f"sequence {n} {rule}")
        for n, rule in RULES
    )


def render_bindings(bindings):
    return "".join(f"interface GigabitEthernet{port}\n{rule}\n" for port, rule in bindings)


def read_view(rows, phase, view):
    tag, stage, name, status = rows.pop(0).split("|")
    require((tag, stage, name) == ("read", phase, view) and status in {"ok", "unknown", "invalid"})
    head = None
    rules = []
    bindings = []
    while rows and rows[0].startswith(("head|", "ace|", "bind|")):
        require(status != "invalid")
        command, value = rows.pop(0).split("|", 1)
        if command == "head":
            require(head is None)
            if view == "display":
                require(value in {"IPv6 access list LAB6", "IPv6 access-list LAB6"})
            else:
                require(re.fullmatch("ipv6 access-list +LAB6", value))
            head = value
        elif command == "ace":
            require(
                head is not None
                and re.fullmatch(r"[ \t][A-Za-z0-9: \t]{1,129}", value)
                and allowed_rule(value)
            )
            rules.append(value)
        else:
            port, rule = value.split("|")
            require(
                view == "full"
                and port in {"1", "2"}
                and re.fullmatch(" +ipv6 traffic-filter LAB6 (in|out)", rule)
            )
            bindings.append((port, rule))
    if phase == "before":
        require(status == "ok" and head is None and not bindings)
        return
    report = {"status": status, "header": head, "entries": rules}
    if view == "full":
        report["bindings"] = [{"port": port, "line": line} for port, line in bindings]
    if view == "display":
        report["matches"] = (
            status == "ok"
            and head is not None
            and [canonical(r) for r in rules] == [f"{rule} sequence {n}" for n, rule in RULES]
        )
    else:
        report["matches"] = False
        if head and rules and status == "ok":
            # Only these literal, parent-scoped lines were captured. Never substitute
            # display text or reinsert a sequence missing from running configuration.
            observed = "\n".join([head, *rules]) + "\n" + render_bindings(bindings)
            intended = POLICY + (
                render_bindings(BINDINGS[phase.removesuffix("-late")]) if view == "full" else ""
            )
            try:
                data = parse("iosxe", observed)
                report["matches"] = (
                    data == parse("iosxe", intended) == parse("iosxe", translate("iosxe", data))
                )
            except ConfigError:
                pass
    return report


def read_traffic(row, phase):
    tag, stage, *fields = row.split("|")
    require((tag, stage) == ("traffic", phase))
    if fields == ["incomplete"]:
        return {"status": "incomplete"}
    require(len(fields) == 7 and fields[0] in {"0", "1"} and fields[-1] in {"0", "1"})
    require(all(value in {"0", "1", "2", "3"} for value in fields[1:-1]))
    values = list(map(int, fields[1:-1]))
    expected = [3, 0, 0, 0, 3] if phase in {"inbound", "outbound"} else [3] * 5
    ok = fields[0] == "1" and fields[-1] == "0" and values == expected
    return {
        "status": "matched" if ok else "mismatch",
        "ready": fields[0] == "1",
        "received": dict(zip(PORTS, values, strict=True)),
        "duplicates": fields[-1] == "1",
    }


def selected_lines(rows, phase, view, parent, allowed):
    tag, stage, name, status = rows.pop(0).split("|")
    require((tag, stage, name) == ("read", phase, view) and status in {"ok", "invalid"})
    lines = []
    while rows and rows[0].startswith("seen|"):
        _, stage, name, heading, line = rows.pop(0).split("|")
        require(status == "ok" and (stage, name, heading) == (phase, view, parent))
        require(line in allowed and line not in lines)
        lines.append(line)
    return {"status": status, "lines": lines}


def read_ports(rows, phase):
    result = {}
    addresses = [" ipv6 address 2001:DB8:1::1/64", " ipv6 address 2001:DB8::1/64"]
    allowed = addresses + [" ipv6 traffic-filter LAB6 in", " ipv6 traffic-filter LAB6 out"]
    for n in ("1", "2"):
        parent = "interface GigabitEthernet" + n
        port = selected_lines(rows, phase, "port" + n, parent, allowed)
        expected = [addresses[int(n) - 1]] + [
            rule for number, rule in BINDINGS[phase] if number == n
        ]
        port["matches"] = port["status"] == "ok" and sorted(port["lines"]) == sorted(expected)
        result[n] = port
    return result


def read_command(rows, key):
    tag, name, status = rows.pop(0).split("|")
    require(
        (tag, name) == ("cmd", key)
        and status in {"accepted", "error", "rejected", "parent-error", "parent-rejected"}
    )
    return status


def read_messages(rows):
    raw = MESSAGES.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MESSAGES_SHA)
    result = {"commands": {}}
    expected = []
    parent = "ipv6 access-list EDGE-MSG"
    for command in raw.decode("ascii").splitlines():
        _, key, _, line = command.split("|")
        result["commands"][key] = read_command(rows, key)
        body, seq = line.rsplit(" sequence ", 1)
        expected.append(f" sequence {seq} {body}")
    # Accept only the other spellings the guest was explicitly allowed to select.
    # A normalization hypothesis is not evidence that the device returned it.
    alternatives = {
        10: "permit icmp any any 2",
        20: "permit icmp any any packet-too-big",
        30: "permit icmp any any packet-too-big",
        40: "deny icmp any any port-unreachable",
        50: "deny icmp any any echo-request log-input",
        70: "permit icmp any any 135",
        80: "permit icmp any any 136",
        90: "permit icmp any any 134",
        100: "permit icmp any any 133",
        110: "permit icmp any any 128",
    }
    allowed = expected + [f" sequence {n} {body}" for n, body in alternatives.items()]
    for view in ("full", "section"):
        read = selected_lines(rows, "messages", view, parent, allowed)
        read["matches"] = read["status"] == "ok" and read["lines"] == expected
        result[view] = read
    result["matches"] = (
        all(status == "accepted" for status in result["commands"].values())
        and result["full"]["matches"]
        and result["section"]["matches"]
    )
    return result


def decode(raw):
    require(len(raw) < 32768 and raw.isascii() and raw.endswith(b"\n") and b"\r" not in raw)
    plan = PLAN.read_bytes()
    require(hashlib.sha256(plan).hexdigest() == PLAN_SHA)
    commands = [line.split("|") for line in plan.decode("ascii").splitlines()]
    rows = raw.decode("ascii").split("\n")[:-1]
    result = {"commands": {}, "stages": {}}
    try:
        second = rows[0] == "version|2"
        if second:
            rows.pop(0)
        read_view(rows, "before", "full")
        for phase in PHASES:
            for step, key, _, _ in commands:
                if step != phase:
                    continue
                result["commands"][key] = read_command(rows, key)
            stage = {view: read_view(rows, phase, view) for view in VIEWS}
            stage["traffic"] = read_traffic(rows.pop(0), phase)
            if second:
                stage["ports"] = read_ports(rows, phase)
                stage["late"] = read_view(rows, phase + "-late", "full")
            result["stages"][phase] = stage
        if second:
            result["messages"] = read_messages(rows)
        require(not rows)
    except (IndexError, ValueError) as exc:
        raise ValueError("Invalid ACL6 projection") from exc
    stages = result["stages"].values()
    result["commands_accepted"] = all(v == "accepted" for v in result["commands"].values())
    for view in VIEWS:
        result[view + "_matched"] = all(stage[view]["matches"] for stage in stages)
    result["traffic_matched"] = all(stage["traffic"]["status"] == "matched" for stage in stages)
    result["matched"] = all(
        result[k]
        for k in (
            "commands_accepted",
            "full_matched",
            "section_matched",
            "display_matched",
            "traffic_matched",
        )
    )
    if second:
        result["late_matched"] = all(stage["late"]["matches"] for stage in stages)
        result["ports_matched"] = all(
            port["matches"] for stage in stages for port in stage["ports"].values()
        )
        result["matched"] = (
            result["matched"]
            and result["late_matched"]
            and result["ports_matched"]
            and result["messages"]["matches"]
        )
    return result


def main(path):
    try:
        report = decode(path.read_bytes())
    except (ValueError, OSError):
        print("Invalid ACL6 capture", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in report.items() if isinstance(v, bool)}, sort_keys=True))
    return int(not report["matched"])


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
