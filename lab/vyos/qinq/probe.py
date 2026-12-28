"""One isolated VyOS guest routing a double-tagged customer LAN to an untagged WAN."""

from __future__ import annotations

import json
import os
import select
import shlex
import subprocess
import sys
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

LAN, WAN = base_probe.LAN, base_probe.WAN
Failed, run = base_probe.Failed, base_probe.run
STACKS = (("before", 301, 110), ("customer", 301, 111), ("service", 302, 110), ("after", 301, 110))
FLOWS = tuple(
    (f"v{family}_{case}", s, c, 3 if case in {"before", "after"} else 0)
    for case, s, c in STACKS
    for family in (4, 6)
)
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "cleanup",
    "internal",
    "stack",
    "family",
    "send",
    "reply",
    "delivery",
    "listener",
    "counter",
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


def encode_readback(lines):
    # Reject an unplanned tag, address or role in the handoff. Ignore unrelated factory defaults.
    expected = {tuple(l.split()) for l in CANDIDATE.splitlines()}
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            if line.startswith("set interfaces ethernet "):
                raise Failed("readback") from None
            continue
        if (
            len(words) >= 5
            and words[:3] == ("set", "interfaces", "ethernet")
            and words[3] in {"eth0", "eth1"}
            and words[4] in {"vif-s", "vif", "address", "disable", "vrf"}
            and words not in expected
        ):
            raise Failed("readback")
    saved = base_probe.CANDIDATE
    try:
        base_probe.CANDIDATE = CANDIDATE
        return base_probe.encode_readback(lines)
    finally:
        base_probe.CANDIDATE = saved


def configure():
    # The candidate is preflighted on the host and delivered as a digest-bound ZIP member.
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    shell = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    body = (
        shell + ["configure || exit 1"] + [line + " || exit 2" for line in CANDIDATE.splitlines()]
    )
    body += ["commit || exit 3", r"printf '\nROSETTA_COMMITTED\n'", "exit"]
    if "ROSETTA_COMMITTED" not in run(
        launch, "configure", ("\n".join(body) + "\n").encode("ascii"), 120
    ):
        raise Failed("commit")
    config = shell + ["run show configuration commands"]
    return encode_readback(
        run(launch, "show", ("\n".join(config) + "\n").encode("ascii"), 45).splitlines()
    )


def lan(*args):
    return run(["ip", "-n", LAN, *args], "stack")


def make_stack(s, c):
    lower = "eth2"
    for tag, name, proto in ((s, "outer", "802.1ad"), (c, "inner", "802.1Q")):
        lan(
            "link",
            "add",
            "link",
            lower,
            "name",
            name,
            "type",
            "vlan",
            "protocol",
            proto,
            "id",
            str(tag),
        )
        lan("link", "set", name, "up")
        details = json.loads(lan("-d", "-j", "link", "show", "dev", name))[0]
        meta = details["linkinfo"]["info_data"]
        if (
            meta["id"] != tag
            or meta["protocol"].lower() != proto.lower()
            or details["link"] != lower
        ):
            raise Failed("stack")
        lower = name
    # Static ARP and ND force the UDP datagrams onto the link even on intentionally wrong tags.
    for family, prefix, next_hop in (
        ("-4", "192.0.2.2/24", "192.0.2.1"),
        ("-6", "2001:db8:1::2/64", "2001:db8:1::1"),
    ):
        lan(
            family, "address", "add", prefix, "dev", "inner", *(["nodad"] if family == "-6" else [])
        )
        lan(
            family,
            "neigh",
            "replace",
            next_hop,
            "lladdr",
            "52:54:00:12:34:56",
            "nud",
            "permanent",
            "dev",
            "inner",
        )
        lan(family, "route", "replace", "default", "via", next_hop, "dev", "inner")
    time.sleep(1)


def packets():
    info = json.loads(lan("-j", "-s", "link", "show", "dev", "inner"))[0]
    return info.get("stats64", info.get("stats", {}))["tx"]["packets"]


def exchange(index, label, allowed):
    local, remote = (
        ("192.0.2.2", "198.51.100.2") if label[1] == "4" else ("2001:db8:1::2", "2001:db8:2::2")
    )

    def argv(ns, program):
        return [
            "ip",
            "netns",
            "exec",
            ns,
            sys.executable,
            "-I",
            "-c",
            program,
            local,
            remote,
            str(33900 + index),
            str(34100 + index * 4),
            "8" if allowed else "0",
        ]

    listener = subprocess.Popen(
        argv(WAN, base_probe.SERVER),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        if (
            not select.select([listener.stdout], [], [], 12)[0]
            or listener.stdout.readline() != b"ready\n"
        ):
            raise Failed("listener")
        before = packets()
        run(argv(LAN, base_probe.CLIENT), "reply" if allowed else "send", timeout=20)
        if not allowed:
            listener.stdin.write(b"done\n")
            listener.stdin.flush()
        if listener.wait(timeout=12) != 0:
            raise Failed("delivery")
        if packets() - before < 3:
            raise Failed("counter")
    finally:
        if listener.poll() is None:
            listener.kill()
        listener.wait(timeout=3)
        listener.stdin.close()
        listener.stdout.close()


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    fail = None
    try:
        preflight()
        print("\nROSETTA_Q_READBACK " + configure(), flush=True)
        run(["ip", "netns", "add", LAN], "topology")
        created.append(LAN)
        run(["ip", "link", "set", "eth2", "netns", LAN], "topology")
        lan("link", "set", "lo", "up")
        lan("link", "set", "eth2", "up")
        base_probe.endpoint(
            WAN, "eth3", ["198.51.100.2", "2001:db8:2::2"], "198.51.100.1", "2001:db8:2::1", created
        )
        time.sleep(4)
        for i, (label, outer, inner, delivered) in enumerate(FLOWS):
            if i % 2 == 0:
                if i:
                    lan("link", "del", "outer")
                make_stack(outer, inner)
            exchange(i, label, delivered > 0)
            print("\nROSETTA_Q_FLOW", label, outer, inner, 3, delivered, flush=True)
    except Failed as exc:
        fail = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        fail = "internal"
    finally:
        for ns in reversed(created):
            try:
                run(["ip", "netns", "del", ns], "cleanup")
            except Failed:
                fail = "cleanup"
    print("\nROSETTA_Q_RESULT " + ("fail " + fail if fail else "pass"), flush=True)
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
