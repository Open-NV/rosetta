"""Validate fixed VyOS milestones, actual quote positions and received datagram counts."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import bundle, probe
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from lab.vyos.urpf import bundle, probe

ISO = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
DIGEST = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
BOOT = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}


def decode_mask(mask, mode, *, plan=probe):
    lines = plan.candidate(mode).splitlines()
    fields = mask.split(",")
    if len(fields) != len(lines):
        raise ValueError("Missing lines")
    result = []
    for line, bits in zip(lines, fields, strict=True):
        tokens = line.split()
        if not re.fullmatch("0|[1-9][0-9]{0,3}", bits) or int(bits) >= 1 << len(tokens):
            raise ValueError("Invalid quote mask")
        result.append(
            " ".join(f"'{t}'" if int(bits) & (1 << i) else t for i, t in enumerate(tokens))
        )
    if plan.encode_readback(result, mode) != mask:
        raise ValueError("Noncanonical quote mask")
    return "\n".join(result) + "\n"


def decode(progress, code, *, plan=probe, pack=bundle):
    if (
        not progress.isascii()
        or len(progress) > 4096
        or type(code) is not int
        or not 0 <= code <= 255
    ):
        raise ValueError("Invalid evidence envelope")
    digest = hashlib.sha256(pack.archive()).hexdigest()
    rows = progress.splitlines()
    steps = ["start " + digest, "login", "shell", "verified", "started"]
    stage = 0
    while stage < len(steps) and rows and rows[0] == steps[stage]:
        rows.pop(0)
        stage += 1
    if not stage:
        raise ValueError("Unidentified probe")
    report = {
        "iso": ISO,
        "iso_sha256": DIGEST,
        "minisign_verified": True,
        "probe_sha256": digest,
        "last_step": steps[stage - 1].split()[0],
        "exit_code": code,
        "topology": "Two internal Ethernet hubs in one live ISO with two namespace endpoints",
        "states": [],
    }
    files = {}
    if stage == len(steps):
        for index, mode in enumerate(plan.MODES):
            if not rows or not rows[0].startswith("readback "):
                break
            parts = rows.pop(0).split(" ")
            if len(parts) != 3 or parts[:2] != ["readback", str(index)]:
                raise ValueError("Unexpected state order")
            text = decode_mask(parts[2], mode, plan=plan)
            name = f"{index + 1}-{mode}.set"
            files[name] = text
            report["last_step"] = f"readback-{index}"
            state = {
                "mode": mode,
                "readback": name,
                "readback_sha256": hashlib.sha256(text.encode("ascii")).hexdigest(),
                "flows": [],
            }
            report["states"].append(state)
            for af in (4, 6):
                if not rows or not rows[0].startswith("udp "):
                    break
                parts = rows.pop(0).split(" ")
                if (
                    len(parts) != 4
                    or parts[:3] != ["udp", str(index), str(af)]
                    or not re.fullmatch("[0-3]{4}", parts[3])
                ):
                    raise ValueError("Invalid family, order or packet count")
                report["last_step"] = f"udp-{index}-{af}"
                state["flows"].append(
                    {
                        "family": f"ipv{af}",
                        "destination": probe.SINK[af],
                        "destination_port": 35000 + index * 100 + af * 30,
                        "tests": [
                            dict(
                                case=label,
                                source=source,
                                sent=3,
                                received=int(actual),
                                expected=int(expected),
                            )
                            for label, source, actual, expected in zip(
                                probe.LABELS,
                                probe.SOURCES[af],
                                parts[3],
                                plan.expected(mode, af),
                                strict=True,
                            )
                        ],
                    }
                )
            if len(state["flows"]) != 2:
                break
    if code == 0:
        if rows != ["complete", "exit 0"] or report["last_step"] != "udp-3-6":
            raise ValueError("Unverified guest exit or incomplete measurement")
        report["status"] = (
            "matched"
            if all(
                item["received"] == item["expected"]
                for s in report["states"]
                for flow in s["flows"]
                for item in flow["tests"]
            )
            else "mismatch"
        )
    else:
        allowed = BOOT if stage == 3 else probe.FAILURES if stage == 5 else set()
        if rows and (len(rows) != 1 or rows[0] not in {"fail " + reason for reason in allowed}):
            raise ValueError("Unrecognized failure")
        report.update(
            status="incomplete",
            reason=rows[0][5:] if rows else ("timeout" if code == 124 else "incomplete"),
        )
    return report, files


def main(*, plan=probe, pack=bundle):
    scratch, output = map(Path, sys.argv[1:3])
    report, files = decode(
        (scratch / "progress").read_text("ascii"), int(sys.argv[3]), plan=plan, pack=pack
    )
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    for name, data in files.items():
        with (output / name).open("x", encoding="ascii") as stream:
            stream.write(data)
    with (output / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("VyOS source validation", report["status"], report.get("reason", ""))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
