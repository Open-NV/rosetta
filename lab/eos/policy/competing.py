"""Translate one IOS XE policy and exercise two competing eBGP paths on isolated cEOS."""

import hashlib
import json
import re
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))

from lab.eos.campaign.run import CampaignError, CliPty, verify_owned_container  # noqa: E402
from lab.eos.peer import invoke, openconfig_session  # noqa: E402
from opennv_rosetta import parse, translate  # noqa: E402
from opennv_rosetta.openconfig import from_openconfig, to_openconfig  # noqa: E402

HERE = Path(__file__).parent
SOURCE = ROOT / "examples/iosxe-bgp-failover.cfg"
TARGET = ROOT / "examples/eos-bgp-failover.cfg"
EXPECTED_SHA = "eeb95d22ccc3608c5b66ee688761f585f3e038cd4e660ed36255ff5e72e68aea"
NETWORK = "203.0.113.0/25"
DENIED = "203.0.113.128/25"
PORTS = ("192.0.2.101/30", "192.0.2.105/30", "198.51.100.1/30")
HOPS = {"primary": "192.0.2.102", "backup": "192.0.2.106"}
PREFERENCES = {"primary": 200, "backup": 120}
PATHS = {"primary": [64513, 64513], "backup": [64514]}
PHASES = (
    ("backup", ("backup",), ()),
    ("both", ("primary",), ()),
    ("withdrawn", (), ("primary",)),
    ("restored", ("primary",), ()),
    ("empty", (), ("primary", "backup")),
)
NS = ["nsenter", "--net=/run/netns/rosetta-peer", "--"]


def candidate():
    doc = to_openconfig(parse("iosxe", SOURCE.read_text()), platform="iosxe")
    rendered = translate("eos", from_openconfig(doc, platform="eos"))
    if (
        rendered != TARGET.read_text()
        or hashlib.sha256(rendered.encode()).hexdigest() != EXPECTED_SHA
    ):
        raise CampaignError("Unexpected two-peer lab commands")
    return doc, rendered


def configure(cid, rendered):
    console = CliPty(cid)
    try:
        prompt, _ = console.wait_prompt(timeout=90)
        if not re.fullmatch(r"[A-Za-z0-9_.:-]+#", prompt):
            raise CampaignError("Expected privileged EXEC")

        def send(cmd, mode="exec"):
            return console.command(cmd, mode, prompt[:-1])

        send("terminal length 0")
        status = send("show interfaces status")
        if sorted(re.findall(r"(?m)^\s*Et(?:hernet)?([123])\s", status)) != ["1", "2", "3"]:
            raise CampaignError("Missing an isolated Ethernet port")
        send("configure", "global")
        for attempt in range(7):
            try:
                send("ip routing", "global")
                break
            except RuntimeError as exc:
                if "unavailable command" not in str(exc).lower() or attempt == 6:
                    raise
                time.sleep(10)
        for index, address in enumerate(PORTS, 1):
            send(f"interface Ethernet{index}", "interface")
            send("no switchport", "interface")
            send("ip address " + address, "interface")
            send("exit", "global")
        openconfig_session.send_policy(send, rendered)
        send("end")
        running = send("show running-config")
        observed = openconfig_session.select_policy(running, tuple(rendered.splitlines()))
        return observed
    finally:
        console.close()


def prepare(cid):
    verify_owned_container(cid)
    subprocess.run(
        [
            "docker",
            "exec",
            cid,
            "sh",
            "-ec",
            """
        test "$ROSETTA_EOS_ACCESS" = 1
        ip netns add rosetta-peer
        ip -n rosetta-peer link set lo up
        n=0
        for pair in labdata0:192.0.2.102/30 labaccess2:192.0.2.106/30 labaccess3:198.51.100.2/30; do
            peer=${pair%:*}
            n=$((n+1))
            test "$(cat /sys/class/net/eth$n/iflink)" = "$(cat /sys/class/net/$peer/ifindex)"
            test "$(cat /sys/class/net/eth$n/ifindex)" = "$(cat /sys/class/net/$peer/iflink)"
            ip link set dev "$peer" netns rosetta-peer
            ip -n rosetta-peer addr replace "${pair#*:}" dev "$peer"
            ip -n rosetta-peer link set "$peer" up
        done
        """,
        ],
        check=True,
        timeout=15,
        capture_output=True,
    )


def worker(role):
    if role not in HOPS:
        raise CampaignError("Unexpected BGP peer")
    codec = (HERE.parent / "peer/peer_worker.py").read_text().split("\ndef run() -> int:", 1)[0]
    return (
        codec + "\n" + (HERE / "competing_worker.py").read_text() + f"\nrun_competing({role!r})\n"
    )


