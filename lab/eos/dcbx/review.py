"""Recheck selected settings and every received discovery frame, offline."""

import hashlib

from lab.eos.dcbx import run
from lab.eos.lldp import run as lldp
from opennv_rosetta import ConfigError, parse
from opennv_rosetta.eos_dcbx import applications
from opennv_rosetta.model import ROOT

SELECTORS = {"ether": 1, "tcp-sctp": 2, "udp": 3, "tcp-sctp-udp": 4}


def require(ok):
    if not ok:
        raise ValueError("Unexpected DCBX report")


def expected(name):
    """The requested application table and interface state after this phase."""
    if name == "baseline":
        return [], None, False
    table = {"iscsi": (run.ISCSI,), "cleared": ()}.get(name, (*run.SPLIT, *run.OTHER))
    mode = {"cee": "cee", "disabled": None}.get(name, "ieee")
    pfc = name not in {"iscsi", "split"}
    return list(table), mode, pfc


def rows(table):
    return sorted(
        [SELECTORS[r["selector"]], r["protocol-id"], r["priority"]] for r in applications(table)
    )


def validate_frame(frame):
    require(isinstance(frame, dict) and set(frame) == {"ttl", "pfc", "apps", "cee"})
    require(type(frame["ttl"]) is int and 0 <= frame["ttl"] <= 65535)
    require(type(frame["cee"]) is bool)
    require(frame["pfc"] is None or (type(frame["pfc"]) is int and 0 <= frame["pfc"] <= 255))
    require(type(frame["apps"]) is list)
    for item in frame["apps"]:
        require(type(item) is list and len(item) == 3 and all(type(v) is int for v in item))
        require(0 <= item[0] <= 7 and 0 <= item[1] <= 65535 and 0 <= item[2] <= 7)


def sample(name, stage):
    require(stage["commands"] == list(run.PHASES[name]))
    failures = []
    rejected = stage["rejections"]
    require(
        type(rejected) is list
        and all(type(i) is int and 0 <= i < len(stage["commands"]) for i in rejected)
    )
    require(rejected == sorted(set(rejected)))
    require(type(stage["unrecognized"]) is int and stage["unrecognized"] >= 0)
    require(
        isinstance(stage["lldp"], list)
        and len(stage["lldp"]) == len(set(stage["lldp"]))
        and set(stage["lldp"]) <= lldp.SELECTED
    )
    if rejected:
        failures.append("command-rejected")
    if stage["unrecognized"]:
        failures.append("unknown-setting")
    if not lldp.state_matches(stage["lldp"]):
        failures.append("lldp-config")
    table, mode, pfc = expected(name)
    target = rows(parse("eos", "\n".join(table) + "\n")[ROOT]["eos-dcbx"]) if table else []
    text = stage["selected"]
    require(run.selected(text) == (text, 0))
    try:
        model = parse("eos", text)[ROOT] if text else {}
    except ConfigError:
        failures.append("invalid-readback")
        model = {}
    actual = model.get("eos-dcbx", {})
    if rows(actual) != target:
        failures.append("application-readback")
    port = actual.get("interface", [{}])[0]
    if port.get("mode", "none") != (mode or "none"):
        failures.append("mode-readback")
    settings = model.get("pfc", {}).get("interface", [{}])[0]
    if pfc and (
        settings.get("mode") != "on"
        or settings.get("priority") != [{"id": 3, "disposition": "no-drop"}]
    ):
        failures.append("pfc-readback")
    if not pfc and settings:
        failures.append("unexpected-pfc-readback")
    frames = stage["frames"]
    require(type(frames) is list and len(frames) <= 100)
    for frame in frames:
        validate_frame(frame)
    if len(frames) < 2 or any(f["ttl"] != 37 for f in frames):
        failures.append("lldp-control")
    if mode == "ieee":
        if not frames or any(f["apps"] != target for f in frames):
            failures.append("advertised-applications")
        if not frames or any(f["pfc"] != (8 if pfc else 0) for f in frames):
            failures.append("advertised-pfc")
        if any(f["cee"] for f in frames):
            failures.append("unexpected-cee")
    elif mode == "cee":
        if not frames or any(not f["cee"] for f in frames):
            failures.append("cee-absent")
    elif any(f["cee"] or f["apps"] or f["pfc"] is not None for f in frames):
        failures.append("unexpected-dcbx")
    return failures


def issues(report):
    require(report["complete"] is True and "failure" not in report and report["network"] == "none")
    require(
        report["worker_sha256"] == run.DIGEST == hashlib.sha256(run.WORKER.read_bytes()).hexdigest()
    )
    require(tuple(report["phases"]) == tuple(run.PHASES))
    require(report["started_utc"] < report["finished_utc"])
    return [
        f"{name}/{issue}"
        for name, stage in report["phases"].items()
        for issue in sample(name, stage)
    ]
