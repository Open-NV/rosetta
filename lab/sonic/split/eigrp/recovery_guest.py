"""Measure both directions across EIGRP withdrawal and process reconfiguration."""

import json
import runpy
import sys
import time
from pathlib import Path

EXTRA = "network 203.0.113.4/30"
PASSIVE = "passive-interface Ethernet4"
REMOVE = "no router eigrp 100"
RELOAD = "reload-original-file"
VARIANTS = ("passive", "both-active")


def stages(variant):
    """Start each variant from an independent pair of routers."""
    require(variant in VARIANTS)
    changes = (EXTRA, PASSIVE) if variant == "passive" else (EXTRA,)
    return {
        "baseline": ((), 18),
        variant: (changes, 18),
        "removed": (tuple("no " + cmd for cmd in changes), 18),
        "disabled": ((REMOVE,), 5),
        "reloaded": ((RELOAD,), 18),
    }


def require(ok):
    if not ok:
        raise ValueError("Unexpected EIGRP trial state")


def configure(lab, side, steps):
    if not steps:
        return
    if steps == (RELOAD,):
        lab.vty(side, "-f", "/tmp/" + side + ".conf")
    else:
        commands = ["configure terminal"]
        if steps != (REMOVE,):
            commands.append("router eigrp 100")
        lab.vty(side, *(item for cmd in (*commands, *steps) for item in ("-c", cmd)))


def snapshot(lab, pair, side, number, disabled):
    prefix = f"192.0.2.{3 - number}/32"
    table = lab.show(side, "show ip route " + prefix + " json")
    kernel = json.loads(lab.ip(side, "-4", "-j", "route", "show", "exact", prefix))
    config = lab.vty(side, "-c", "show running-config")
    if disabled:
        require(not any(line.startswith("router eigrp") for line in config.splitlines()))
        require(not table and not kernel)
        return {"process_present": False, "rib": table, "kernel": kernel}
    result = pair["read"](lab, side, number)
    require(pair["active_paths"](table, kernel, 3 - number) == result["installed_paths"])
    neighbors = lab.vty(side, "-c", "show ip eigrp neighbor")
    require(pair["neighbors"](neighbors, 3 - number) == result["neighbors"])
    return dict(result, process_present=True, rib=table, kernel=kernel, table=neighbors)


def restart_exited(lab, base, stage):
    """Record exits after removing the process. Restart only this guest's EIGRP children."""
    for side in base["SIDES"]:
        executable = "/usr/lib/frr/eigrpd"
        command = [
            *lab.ns[side],
            executable,
            "-N",
            side,
            "-P",
            "0",
            "-i",
            str(base["ROOT"] / side / "eigrpd.pid"),
        ]
        (child,) = [p for p in lab.children if p.args == command]
        code = child.poll()
        stage[side]["daemon_exit"] = code
        if code is not None:
            lab.children.remove(child)
            replacement = lab.child(command)
            time.sleep(1.5)
            require(replacement.poll() is None)
        require(sorted(lab.vty(side, "-c", "show daemons").split()) == ["eigrpd", "mgmtd", "zebra"])


def measure(lab, base, pair, paths, report):
    base["preflight"]("eigrpd")
    report["phase"] = "setup"
    lab.namespace()
    lab.interfaces()
    pair["second_link"](lab)
    for side, n in base["NUMBERS"].items():
        paths["add_sources"](lab, side, n)
    lab.daemons()
    lab.load()
    for name, (steps, delay) in stages(report["variant"]).items():
        report["phase"] = name
        for side in base["SIDES"]:
            configure(lab, side, steps)
        start = time.monotonic()
        time.sleep(delay)
        stage = report["observations"][name] = {}
        for side, n in base["NUMBERS"].items():
            row = stage[side] = snapshot(lab, pair, side, n, steps == (REMOVE,))
            row["elapsed_ms"] = int(1000 * (time.monotonic() - start))
            if row["process_present"]:
                row["received_at_peer"] = paths["probe"](lab, side, n, name)
                state = pair["read"](lab, side, n)
                row["stable"] = all(row[key] == val for key, val in state.items())
        if steps == (REMOVE,):
            report["phase"] = "restart-" + name
            restart_exited(lab, base, stage)
        require(all(child.poll() is None for child in lab.children))
    report["phase"] = "complete"


def main():
    path = Path("/tmp/paths.py")
    with path.open("x", encoding="ascii") as stream:
        stream.write(sys.argv[1])
    paths = runpy.run_path(str(path))
    pair = paths["load"]("eigrp.py", sys.argv[2])
    base = paths["load"]("interior.py", sys.argv[3])
    base["DAEMON"]["eigrp"] = "eigrpd"
    base["FAMILIES"]["eigrp"] = (4,)

    class TestPair(base["Lab"]):
        def child(self, args):
            if args == ["unshare", "--net", "sleep", "150"]:
                args = [*args[:-1], "300"]
            return super().child(args)

    lab = TestPair("eigrp", sys.argv[4:6])
    report = {"phase": "preflight", "observations": {}, "variant": sys.argv[6]}
    try:
        measure(lab, base, pair, paths, report)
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
