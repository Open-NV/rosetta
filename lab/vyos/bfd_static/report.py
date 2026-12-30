"""Decode closed, ordered serial records. Retain incomplete observations separately."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.c8000v.bfd_path import PLAN, TALLIES, verify
from lab.vyos.bfd_static import bundle, peer, probe


def require(value):
    if not value:
        raise ValueError("Unrecognized or inconsistent static BFD evidence")


def restore(encoded):
    lines = probe.candidate().splitlines()
    result = []
    for pair in encoded.split(","):
        require(re.fullmatch("[0-9]{1,2}-[0-9]{1,5}", pair))
        i, mask = map(int, pair.split("-"))
        require(0 <= i < len(lines))
        words = lines[i].split()
        require(mask < 1 << len(words))
        result.append(
            " ".join(f"'{word}'" if mask & (1 << pos) else word for pos, word in enumerate(words))
        )
    require(probe.masks(result) == encoded)
    return result


def read_state(values):
    require(len(values) == 6 and values[0] in {"up", "down", "init", "absent", "other", "unknown"})
    for path in values[1:3]:
        require(
            path in {"absent", "inactive", "other", "unknown"}
            or (
                re.fullmatch("(primary|backup)-[1-9][0-9]{0,2}", path)
                and int(path.split("-")[1]) <= 255
            )
        )
    require(values[3] in {"connected", "missing", "unknown"})
    require(set(values[4:]) <= {"primary", "backup", "absent", "unknown", "other"})
    return values


def decode(raw, code):
    require(type(code) is int and 0 <= code <= 255 and raw.isascii() and len(raw) < 8192)
    lines = raw.splitlines()
    sha = hashlib.sha256(bundle.archive()).hexdigest()
    require(lines and lines.pop(0) == "start " + sha)
    record = {
        "probe_sha256": sha,
        "exit_code": code,
        "complete": False,
        "reads": [],
        "states": {},
        "series": {},
    }
    stages = ["login", "shell", "verified", "started", "step committed", "read"]
    for name in PLAN:
        stages.append("step " + name)
        if name in probe.STABLE:
            stages.extend(["state " + name] * 2)
    stages.extend("row " + name for name in PLAN)
    stages.extend(["result", "read", "step complete", "exit 0"])
    index = 0
    for line in lines:
        if line.startswith("fail "):
            require(code != 0 and "failure" not in record)
            reason = line[5:]
            require(
                reason
                in probe.FAILURES
                | {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}
            )
            record["failure"] = reason
            continue
        if line.startswith("exit ") and code:
            require("failure" in record and line == "exit " + str(code) and line == lines[-1])
            continue
        require(index < len(stages) and "failure" not in record)
        if line.startswith(("row ", "result ")) and code:
            # An early worker error can truncate the planned phases and counters.
            if not record["series"]:
                index = stages.index("row baseline")
            if line.startswith("result "):
                index = stages.index("result")
        expected = stages[index]
        if expected == "read":
            require(line.startswith("read "))
            record["reads"].append(restore(line[5:]))
        elif expected.startswith("state "):
            require(line.startswith(expected + " "))
            record["states"].setdefault(expected[6:], []).append(read_state(line.split()[2:]))
        elif expected.startswith("row "):
            require(line.startswith(expected + " "))
            values = line[len(expected) + 1 :].split(",")
            require(
                len(values) == len(TALLIES)
                and all(re.fullmatch("0|[1-9][0-9]{0,3}", v) and int(v) <= 4096 for v in values)
            )
            record["series"][expected[4:]] = dict(zip(TALLIES, map(int, values), strict=True))
        elif expected == "result":
            require(line.startswith("result ") and line[7:] in peer.FAILURES | {"passed"})
            record["packet_result"] = line[7:]
        else:
            require(line == expected)
        index += 1
    record["milestones"] = index
    if code:
        record.setdefault("failure", "incomplete")
    else:
        require(index == len(stages) and record.get("packet_result") == "passed")
        verify(record["series"])
        require(record["reads"][0] == record["reads"][1])
        for stage in probe.STABLE:
            a, b = record["states"][stage]
            require(a == b and probe.good(stage, a))
        record["complete"] = True
    return record


def main():
    scratch, folder = map(Path, sys.argv[1:3])
    observed = decode((scratch / "progress").read_text(encoding="ascii"), int(sys.argv[3]))
    with (folder / "observations.json").open("x", encoding="ascii") as stream:
        json.dump(observed, stream, indent=2)
        stream.write("\n")
    print("BFD result", observed.get("failure", "verified"))
    return observed["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