@contextmanager
def speaker(cid, role):
    proc = subprocess.Popen(
        ["docker", "exec", "-i", cid, *NS, "python3", "-I", "-c", worker(role)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        reader = invoke.EventReader(proc)

        def expect(event, cmd=None):
            if cmd:
                invoke.control(proc, cmd)
            if reader.line(40) != "EVENT " + event:
                raise CampaignError("Out of order BGP speaker event")

        yield expect
        expect("completed", "FINISH")
        if proc.wait(timeout=8):
            raise CampaignError("BGP speaker did not finish")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            stream.close()


def expected_paths(active):
    return [
        {
            "peer": HOPS[name],
            "local_preference": PREFERENCES[name],
            "as_path": PATHS[name],
            "best": name == "primary" or "primary" not in active,
        }
        for name in HOPS
        if name in active
    ]


def project_bgp(output):
    """Only count valid external paths from this lab's two configured speakers."""
    vrf = json.loads(output)["vrfs"]["default"]
    entries = vrf["bgpRouteEntries"]
    if (
        vrf["vrf"] != "default"
        or str(vrf["asn"]) != "64512"
        or vrf["routerId"] != "192.0.2.101"
        or not isinstance(entries, dict)
        or entries.keys() - {NETWORK}
    ):
        raise CampaignError("Unexpected BGP table or unfiltered prefix")
    if not entries:
        return []
    entry = entries[NETWORK]
    paths = entry["bgpRoutePaths"]
    if (
        entry["address"] != "203.0.113.0"
        or entry["maskLength"] != 25
        or entry["totalPaths"] != len(paths)
        or not 1 <= len(paths) <= 2
    ):
        raise CampaignError("Missing BGP paths or wrong destination")
    rows = []
    for path in paths:
        hop = path["nextHop"]
        flags = path["routeType"]
        peer = path["peerEntry"]
        attrs = path["asPathEntry"]
        if (
            hop not in HOPS.values()
            or not hop == peer["peerAddr"] == peer["peerRouterId"]
            or flags["valid"] is not True
            or flags["stale"] is not False
            or flags["suppressed"] is not False
            or type(flags["active"]) is not bool
            or flags["origin"] != "Igp"
            or path["med"] != 0
            or path["weight"] != 0
            or attrs["asPathType"] != "External"
            or not re.fullmatch(r"(?:[0-9]+ )+i", attrs["asPath"])
        ):
            raise CampaignError("Unexpected path attributes or external peer")
        rows.append(
            {
                "peer": hop,
                "local_preference": path["localPreference"],
                "as_path": [int(n) for n in attrs["asPath"].split()[:-1]],
                "best": flags["active"],
            }
        )
    return sorted(rows, key=lambda row: row["peer"])


def table(cid, cmd):
    return subprocess.run(
        ["docker", "exec", cid, "Cli", "-p", "15", "-c", cmd],
        capture_output=True,
        check=True,
        text=True,
        timeout=15,
    ).stdout


def route(output):
    routes = json.loads(output)["vrfs"]["default"]["routes"]
    if DENIED in routes or "198.51.100.0/30" not in routes:
        raise CampaignError("Missing LAN route or unexpected denied route")
    if NETWORK not in routes:
        return None
    entry = routes[NETWORK]
    if entry["routeType"] != "eBGP" or entry["routeAction"] != "forward":
        raise CampaignError("Missing BGP route type")
    (via,) = entry["vias"]
    return {"peer": via["nexthopAddr"], "interface": via["interface"]}


def forwarding(best):
    if best == "none":
        return None
    return {"peer": HOPS[best], "interface": "Ethernet1" if best == "primary" else "Ethernet2"}


def observe(cid, active, best):
    until = time.monotonic() + 35
    while True:
        bgp = table(cid, "show ip bgp | json")
        routes = table(cid, "show ip route | json")
        try:
            rows = project_bgp(bgp)
            via = route(routes)
            if rows == expected_paths(active) and via == forwarding(best):
                return rows, via
            raise CampaignError("Path selection has not converged")
        except (CampaignError, KeyError, ValueError):
            if time.monotonic() >= until:
                body = json.loads(bgp)["vrfs"]["default"]["bgpRouteEntries"]
                print("BGP paths", str(body.get(NETWORK))[:2400], file=sys.stderr)
                print("Has denied prefix", DENIED in body, file=sys.stderr)
                raise
            time.sleep(1)


def traffic(cid, phase, best):
    probe = (HERE / "competing_traffic.py").read_text()
    reply = subprocess.run(
        ["docker", "exec", cid, *NS, "python3", "-I", "-c", probe, phase, best],
        capture_output=True,
        text=True,
        timeout=12,
    )
    if reply.returncode:
        print(
            reply.stderr.splitlines()[-1][:140] if reply.stderr else "No probe output",
            file=sys.stderr,
        )
        raise CampaignError("Traffic check failed")
    return json.loads(reply.stdout)


def expected():
    stages = []
    active = set()
    for phase, add, remove in PHASES:
        active.update(add)
        active.difference_update(remove)
        best = "primary" if "primary" in active else "backup" if active else "none"
        stages.append(
            {
                "phase": phase,
                "paths": expected_paths(active),
                "route": forwarding(best),
                "received": {k: 3 if k == best else 0 for k in (*HOPS, "denied")},
            }
        )
    return stages


def encode(data):
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def run(cid, directory):
    verify_owned_container(cid)
    doc, rendered = candidate()
    readback = configure(cid, rendered)
    (directory / "observed.cfg").write_text(readback)
    (directory / "openconfig.json").write_text(encode(doc))
    print("Both policies and attachments matched", flush=True)
    prepare(cid)
    observations = []
    active = set()
    with ExitStack() as stack:
        peers = {role: stack.enter_context(speaker(cid, role)) for role in HOPS}
        for expect in peers.values():
            expect("peer_listener_ready")
            expect("ready")
        for phase, add, remove in PHASES:
            for role in add:
                peers[role]("announced", "ANNOUNCE")
                active.add(role)
            for role in remove:
                peers[role]("withdrawn", "WITHDRAW")
                active.remove(role)
            best = "primary" if "primary" in active else "backup" if active else "none"
            rows, via = observe(cid, active, best)
            print(phase, best, "route confirmed", flush=True)
            received = traffic(cid, phase, best)
            if observe(cid, active, best) != (rows, via):
                raise CampaignError("Unstable BGP policy")
            for expect in peers.values():
                expect("checked", "CHECK")
            observations.append({"phase": phase, "paths": rows, "route": via, "received": received})
    if encode(observations) != encode(expected()):
        raise CampaignError("Unexpected packet counts or selected routes")
    (directory / "exchange.json").write_text(encode(observations))


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
