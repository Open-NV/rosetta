"""Observe fixed MAC table revisions and link notification commands in an isolated cEOS switch."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.fdb.frames import COUNT, ENDPOINTS, TARGETS

WORKER = Path(__file__).with_name("frames.py")
UC = "mac address-table static 0200.0000.0314 vlan 314"
MC = "mac address-table static 0300.0000.0314 vlan 314"
IP = "mac address-table static 0100.5e40.0301 vlan 314"
IP6 = "mac address-table static 3333.ff00.0314 vlan 314"
PORTS = {
    f"interface Ethernet{n}": (
        "switchport",
        "switchport mode access",
        f"switchport access vlan {315 if n == 6 else 314}",
    )
    for n in range(2, 7)
}
CHANNELS = {
    f"interface Port-Channel{n}": (
        "switchport",
        "switchport mode trunk",
        "switchport trunk allowed vlan 314,315",
    )
    for n in (21, 22)
}
LINK = "logging event link-status"
LINK_PORT = "interface Ethernet7"
SETUP = (
    ("vlan 314",),
    ("vlan 315",),
    *((parent, *lines) for parent, lines in {**PORTS, **CHANNELS}.items()),
)
PHASES = {
    "baseline": SETUP,
    "ipv4-mapped": (
        (IP + " interface ethernet 3,5",),
        ("no " + LINK + " global",),
        (LINK_PORT, LINK),
    ),
    "ipv6-mapped": (
        (IP6 + " interface Ethernet4",),
        ("default " + LINK + " global",),
        (LINK_PORT, "no " + LINK),
    ),
    "ordinary": ((MC + " interface Ethernet3 Ethernet5",), (LINK_PORT, "default " + LINK)),
    "extra": ((MC + " interface Ethernet4",), (UC + " interface Ethernet5",)),
    "fresh": (("no " + MC,), (MC + " interface Et3,5",), (UC + " drop",)),
    "fresh-ip": (
        ("no " + IP,),
        ("no " + IP6,),
        (IP + " interface Ethernet5",),
        (IP6 + " interface Ethernet3",),
    ),
    "removed": (("no " + UC,), ("no " + MC,), ("no " + IP,), ("no " + IP6,)),
}
PARENTS = {**PORTS, **CHANNELS, LINK_PORT: (LINK, "no " + LINK, "default " + LINK)}
SUFFIX = re.compile(
    r"(?:drop|interface (?:Ethernet|ethernet|Et|Port-Channel|port-channel|Po) ?(?:[2-5]|2[12])"
    r"(?:(?:, ?|-| )(?:interface )?(?:(?:Ethernet|ethernet|Et|Port-Channel|port-channel|Po) ?)?(?:[2-5]|2[12])){0,6})"
)
VLANS = ("vlan 314", "vlan 315", "vlan 314-315", "vlan 314,315")
GROUP = re.compile(
    r"(?:ip|ipv6) (?:igmp|mld) snooping (?:vlan 314 )?static-group "
    r"(?:[0-9]{3}\.64\.3\.1|ff02::1:ff00:314|[0-9a-f]{4}\.[0-9a-f]{4}\.0(?:301|314)) "
)


def project(output):
    selected = []
    parent = None
    entered = False
    banner = False
    other = 0
    for raw in output.splitlines():
        if banner:
            banner = raw != "EOF"
            continue
        if raw.startswith("banner "):
            banner = True
            parent = None
            continue
        line = raw.strip()
        if not line or line == "!":
            parent = None
            continue
        if not raw[0].isspace():
            parent = line if line in PARENTS else None
            entered = False
            if line in (
                *VLANS,
                LINK + " global",
                "no " + LINK + " global",
                "default " + LINK + " global",
            ):
                selected.append(line)
            elif group := GROUP.match(line):
                if SUFFIX.fullmatch(line[group.end() :]):
                    selected.append(line)
                else:
                    other += 1
            elif line.startswith("mac address-table static "):
                if any(
                    line.startswith(prefix + " ") and SUFFIX.fullmatch(line[len(prefix) + 1 :])
                    for prefix in (UC, MC, IP, IP6)
                ):
                    selected.append(line)
                else:
                    other += 1
            elif line.startswith((LINK, "no " + LINK)):
                other += 1
        elif parent:
            if line in PARENTS[parent] or (
                parent in CHANNELS and line == "switchport trunk allowed vlan 314-315"
            ):
                if not entered:
                    selected.append(parent)
                    entered = True
                selected.append("   " + line)
            elif line.startswith(
                (
                    "switchport",
                    "no switchport",
                    "channel-group",
                    "logging event",
                    "no logging event",
                )
            ):
                other += 1
    if banner:
        raise CampaignError("Truncated banner")
    return {"lines": selected, "unexpected": other}


def apply(cli, path):
    if not any(path in paths for paths in PHASES.values()):
        raise ValueError("Expected fixed switch trial")
    cli.command("configure", "global", retries=0)
    try:
        mode = (
            "interface"
            if path[0] in PARENTS
            else "vlan"
            if path[0].startswith("vlan ")
            else "global"
        )
        for i, line in enumerate(path):
            try:
                cli.command(line, mode, retries=0)
            except StepError as error:
                if error.category != "cli_rejected":
                    raise
                return ["rejected", i, error.reason]
        return ["accepted", len(path)]
    finally:
        cli.command("end", "exec", retries=0)


def validate_counts(result):
    if type(result) is not dict or set(result) != {"sent_per_target", "received", "unexpected"}:
        raise ValueError("Unknown frame report")
    if type(result["sent_per_target"]) is not int or result["sent_per_target"] != COUNT:
        raise ValueError("Invalid send count")
    if type(result["unexpected"]) is not int or result["unexpected"] < 0:
        raise ValueError("Invalid anomaly count")
    rows = result["received"]
    if type(rows) is not dict or set(rows) != set(TARGETS):
        raise ValueError("Unexpected targets")
    for values in rows.values():
        if (
            type(values) is not list
            or len(values) != len(ENDPOINTS) - 1
            or any(type(v) is not int or not 0 <= v <= COUNT for v in values)
        ):
            raise ValueError("Invalid receive counts")
    return result


def measure(cid, worker):
    verify_owned_container(cid)
    p = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        capture_output=True,
        timeout=16,
        input=worker,
        check=False,
    )
    if p.returncode:
        raise CampaignError("Frame worker failed")
    return validate_counts(json.loads(p.stdout))


def group_table(output):
    """Return only fixed lab addresses and recognized egress tokens."""
    rows = {}
    for prefix in (MC, IP, IP6):
        mac = prefix.split()[3]
        matches = [line for line in output.splitlines() if mac in line.casefold()]
        ports = []
        for line in matches:
            ports.extend(re.findall(r"\b(?:Et(?:hernet)?[345]|Po(?:rt-Channel)?2[12])\b", line))
        rows[mac] = {"matches": len(matches), "ports": ports}
    return rows


def compare(base, raw):
    """Record counts of unprojected changes. Never retain unknown configuration."""

    def residue(text):
        known = {line.strip() for line in project(text)["lines"]}
        return {line.strip() for line in text.splitlines() if line.strip() not in known}

    extra = residue(raw) - residue(base)
    return {
        "extra": len(extra),
        "mapped_lines": sum(
            any(mac.split()[3] in line.casefold() for mac in (IP, IP6)) for line in extra
        ),
        "snooping_lines": sum("snooping" in line for line in extra),
        "multicast_lines": sum("multicast" in line for line in extra),
    }


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and fresh output")
    verify_owned_container(cid)
    worker = WORKER.read_bytes()
    report = {
        "plan_sha256": signature(PHASES),
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "complete": False,
        "phases": {},
    }
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        empty = project(cli.command("show running-config", "exec", retries=0))
        if empty != {"lines": [], "unexpected": 0}:
            raise CampaignError("Expected a fresh switch")
        report["preflight"] = True
        for name, paths in PHASES.items():
            phase = {"commands": []}
            report["phases"][name] = phase
            for path in paths:
                status = apply(cli, path)
                phase["commands"].append(status)
                if name == "baseline" and status[0] != "accepted":
                    raise CampaignError("Incomplete switch topology")
            if name == "baseline":
                time.sleep(70)
            for read in ("first", "repeat"):
                time.sleep(2)
                raw = cli.command("show running-config", "exec", retries=0)
                if name == "baseline" and read == "first":
                    baseline = raw
                phase[read] = project(raw)
                phase[read + "_residue"] = compare(baseline, raw)
                try:
                    phase[read + "_table"] = group_table(
                        cli.command("show mac address-table multicast", "exec", retries=0)
                    )
                except StepError as error:
                    if error.category != "cli_rejected":
                        raise
                    phase[read + "_table"] = {"rejected": error.reason}
                phase[read + "_frames"] = measure(cid, worker)
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
