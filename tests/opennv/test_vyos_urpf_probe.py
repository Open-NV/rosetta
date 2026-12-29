"""Replay the dual-stack source-validation measurement protocol without opening a network."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from lab.vyos.urpf import bundle, probe, report
from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

LAB = Path(__file__).resolve().parents[2] / "lab/vyos/urpf"
MASK = "0,0,0,0,0,0,0,0"


def _transcript():
    lines = [
        "start " + hashlib.sha256(bundle.archive()).hexdigest(),
        "login",
        "shell",
        "verified",
        "started",
    ]
    for i, received in enumerate(["3003", "3303", "3333", "3003"]):
        lines.extend([f"readback {i} {MASK}", f"udp {i} 4 {received}", f"udp {i} 6 {received}"])
    return "\n".join([*lines, "complete", "exit 0", ""])


def test_trial_repeats_strict_after_explicit_disabled():
    assert probe.MODES == ("strict", "loose", "disable", "strict")
    trial, files = report.decode(_transcript(), 0)
    assert trial["status"] == "matched"
    assert len(trial["states"]) == len(files) == 4
    for i, state in enumerate(trial["states"]):
        assert state["mode"] == probe.MODES[i]
        text = files[state["readback"]]
        assert text == (LAB / (state["mode"] + ".set")).read_text("ascii")
        assert len(require_valid(text).commands) == 8
        data = parse("vyos", text)
        assert parse("vyos", translate("vyos", data)) == data
        assert [f["family"] for f in state["flows"]] == ["ipv4", "ipv6"]
        for flow in state["flows"]:
            assert [t["case"] for t in flow["tests"]] == [
                "connected",
                "asymmetric",
                "unrouted",
                "connected_after",
            ]
            assert [t["received"] for t in flow["tests"]] == [
                [3, 0, 0, 3],
                [3, 3, 0, 3],
                [3, 3, 3, 3],
                [3, 0, 0, 3],
            ][i]
            assert all(t["received"] == t["expected"] for t in flow["tests"])


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("login\n", ""),
        ("verified\n", ""),
        ("udp 0 4", "udp 0 6"),
        ("udp 0 4 3003", "udp 0 4 3003\nudp 0 4 3003"),
        ("readback 2", "readback 3"),
        ("readback 1", "readback 0"),
        ("udp 3 6 3003\n", ""),
        ("3003", "3004"),
        ("3003", "3 0 0 3"),
        ("3003", "-303"),
        ("3303", "13303"),
        ("readback 0 0,", "readback 0 01,"),
        ("readback 0 0,", "readback 0 256,"),
        ("complete\n", ""),
        ("exit 0", "exit 1"),
        ("exit 0", "exit 0\nprivate"),
        ("exit 0", ""),
        ("start ", "start a"),
        (MASK, "0,0,0"),
    ],
)
def test_never_promote_invalid_or_unordered_progress(before, after):
    raw = _transcript()
    assert before in raw
    with pytest.raises(ValueError):
        report.decode(raw.replace(before, after, 1), 0)


@pytest.mark.parametrize("values", ["0000", "3000", "3303", "3001", "3033", "3333"])
def test_mismatch_keeps_received_counts(values):
    trial, files = report.decode(_transcript().replace("3003", values, 1), 0)
    assert trial["status"] == "mismatch" and len(files) == 4
    tests = trial["states"][0]["flows"][0]["tests"]
    assert [t["received"] for t in tests] == list(map(int, values))
    assert [t["expected"] for t in tests] == [3, 0, 0, 3]


def test_incomplete_progress_stays_incomplete_and_closed():
    prefix = _transcript().split("udp 2 4")[0]
    partial, files = report.decode(prefix + "fail routes\n", 1)
    assert (
        len(files) == 3 and partial["status"] == "incomplete" and not partial["states"][-1]["flows"]
    )
    for end in ["fail data\n", "complete\nexit 0\n", "fail routes\nmore\n"]:
        with pytest.raises(ValueError):
            report.decode(prefix + end, 1)


def test_readback_quote_positions_survive_with_no_unrelated_fields():
    lines = probe.candidate("loose").splitlines()
    lines[-1] = lines[-1].replace("loose", "'loose'")
    mask = probe.encode_readback([*reversed(lines), "set system host-name PRIVATE"], "loose")
    assert report.decode_mask(mask, "loose") == "\n".join(lines) + "\n"
    for bad in [
        lines[1:],
        lines * 2,
        [*lines, lines[-1].replace("loose", "strict")],
        [*lines, "set firewall global-options source-validation strict"],
        [*lines, "set protocols static route 0.0.0.0/0 blackhole"],
    ]:
        with pytest.raises(probe.Failed):
            probe.encode_readback(bad, "loose")


def test_bundle_and_fixed_endpoints():
    data = bundle.archive()
    assert data == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.namelist() == ["__main__.py", "fixed.py"]
        assert z.read("__main__.py") == (LAB / "probe.py").read_bytes()
        assert z.read("fixed.py") == (LAB.parent / "forwarding/probe.py").read_bytes()
    compile(probe.SERVER, "listener", "exec")
    compile(probe.CLIENT, "sender", "exec")
    assert "sock.bind((addr,n))" in probe.CLIENT
    assert "SOCK_RAW" not in probe.CLIENT + probe.SERVER


@pytest.mark.parametrize(
    "failure", ["wrong_port", "no_gateway", "reachable_unknown", "default_route", "none"]
)
def test_route_proof_precedes_packet_counts(monkeypatch, failure):
    def fake_run(cmd, reason):
        assert reason == "routes"
        af = int(cmd[1][1:])
        target = cmd[-1]
        if target == probe.SOURCES[af][2]:
            assert cmd[4:8] == ["show", "table", "all", "match"]
            if failure == "reachable_unknown":
                return '[{"dev":"eth0"}]'
            if failure == "default_route":
                return '[{"gateway":"192.0.2.2"}]'
            return "[]"
        if target == probe.SOURCES[af][0]:
            return '[{"dev":"eth0"}]'
        item = {"dev": "eth1"}
        if target == probe.SOURCES[af][1]:
            if failure != "no_gateway":
                item["gateway"] = probe.SINK[af]
            if failure == "wrong_port":
                item["dev"] = "eth0"
        return json.dumps([item])

    monkeypatch.setattr(probe, "run", fake_run)
    if failure == "none":
        probe.verify_routes()
    else:
        with pytest.raises(probe.Failed, match="routes"):
            probe.verify_routes()
