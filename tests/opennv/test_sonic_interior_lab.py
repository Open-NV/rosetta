"""Offline replay for the isolated OSPF6 and IS-IS route loss and recovery trials."""

import datetime as dt
import json
from dataclasses import replace
from pathlib import Path

import pytest

from lab.sonic import frr_lab
from lab.sonic.split import probe
from lab.sonic.split.interior import guest, run
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split

CAP = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/split/interior"
PROTOCOLS = ("ospf6", "isis")


def read(name):
    return json.loads((CAP / name).read_text())


def payload(proto):
    report = read(proto + ".json")
    raw = {
        "phase": "complete",
        "scoped": {
            side: (CAP / f"{proto}-{side}.cfg").read_bytes().decode("ascii") for side in guest.SIDES
        },
    }
    for key in ("initial", "withdrawal", "ipv6_reapplied", "recovery"):
        raw[key] = report[key]
    return raw, report


def test_syntax_attempts_are_separate_and_pinned():
    report = read("syntax.json")
    cases = json.loads((run.BASE / "cases.json").read_text())
    assert report["matched"] is True and report["mode"] == "interior-frr-file-syntax-only"
    assert report["cases_sha256"] == run.HASHES["cases.json"]
    assert report["image_config_id"] == run.IMAGE
    assert not any(
        report[k] for k in ("config_db_applied", "routing_daemons_started", "traffic_generated")
    )
    assert set(report["results"]) == {row["id"] for row in cases}
    assert len(cases) == 28 and sum(row["expect_syntax"] for row in cases) == 19
    assert report["daemons"] == {
        name: {"executable": True, "packaged_setting": "no"} for name in run.DAEMONS.values()
    }
    for case in cases:
        assert probe.accepted(case, report["results"][case["id"]])
        assert case["source"].startswith("https://docs.frrouting.org/") and case["assumption"]
    times = [
        dt.datetime.fromisoformat(read(name + ".json")["captured_utc"])
        for name in ("syntax", *PROTOCOLS)
    ]
    assert times[0] < times[1] < times[2]


@pytest.mark.parametrize("proto", PROTOCOLS)
def test_captured_exchange_and_projection_match_two_independent_inputs(proto):
    raw, report = payload(proto)
    report.pop("captured_utc")
    assert run.check(proto, raw) == report
    assert (
        report["config_db_applied"]
        is report["hardware_tested"]
        is report["normal_startup"]
        is False
    )
    assert report["transit_forwarding_tested"] is False
    assert len(report["initial"]) == (4 if proto == "isis" else 2)
    assert report["initial"] == report["recovery"] == dict.fromkeys(report["verified_paths"], "3/3")
    assert report["withdrawal"] == dict.fromkeys(report["verified_paths"], "unreachable")
    for side in ("red", "blue"):
        start = parse_frr_split((run.BASE / f"{proto}-{side}.cfg").read_text())
        observed = parse_frr_split(raw["scoped"][side])
        if proto == "isis":
            assert start.isis_router.lsp_gen_interval == 2
            assert start.isis_router.lsp_refresh_interval is None
            assert start.isis_router.max_lsp_lifetime is None
            start = replace(
                start,
                isis_router=replace(
                    start.isis_router, lsp_refresh_interval=900, max_lsp_lifetime=1200
                ),
            )
        assert start == observed == parse_frr_split(render_frr_split(observed))


@pytest.mark.parametrize("proto", PROTOCOLS)
@pytest.mark.parametrize(
    "change",
    [
        "peer",
        "port",
        "missing",
        "extra",
        "partial",
        "stale",
        "restore",
        "unreviewed",
        "indented",
        "phase",
        "duplicate",
    ],
)
def test_replay_rejects_corrupt_or_incomplete_observations(proto, change):
    data, _ = payload(proto)
    text = data["scoped"]["red"]
    if change == "peer":
        data["scoped"]["red"] = data["scoped"]["blue"]
    elif change == "port":
        data["scoped"]["red"] = text.replace("Ethernet0", "Ethernet4")
    elif change == "missing":
        del data["initial"]["red-ipv6"]
    elif change == "extra":
        data["recovery"]["unknown"] = "3/3"
    elif change == "partial":
        data["initial"]["blue-ipv6"] = "2/3"
    elif change == "stale":
        data["withdrawal"]["red-ipv6"] = "3/3"
    elif change == "restore":
        data["ipv6_reapplied"] = []
    elif change == "unreviewed":
        data["scoped"]["red"] = "hostname absent\n" + text
    elif change == "indented":
        data["scoped"]["red"] = text + " redistribute connected\n"
    elif change == "phase":
        data["phase"] = "recovery"
    elif change == "duplicate":
        data["scoped"]["red"] = text + text
    with pytest.raises(ValueError):
        run.check(proto, data)


