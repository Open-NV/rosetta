"""Signed image provenance, stage controls and filtered qdisc replay. No guest is launched."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.vyos.qos import bundle, ethernet, isolated, probe, report
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/vyos/qos"


def progress(record, native):
    lines = native.splitlines()
    digest = record["probe_sha256"]
    result = f"start {digest}\nlogin\nshell\nverified\nstarted\n"
    for row in record["cases"]:
        if row["status"] == "incomplete":
            result += f"rejected {row['case']} {row['stage']}\n"
        else:
            n = row["matched_statements"]
            mask = probe.encode(lines[:n], [line.replace("'", "") for line in lines[:n]])
            result += f"observed {row['case']} {mask} {row['qdisc']}\n"
            del lines[:n]
    assert not lines
    return result + record["status"] + "\n"


@pytest.mark.parametrize("trial", [1, 2, 3, 4])
def test_pinned_guest_readback(trial):
    d = CAPTURES / f"trial-{trial}"
    record = json.loads((d / "trial.json").read_text())
    text = (d / "running-readback.set").read_text() if trial >= 2 else ""
    original = trial == 1
    inputs = (
        bundle.ROOT
        / {1: "original.set", 2: "second.set", 3: "candidate.set", 4: "ethernet.set"}[trial]
    )
    assert (d / "candidate.set").read_bytes() == inputs.read_bytes()
    assert record.pop("capture_time_utc").startswith("2026-12-29T" if trial == 4 else "2026-12-28T")
    assert record["probe_sha256"] == hashlib.sha256(bundle.archive(trial=trial)).hexdigest()
    assert record["iso_sha256"] == report.DIGEST and record["minisign_verified"]
    replay, readback = report.decode(
        progress(record, text),
        record["probe_sha256"],
        int(record["status"] != "pass"),
        trial=trial,
    )
    assert replay == record and readback == text
    if original:
        assert record["status"] == "partial"
        assert [r.get("stage") for r in record["cases"]] == ["readback"] * 4
        assert not (d / "running-readback.set").exists()
        return
    if trial == 2:
        assert record["status"] == "partial"
        assert [case.get("qdisc") for case in record["cases"]] == ["cake", "sfq", None, None]
        assert [case.get("stage") for case in record["cases"]] == [
            None,
            None,
            "readback",
            "readback",
        ]
        assert len(text.splitlines()) == 8
    if trial == 3:
        assert record["status"] == "pass"
        assert [case["qdisc"] for case in record["cases"]] == ["cake", "sfq", "prio", "ingress"]
        assert len(text.splitlines()) == 15
        assert parse("vyos", inputs.read_text()) == parse("vyos", text)
    if trial == 4:
        assert record["status"] == "pass"
        assert [(c["interface"], c["qdisc"], c["matched_statements"]) for c in record["cases"]] == [
            ("eth0", "prio", 7),
            ("eth1", "cake", 6),
            ("eth2", "sfq", 3),
        ]
        assert len(text.splitlines()) == 16
        assert parse("vyos", inputs.read_text()) == parse("vyos", text)
    expected = json.loads((d / "expected.json").read_text())
    require_valid(text)
    assert parse("vyos", text) == expected
    assert parse("vyos", translate("vyos", expected)) == expected
    result = check_device("vyos", text).candidate
    # The readback deliberately contains only QoS. The full device must
    # also define the interfaces before any dependency can be cleared.
    assert result.round_trip
    count = {2: 2, 3: 4, 4: 3}[trial]
    assert [(r.code, r.item) for r in result.unresolved] == [
        ("vyos-qos-interface", idx + 1) for idx in range(count)
    ]
    ports = "".join(f"set interfaces ethernet eth{i} description 'LAB-{i}'\n" for i in range(count))
    together = check_device("vyos", ports + text).candidate
    assert together.round_trip and not together.unresolved
    assert together.issues == result.issues
    assert "vyos-qos-qdisc-capacity-and-traffic-review-required" in result.issues


@pytest.mark.parametrize(
    "event,bad",
    [
        ("started\n", ""),
        ("login\n", "login\nlogin\n"),
        ("verified\n", "unknown\n"),
        ("observed cake", "observed priority"),
        ("observed fair", "observed unknown"),
        ("pass\n", "pass\nextra\n"),
        ("observed cake 0", "observed cake 999999"),
        ("observed priority", "rejected priority"),
        (" sfq\n", " cake\n"),
        (" ingress\n", " unknown\n"),
        ("pass\n", "partial\n"),
    ],
)
def test_reject_corrupt_milestones(event, bad):
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    data = f"start {digest}\nlogin\nshell\nverified\nstarted\n"
    for name, _, kind, lo, hi in probe.CASES:
        mask = ",".join(["0"] * (hi - lo))
        data += f"observed {name} {mask} {kind}\n"
    data += "pass\n"
    assert report.decode(data, digest, 0)[1].encode() == probe.RAW
    assert event in data
    with pytest.raises(ValueError):
        report.decode(data.replace(event, bad, 1), digest, 0)


@pytest.mark.parametrize(
    "ingress,lines,kind",
    [
        (False, ["qdisc cake 1: root bandwidth 20Mbit"], "cake"),
        (False, ["qdisc prio 1: root refcnt 2", "qdisc sfq 2: parent 1:1"], "prio"),
        (True, ["qdisc fq_codel 0: root", "qdisc ingress ffff: parent ffff:fff1"], "ingress"),
        (False, ["qdisc unknown 1: root"], "other"),
        (False, ["qdisc sfq 2: parent 1:1"], "missing"),
        (False, ["qdisc cake 1: root", "qdisc sfq 1: root"], "other"),
    ],
)
def test_qdisc_selection(ingress, lines, kind):
    assert probe.qdisc(lines, ingress) == kind


def test_unscheduled_input_cannot_be_replayed(monkeypatch):
    commands = probe.candidate()
    for changed in [
        commands[1:],
        commands + [commands[0]],
        commands + ["set qos policy cake UNPLANNED bandwidth 2mbit"],
    ]:
        with pytest.raises(probe.Failed):
            probe.encode(changed, commands)
    monkeypatch.setattr(probe, "RAW", probe.RAW + b"\n")
    with pytest.raises(probe.Failed):
        probe.candidate()


def test_isolated_selector_does_not_require_the_previous_policy():
    commands = probe.candidate()
    limiter = commands[12:]
    prior = commands[:7]
    bad_group = commands[8:12]
    assert isolated.select(limiter + prior + bad_group, limiter) == "0,0,0"
    for extra in (
        "set qos interface eth3 egress OTHER",
        "set qos policy limiter LAB-LIMIT default exceed drop",
        limiter[0],
    ):
        with pytest.raises(probe.Failed):
            isolated.select(limiter + [extra], limiter)
    with pytest.raises(probe.Failed):
        isolated.select(limiter[:-1], limiter)


def test_historical_inputs_are_not_silently_rewritten():
    first = (bundle.ROOT / "original.set").read_text()
    second = (bundle.ROOT / "second.set").read_text()
    assert first.replace("100ms", "75").replace("1024", "96") == second
    assert second.replace("ip dscp ef", "ip dscp EF") == probe.RAW.decode()
    for invalid in (first, second):
        with pytest.raises(ConfigError):
            parse("vyos", invalid)


def test_ethernet_trial_keeps_later_results_independent_of_failed_commits(monkeypatch):
    commands = ethernet.candidate()
    for mask in range(1, 8):
        expected = []
        for i, (_, _, _, lo, hi) in enumerate(ethernet.CASES):
            if mask & (1 << i):
                expected += commands[lo:hi]
                assert ethernet.group_for(expected) == commands[lo:hi]
    with pytest.raises(probe.Failed):
        ethernet.group_for(["unexpected"])
    monkeypatch.setattr(ethernet, "RAW", ethernet.RAW.replace(b"eth0", b"eth9"))
    with pytest.raises(probe.Failed):
        ethernet.candidate()
