"""One policy per Ethernet port. Only the pinned 16-command input is executable."""

import hashlib
import re
from pathlib import Path

if __package__:
    from lab.vyos.qos import isolated
    from lab.vyos.qos import probe as worker

    RAW = Path(__file__).with_name("ethernet.set").read_bytes()
else:
    import isolated
    import worker

    RAW = worker.RAW

DIGEST = "fed86702452cad3cc2898fb1a6009574753e1b3cbd24ceb38d528395ecdc13fb"
CASES = (
    ("priority", "eth0", "prio", 0, 7),
    ("cake", "eth1", "cake", 7, 13),
    ("fair", "eth2", "sfq", 13, 16),
)


def candidate():
    if hashlib.sha256(RAW).hexdigest() != DIGEST:
        raise worker.Failed("preflight")
    lines = RAW.decode("ascii").splitlines()
    if len(lines) != 16 or any(
        not re.fullmatch(r"set qos [a-zA-Z0-9 :-]+", line) for line in lines
    ):
        raise worker.Failed("preflight")
    return lines


def group_for(expected):
    # A preceding failed commit is absent from expected. Identify this policy
    # by its exact trailing commands rather than its cumulative line count.
    lines = candidate()
    for _, _, _, lo, hi in CASES:
        group = lines[lo:hi]
        if expected[-len(group) :] == group:
            return group
    raise worker.Failed("readback")


def readback(expected):
    group = group_for(expected)
    script = worker.SHELL + ["run show configuration commands"]
    output = worker.run(worker.LAUNCH, "show", ("\n".join(script) + "\n").encode("ascii"), 45)
    return isolated.select(output.splitlines(), group)


if __name__ == "__main__":
    worker.candidate = candidate
    worker.CASES = CASES
    worker.readback = readback
    raise SystemExit(worker.main())
