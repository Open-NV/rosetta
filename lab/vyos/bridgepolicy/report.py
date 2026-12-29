"""Closed decoder for bridge policy readback, UDP observations, and counters."""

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
    from lab.vyos.bridgepolicy import bundle, probe

BOOT = {"sudo", "copy", "digest", "sudo_timeout", "copy_timeout", "digest_timeout"}
EXPECTED_FLOWS = (1, 1, 0, 1)
EXPECTED_COUNTERS = {"a": (1, 1, 0, 0), "b": (1, 1, 1, 1)}


def decode_mask(mask):
    lines = probe.CANDIDATE.splitlines()
    fields = mask.split(",")
    if len(fields) != len(lines) or len(mask) > 192:
        raise ValueError("Missing or oversized readback mask")
    output = []
    for line, bits in zip(lines, fields, strict=True):
        tokens = line.split(" ")
        if not re.fullmatch("0|[1-9][0-9]{0,3}", bits) or int(bits) >= 1 << len(tokens):
            raise ValueError("Invalid quote mask")
        output.append(
            " ".join(
                f"'{token}'" if int(bits) & (1 << i) else token for i, token in enumerate(tokens)
            )
        )
    if probe.encode_readback(output) != mask:
        raise ValueError("Noncanonical quote mask")
    return "\n".join(output) + "\n"


def _counter_row(parts, direction):
    if parts == ["counters", direction, "unavailable"]:
        return None
    if len(parts) != 6 or parts[:2] != ["counters", direction]:
        raise ValueError("Invalid bridge counter event")
    values = parts[2:]
    if any(not re.fullmatch("0|[1-9][0-9]{0,5}", value) or int(value) > 100000 for value in values):
        raise ValueError("Invalid bridge counter value")
    return tuple(int(value) for value in values)


def decode(progress, code):
    if (
        not progress.isascii()
        or len(progress) > 4096
        or type(code) is not int
        or not 0 <= code <= 255
    ):
        raise ValueError("Invalid evidence envelope")
    rows = progress.splitlines()
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    steps = ["start " + digest, "login", "shell", "verified", "started"]
    stage = 0
    while stage < len(steps) and rows and rows[0] == steps[stage]:
        rows.pop(0)
        stage += 1
    if stage == 0:
        raise ValueError("Unidentified probe")
    report = {
        "iso": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "iso_sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "minisign_verified": True,
        "probe_sha256": digest,
        "last_step": steps[stage - 1].split(" ")[0],
        "exit_code": code,
        "topology": "One bridge with two isolated Ethernet links and fixed-MAC namespace peers",
        "flows": [],
        "counters": {},
    }
    files = {}
    if stage == len(steps):
        expected = [
            ("preflight", re.compile(r"preflight")),
            ("set_ok", re.compile(r"set_ok")),
            ("committed", re.compile(r"committed")),
            ("readback", re.compile(r"readback ([0-9,]{1,192})")),
            ("topology", re.compile(r"topology")),
            ("arp", re.compile(r"arp 1 1")),
        ]
        for name, pattern in expected:
            if not rows or rows[0].startswith("fail "):
                break
            line = rows.pop(0)
            match = pattern.fullmatch(line)
            if match is None:
                raise ValueError("Invalid bridge policy milestone")
            report["last_step"] = name
            if name == "readback":
                rendered = decode_mask(match[1])
                files["running-readback.set"] = rendered
                report["readback"] = "running-readback.set"
                report["readback_sha256"] = hashlib.sha256(rendered.encode("ascii")).hexdigest()

        if report["last_step"] == "arp":
            for direction in probe.DIRECTIONS:
                for case in probe.CASES:
                    if not rows or rows[0].startswith("fail "):
                        break
                    parts = rows.pop(0).split(" ")
                    if (
                        len(parts) != 4
                        or parts[:3] != ["flow", direction, case]
                        or parts[3] not in {"0", "1"}
                    ):
                        raise ValueError("Invalid bridge flow event")
                    report["last_step"] = f"flow-{direction}-{case}"
                    report["flows"].append(
                        {
                            "direction": direction,
                            "case": case,
                            "received": int(parts[3]),
                            "expected": EXPECTED_FLOWS[probe.CASES.index(case)],
                        }
                    )
                if len([flow for flow in report["flows"] if flow["direction"] == direction]) != 4:
                    break
                if not rows or rows[0].startswith("fail "):
                    break
                parts = rows.pop(0).split(" ")
                values = _counter_row(parts, direction)
                report["last_step"] = "counters-" + direction
                report["counters"][direction] = (
                    {"status": "unavailable"}
                    if values is None
                    else {
                        "status": "observed",
                        "rule_packets": dict(zip(("10", "20", "30", "40"), values, strict=True)),
                    }
                )

            for marker in ("cleanup", "complete"):
                if not rows or rows[0].startswith("fail "):
                    break
                if rows.pop(0) != marker:
                    raise ValueError("Missing cleanup or completion event")
                report["last_step"] = marker

    if report["last_step"] == "complete":
        if (
            code != 0
            or rows != ["exit 0"]
            or len(report["flows"]) != 8
            or set(report["counters"]) != {"a", "b"}
        ):
            raise ValueError("Unverified guest exit")
        flow_mismatch = any(item["received"] != item["expected"] for item in report["flows"])
        counter_mismatch = any(
            state.get("status") == "observed"
            and tuple(state["rule_packets"].get(rule) for rule in ("10", "20", "30", "40"))
            != EXPECTED_COUNTERS[direction]
            for direction, state in report["counters"].items()
        )
        report["mismatch"] = int(flow_mismatch or counter_mismatch)
        report["status"] = (
            "mismatch"
            if report["mismatch"]
            else "unconfirmed"
            if any(state["status"] == "unavailable" for state in report["counters"].values())
            else "matched"
        )
    elif code == 0:
        raise ValueError("Incomplete bridge policy observation")
    else:
        if stage == 3:
            allowed = BOOT
            prefix = "fail "
        elif stage == 5:
            allowed = probe.FAILURES
            prefix = "fail "
        else:
            allowed = set()
            prefix = "fail "
        if rows and (len(rows) != 1 or rows[0] not in {prefix + reason for reason in allowed}):
            raise ValueError("Unrecognized bridge policy failure")
        report.update(
            status="incomplete",
            mismatch=0,
            reason=rows[0][len(prefix) :] if rows else ("timeout" if code == 124 else "incomplete"),
        )
    return report, files


def main():
    scratch, output = map(Path, sys.argv[1:3])
    report, files = decode((scratch / "progress").read_text("ascii"), int(sys.argv[3]))
    report["capture_time_utc"] = datetime.now(timezone.utc).isoformat()
    for name, data in files.items():
        with (output / name).open("x", encoding="ascii") as stream:
            stream.write(data)
    with (output / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("VyOS bridge policy", report["status"], "mismatch", report.get("mismatch", 0))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    raise SystemExit(main())
