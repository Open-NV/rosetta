"""Compare changes to a secondary EIGRP link without resetting the routing process."""

import json
import runpy
import sys
import time
from pathlib import Path

ROUTER = "router eigrp 100"
LINK = "interface Ethernet4"
NETWORK = "network 203.0.113.4/30"
ADD = (ROUTER, NETWORK)
REMOVE = (ROUTER, "no " + NETWORK)
SHUT = (LINK, "shutdown")
UP = (LINK, "no shutdown")
# Both links are active before the first change. Reverse keeps only Ethernet4.
PLANS = {
    "limit": ((ROUTER, "maximum-paths 1"), REMOVE, (ROUTER, "no maximum-paths")),
    "reverse": (
        (ROUTER, "maximum-paths 1"),
        (ROUTER, "no network 203.0.113.0/30"),
        (ROUTER, "no maximum-paths"),
    ),
    "late": (REMOVE, (ROUTER, "maximum-paths 1"), (ROUTER, "no maximum-paths")),
    "variance": (
        (ROUTER, "maximum-paths 2", "variance 2"),
        REMOVE,
        (ROUTER, "no variance", "no maximum-paths"),
    ),
    "delay": ((LINK, "delay 12000"), REMOVE, (LINK, "no delay")),
    "before": (SHUT, REMOVE, UP),
    "after": (REMOVE, SHUT, UP),
}
PHASES = ("baseline", "both", "first", "second", "restored", "settled")


def final_wait(variant):
    return 120 if variant in {"limit", "reverse", "late"} else 18


def require(condition):
    if not condition:
        raise ValueError("Unexpected isolated EIGRP state")


def selected_config(text, n):
    headers = (ROUTER, LINK)
    children = {
        ROUTER: {
            f"eigrp router-id 192.0.2.{n}",
            f"network 192.0.2.{n}/32",
            "network 203.0.113.0/30",
            NETWORK,
            "maximum-paths 1",
            "maximum-paths 2",
            "variance 2",
        },
        LINK: {"shutdown", "delay 12000"},
    }
    result = {}
    parent = None
    for line in text.splitlines():
        if not line.startswith(" "):
            if line.startswith("router eigrp"):
                require(line == ROUTER)
            parent = line if line in headers else None
            if parent:
                require(parent not in result)
                result[parent] = []
        elif parent and line.strip() not in ("", "!"):
            token = line.strip()
            require(token in children[parent] and token not in result[parent])
            result[parent].append(token)
    require(ROUTER in result)
    return "".join(
        f"{header}\n" + "".join(f" {c}\n" for c in words) + "!\n"
        for header, words in result.items()
        if words
    )


def state(lab, pair, side, n):
    prefix = f"192.0.2.{3 - n}/32"
    devices = json.loads(lab.ip(side, "-j", "link", "show"))
    flags = {row["ifname"]: row["flags"] for row in devices if row["ifname"] in pair["PORTS"]}
    require(set(flags) == set(pair["PORTS"]))
    ports = [port for port in pair["PORTS"] if {"UP", "LOWER_UP"} <= set(flags[port])]
    peers = lab.vty(side, "-c", "show ip eigrp neighbor")
    pair["neighbors"](peers, 3 - n)
    rib = lab.show(side, "show ip route " + prefix + " json")
    kernel = json.loads(lab.ip(side, "-4", "-j", "route", "show", "exact", prefix))
    require(set(rib) <= {prefix} and all(row["dst"] == prefix[:-3] for row in kernel))
    config = selected_config(lab.vty(side, "-c", "show running-config"), n)
    return {"config": config, "up": ports, "neighbors": peers, "rib": rib, "kernel": kernel}


def checkpoint(lab, base, pair, paths, report, name, delay, commands):
    report["phase"] = name
    if commands:
        for side in base["SIDES"]:
            args = ["-c", "configure terminal", *(item for cmd in commands for item in ("-c", cmd))]
            if name == "restored" and commands[0] == LINK:
                # A diagnostic can accompany exit zero. Still sample both ends and
                # record whether the link and settings actually returned to baseline.
                result = base["command"](
                    [
                        *lab.ns[side],
                        "vtysh",
                        "--config_dir",
                        "/tmp/" + side,
                        "--vty_socket",
                        str(base["ROOT"] / side),
                        *args,
                    ],
                    check=False,
                )
                report.setdefault("restore", {})[side] = {
                    "exit": result.returncode,
                    "diagnostic": bool(result.stdout.strip() or result.stderr.strip()),
                }
            else:
                lab.vty(side, *args)
    start = time.monotonic()
    time.sleep(delay)
    stage = report["observations"][name] = {}
    for side, n in base["NUMBERS"].items():
        row = stage[side] = state(lab, pair, side, n)
        row["elapsed_ms"] = int((time.monotonic() - start) * 1000)
        try:
            row["received"] = paths["probe"](lab, side, n, name)
        except OSError as exc:
            # Preserve unreachable results without publishing arbitrary guest diagnostics.
            row["probe_errno"] = exc.errno
        require(all(child.poll() is None for child in lab.children))


def measure(lab, base, pair, paths, monitor, report):
    base["preflight"]("eigrpd")
    report["phase"] = "setup"
    lab.namespace()
    lab.interfaces()
    pair["second_link"](lab)
    for side, n in base["NUMBERS"].items():
        paths["add_sources"](lab, side, n)
    lab.daemons()
    lab.load()
    checkpoint(lab, base, pair, paths, report, "baseline", 18, ())
    checkpoint(lab, base, pair, paths, report, "both", 18, ADD)
    with monitor(lab, report):
        time.sleep(2)
        for phase, commands in zip(PHASES[2:5], PLANS[report["variant"]], strict=True):
            checkpoint(lab, base, pair, paths, report, phase, 8, commands)
        checkpoint(lab, base, pair, paths, report, "settled", final_wait(report["variant"]), ())
    require(all(child.poll() is None for child in lab.children))
    report["phase"] = "complete"


def main():
    require(len(sys.argv) == 8 and sys.argv[7] in PLANS)
    path = Path("/tmp/paths.py")
    with path.open("x", encoding="ascii") as stream:
        stream.write(sys.argv[2])
    paths = runpy.run_path(str(path))
    monitor = paths["load"]("continuity.py", sys.argv[1])["monitor"]
    pair = paths["load"]("eigrp.py", sys.argv[3])
    base = paths["load"]("interior.py", sys.argv[4])
    base["DAEMON"]["eigrp"] = "eigrpd"
    base["FAMILIES"]["eigrp"] = (4,)

    class Pair(base["Lab"]):
        def child(self, args):
            if args == ["unshare", "--net", "sleep", "150"]:
                args = [*args[:-1], "260"]
            return super().child(args)

    lab = Pair("eigrp", sys.argv[5:7])
    report = {"phase": "preflight", "variant": sys.argv[7], "observations": {}}
    try:
        measure(lab, base, pair, paths, monitor, report)
    except Exception as exc:
        tb = exc.__traceback__
        report["error"] = type(exc).__name__
        report["frames"] = []
        while tb:
            report["frames"].append([tb.tb_frame.f_code.co_name, tb.tb_lineno])
            tb = tb.tb_next
    finally:
        lab.close()
    print(json.dumps(report))


if __name__ == "__main__":
    main()
