"""Accept only the known probe sequence and reconstruct allowlisted public rows."""

import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import bundle, probe
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.macsec_policy import bundle, probe

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
IMAGE_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def require(valid):
    if not valid:
        raise ValueError("Invalid MACsec policy evidence")


def reconstruct(payload):
    require(re.fullmatch(r"[0-9]:[0-9]{1,3}(?:,[0-9]:[0-9]{1,3}){0,9}", payload))
    rows = []
    for entry in payload.split(","):
        index, mask = map(int, entry.split(":"))
        words = probe.FIELDS[index].split()
        require(mask < 1 << len(words))
        rows.append(
            " ".join(f"'{word}'" if mask & (1 << i) else word for i, word in enumerate(words))
        )
    selected = probe.select(rows)
    require(payload == ",".join(f"{i}:{mask}" for i, mask in selected.items()))
    return set(selected), "\n".join(rows) + "\n"


def decode(progress, code):
    require(progress.isascii() and len(progress) < 4096 and type(code) is int and code in {0, 1})
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    lines = progress.splitlines()
    require(lines[:5] == ["start " + digest, "login", "shell", "verified", "started"])
    lines = lines[5:]
    info = {
        "iso": ISO,
        "iso_sha256": IMAGE_SHA,
        "minisign_verified": True,
        "probe_sha256": digest,
        "exit_code": code,
        "stages": {},
    }
    files = {}

    def failure(stage, step):
        require(code == 1 and lines == ["fail " + step, "exit 1"])
        info.update(status="incomplete", stopped_at=stage, reason=step)
        return info, files

    if lines and lines[0] in {"fail preflight", "fail baseline"}:
        return failure("setup", lines[0].split()[1])
    require(lines and lines.pop(0) == "baseline")
    for stage, expected in probe.STAGES.items():
        if lines and lines[0] == "fail commit":
            return failure(stage, "commit")
        require(lines and lines.pop(0) == "commit " + stage)
        info["stages"][stage] = "committed"
        if lines and lines[0] == "fail read":
            return failure(stage, "read")
        prefix = "read " + stage + " "
        require(lines and lines[0].startswith(prefix))
        observed, native = reconstruct(lines.pop(0)[len(prefix) :])
        if observed != set(expected):
            return failure(stage, "read")
        files[stage + ".set"] = native
        info["stages"][stage] = "matched"
    require(code == 0 and lines == ["complete", "exit 0"])
    info.update(status="matched")
    return info, files


def main():
    scratch, dest = map(Path, sys.argv[1:3])
    raw = (scratch / "progress").read_text("ascii")
    info, files = decode(raw, int(sys.argv[3]))
    if info["status"] == "matched":
        files["progress.txt"] = raw
    files["result.json"] = json.dumps(info, indent=2) + "\n"
    for name, value in files.items():
        with (dest / name).open("x", encoding="ascii") as target:
            target.write(value)
    print("VyOS MACsec policy", info["status"], info.get("stopped_at", ""), info.get("reason", ""))
    return int(info["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
