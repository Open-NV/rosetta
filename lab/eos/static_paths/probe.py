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
from lab.eos.static_paths import traffic  # noqa: E402
from lab.eos.vrf_health import check_stack, stack_snapshot  # noqa: E402

VRF = "VrfRED"
DEST = {"ip": "203.0.113.0/24", "ipv6": "2001:db8:99::/64"}
LINKS = {
    "Ethernet1": ("192.0.2.101/30", "2001:db8:1::1/64"),
    "Ethernet2": ("198.51.100.1/29", "2001:db8:2::1/64"),
    "Ethernet3": ("198.51.100.9/29", "2001:db8:3::1/64"),
}
SOURCES = dict.fromkeys(("Ethernet4", "Ethernet5"), ("192.0.2.105/30", "2001:db8:4::1/64"))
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


def setup(forwarding=False):
    yield "vrf instance VrfRED", "vrf"
    yield "exit", "global"
    for scope in ("", " vrf VrfRED"):
        yield "ip routing" + scope, "global"
        yield "ipv6 unicast-routing" + scope, "global"
    links = LINKS | SOURCES if forwarding else LINKS
    for port, (addr4, addr6) in links.items():
        yield "interface " + port, "interface"
        yield "no switchport", "interface"
        if port in ("Ethernet3", "Ethernet5"):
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


PEER_NS = ["nsenter", "--net=/var/run/netns/rosetta-static", "--"]


def prepare_peers(cid):
    """Put all five test endpoints outside EOS's own routing tables before adding addresses."""
    verify_owned_container(cid)
    subprocess.run(
        [
            "docker",
            "exec",
            cid,
            "sh",
            "-ec",
            """
        test "$ROSETTA_EOS_STATIC_TRAFFIC" = 1
        ip netns add rosetta-static
        n=0
        for peer in labdata0 labaccess2 labaccess3 labaccess4 labaccess5; do
            n=$((n+1))
            test "$(cat /sys/class/net/eth$n/iflink)" = "$(cat /sys/class/net/$peer/ifindex)"
            test "$(cat /sys/class/net/eth$n/ifindex)" = "$(cat /sys/class/net/$peer/iflink)"
            ip link set dev "$peer" netns rosetta-static
            ip -n rosetta-static link set dev "$peer" up
        done
        ip -n rosetta-static link set dev lo up
        ip -n rosetta-static addr replace 192.0.2.102/30 dev labdata0
        ip -n rosetta-static addr replace 198.51.100.2/29 dev labaccess2
        ip -n rosetta-static addr replace 198.51.100.10/29 dev labaccess3
        """,
        ],
        capture_output=True,
        check=True,
        timeout=15,
    )


