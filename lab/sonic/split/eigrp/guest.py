"""Isolated FRR EIGRP neighbors over two independent Ethernet links."""

import json
import re
import runpy
import sys
import time
from pathlib import Path

PORTS = ("Ethernet0", "Ethernet4")
STEPS = {
    "restricted": (),
    "default": (
        "passive-interface default",
        "no passive-interface Ethernet0",
        "network 203.0.113.4/30",
    ),
    "explicit": ("no passive-interface default", "passive-interface Ethernet4"),
    "restored": ("no network 203.0.113.4/30", "no passive-interface Ethernet4"),
}


def require(check):
    if not check:
        raise ValueError("Unexpected EIGRP lab result")


def record_config(text, number):
    lines = text.splitlines()
    require([line for line in lines if line.startswith("router eigrp")] == ["router eigrp 100"])
    start = lines.index("router eigrp 100")
    body = lines[start + 1 : lines.index("exit", start)]
    expected = {
        f" eigrp router-id 192.0.2.{number}",
        f" network 192.0.2.{number}/32",
        " network 203.0.113.0/30",
        " network 203.0.113.4/30",
        " passive-interface default",
        " no passive-interface Ethernet0",
        " passive-interface Ethernet4",
    }
    require(body and set(body) <= expected and len(body) == len(set(body)))
    return "\n".join(["router eigrp 100", *body, "!", ""])


def neighbors(text, remote):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    require(
        lines[0] == "EIGRP neighbors for AS(100)"
        and lines[1].startswith("H ")
        and lines[2].startswith("(sec)")
    )
    peers = {}
    for line in lines[3:]:
        fields = line.split()
        require(len(fields) == 9 and fields[0].isdecimal())
        address, port = fields[1:3]
        require(port in PORTS and port not in peers)
        require(address == f"203.0.113.{remote + int(port[-1])}")
        peers[port] = address
    return dict(sorted(peers.items()))


def active_paths(route, kernel, remote):
    destination = f"192.0.2.{remote}"
    prefix = destination + "/32"
    require(set(route) == {prefix})
    (row,) = route[prefix]
    (entry,) = kernel
    require(row["prefix"] == prefix and entry["dst"] == destination)
    require(row["protocol"] == entry["protocol"] == "eigrp")
    require(row["distance"] == 90 and row["table"] == 254 and row["vrfName"] == "default")
    require(all(row[key] is True for key in ("selected", "destSelected", "installed")))
    active = {}
    for hop in row["nexthops"]:
        if hop.get("fib") is not True:
            continue
        port = hop["interfaceName"]
        require(hop["active"] is True and port in PORTS and port not in active)
        require(hop["ip"] == f"203.0.113.{remote + int(port[-1])}")
        active[port] = hop["ip"]
    paths = entry.get("nexthops", [entry])
    require(active and len(active) == len(paths))
    require(active == {h["dev"]: h["gateway"] for h in paths})
    return dict(sorted(active.items()))


def second_link(lab):
    lab.ip("red", "link", "add", "Ethernet4", "type", "veth", "peer", "name", "pair4")
    lab.ip("red", "link", "set", "pair4", "netns", lab.ns["blue"][2])
    lab.ip("blue", "link", "set", "pair4", "name", "Ethernet4")
    for side, n in (("red", 1), ("blue", 2)):
        lab.ip(side, "link", "set", "Ethernet4", "addrgenmode", "none")
        lab.ip(side, "link", "set", "Ethernet4", "up")
        lab.ip(side, "addr", "add", f"203.0.113.{n + 4}/30", "dev", "Ethernet4")


def read(lab, side, number):
    remote = 3 - number
    up = {
        v["ifname"]
        for v in json.loads(lab.ip(side, "-j", "link", "show"))
        if "LOWER_UP" in v["flags"]
    }
    require(set(PORTS) <= up)
    active = active_paths(
        lab.show(side, f"show ip route 192.0.2.{remote}/32 json"),
        json.loads(lab.ip(side, "-4", "-j", "route", "show", f"192.0.2.{remote}")),
        remote,
    )
    peers = neighbors(lab.vty(side, "-c", "show ip eigrp neighbor"), remote)
    # Preserve a selected path even if its neighbor disappeared. The host
    # reports the inconsistency instead of losing this negative observation.
    return {
        "neighbors": peers,
        "installed_paths": active,
        "config": record_config(lab.vty(side, "-c", "show running-config"), number),
    }


def try_passive(base, lab, side, port):
    require(port in ("default", "Ethernet4"))
    proc = base["command"](
        [
            *lab.ns[side],
            "vtysh",
            "--config_dir",
            "/tmp/" + side,
            "--vty_socket",
            str(base["ROOT"] / side),
            "-c",
            "configure terminal",
            "-c",
            "router eigrp 100",
            "-c",
            "passive-interface " + port,
        ],
        check=False,
    )
    require(not proc.stderr.strip())
    if (
        proc.returncode == 1
        and proc.stdout.strip() == "% Configuration failed.\n\nError type: validation"
    ):
        return "validation-rejected"
    require(proc.returncode == 0 and not proc.stdout.strip())
    return "accepted"


