"""Decode closed, ordered VPN outcomes. Never forward terminal or setup text."""

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import probe
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.vpn_policy import probe

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
IMAGE_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def require(ok):
    if not ok:
        raise ValueError("Invalid VPN evidence")


def reconstruct(stage, payload):
    require(re.fullmatch(r"[0-9]:[0-9]{1,3}(?:,[0-9]:[0-9]{1,3}){0,9}", payload))
    options = probe.public(stage)
    lines = []
    for item in payload.split(","):
        index, mask = map(int, item.split(":"))
        require(index < len(options))
        words = options[index].split()
        require(mask < 1 << len(words))
        lines.append(
            " ".join(f"'{word}'" if mask & (1 << i) else word for i, word in enumerate(words))
        )
    selected = probe.select(stage, lines)
    require(len(selected) == len(options))
    require(payload == ",".join(f"{i}:{mask}" for i, mask in selected.items()))
    return "\n".join(lines) + "\n"


FIRST_PROBE = "b0a32a88ef2c3619ee4066f7d110ade41ddf2330577af3ba1cfc6872500af13a"


def decode(progress, code, *, role_only=False, archived=False):
    require(type(code) is int and code == 0 and len(progress) < 2048 and progress.isascii())
    rows = progress.splitlines()
    require(progress == "\n".join(rows) + "\n")
    require(not (archived and role_only))
    digest = (
        FIRST_PROBE if archived else hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
    )
    plan = probe.ROLE_PLAN if role_only else probe.GROUPS
    require(rows[:6] == ["start " + digest, "login", "shell", "verified", "started", "baseline"])
    require(rows[-2:] == ["complete", "exit 0"] and len(rows) == len(plan) + 8)
    stages = {}
    files = {}
    for stage, row in zip(plan, rows[6:-2], strict=True):
        require(row.startswith(stage + " "))
        outcome = row[len(stage) + 1 :]
        previous = probe.DEPENDS.get(stage)
        if previous and stages[previous] != "matched":
            require(outcome == "skipped")
        elif outcome == "role-rejected":
            require(stage == "role" and not role_only)
        elif outcome.startswith(("unchanged ", "denied ")):
            require(stage == "role" and role_only)
            outcome, payload = outcome.split(" ", 1)
            files["role.set"] = reconstruct("open", payload)
        elif outcome.startswith("match "):
            files[stage + ".set"] = reconstruct(stage, outcome[6:])
            outcome = "matched"
        else:
            require(outcome in {"setup", "configure", "commit", "read", "missing"})
        stages[stage] = outcome
    return {
        "iso": ISO,
        "iso_sha256": IMAGE_SHA,
        "minisign_verified": True,
        "probe_sha256": digest,
        "exit_code": code,
        "stages": stages,
        "status": "matched"
        if len(files) + int(stages["role"] == "role-rejected") == len(stages)
        else "partial",
    }, files


def main():
    scratch, dest = map(Path, sys.argv[1:3])
    progress = (scratch / "progress").read_text("ascii")
    info, files = decode(progress, int(sys.argv[3]), role_only=sys.argv[4:] == ["vpn-role"])
    files["progress.txt"] = progress
    files["result.json"] = json.dumps(info, indent=2) + "\n"
    for name, body in files.items():
        with (dest / name).open("x", encoding="ascii") as f:
            f.write(body)
    print("VyOS VPN outcomes", info["stages"])
    return int(info["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
