"""Only return recognized command comparisons and scoped FRR results."""

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import bundle
else:
    import bundle

STAGES = ("2", "1", "4", "64", "implicit", "restored")
FAILURES = {
    "preflight",
    "interfaces",
    "routes",
    "baseline",
    "configure",
    "commit",
    "readback",
    "control",
    "internal",
}


def require(ok):
    if not ok:
        raise ValueError("Invalid OSPF path observation")


def digest():
    return hashlib.sha256(bundle.archive()).hexdigest()


def valid(key, cfg, frr):
    wanted = {"implicit": "absent", "restored": "baseline"}.get(key, key)
    if key == "restored":
        return cfg in {"baseline", "empty-parent", "other"} and frr == "not-queried"
    return cfg in {wanted, "other"} and (
        frr in {"absent", "unavailable", "other"} or bool(re.fullmatch("[1-9][0-9]{0,2}", frr))
    )


def decode(progress, return_code):
    require(len(progress) < 4096)
    lines = progress.splitlines()
    require(lines[:5] == [f"start {digest()}", "login", "shell", "verified", "started"])
    rest = lines[5:]
    stages = {}
    for key in STAGES:
        if not rest or not rest[0].startswith("OSPF_PATHS "):
            break
        row = re.fullmatch(r"OSPF_PATHS stage=(\w+) configured=(\S+) frr=(\S+)", rest.pop(0))
        require(row and row[1] == key and valid(key, row[2], row[3]))
        stages[key] = {"configuration": row[2], "frr": row[3]}
    report = {"archive_sha256": digest(), "stages": stages, "complete": False}
    if return_code:
        require(
            not rest
            or len(rest) == 1
            and rest[0] in {"OSPF_PATHS_FAILED " + reason for reason in FAILURES}
        )
        report["error"] = rest[0].split()[1] if rest else "interrupted"
    else:
        require(tuple(stages) == STAGES and rest == ["done", "exit 0"])
        report["complete"] = True
    return report


def counts(report):
    require(report["archive_sha256"] == digest() and report["complete"] is True)
    require(set(report["stages"]) == set(STAGES))
    passed = 0
    for stage, row in report["stages"].items():
        cfg, frr = row["configuration"], row["frr"]
        require(valid(stage, cfg, frr))
        passed += int(cfg in {stage, "absent", "baseline"} and (frr == cfg or stage == "restored"))
    return passed, len(STAGES)


def main():
    scratch, target = map(Path, sys.argv[1:3])
    report = decode((scratch / "progress").read_text(encoding="ascii"), int(sys.argv[3]))
    with (target / "trial.json").open("x", encoding="ascii") as handle:
        handle.write(json.dumps(report, indent=2) + "\n")
    if not report["complete"]:
        (scratch / "progress").unlink()
        return 2
    print("OSPF stage comparisons", counts(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