def measure(base, lab, result):
    base["preflight"]("eigrpd")
    for step in ("namespace", "interfaces", "daemons", "load"):
        result["phase"] = step
        getattr(lab, step)()
        if step == "interfaces":
            second_link(lab)
    for stage, changes in STEPS.items():
        result["phase"] = stage
        for side in base["SIDES"]:
            if stage == "default":
                # Check the individual interactive command separately from the
                # complete file load. A negative result must not disappear.
                path = str(base["ROOT"] / side)
                outcome = try_passive(base, lab, side, "default")
                if outcome == "accepted":
                    lab.vty(
                        side,
                        "-c",
                        "configure terminal",
                        "-c",
                        "router eigrp 100",
                        "-c",
                        "no passive-interface default",
                    )
                result.setdefault("interactive_default", {})[side] = outcome
                f = Path("/tmp") / (side + "-default.conf")
                lines = lab.source[side].splitlines()
                f.write_text(
                    "\n".join(
                        [
                            *lines[:2],
                            *(" " + cmd for cmd in changes[:2]),
                            *lines[2:-1],
                            " " + changes[2],
                            "!",
                            "",
                        ]
                    )
                )
                attempt = base["command"](
                    [
                        *lab.ns[side],
                        "vtysh",
                        "--config_dir",
                        "/tmp/" + side,
                        "--vty_socket",
                        path,
                        "-f",
                        str(f),
                    ],
                    check=False,
                )
                messages = [
                    line
                    for line in (attempt.stdout + "\n" + attempt.stderr).splitlines()
                    if line
                    and not re.fullmatch(
                        r"\[\d+\|(?:zebra|mgmtd|eigrpd)\] (?:sending configuration|done)", line
                    )
                    and line != "Waiting for children to finish applying config..."
                ]
                rejection = [
                    "% Configuration failed.",
                    "Error type: validation",
                    "The following commands were dynamically grouped into the same transaction and rejected:",
                    *("- " + line for line in f.read_text().splitlines() if line != "!"),
                ]
                require(messages in ([], rejection) and attempt.returncode in (0, 1))
                require(messages or attempt.returncode == 0)
                result.setdefault("file_default", {})[side] = {
                    "exit": attempt.returncode,
                    "outcome": "validation-rejected" if messages else "accepted",
                }
            elif changes:
                apply = changes
                if (
                    stage == "explicit"
                    and result["file_default"][side]["outcome"] == "validation-rejected"
                ):
                    # Only in this disconnected guest, test both orderings.
                    before = try_passive(base, lab, side, "Ethernet4")
                    result.setdefault("passive_before_network", {})[side] = before
                    apply = ("network 203.0.113.4/30",)
                    if before == "validation-rejected":
                        apply += ("passive-interface Ethernet4",)
                opts = [item for cmd in apply for item in ("-c", cmd)]
                lab.vty(side, "-c", "configure terminal", "-c", "router eigrp 100", *opts)
        start = time.monotonic()
        time.sleep(18)
        phase = result["observations"][stage] = {
            "settled_ms": int((time.monotonic() - start) * 1000)
        }
        for side, n in base["NUMBERS"].items():
            sample = read(lab, side, n)
            phase[side] = sample
            r = base["command"](
                [
                    *lab.ns[side],
                    "ping",
                    "-4",
                    "-I",
                    f"192.0.2.{n}",
                    "-n",
                    "-c",
                    "3",
                    "-s",
                    "1400",
                    "-i",
                    "0.25",
                    "-W",
                    "1",
                    f"192.0.2.{3 - n}",
                ]
            )
            require(re.search(r"(?m)^3 packets transmitted, 3 received, 0% packet loss,", r.stdout))
            require(read(lab, side, n) == sample)
            sample.update(repeated=True, replies=3)
        require(all(p.poll() is None for p in lab.children))
    result["phase"] = "complete"


def main():
    path = Path("/tmp/interior.py")
    with path.open("x", encoding="ascii") as stream:
        stream.write(sys.argv[1])
    base = runpy.run_path(str(path))
    base["DAEMON"]["eigrp"] = "eigrpd"
    base["FAMILIES"]["eigrp"] = (4,)
    lab = base["Lab"]("eigrp", sys.argv[2:])
    result = {"phase": "preflight", "observations": {}}
    try:
        measure(base, lab, result)
    except Exception as exc:
        result["error"] = type(exc).__name__
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        result["error_line"] = tb.tb_lineno
    finally:
        lab.close()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
