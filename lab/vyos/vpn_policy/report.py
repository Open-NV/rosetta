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


def decode(progress, code):
    require(type(code) is int and code == 0 and len(progress) < 2048 and progress.isascii())
    rows = progress.splitlines()
    require(progress == "\n".join(rows) + "\n")
    digest = hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
    require(rows[:6] == ["start " + digest, "login", "shell", "verified", "started", "baseline"])
    require(rows[-2:] == ["complete", "exit 0"] and len(rows) == len(probe.GROUPS) + 8)
    stages = {}
    files = {}
    for stage, row in zip(probe.GROUPS, rows[6:-2], strict=True):
        require(row.startswith(stage + " "))
        outcome = row[len(stage) + 1 :]
        previous = probe.DEPENDS.get(stage)
        if previous and stages[previous] != "matched":
            require(outcome == "skipped")
        elif outcome == "role-rejected":
            require(stage == "role")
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
    info, files = decode(progress, int(sys.argv[3]))
    files["progress.txt"] = progress
    files["result.json"] = json.dumps(info, indent=2) + "\n"
    for name, body in files.items():
        with (dest / name).open("x", encoding="ascii") as f:
            f.write(body)
    print("VyOS VPN outcomes", info["stages"])
    return int(info["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
