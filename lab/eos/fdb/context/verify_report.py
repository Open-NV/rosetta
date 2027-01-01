"""Validate sanitized FDB context transition reports without accessing a guest."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from lab.eos.apis.probe import signature
from lab.eos.fdb.context.probe import PHASES, check_phase

PHASE_NAMES = ("baseline", "access-pinned", "access-removed", "trunk-pinned", "trunk-removed")
TOP = {"plan_sha256", "worker_sha256", "complete", "preflight", "phases"}


def validate_report(report: object, worker_path: Path | None = None, *, portable=False) -> dict:
    expected = TOP | {"conversions"} if portable else TOP
    if type(report) is not dict or set(report) != expected:
        raise ValueError("invalid report fields")
    for key in ("plan_sha256", "worker_sha256"):
        if not isinstance(report[key], str) or not re.fullmatch(r"[0-9a-f]{64}", report[key]):
            raise ValueError("invalid report digest")
    plan = PHASES
    if portable:
        from lab.eos.fdb.context.portable import build, verify_readback

        plan, conversions = build(PHASES)
        if report["conversions"] != conversions:
            raise ValueError("static MAC translations changed")
    if report["plan_sha256"] != signature(plan):
        raise ValueError("plan digest mismatch")
    if (
        worker_path
        and report["worker_sha256"] != hashlib.sha256(worker_path.read_bytes()).hexdigest()
    ):
        raise ValueError("worker digest mismatch")
    if report["complete"] is not True or report["preflight"] is not True:
        raise ValueError("incomplete transition report")
    phases = report["phases"]
    if type(phases) is not dict or tuple(phases) != PHASE_NAMES:
        raise ValueError("phase order mismatch")
    for name in PHASE_NAMES:
        row = phases[name]
        if type(row) is not dict or set(row) != {"commands", "first", "repeat"}:
            raise ValueError("invalid phase report")
        if row["commands"] != [["accepted"]]:
            raise ValueError("transition command was not accepted")
        for attempt in ("first", "repeat"):
            state = row[attempt]
            fields = {"config", "table", "frames"}
            if portable:
                fields.add("ports")
            if type(state) is not dict or set(state) != fields:
                raise ValueError("invalid observation fields")
            check_phase(name, state["config"], state["table"], state["frames"])
            if portable:
                verify_readback(state, conversions, name)
        if row["first"] != row["repeat"]:
            raise ValueError("inconsistent observations")
    return report


def main(path: str, *, portable=False) -> int:
    report_path = Path(path)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    validate_report(report, Path(__file__).with_name("frames.py"), portable=portable)
    print("validated EOS FDB context transition report")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["--openconfig"]):
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1], portable=len(sys.argv) == 3))
