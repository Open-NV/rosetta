"""Exercise a VyOS VRRP gateway in a disposable signed guest with no uplink."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
import zipfile
from pathlib import Path

if __package__:
    from lab.vyos.forwarding import probe as base_probe

    CANDIDATE = Path(__file__).with_name("candidate.set").read_text("ascii")
else:
    import base_probe

    with zipfile.ZipFile(Path(__file__).parent) as files:
        CANDIDATE = files.read("candidate.set").decode("ascii")

Failed = base_probe.Failed
run = base_probe.run
PHASES = ("active", "disabled", "restored")
DISABLE = "set high-availability vrrp group GATE disable"
PHYSICAL = "192.0.2.101"
VIRTUAL = "192.0.2.100"
DESTINATION = "198.51.100.2"
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "ownership",
    "probe",
    "delivery",
    "cleanup",
    "internal",
}


def preflight():
    if (
        os.geteuid() != 0
        or Path(__file__).parent != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    base_probe.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def lines_for(phase):
    if phase not in PHASES:
        raise Failed("readback")
    return CANDIDATE.splitlines() + ([DISABLE] if phase == "disabled" else [])


def encode_readback(lines, phase):
    allowed = {tuple(line.split()): i for i, line in enumerate(lines_for(phase))}
    masks = {}
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words not in allowed:
            if (
                words[:3] == ("set", "high-availability", "vrrp")
                or words[:3] == ("set", "interfaces", "ethernet")
                and words[4:5] == ("address",)
            ):
                raise Failed("readback")
            continue
        index = allowed[words]
        if index in masks or len(words) != len(line.split()):
            raise Failed("readback")
        mask = 0
        for n, (raw, value) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + value + "'":
                mask |= 1 << n
            elif raw != value:
                raise Failed("readback")
        masks[index] = mask
    if len(masks) != len(allowed):
        raise Failed("readback")
    return ",".join(str(masks[i]) for i in range(len(allowed)))


def commit(phase):
    commands = {
        "active": CANDIDATE.splitlines(),
        "disabled": [DISABLE],
        "restored": [DISABLE.replace("set ", "delete ", 1)],
    }[phase]
    template = "source /opt/vyatta/etc/functions/script-template"
    script = [
        "unset HISTFILE",
        "set +o history",
        template,
        "configure || exit 20",
        *(line + " || exit 21" for line in commands),
        "commit || exit 22",
        "printf '\\nVRRP_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    response = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "VRRP_COMMITTED" not in response.splitlines():
        raise Failed("commit")
    show = ("unset HISTFILE\n" + template + "\nrun show configuration commands\n").encode("ascii")
    return encode_readback(run(launch, "show", show, 40).splitlines(), phase)


def endpoint(ns, dev, address, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")
    for args in (
        ["link", "set", "lo", "up"],
        ["link", "set", dev, "up"],
        ["addr", "add", address, "dev", dev],
    ):
        run(["ip", "-n", ns, *args], "topology")
    if run(["ip", "-n", ns, "route", "show", "default"], "isolation").strip():
        raise Failed("isolation")


def owner(phase):
    expected = phase != "disabled"
    consecutive = 0
    for _ in range(40):
        links = json.loads(run(["ip", "-4", "-j", "address", "show", "dev", "eth0"], "ownership"))
        if len(links) != 1 or links[0]["ifname"] != "eth0":
            raise Failed("ownership")
        ips = [x["local"] for x in links[0]["addr_info"]]
        if ips.count(PHYSICAL) != 1 or ips.count(VIRTUAL) > 1:
            raise Failed("ownership")
        consecutive = consecutive + 1 if (VIRTUAL in ips) == expected else 0
        if consecutive >= 3:
            return int(expected)
        time.sleep(1)
    raise Failed("ownership")


def ping(via):
    ns = base_probe.LAN
    run(
        ["ip", "-n", ns, "route", "replace", DESTINATION + "/32", "via", via, "dev", "eth2"],
        "topology",
    )
    route = json.loads(run(["ip", "-n", ns, "-j", "route", "get", DESTINATION], "topology"))
    if len(route) != 1 or route[0].get("gateway") != via or route[0].get("dev") != "eth2":
        raise Failed("topology")
    run(["ip", "-n", ns, "neigh", "flush", "to", via, "dev", "eth2"], "topology")
    result = subprocess.run(
        ["ip", "netns", "exec", ns, "ping", "-4", "-n", "-c", "3", "-W", "2", DESTINATION],
        capture_output=True,
        timeout=16,
        text=True,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
    )
    matches = re.findall(
        r"(?m)^3 packets transmitted, ([0-3]) (?:packets )?received, (?:\+\d+ errors, )?\d+% packet loss",
        result.stdout,
    )
    if len(matches) != 1 or result.returncode != (1 if matches[0] == "0" else 0):
        raise Failed("probe")
    return int(matches[0])


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    error = None
    try:
        preflight()
        for phase in PHASES:
            masks = commit(phase)
            print("\nVRRP_READBACK", phase, masks, flush=True)
            if phase == "active":
                endpoint(base_probe.LAN, "eth2", "192.0.2.102/29", created)
                endpoint(base_probe.WAN, "eth3", DESTINATION + "/30", created)
                run(
                    [
                        "ip",
                        "-n",
                        base_probe.WAN,
                        "route",
                        "add",
                        "192.0.2.96/29",
                        "via",
                        "198.51.100.1",
                        "dev",
                        "eth3",
                    ],
                    "topology",
                )
            owns = owner(phase)
            replies = [ping(via) for via in (PHYSICAL, VIRTUAL, PHYSICAL)]
            print("\nVRRP_RESULT", phase, owns, *replies, flush=True)
            if replies != [3, 3 if owns else 0, 3]:
                raise Failed("delivery")
    except Failed as exc:
        error = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        error = "internal"
    finally:
        for ns in reversed(created):
            try:
                run(["ip", "netns", "del", ns], "cleanup")
            except Failed:
                error = "cleanup"
    print("\nVRRP_FINAL " + ("fail " + error if error else "pass"), flush=True)
    return int(bool(error))


if __name__ == "__main__":
    raise SystemExit(main())