def peers(cid, forwarding=False):
    """Set up IPv6 after EOS startup and check both addresses on each test endpoint."""
    verify_owned_container(cid)
    if forwarding:
        prepare_peers(cid)
    launch = ["docker", "exec", cid] + (PEER_NS if forwarding else [])
    # Startup can disable IPv6 on the synthetic peers. Only change the peer
    # ends of these three links, leaving all switch interfaces under EOS control.
    subprocess.run(
        [
            *launch,
            "sh",
            "-ec",
            """
        for pair in 1:labdata0 2:labaccess2 3:labaccess3; do
            peer=${pair#*:}
            echo 0 > "/proc/sys/net/ipv6/conf/$peer/disable_ipv6"
            ip -6 addr add "2001:db8:${pair%:*}::2/64" dev "$peer" nodad
        done
        """,
        ],
        capture_output=True,
        check=True,
        timeout=12,
    )
    reply = subprocess.run(
        [*launch, "ip", "-o", "addr", "show"],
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


def vrf_status(cid):
    """Record only the dedicated port state and exact test prefixes, never a console dump."""
    result = {}
    for family, prefix in DEST.items():
        link = "198.51.100.8/29" if family == "ip" else "2001:db8:3::/64"
        hop = PATHS["Ethernet3"][int(family == "ipv6")]
        reply = subprocess.run(
            [
                "docker",
                "exec",
                cid,
                "Cli",
                "-p",
                "15",
                "-c",
                f"show {family} route vrf VrfRED | json",
            ],
            capture_output=True,
            check=True,
            timeout=12,
        )
        table = json.loads(reply.stdout)["vrfs"][VRF]
        routes_by_prefix = table.get("routes", table.get("routeEntries"))
        direct = routes_by_prefix.get(link, {})
        result[family] = {
            "connected": str(direct.get("routeType", direct.get("protocol", ""))).lower()
            == "connected"
            and any(v.get("interface") == "Ethernet3" for v in direct.get("vias", [])),
            "destination": prefix in routes_by_prefix,
        }
        query = "show ip arp vrf VrfRED" if family == "ip" else "show ipv6 neighbors vrf VrfRED"
        reply = subprocess.run(
            ["docker", "exec", cid, "Cli", "-p", "15", "-c", query],
            capture_output=True,
            text=True,
            timeout=12,
        )
        result[family]["neighbor"] = (
            None
            if reply.returncode
            else any(
                hop in line.split()
                and ("Ethernet3" in line or "Et3" in line)
                and "incomplete" not in line.lower()
                for line in reply.stdout.splitlines()
            )
        )
    return result


def resolve_peers(cid, port="Ethernet3"):
    """Resolve both address families on one of the fixed gateway links."""
    result = {}
    verify_owned_container(cid)
    scope = "vrf VrfRED " if port == "Ethernet3" else ""
    for hop in PATHS[port]:
        reply = subprocess.run(
            [
                "docker",
                "exec",
                cid,
                "Cli",
                "-p",
                "15",
                "-c",
                f"ping {scope}{hop} repeat 2 timeout 1",
            ],
            capture_output=True,
            text=True,
            timeout=12,
        )
        match = re.search(r"2 packets transmitted, (\d) (?:packets )?received", reply.stdout)
        result[hop] = int(match[1]) if match and int(match[1]) <= 2 else None
    return result


def membership(cid, forwarding=False):
    """Keep only membership of the test ports in the two routing tables."""
    links = LINKS | SOURCES if forwarding else LINKS
    reply = subprocess.run(
        ["docker", "exec", cid, "Cli", "-p", "15", "-c", "show vrf | json"],
        capture_output=True,
        check=True,
        timeout=12,
    )
    tables = json.loads(reply.stdout)["vrfs"]
    result = {}
    for name in ("default", VRF):
        table = tables[name]
        if table["vrfState"] != "up":
            raise CampaignError("inactive VRF")
        result[name] = {}
        for key in ("interfacesV4", "interfacesV6"):
            ports = table[key]
            if not isinstance(ports, list) or set(ports) - links.keys():
                raise CampaignError("unexpected member in isolated routing table")
            result[name][key] = sorted(ports)
    return result


def deliver(cid, stage, active):
    verify_owned_container(cid)
    reply = subprocess.run(
        ["docker", "exec", "-i", cid, *PEER_NS, "python3", "-", str(stage)],
        input=Path(traffic.__file__).read_bytes(),
        capture_output=True,
        check=True,
        timeout=18,
    )
    if len(reply.stdout) > 2048:
        raise CampaignError("unexpected traffic report size")
    result = json.loads(reply.stdout)
    return result, traffic.passed(result, stage, active)


def run(cid, output, mode="static-paths"):
    if mode not in {"static-paths", "static-traffic"}:
        raise ValueError("unexpected static route scenario")
    forwarding = mode == "static-traffic"
    if not re.fullmatch("[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh report")
    verify_owned_container(cid)
    example()
    report = {"started": datetime.now(timezone.utc).isoformat(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        report["peers"] = peers(cid, forwarding)
        if forwarding:
            report["peer_namespace"] = "rosetta-static"
        cli.command("terminal length 0", "exec")
        if selected(cli.command("show running-config", "exec")):
            raise CampaignError("test prefixes already present")
        previous = ()
        for stage, (name, active) in enumerate(STAGES.items()):
            row = {"stage": name, "accepted": []}
            report["stages"].append(row)
            cli.command("configure", "global")
            for cmd, prompt in setup(forwarding) if name == "empty" else change(previous, active):
                cli.command(cmd, prompt, retries=5)
                row["accepted"].append(cmd)
            cli.command("end", "exec")
            time.sleep(6 if name == "empty" else 1)
            if name == "empty":
                report["before_resolution"] = vrf_status(cid)
                report["echo_responses"] = resolve_peers(cid)
                if forwarding:
                    # Give every next hop the same neighbor discovery check before
                    # testing the empty tables. The traffic criteria stay unchanged.
                    report["default_echo_responses"] = {
                        port: resolve_peers(cid, port) for port in ("Ethernet1", "Ethernet2")
                    }
                report["after_resolution"] = vrf_status(cid)
            for _ in range(3):
                row["readback"] = observe(cid, cli)
                if row["readback"] == expected(active):
                    break
                time.sleep(1)
            time.sleep(1)
            row["repeat"] = observe(cid, cli)
            if name in ("both", "red-only", "default-only"):
                row["red_status"] = vrf_status(cid)
            if forwarding or "red_status" in row:
                row["members"] = membership(cid, forwarding)
            row["matched"] = row["repeat"] == expected(active) and row["readback"] == row["repeat"]
            if forwarding:
                row["traffic"], row["delivered"] = deliver(cid, stage, active)
                if "gateways" in row["traffic"]:
                    raise CampaignError("ingress resolution failed")
            previous = active
        report["health"] = stack_snapshot(cid, VRF)
        check_stack(report["health"])
        global_ports = ["Ethernet1", "Ethernet2"] + (["Ethernet4"] if forwarding else [])
        named_ports = ["Ethernet3"] + (["Ethernet5"] if forwarding else [])
        for row in report["stages"]:
            if "members" in row:
                for key in ("interfacesV4", "interfacesV6"):
                    if (
                        row["members"]["default"][key] != global_ports
                        or row["members"][VRF][key] != named_ports
                    ):
                        raise CampaignError("unexpected interface membership")
        if forwarding and not all(row["delivered"] for row in report["stages"]):
            raise CampaignError("overlapping static traffic mismatch")
        if not all(row["matched"] for row in report["stages"]):
            raise CampaignError("static paths did not converge")
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with output.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), *sys.argv[3:])
