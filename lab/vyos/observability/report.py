"""Decode the closed markers from one observability commit and readback."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import bundle, probe
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.observability import bundle, probe

BOOT = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}


def decode_mask(mask, *, ipfix=False):
    lines = (probe.IPFIX if ipfix else probe.CANDIDATE).splitlines()
    fields = mask.split(",")
    if len(fields) != len(lines):
        raise ValueError("Missing readback lines")
    output = []
    for line, bits in zip(lines, fields, strict=True):
        tokens = shlex.split(line)
        if not re.fullmatch("0|[1-9][0-9]{0,3}", bits) or int(bits) >= 1 << len(tokens):
            raise ValueError("Invalid quote mask")
        output.append(
            " ".join(
                f"'{token}'" if int(bits) & (1 << pos) else token
                for pos, token in enumerate(tokens)
            )
        )
    rendered = "\n".join(output) + "\n"
    if probe.encode_readback(rendered.splitlines(), ipfix=ipfix) != mask:
        raise ValueError("Noncanonical quote mask")
    return rendered


def decode(progress, code, *, ipfix=False):
    if (
        not progress.isascii()
        or len(progress) > 4096
        or type(code) is not int
        or not 0 <= code <= 255
    ):
        raise ValueError("Invalid evidence envelope")
    rows = progress.splitlines()
    digest = hashlib.sha256(bundle.archive(ipfix=ipfix)).hexdigest()
    steps = ["start " + digest, "login", "shell", "verified", "started"]
    stage = 0
    while stage < len(steps) and rows and rows[0] == steps[stage]:
        rows.pop(0)
        stage += 1
    if not stage:
        raise ValueError("Unidentified probe")
    result = {
        "iso": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "iso_sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "minisign_verified": True,
        "probe_sha256": digest,
        "last_step": steps[stage - 1].split()[0],
        "exit_code": code,
        "scope": ["pre-login banner", "post-login banner", "time-zone", "flow-accounting"]
        if ipfix
        else ["pre-login banner", "time-zone", "flow-accounting", "FRR BMP enable flag"],
    }
    files = {}
    markers = ("preflight", "set-ok", "committed")
    if stage == len(steps):
        for marker in markers:
            if not rows or rows[0] != marker:
                break
            rows.pop(0)
            result["last_step"] = marker
        else:
            if not rows or not rows[0].startswith("readback "):
                if code == 0 or (
                    rows
                    and (len(rows) != 1 or rows[0] not in {"fail " + s for s in probe.FAILURES})
                ):
                    raise ValueError("Missing scoped readback")
                result.update(status="incomplete", reason=rows[0][5:] if rows else "incomplete")
                return result, files
            match = re.fullmatch(r"readback ([0-9,]{1,60})", rows.pop(0))
            if match is None:
                raise ValueError("Invalid scoped readback")
            text = decode_mask(match[1], ipfix=ipfix)
            files["running-readback.set"] = text
            result["readback"] = "running-readback.set"
            result["readback_sha256"] = hashlib.sha256(text.encode("ascii")).hexdigest()
            result["last_step"] = "readback"
            if not rows or rows.pop(0) != "complete":
                raise ValueError("Missing successful completion")
            result["last_step"] = "complete"
    if result["last_step"] == "complete":
        if code != 0 or rows != ["exit 0"]:
            raise ValueError("Unverified guest exit")
        result["status"] = "matched"
    elif code == 0:
        raise ValueError("Incomplete successful probe")
    else:
        allowed = BOOT if stage == 3 else probe.FAILURES if stage == 5 else set()
        if rows and (len(rows) != 1 or rows[0] not in {"fail " + reason for reason in allowed}):
            raise ValueError("Unrecognized failure")
        result.update(
            status="incomplete",
            reason=rows[0][5:] if rows else ("timeout" if code == 124 else "incomplete"),
        )
    return result, files


def main():
    scratch, output = map(Path, sys.argv[1:3])
    if sys.argv[4:] not in ([], ["ipfix"]):
        raise SystemExit(2)
    result, files = decode(
        (scratch / "progress").read_text("ascii"), int(sys.argv[3]), ipfix=len(sys.argv) == 5
    )
    result["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    for name, text in files.items():
        with (output / name).open("x", encoding="ascii") as stream:
            stream.write(text)
    with (output / "trial.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print("VyOS observability", result["status"], result.get("reason", ""))
    return int(result["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
