"""Audit revision-pinned lab scripts offline without checking out historical trees."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "fixtures/captures"
INDEX = ROOT / "lab/runner-history.json"


def _path(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][-A-Za-z0-9_./]*", value):
        raise ValueError("Invalid record path")
    if {"", ".", ".."}.intersection(value.split("/")):
        raise ValueError("Invalid path component")
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid file digest")
    return value


def manifests():
    # Some trials recorded one set of scripts per phase.
    for path in sorted(CAPTURES.rglob("provenance.json")):
        info = json.loads(path.read_bytes())
        if "runner_revision" in info:
            yield path.relative_to(CAPTURES).as_posix(), info
    for record, info in json.loads(INDEX.read_bytes()).items():
        path = CAPTURES / _path(record)
        if not path.resolve().is_relative_to(CAPTURES) or path.is_symlink():
            raise ValueError("Capture must stay inside the public fixture tree")
        if hashlib.sha256(path.read_bytes()).hexdigest() != _digest(info["capture_sha256"]):
            raise ValueError(f"Changed capture {record}")
        yield record, info


def _groups(info):
    if "runner_sha256" in info:
        yield info["runner_sha256"]
    for key, value in info.items():
        if key != "runner_sha256" and isinstance(value, dict):
            yield from _groups(value)


def inputs(records):
    seen = set()
    for record, info in records:
        if _path(record) in seen:
            raise ValueError("Duplicate capture ID")
        seen.add(record)
        revision = info["runner_revision"]
        if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("Expected full runner revision")
        groups = list(_groups(info))
        if not groups:
            raise ValueError("No runner digests for a pinned revision")
        for group in groups:
            if not isinstance(group, dict) or not group:
                raise ValueError("Empty runner digest group")
            for name, digest in sorted(group.items()):
                # Translation trials also pin the source configuration, converter
                # and bundled YANG model that produced the device commands.
                if not re.fullmatch(
                    r"lab/.+|examples/[^/]+\.cfg|opennv_rosetta/[^/]+\.py|"
                    r"ntc_rosetta/yang/openconfig/release/models/.+\.yang|"
                    r"ntc_rosetta/yang/openconfig\.json|"
                    r"fixtures/devices/acl/(?:(?:ordering|icmpv6)/)?[^/]+\.(?:cfg|json)",
                    _path(name),
                ):
                    raise ValueError("Expected a lab script or translation input")
                yield record, revision, name, _digest(digest)
    if not seen:
        raise ValueError("No archived trials")


def load_blob(revision, name):
    result = subprocess.run(
        ["git", "--no-replace-objects", "cat-file", "blob", revision + ":" + name],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
        timeout=15,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Missing local Git object for {revision} and {name}")
    return result.stdout


def audit(records, reader=load_blob):
    counts = {}
    for record, revision, name, expected in inputs(records):
        if hashlib.sha256(reader(revision, name)).hexdigest() != expected:
            raise ValueError(f"Runner mismatch for {record} at {revision} and {name}")
        counts[record] = counts.get(record, 0) + 1
    return {"records": len(counts), "file_checks": sum(counts.values()), "by_record": counts}


if __name__ == "__main__":
    try:
        print(json.dumps(audit(manifests()), indent=2, sort_keys=True))
    except (KeyError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Runner audit failed — {exc}") from None
