"""Offline boundary checks for the VyOS decoder and SONiC CDP runner."""

from __future__ import annotations

import hashlib

import pytest

from lab.sonic.cdp import run as sonic_run
from lab.vyos.cdp_wire import report as vyos_report


def _progress() -> str:
    digest = hashlib.sha256(vyos_report.bundle.archive()).hexdigest()
    return "\n".join(
        [
            f"start {digest}",
            "login",
            "shell",
            "verified",
            "started",
            "CDP_CONFIG plain",
            "CDP_SAMPLE plain 0,0,0,0,1,1,0,0,1,0,0",
            "CDP_CONFIG version2",
            "CDP_SAMPLE version2 1,0,0,0,1,1,0,0,1,22,1",
            "CDP_SAMPLE version1 1,0,0,0,1,1,0,0,1,23,1",
            "CDP_RESTORE clean",
            "CDP_SAMPLE removed 1,1,0,0,0,0,0,0,0,0,0",
            "CDP_OPTIONS exact",
            "done",
            "exit 0",
        ]
    )


def test_vyos_report_accepts_complete_observation_and_pins_archive_digest():
    result = vyos_report.decode(_progress(), 0)

    assert result["phase"] == "complete"
    assert result["archive_sha256"] == hashlib.sha256(vyos_report.bundle.archive()).hexdigest()
    assert list(result["observations"]) == list(vyos_report.STEPS)
    assert result["rollback"] == "clean"
    assert result["location_and_management"] == "exact"


@pytest.mark.parametrize(
    "change",
    [
        lambda lines: lines[:-1],
        lambda lines: ["start " + "0" * 64, *lines[1:]],
        lambda lines: [*lines[:6], "CDP_CONFIG unexpected", *lines[7:]],
        lambda lines: [*lines[:6], "CDP_CONFIG plain", "CDP_SAMPLE plain 1,2"],
        lambda lines: [*lines[:-3], "CDP_OPTIONS exact", "surprise", *lines[-2:]],
    ],
    ids=("truncated", "wrong-digest", "unexpected-config", "short-sample", "extra-content"),
)
def test_vyos_report_rejects_corrupt_truncated_and_unexpected_content(change):
    lines = _progress().splitlines()

    with pytest.raises(ValueError, match="Invalid discovery observation"):
        vyos_report.decode("\n".join(change(lines)), 0)


def test_vyos_report_allows_only_known_failure_marker_after_partial_observation():
    lines = _progress().splitlines()[:7] + ["CDP_FAILED socket"]

    report = vyos_report.decode("\n".join(lines), 2)

    assert report["phase"] == "incomplete"
    assert report["error"] == "socket"


def test_sonic_arguments_are_digest_checked_and_run_in_isolated_python():
    args = sonic_run.arguments()

    assert args[:2] == ["-I", "-c"]
    assert len(args) == len(sonic_run.DIGESTS) + 3
    assert all(isinstance(item, str) for item in args)
    assert len(args[-1]) > 0


def test_sonic_arguments_reject_a_digest_mismatch(monkeypatch):
    changed = dict(sonic_run.DIGESTS)
    path = next(iter(changed))
    changed[path] = "0" * 64
    monkeypatch.setattr(sonic_run, "DIGESTS", changed)

    with pytest.raises(ValueError, match="Unexpected probe boundary or report"):
        sonic_run.arguments()


def test_sonic_verify_accepts_and_rejects_isolation_boundaries():
    args = ["-I", "-c", "pass"]
    row = {
        "Image": sonic_run.IMAGE,
        "State": {"Status": "created"},
        "Config": {"Entrypoint": ["/usr/bin/python3"], "Cmd": args},
        "Mounts": [],
        "HostConfig": {
            "NetworkMode": "none",
            "Privileged": False,
            "ReadonlyRootfs": True,
            "Binds": [],
            "Devices": [],
            "PortBindings": {},
            "PidMode": "",
            "IpcMode": "private",
            "SecurityOpt": ["no-new-privileges"],
            "Tmpfs": sonic_run.TMPFS,
            "CapDrop": ["ALL"],
            "CapAdd": list(sonic_run.CAPS),
            "GroupAdd": ["adm", "_lldpd"],
            "PidsLimit": 25,
            "NanoCpus": 500000000,
            "Memory": 224 * 1024**2,
            "MemorySwap": 224 * 1024**2,
        },
    }

    sonic_run.verify(row, args)
    row["HostConfig"]["NetworkMode"] = "bridge"

    with pytest.raises(ValueError, match="Unexpected probe boundary or report"):
        sonic_run.verify(row, args)
