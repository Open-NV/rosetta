"""Two equal cost OSPFv2 links entirely inside one private SONiC guest."""

import json
import re
import runpy
import sys
import time
from pathlib import Path

PORTS = ("Ethernet0", "Ethernet4")
STAGES = ("two", "one", "higher-cost", "raised-limit", "restored")
SIDES = ("red", "blue")


def require(ok):
    if not ok:
        raise ValueError("Unexpected private OSPF state")


def link(lab):
    lab.namespace()
    lab.interfaces()
    lab.ip("red", "link", "add", "Ethernet4", "type", "veth", "peer", "name", "pair4")
    lab.ip("red", "link", "set", "pair4", "netns", str(lab.children[0].pid))
    lab.ip("blue", "link", "set", "pair4", "name", "Ethernet4")
    for i, s in enumerate(SIDES, 1):
        lab.ip(s, "link", "set", "Ethernet4", "addrgenmode", "none")
        lab.ip(s, "addr", "add", f"203.0.113.{4 + i}/30", "dev", "Ethernet4")
        lab.ip(s, "link", "set", "Ethernet4", "up")
        require(not json.loads(lab.ip(s, "-j", "route", "show", "default")))


def view(lab, side, peer):
    dst = f"192.0.2.{peer}"
    kernel = json.loads(lab.ip(side, "-j", "route", "show", "exact", dst + "/32"))
    routes = lab.show(side, f"show ip route {dst}/32 json")
    rib = routes.get(dst + "/32", [])
    state = {"rib": [], "kernel": []}
    if not kernel or not rib:
        return state
    require(len(kernel) == len(rib) == 1)
    k, r = kernel[0], rib[0]
    require(
        k["protocol"] == "ospf"
        and r["protocol"] == "ospf"
        and r.get("selected") is True
        and r["distance"] == 110
    )
    for name, hops, interface, gw in (
        ("kernel", k.get("nexthops", [k]), "dev", "gateway"),
        ("rib", [h for h in r["nexthops"] if h.get("active")], "interfaceName", "ip"),
    ):
        for hop in hops:
            port = hop[interface]
            require(port in PORTS and hop[gw] == f"203.0.113.{peer + 4 * PORTS.index(port)}")
            state[name].append(port)
        state[name].sort()
    return state


def settings(lab, s):
    current = False
    limits = []
    for line in lab.vty(s, "-c", "show running-config").splitlines():
        if line and not line.startswith(" "):
            current = line == "router ospf"
        if current and line.strip().startswith("maximum-paths "):
            match = re.fullmatch("maximum-paths ([1-9][0-9]{0,2})", line.strip())
            require(match)
            limits.append(int(match[1]))
    require(len(limits) <= 1)
    return next(iter(limits), None)


def collect(base, lab, result):
    result["phase"] = "preflight"
    base["preflight"]("ospfd")
    result["phase"] = "links"
    link(lab)
    result["phase"] = "daemons"
    lab.daemons()
    result["phase"] = "load"
    lab.load()
    for phase in STAGES:
        result["phase"] = phase
        if phase in {"higher-cost", "restored"}:
            first = result["observations"]["one"]["red"]["kernel"]
            require(len(first) == 1 and first[0] in PORTS)
            value = 40 if phase == "higher-cost" else 10
            change = base["command"](
                [
                    *lab.ns["red"],
                    "vtysh",
                    "--config_dir",
                    "/tmp/red",
                    "--vty_socket",
                    str(base["ROOT"] / "red"),
                    "-c",
                    "configure terminal",
                    "-c",
                    "interface " + first[0],
                    "-c",
                    f"ip ospf cost {value}",
                ],
                check=False,
            )
            messages = [
                s.strip() for s in (change.stdout + "\n" + change.stderr).splitlines() if s.strip()
            ]
            note = messages == [
                "% Configuration applied with notes:",
                "No changes found to be committed!",
            ]
            result.setdefault("interface_cli", {})[phase] = {
                "exit_status": change.returncode,
                "response": "no-change-note" if note else "diagnostic" if messages else "empty",
            }
            require(change.returncode == 0 and (not messages or note))
            section = lab.vty("red", "-c", "show running-config")
            active = False
            costs = []
            for line in section.splitlines():
                if line and not line.startswith(" "):
                    active = line == "interface " + first[0]
                if active and line.strip().startswith("ip ospf cost "):
                    costs.append(line.strip())
            require(costs == [f"ip ospf cost {value}"])
            result.setdefault("cost_changes", {})[phase] = {"port": first[0], "cost": value}
        if phase in {"one", "raised-limit"}:
            lab.vty(
                "red",
                "-c",
                "configure terminal",
                "-c",
                "router ospf",
                "-c",
                "maximum-paths 1" if phase == "one" else "maximum-paths 2",
                "-c",
                "end",
            )
        result["observations"][phase] = rows = {}
        for i, s in enumerate(SIDES, 1):
            number = 1 if phase in {"one", "higher-cost", "raised-limit"} and s == "red" else 2
            rows[s] = {"limit": settings(lab, s)}
            until = time.monotonic() + (63 if phase == "two" and s == "red" else 11)
            while True:
                found = view(lab, s, 3 - i)
                changed = (
                    phase not in {"higher-cost", "raised-limit"}
                    or s != "red"
                    or (found["kernel"] != result["observations"]["one"]["red"]["kernel"])
                )
                if changed and len(found["kernel"]) == number and found["kernel"] == found["rib"]:
                    break
                if time.monotonic() >= until:
                    break
                time.sleep(1)
            rows[s].update(found)
            ping = base["command"](
                [
                    *lab.ns[s],
                    "ping",
                    "-n",
                    "-c",
                    "3",
                    "-i",
                    "0.25",
                    "-W",
                    "1",
                    "-I",
                    f"192.0.2.{i}",
                    f"192.0.2.{3 - i}",
                ],
                check=False,
            )
            match = re.search(r"(?m)^3 packets transmitted, (\d+) received,", ping.stdout)
            rows[s]["replies"] = int(match[1]) if match else None
            rows[s]["stable"] = view(lab, s, 3 - i) == found
            require(all(p.poll() is None for p in lab.children))
    result["phase"] = "complete"


def main():
    path = Path("/tmp/interior.py")
    with path.open("x", encoding="ascii") as f:
        f.write(sys.argv[1])
    base = runpy.run_path(str(path))
    base["DAEMON"]["ospf"] = "ospfd"
    base["FAMILIES"]["ospf"] = (4,)
    lab = base["Lab"]("ospf", sys.argv[2:])
    report = {"phase": "start", "observations": {}}
    try:
        collect(base, lab, report)
    except Exception as error:
        tb = error.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        report.update(
            error=type(error).__name__, function=tb.tb_frame.f_code.co_name, line=tb.tb_lineno
        )
    finally:
        lab.close()
    print(json.dumps(report))


if __name__ == "__main__":
    main()
