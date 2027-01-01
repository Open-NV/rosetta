"""Reject unrecognized serial content and retain only counts from the isolated guest."""

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import bundle
else:
    import bundle

STEPS = ("plain", "version2", "version1", "removed")
KEYS = ("lldp", "v1", "v2", "hold")
ERRORS = {
    "preflight",
    "interfaces",
    "routes",
    "readback",
    "baseline",
    "configure",
    "commit",
    "control",
    "socket",
    "observation",
    "internal",
}


def require(ok):
    if not ok:
        raise ValueError("Invalid discovery observation")


def decode(progress, status):
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    lines = progress.splitlines()
    pre = [f"start {digest}", "login", "shell", "verified", "started"]
    require(lines[: len(pre)] == pre)
    rest = lines[len(pre) :]
    result = {"archive_sha256": digest, "phase": "incomplete", "readbacks": [], "observations": {}}
    for stage in STEPS:
        if stage == "removed":
            if not rest or not rest[0].startswith("CDP_RESTORE "):
                break
            reason = rest.pop(0).removeprefix("CDP_RESTORE ")
            require(reason in {"clean", "empty-parent", "still-enabled", "other"})
            result["rollback"] = reason
            if reason == "clean":
                result["readbacks"].append(stage)
        elif stage != "version1":
            if not rest or rest[0] != f"CDP_CONFIG {stage}":
                break
            result["readbacks"].append(stage)
            rest.pop(0)
        if not rest or not rest[0].startswith(f"CDP_SAMPLE {stage} "):
            break
        parts = rest.pop(0).split(" ")
        require(len(parts) == 3 and re.fullmatch(r"(?:[0-9]{1,3},){10}[0-9]{1,3}", parts[2]))
        v = list(map(int, parts[2].split(",")))
        require(v[8] in (0, 1) and v[10] in (0, 1))
        row = {
            "before": dict(zip(KEYS, v[:4], strict=True)),
            "after": dict(zip(KEYS, v[4:8], strict=True)),
            "learned": bool(v[8]),
        }
        if stage in ("version1", "version2"):
            require(v[9] >= 22)
            row.update(age_seconds=v[9], still_present=bool(v[10]))
        else:
            require(v[9:] == [0, 0])
        result["observations"][stage] = row
    if rest and rest[0].startswith("CDP_OPTIONS "):
        option = rest.pop(0).removeprefix("CDP_OPTIONS ")
        require(option in {"exact", "with-port-parent", "skipped", "changed"})
        require(list(result["observations"]) == list(STEPS))
        result["location_and_management"] = option
    if status == 0:
        require("location_and_management" in result)
        require(rest == ["done", "exit 0"] and list(result["observations"]) == list(STEPS))
        result["phase"] = "complete"
    else:
        require(not rest or len(rest) == 1 and rest[0] in {"CDP_FAILED " + key for key in ERRORS})
        result["error"] = rest[0].split()[1] if rest else "interrupted"
    return result


def main():
    scratch, target = map(Path, sys.argv[1:3])
    report = decode((scratch / "progress").read_text(encoding="ascii"), int(sys.argv[3]))
    with (target / "observation.json").open("x", encoding="ascii") as f:
        f.write(json.dumps(report, indent=2) + "\n")
    print("CDP observations", report["phase"], report.get("error", ""))
    if report["phase"] == "complete":
        return 0
    (scratch / "progress").unlink()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