def test_timer_expansion_must_match_the_measured_values():
    data, _ = payload("isis")
    for change in ("refresh-interval 901", "refresh-interval 900 extra"):
        changed = data["scoped"]["red"].replace("refresh-interval 900", change)
        with pytest.raises(ValueError):
            run.check("isis", {**data, "scoped": {**data["scoped"], "red": changed}})


@pytest.mark.parametrize(
    ("proto", "af", "dst", "gateway", "origin"),
    [
        ("ospf6", 6, "2001:db8:2::1", "fe80::2", "ospf"),
        ("isis", 4, "192.0.2.2", "203.0.113.2", "isis"),
        ("isis", 6, "2001:db8:2::1", "fe80::2", "isis"),
    ],
)
def test_kernel_guard_rejects_static_fallback_duplicate_or_default(proto, af, dst, gateway, origin):
    row = {"dst": dst, "gateway": gateway, "dev": "Ethernet0", "protocol": origin}
    assert guest.kernel(proto, [row], "red", af)
    assert not guest.kernel(proto, [], "red", af)
    for extra in (
        row,
        dict(row, dst="default"),
        dict(row, protocol="static"),
        dict(row, gateway="fe80::9"),
        dict(row, dev="Loopback0"),
        dict(row, dst="192.0.2.99"),
    ):
        with pytest.raises(ValueError):
            guest.kernel(proto, [row, extra], "red", af)
    for key, bad in (("dev", "Loopback0"), ("gateway", "fe80::9"), ("protocol", "static")):
        with pytest.raises(ValueError):
            guest.kernel(proto, [dict(row, **{key: bad})], "red", af)


@pytest.mark.parametrize("failure", ("syntax", "ospf6", "isis", None))
def test_trials_stop_at_first_failure_and_never_save_raw_diagnostics(
    tmp_path, monkeypatch, failure
):
    calls = []

    def syntax(**kwargs):
        calls.append("syntax")
        assert kwargs["cases_sha"] == run.HASHES["cases.json"]
        return {**read("syntax.json"), "matched": failure != "syntax"}

    def execute(args, label, timeout):
        proto = args[3]
        assert label == run.LABEL + "." + proto
        assert args == run.inputs(proto) and timeout == 135
        calls.append(proto)
        if proto == failure:
            return {"phase": "recovery", "diagnostic": "private-output"}
        return payload(proto)[0]

    monkeypatch.setattr(probe, "run_profile", syntax)
    monkeypatch.setattr(frr_lab, "execute", execute)
    target = tmp_path / "results"
    if failure is None:
        run.run(target)
        assert len(list(target.iterdir())) == 7
    else:
        with pytest.raises(ValueError):
            run.run(target)
        assert not (target / f"{failure}-blue.cfg").exists()
        if failure != "syntax":
            assert json.loads((target / (failure + ".failed.json")).read_text()) == {
                "phase": "recovery"
            }
    order = ["syntax", *PROTOCOLS]
    assert calls == (order if failure is None else order[: order.index(failure) + 1])


def test_reject_modified_guest_and_foreign_image(monkeypatch, tmp_path):
    (tmp_path / "guest.py").write_text("unreviewed")
    with pytest.raises(ValueError):
        run.inputs("../isis")
    with monkeypatch.context() as m:
        m.setattr(run, "BASE", tmp_path)
        with pytest.raises(ValueError):
            run.inputs("ospf6")
    monkeypatch.setattr(frr_lab, "IMAGE", "other")
    with pytest.raises(ValueError):
        run.inputs("isis")


def test_early_negative_results_remain_distinct():
    failed, short, unrestored = read("exploration.json")["trials"]
    assert failed["vtysh_load_exits"] == [2, 2]
    assert read("syntax.json")["results"][failed["superseded_by"]]["exit"] == 2
    assert short["red_neighbor_observed"] == "Up" and short["remote_host_routes_observed"] == 0
    assert short["icmp_received"] == 0 and short["icmp_transmitted"] == 12
    assert unrestored["remote_hosts_after_link_up"] == 0
