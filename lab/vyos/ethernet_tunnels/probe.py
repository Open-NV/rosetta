"""Verify two Ethernet overlays and a wrong-VNI control in one disposable VyOS guest."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import zipfile
from pathlib import Path

if __package__:
    from lab.vyos.vxlan import probe as base_probe

    CANDIDATE = Path(__file__).with_name("candidate.set").read_text("ascii")
else:
    import base_probe

    with zipfile.ZipFile(Path(__file__).parent) as archive:
        CANDIDATE = archive.read("candidate.set").decode("ascii")

NS = "rosetta-overlay-peer"
LOCAL = "192.0.2.1"
REMOTE = "192.0.2.2"
EXPECTED = tuple(tuple(line.split()) for line in CANDIDATE.splitlines())
TESTS = (("geneve", 3), ("gretap", 3), ("wrong-vni", 0), ("gretap-control", 3), ("restored", 3))
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "readback",
    "namespace",
    "peer",
    "local-geneve",
    "local-gretap",
    "peer-geneve",
    "peer-gretap",
    "route",
    "ping",
    "delivery",
    "cleanup",
    "internal",
}


class Failed(Exception):
    pass


def run(args, stage, stdin=None, timeout=12):
    try:
        return base_probe.run(args, "internal", stdin=stdin, timeout=timeout)
    except base_probe.Failed:
        raise Failed(stage) from None


def preflight():
    if (
        os.geteuid() != 0
        or Path(__file__).parent != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            x.split()[1:3] == ["/run", "tmpfs"]
            for x in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    links = json.loads(run(["ip", "-j", "-d", "link", "show"], "isolation"))
    found = {
        r["ifname"]: r.get("address")
        for r in links
        if r["ifname"].startswith("eth") or r.get("link_type") == "ether"
    }
    if found != {"eth0": base_probe.LOCAL_MAC, "eth1": base_probe.PEER_MAC}:
        raise Failed("isolation")
    if any(r["ifname"] in {"tun42", "gnv120", "gretap-peer", "geneve-peer"} for r in links):
        raise Failed("isolation")
    if any(x.split()[:1] == [NS] for x in run(["ip", "netns", "list"], "isolation").splitlines()):
        raise Failed("isolation")
    for family in ("-4", "-6"):
        routes = json.loads(run(["ip", family, "-j", "route", "show", "default"], "isolation"))
        if any(
            r.get("type") not in {"unreachable", "blackhole", "prohibit"}
            or {"dev", "gateway", "nexthops"} & r.keys()
            for r in routes
        ):
            raise Failed("isolation")


def readback(lines, initial=False):
    found = {}
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words[:3] not in {
            ("set", "interfaces", kind) for kind in ("ethernet", "geneve", "tunnel")
        }:
            continue
        if words[:3] == ("set", "interfaces", "ethernet") and len(words) >= 4:
            hw = {"eth0": base_probe.LOCAL_MAC, "eth1": base_probe.PEER_MAC}.get(words[3])
            if hw and words[4:] in ((), ("hw-id", hw)):
                continue
        if initial or words not in EXPECTED or words in found or len(words) != len(line.split()):
            raise Failed("readback")
        mask = 0
        for i, (word, raw) in enumerate(zip(words, line.split(), strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << i
            elif raw != word:
                raise Failed("readback")
        found[words] = mask
    if initial:
        return ""
    if len(found) != len(EXPECTED):
        raise Failed("readback")
    return ",".join(str(found[row]) for row in EXPECTED)


def configure():
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    template = "unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\n"
    show = (template + "run show configuration commands\n").encode("ascii")
    initial = run(launch, "readback", show, 40).splitlines()
    if not initial:
        raise Failed("preflight")
    readback(initial, True)
    lines = [
        "configure || exit 20",
        *(row + " || exit 21" for row in CANDIDATE.splitlines()),
        "commit || exit 22",
        "printf '\\nOVERLAY_COMMITTED\\n'",
        "exit",
    ]
    result = run(launch, "configure", (template + "\n".join(lines) + "\n").encode("ascii"), 120)
    if "OVERLAY_COMMITTED" not in result.splitlines():
        raise Failed("commit")
    return readback(run(launch, "readback", show, 40).splitlines())


def verify_link(rows, kind, peer, vni):
    name = kind + "-peer" if peer else "gnv120" if kind == "geneve" else "tun42"
    stage = ("peer-" if peer else "local-") + kind
    if (
        len(rows) != 1
        or rows[0].get("ifname") != name
        or rows[0].get("mtu") != 1400
        or "UP" not in rows[0].get("flags", [])
    ):
        raise Failed(stage)
    info = rows[0].get("linkinfo", {})
    data = info.get("info_data", {})
    if info.get("info_kind") != kind or data.get("remote") != (LOCAL if peer else REMOTE):
        raise Failed(stage)
    if kind == "geneve":
        if data.get("id") != vni or data.get("port", data.get("dstport")) != 6082:
            raise Failed(stage)
    elif data.get("local") != (REMOTE if peer else LOCAL):
        raise Failed(stage)


def check_link(kind, peer=False, vni=10120):
    name = kind + "-peer" if peer else "gnv120" if kind == "geneve" else "tun42"
    cmd = ["ip"] + (["-n", NS] if peer else []) + ["-d", "-j", "link", "show", "dev", name]
    verify_link(json.loads(run(cmd, ("peer-" if peer else "local-") + kind)), kind, peer, vni)


def peer(*tokens):
    return run(["ip", "-n", NS, *tokens], "peer")


def endpoint(kind, vni=10120):
    name = kind + "-peer"
    args = (
        ["id", str(vni), "remote", LOCAL, "dstport", "6082"]
        if kind == "geneve"
        else ["remote", LOCAL, "local", REMOTE]
    )
    peer("link", "add", name, "type", kind, *args)
    peer("link", "set", "dev", name, "mtu", "1400", "up")
    peer("address", "add", "198.51.100.2/30" if kind == "geneve" else "203.0.113.2/30", "dev", name)
    check_link(kind, True, vni)


def ping(kind, reverse):
    dev = kind + "-peer" if reverse else "gnv120" if kind == "geneve" else "tun42"
    prefix = "198.51.100." if kind == "geneve" else "203.0.113."
    dst = prefix + ("1" if reverse else "2")
    command = ["ip"] + (["-n", NS] if reverse else [])
    routes = json.loads(run(command + ["-j", "route", "get", dst], "route"))
    if len(routes) != 1 or routes[0].get("dev") != dev or "gateway" in routes[0]:
        raise Failed("route")
    run(command + ["neigh", "flush", "to", dst, "dev", dev], "route")
    args = (["ip", "netns", "exec", NS] if reverse else []) + [
        "ping",
        "-4",
        "-n",
        "-c",
        "3",
        "-W",
        "2",
        "-I",
        dev,
        "-M",
        "do",
        "-s",
        "1372",
        dst,
    ]
    result = subprocess.run(args, capture_output=True, text=True, timeout=18, env=base_probe._env())
    matches = re.findall(
        r"(?m)^3 packets transmitted, ([0-3]) (?:packets )?received,", result.stdout
    )
    if len(matches) != 1 or result.returncode != (1 if matches[0] == "0" else 0):
        raise Failed("ping")
    return int(matches[0])


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = False
    error = None
    try:
        preflight()
        print("\nL2_READBACK " + configure(), flush=True)
        check_link("geneve")
        check_link("gretap")
        run(["ip", "netns", "add", NS], "namespace")
        created = True
        run(["ip", "link", "set", "eth1", "netns", NS], "namespace")
        peer("link", "set", "lo", "up")
        peer("link", "set", "eth1", "up")
        peer("address", "add", REMOTE + "/30", "dev", "eth1")
        if json.loads(peer("-j", "route", "show", "default")):
            raise Failed("isolation")
        endpoint("geneve")
        endpoint("gretap")
        for phase, want in TESTS:
            if phase in ("wrong-vni", "restored"):
                peer("link", "del", "geneve-peer")
                endpoint("geneve", 10121 if phase == "wrong-vni" else 10120)
            kind = "gretap" if phase.startswith("gretap") else "geneve"
            forward = ping(kind, False)
            reverse = ping(kind, True)
            print(f"\nL2_RESULT {phase} {forward} {reverse}", flush=True)
            if forward != want or reverse != want:
                raise Failed("delivery")
    except Failed as exc:
        error = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        error = "internal"
    finally:
        if created:
            try:
                run(["ip", "netns", "del", NS], "cleanup")
            except Failed:
                error = "cleanup"
    print("\nL2_FINAL " + ("fail " + error if error else "pass"), flush=True)
    return int(error is not None)


if __name__ == "__main__":
    raise SystemExit(main())
