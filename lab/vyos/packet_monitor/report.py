"""Validate a bounded guest transcript without copying console or packet bytes."""

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import probe
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.packet_monitor import probe


def require(valid):
    if not valid:
        raise ValueError("Invalid monitor evidence")


def decode(progress, code):
    require(type(code) is int and code in {0, 1} and len(progress) < 1024 and progress.isascii())
    rows = progress.splitlines()
    digest = hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
    require(progress == "\n".join(rows) + "\n")
    require(rows[:5] == ["start " + digest, "login", "shell", "verified", "started"])
    require(rows[-1] == f"exit {code}")
    out = {"probe_sha256": digest, "exit_code": code, "checks": {}, "status": "incomplete"}
    results = rows[5:-1]
    if not code:
        require(len(results) == 6 and results[-1] == "cleaned")
    else:
        require(
            1 <= len(results) <= 6
            and results[-1]
            in {"fail preflight", "fail setup", "fail warmup", "fail monitor", "fail cleanup"}
        )
        out["failure"] = results[-1].split()[1]
        if len(results) == 1:
            require(out["failure"] in {"preflight", "setup", "warmup"})
            return out
        require(out["failure"] in {"monitor", "cleanup"})
    require(results[0] == "ready")
    for slot, row in zip(probe.SLOTS, results[1:-1]):
        require(row.startswith(slot + " "))
        outcome = row[len(slot) + 1 :]
        hit = re.fullmatch(r"counts 3 2 (0|[1-9][0-9]?) (0|[1-9][0-9]?)", outcome)
        if hit:
            seen, dropped = map(int, hit.groups())
            expected = 6 if slot.endswith("-a") else 4
            result = {
                "status": "matched" if (seen, dropped) == (expected, 0) else "mismatch",
                "replies": [3, 2],
                "captured": seen,
                "dropped": dropped,
            }
        else:
            require(
                outcome in {"returned", "summary", "file"}
                or (
                    code == 1
                    and out["failure"] == "monitor"
                    and outcome in {"launch", "timeout", "traffic", "stop"}
                )
            )
            result = {"status": outcome}
        out["checks"][slot] = result
    if not code:
        out["status"] = (
            "matched"
            if all(item["status"] == "matched" for item in out["checks"].values())
            else "partial"
        )
    return out


def main():
    scratch, dest = map(Path, sys.argv[1:3])
    data = (scratch / "progress").read_text("ascii")
    info = decode(data, int(sys.argv[3]))
    for name, body in (("progress.txt", data), ("result.json", json.dumps(info, indent=2) + "\n")):
        with (dest / name).open("x", encoding="ascii") as handle:
            handle.write(body)
    print("VyOS packet monitor", info["status"], info.get("failure", ""))
    return int(info["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
