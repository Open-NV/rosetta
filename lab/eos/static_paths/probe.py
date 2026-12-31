"""Validate independent, overlapping static prefixes in two isolated cEOS tables."""

import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container  # noqa: E402

VRF = "VrfRED"
DEST = {"ip": "203.0.113.0/24", "ipv6": "2001:db8:99::/64"}
LINKS = {
    "Ethernet1": ("192.0.2.101/30", "2001:db8:1::1/64"),
    "Ethernet2": ("198.51.100.1/29", "2001:db8:2::1/64"),
    "Ethernet3": ("198.51.100.9/29", "2001:db8:3::1/64"),
}
PATHS = {
    "Ethernet1": ("192.0.2.102", "2001:db8:1::2"),
    "Ethernet2": ("198.51.100.2", "2001:db8:2::2"),
    "Ethernet3": ("198.51.100.10", "2001:db8:3::2"),
}
STAGES = {
    "empty": (),
    "both": (1, 2, 3),
    "one-default": (2, 3),
    "red-only": (3,),
    "restored": (1, 2, 3),
    "default-only": (1, 2),
    "cleared": (),
}


def routes(active):
    for port in active:
        qualifier = " vrf VrfRED" if port == 3 else ""
        for (family, prefix), hop in zip(DEST.items(), PATHS[f"Ethernet{port}"]):
            yield f"{family} route{qualifier} {prefix} {hop}"


def example():
    lines = (ROOT / "examples/eos-static.cfg").read_text().splitlines()
    if lines[:2] != ["vrf instance VrfRED", "!"] or sorted(lines[2:]) != sorted(routes((1, 2, 3))):
        raise CampaignError("unexpected translated static configuration")
    return lines[2:]


def setup():
    yield "vrf instance VrfRED", "vrf"
    yield "exit", "global"
    for scope in ("", " vrf VrfRED"):
        yield "ip routing" + scope, "global"
        yield "ipv6 unicast-routing" + scope, "global"
    for port, (addr4, addr6) in LINKS.items():
        yield "interface " + port, "interface"
        yield "no switchport", "interface"
        if port == "Ethernet3":
            yield "vrf VrfRED", "interface"
        yield "ip address " + addr4, "interface"
        yield "ipv6 address " + addr6, "interface"
        yield "no shutdown", "interface"
        yield "exit", "global"


def change(before, after):
    old, new = set(routes(before)), set(routes(after))
    for line in example():
        if line in old - new:
            yield "no " + line, "global"
        if line in new - old:
            yield line, "global"


def selected(raw):
    allowed = set(routes((1, 2, 3)))
    result = []
    for line in raw.splitlines():
        cmd = line.strip()
        if cmd.startswith(("ip route ", "ipv6 route ")) and any(p in cmd for p in DEST.values()):
            if line.startswith(" ") or cmd not in allowed:
                raise CampaignError("unexpected test route in running configuration")
            result.append(cmd)
    return sorted(result)


def project(table, family):
    """Extract the queried prefix, interface names and documentation addresses only."""
    prefix = DEST[family]
    output = {}
    for name in ("default", VRF):
        body = table["vrfs"][name]
        routes_by_prefix = body.get("routes", body.get("routeEntries"))
        if not isinstance(routes_by_prefix, dict):
            raise CampaignError("expected a route table")
        route = routes_by_prefix.get(prefix)
        paths = []
        if route is not None:
            if str(route.get("routeType", route.get("protocol", ""))).lower() != "static":
                raise CampaignError("unexpected route source")
            for via in route["vias"]:
                port = via["interface"]
                addr = via.get("nexthopAddr", via.get("nextHop", via.get("nextHopAddr")))
                if port not in PATHS or addr != PATHS[port][int(family == "ipv6")]:
                    raise CampaignError("unexpected next hop")
                paths.append({"interface": port, "address": addr})
            if not paths:
                raise CampaignError("empty route")
        output[name] = sorted(paths, key=lambda item: item["interface"])
    return output


def observe(cid, cli):
    observed = {"config": selected(cli.command("show running-config", "exec")), "tables": {}}
    for family, prefix in DEST.items():
        cmd = f"show {family} route vrf all | json"
        reply = subprocess.run(
            ["docker", "exec", cid, "Cli", "-p", "15", "-c", cmd],
            capture_output=True,
            check=True,
            timeout=15,
        )
        observed["tables"][prefix] = project(json.loads(reply.stdout), family)
    return observed


def expected(active):
    tables = {}
    for i, prefix in enumerate(DEST.values()):
        vrfs = {"default": [], VRF: []}
        for number in active:
            port = f"Ethernet{number}"
            vrfs[VRF if number == 3 else "default"].append(
                {"interface": port, "address": PATHS[port][i]}
            )
        tables[prefix] = vrfs
    return {"config": sorted(routes(active)), "tables": tables}


def peers(cid):
    """Check the isolated endpoints before asking EOS to resolve each next hop."""
    verify_owned_container(cid)
    reply = subprocess.run(
        ["docker", "exec", cid, "ip", "-o", "addr", "show"],
        capture_output=True,
        text=True,
        check=True,
        timeout=12,
    )
    addresses = {}
    for line in reply.stdout.splitlines():
        cells = line.split()
        if len(cells) >= 4:
            addresses.setdefault(cells[1].partition("@")[0], set()).add(cells[3].partition("/")[0])
    result = {}
    for i, name in enumerate(("labdata0", "labaccess2", "labaccess3"), 1):
        required = PATHS[f"Ethernet{i}"]
        if not set(required) <= addresses.get(name, set()):
            raise CampaignError("missing private next-hop address")
        result[name] = list(required)
    return result


def run(cid, output):
    if not re.fullmatch("[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh report")
    verify_owned_container(cid)
    example()
    report = {"started": datetime.now(timezone.utc).isoformat(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        report["peers"] = peers(cid)
        cli.command("terminal length 0", "exec")
        if selected(cli.command("show running-config", "exec")):
            raise CampaignError("test prefixes already present")
        previous = ()
        for name, active in STAGES.items():
            row = {"stage": name, "accepted": []}
            report["stages"].append(row)
            cli.command("configure", "global")
            for cmd, mode in setup() if name == "empty" else change(previous, active):
                cli.command(cmd, mode, retries=5)
                row["accepted"].append(cmd)
            cli.command("end", "exec")
            time.sleep(6 if name == "empty" else 1)
            for _ in range(4):
                row["readback"] = observe(cid, cli)
                if row["readback"] == expected(active):
                    break
                time.sleep(1)
            time.sleep(1)
            row["repeat"] = observe(cid, cli)
            if row["repeat"] != expected(active) or row["readback"] != row["repeat"]:
                raise CampaignError("static paths did not converge")
            previous = active
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with output.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
