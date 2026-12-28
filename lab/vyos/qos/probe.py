"""Compare four isolated QoS policies with the actual VyOS guest qdiscs."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import sys
import time
import zipfile
from pathlib import Path

if __package__:
    from lab.vyos.forwarding import probe as base_probe

    RAW = Path(__file__).with_name("candidate.set").read_bytes()
else:
    import base_probe

    with zipfile.ZipFile(Path(__file__).parent) as files:
        RAW = files.read("candidate.set")

Failed, run = base_probe.Failed, base_probe.run
DIGEST = "8ed901738c78ef98176717b0ae53440ccfdf921ca40208f1f7a2ff3d1a10a9d3"
CASES = (
    ("cake", "eth0", "cake", 0, 5),
    ("fair", "eth1", "sfq", 5, 8),
    ("priority", "eth2", "prio", 8, 12),
    ("limiter", "eth3", "ingress", 12, 15),
)
KINDS = {
    "sfq",
    "cake",
    "ingress",
    "prio",
    "clsact",
    "htb",
    "fq_codel",
    "noqueue",
    "mq",
    "other",
    "missing",
}
STEPS = {"configure", "set", "commit", "show", "readback", "inspect"}
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
SHELL = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]


def candidate():
    if hashlib.sha256(RAW).hexdigest() != DIGEST:
        raise Failed("preflight")
    lines = RAW.decode("ascii").splitlines()
    if len(lines) != 15 or any(not re.fullmatch(r"set qos [a-zA-Z0-9 -]+", line) for line in lines):
        raise Failed("preflight")
    return lines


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


def encode(lines, expected):
    observed = []
    for line in lines:
        if not line.startswith("set qos "):
            continue
        try:
            row = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if row not in {tuple(cmd.split()) for cmd in expected}:
            raise Failed("readback")
        observed.append(line)
    original = base_probe.CANDIDATE
    try:
        base_probe.CANDIDATE = "\n".join(expected)
        return base_probe.encode_readback(observed)
    finally:
        base_probe.CANDIDATE = original


def configure(group):
    # Failures are carried as constant sentinels. No console lines are exported.
    script = SHELL + ["configure || exit 1"]
    script += [line + " || { echo ROSETTA_SET_ERROR; discard; exit 0; }" for line in group]
    script += [
        "commit || { echo ROSETTA_COMMIT_ERROR; discard; exit 0; }",
        "echo ROSETTA_APPLIED",
        "exit",
    ]
    output = run(LAUNCH, "configure", ("\n".join(script) + "\n").encode("ascii"), 85).splitlines()
    if "ROSETTA_SET_ERROR" in output:
        raise Failed("set")
    if "ROSETTA_COMMIT_ERROR" in output:
        raise Failed("commit")
    if output.count("ROSETTA_APPLIED") != 1:
        raise Failed("configure")


def readback(expected):
    script = SHELL + ["run show configuration commands"]
    return encode(
        run(LAUNCH, "show", ("\n".join(script) + "\n").encode("ascii"), 45).splitlines(), expected
    )


def qdisc(lines, ingress):
    matches = []
    for line in lines:
        row = line.split()
        if len(row) < 4 or row[0] != "qdisc":
            continue
        if row[1] in {"ingress", "clsact"} if ingress else row[3] == "root":
            matches.append(row[1] if row[1] in KINDS else "other")
    if not matches:
        return "missing"
    return matches[0] if len(matches) == 1 else "other"


def main():
    print("\nROSETTA_STARTED", flush=True)
    try:
        preflight()
        commands = candidate()
        expected = []
        initial = run(
            LAUNCH,
            "show",
            ("\n".join(SHELL + ["run show configuration commands"]) + "\n").encode("ascii"),
            45,
        )
        if not initial or any(line.startswith("set qos ") for line in initial.splitlines()):
            raise Failed("preflight")
        success = True
        for label, port, kind, lo, hi in CASES:
            group = commands[lo:hi]
            try:
                configure(group)
                expected += group
                mask = ",".join(readback(expected).split(",")[-len(group) :])
                time.sleep(1)
                observed = qdisc(
                    run(["tc", "qdisc", "show", "dev", port], "inspect").splitlines(),
                    kind == "ingress",
                )
                print("\nROSETTA_TC_OBS", label, mask, observed, flush=True)
                success &= observed == kind
            except Failed as exc:
                if str(exc) not in STEPS:
                    raise
                print("\nROSETTA_TC_REJECT", label, str(exc), flush=True)
                success = False
        print("\nROSETTA_TC_DONE", "pass" if success else "partial", flush=True)
        return int(not success)
    except Exception as exc:
        reason = (
            str(exc)
            if isinstance(exc, Failed) and str(exc) in {"preflight", "isolation", "show"}
            else "internal"
        )
        print("\nROSETTA_TC_FAIL", reason, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
