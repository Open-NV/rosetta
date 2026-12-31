"""Test the translated IPv6 exchange and synthetic traffic checks without Docker."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.ipv6 import datagrams, invoke, restart, session
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]


def test_ipv6_transport_uses_the_same_import_and_export_filters_across_profiles():
    data, rendered = restart.candidate()
    assert restart.SOURCE == BASE / "examples/iosxe-bgp-ipv6-filters.cfg"
    for platform in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos"):
        model = from_openconfig(data, platform=platform)
        assert not check_references(model)
        cli = translate(platform, model)
        assert to_openconfig(parse(platform, cli), platform=platform) == data
        if platform == "eos":
            assert cli == rendered
    for platform in ("vyos", "sonic", "iosxr"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=platform)


def test_only_the_reviewed_translation_can_be_submitted():
    _, rendered = restart.candidate()
    with pytest.raises(CampaignError):
        list(restart.plan(rendered.replace("deny 10", "permit 10")))
    plan = list(restart.plan(rendered))
    assert plan[-3:] == [
        ("network 2001:db8:210::/64", "bgp-af"),
        ("network 2001:db8:211::/64", "bgp-af"),
        ("end", "exec"),
    ]
    assert ("neighbor 2001:db8:1::2 route-map FROM-PARTNER-V6 in", "bgp-af") in plan
    assert ("neighbor 2001:db8:1::2 route-map TO-PARTNER-V6 out", "bgp-af") in plan
    assert ("route-map FROM-PARTNER-V6 deny 10", "route-map") in plan
    assert ("seq 10 permit 2001:db8:111::/48 le 128", "ipv6-pfx") in plan


@pytest.mark.parametrize("removed", (False, True))
def test_scoped_capture_filters_unrelated_commands_and_detects_policy_changes(removed):
    _, rendered = restart.candidate()
    source = restart.peer_config(rendered, removed)
    raw = "hostname OUTSIDE\n" + source + "interface Ethernet9\n description IGNORED\nend\n"
    captured = restart.extract(raw, rendered, removed)
    assert "OUTSIDE" not in captured and "IGNORED" not in captured
    assert restart.model(captured) == restart.model(source)
    with pytest.raises((CampaignError, ConfigError)):
        restart.extract(raw, rendered, not removed)
    for invalid in (
        raw.replace("deny 10", "permit 10"),
        raw.replace("PARTNER-V6 in", "PARTNER-V6 out"),
        raw.replace("prefix-list BLOCKED-V6\n!", "prefix-list LOCAL-V6\n!"),
        raw.replace("ge 64 le 72", "ge 64 le 74"),
        raw.replace("  neighbor 2001:db8:1::2 route-map TO-PARTNER-V6 out\n", ""),
    ):
        assert invalid != raw
        with pytest.raises((CampaignError, ConfigError)):
            restart.extract(invalid, rendered, removed)
    network = parse("eos", captured)[ROOT]["routing"]["bgp"]["afi-safi"][0]["network"]
    assert ("2001:db8:210::/64" in network) == (not removed)


@pytest.mark.parametrize("active", (False, True))
def test_missing_controls_and_leaks_never_pass(active):
    counts = {"connected": 8, "accepted": 8 if active else 0, "denied": 0}
    assert restart.passed(counts, active)
    assert not restart.passed(counts, not active)
    for key in counts:
        assert not restart.passed({**counts, key: 1}, active)
    assert not restart.passed({**counts, "connected": 0}, active)
    assert not restart.passed({**counts, "denied": 8}, active)
    markers = {
        datagrams.marker(stage, name, i)
        for stage in ("before", "removed", "restored", "removed-again")
        for name in datagrams.TARGETS
        for i in range(datagrams.COUNT)
    }
    assert len(markers) == 96


def replay_exchange(directory, rendered, expected):
    for view in ("startup", "running", "startup-withdrawn", "running-withdrawn"):
        raw = (directory / (view + ".cfg")).read_text()
        removed = view == "running-withdrawn"
        assert restart.extract(raw, rendered, removed) == raw
        assert restart.model(raw) == restart.model(restart.peer_config(rendered, removed))
        assert restart.model(raw) == expected[removed]
    steps = (directory / "withdraw-candidate.txt").read_text().splitlines()
    assert steps == [cmd for cmd, _ in session.WITHDRAW_STEPS]
    observed = json.loads((directory / "readback.json").read_text())
    report = invoke.make_report(observed["observed_bgp_table"])
    report["captured_utc"] = observed["captured_utc"]
    assert observed == report
    assert observed["checks"]["eos_mp_reach_exact_ever_announced"] == ["2001:db8:210::/64"]
    assert observed["checks"]["eos_mp_unreach_exact_observed_after_checkpoint"] == [
        "2001:db8:210::/64"
    ]
    assert observed["observed_bgp_table"]["initial"]["2001:db8:110::/64"]["via_pinned_peer"]
    assert not observed["observed_bgp_table"]["initial"]["2001:db8:111::/64"]["present"]
    return datetime.fromisoformat(observed["captured_utc"])


def replay_trial(directory, *, complete):
    meta = json.loads((directory / "provenance.json").read_text())
    assert meta["resources"]["cpus"] == 1
    assert meta["resources"]["network"] == "none"
    assert meta["resources"]["mounts"] == 0
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["artifacts"] == {
        path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in directory.rglob("*")
        if path.is_file() and path.name != "provenance.json"
    }
    data, rendered = restart.candidate()
    assert rendered == (directory / "translated.cfg").read_text()
    assert data == json.loads((directory / "openconfig.json").read_text())
    submitted = (directory / "submitted.txt").read_text().splitlines()
    assert submitted == [cmd for cmd, _ in restart.plan(rendered)]
    expected = {flag: restart.model(restart.peer_config(rendered, flag)) for flag in (True, False)}
    before = replay_exchange(directory / "before", rendered, expected)
    progress = json.loads((directory / "progress.json").read_text())
    first, second = map(datetime.fromisoformat, progress["boot"])
    end = datetime.fromisoformat(meta["finished_utc"])
    assert datetime.fromisoformat(meta["started_utc"]) <= first < before < second < end
    assert progress["complete"] is complete
    if complete:
        restored = replay_exchange(directory / "restored", rendered, expected)
        assert second < restored and restored.replace(microsecond=0) <= end
        assert set(progress["traffic"]) == {"before", "removed", "restored", "removed-again"}
        assert meta["exit_code"] == 0
    else:
        assert not (directory / "restored/readback.json").exists()
        assert meta["exit_code"] != 0
        assert set(progress["traffic"]) == {"before", "removed"}
    return progress


CAPTURE = BASE / "fixtures/captures/eos/ipv6-filter-restart"


def test_first_trial_did_not_prove_delivery_or_restoration():
    result = replay_trial(CAPTURE / "trial-1", complete=False)
    for counts in result["traffic"].values():
        assert counts == {"connected": 0, "accepted": 0, "denied": 0}
        assert not restart.passed(counts, False)


def test_wait_for_actual_policy_even_if_cli_already_responds(tmp_path, monkeypatch):
    from types import SimpleNamespace

    _, rendered = restart.candidate()
    full = "hostname " + session.HOSTNAME + "\n" + restart.peer_config(rendered, False)
    stale = "hostname " + session.HOSTNAME + "\n" + restart.peer_config(rendered, True)
    replies = iter([full, "hostname startup\n", full, stale, full, full])
    calls = []

    def query(args, **kwargs):
        calls.append(args[-1])
        return SimpleNamespace(stdout=next(replies), returncode=0)

    monkeypatch.setattr(restart, "verify", lambda _: None)
    monkeypatch.setattr(restart.subprocess, "run", query)
    monkeypatch.setattr(restart.time, "sleep", lambda _: None)
    restart.await_restore("lab", tmp_path, rendered)
    assert calls == ["show startup-config", "show running-config"] * 3
    history = json.loads((tmp_path / "readiness.json").read_text())
    assert [row["running_filters"] for row in history] == [False, False, True]
    assert [row["running_hostname"] for row in history] == [False, True, True]
    assert "2001:db8" not in (tmp_path / "readiness.json").read_text()


def test_checksum_probe_is_scoped_to_directly_connected_target(monkeypatch):
    sent = []

    class Sender:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def bind(self, address):
            assert address == (datagrams.SOURCE, datagrams.PORT)

        def setsockopt(self, level, option, value):
            assert (level, option, value) == (
                datagrams.socket.IPPROTO_IPV6,
                datagrams.socket.IPV6_UNICAST_HOPS,
                42,
            )

        def sendto(self, message, target):
            sent.append((message, target))
            return len(message)

    monkeypatch.setattr(datagrams.socket, "socket", lambda *args: Sender())
    monkeypatch.setattr(datagrams.time, "sleep", lambda _: None)
    datagrams.send("control")
    assert sent == [
        (datagrams.marker("control", "connected", n), ("2001:db8:1::2", datagrams.PORT))
        for n in range(-3, 8)
    ]


def test_prompt_is_only_used_for_mode_checks():
    class Cli:
        configured = "hostname " + session.HOSTNAME
        prompt = "temporary#"

        def wait_prompt(self, timeout):
            return self.prompt, ""

        def command(self, text, mode, name):
            assert mode == "exec" and name + "#" == self.prompt
            assert text in {"terminal length 0", "show running-config"}
            return self.configured

    cli = Cli()
    assert invoke.checked_prompt(cli, 5) == "temporary"
    cli.prompt = session.HOSTNAME + "#"
    for invalid in (
        "",
        "hostname other",
        "description hostname " + session.HOSTNAME,
        "hostname other\nhostname " + session.HOSTNAME,
    ):
        cli.configured = invalid
        with pytest.raises(invoke.peer.CheckError):
            invoke.checked_prompt(cli, 5)
    cli.configured = "hostname " + session.HOSTNAME
    for prompt in ("router>", "host(config)#", "#", "two words#"):
        cli.prompt = prompt
        with pytest.raises(invoke.peer.CheckError):
            invoke.checked_prompt(cli, 5)


def assert_restored_config(path):
    history = json.loads((path / "restored/readiness.json").read_text())
    assert history[-1] == {
        "startup_hostname": True,
        "startup_filters": True,
        "running_hostname": True,
        "running_filters": True,
    }


def assert_sender_check(directory):
    control = json.loads((directory / "sender.json").read_text())
    assert control["initial"] == {"tx_offload": "on", "received": 0, "bad_checksums": 11}
    assert control["software"] == {"tx_offload": "off", "received": 8, "bad_checksums": 0}


def test_second_trial_separates_configuration_recovery_from_live_peer_evidence():
    directory = CAPTURE / "trial-2"
    progress = replay_trial(directory, complete=False)
    assert_restored_config(directory)
    assert_sender_check(directory / "before")
    assert restart.passed(progress["traffic"]["before"], True)
    assert restart.passed(progress["traffic"]["removed"], False)
    assert "restored" not in progress["traffic"]


def test_restore_retries_both_views_after_a_slow_command(tmp_path, monkeypatch):
    _, rendered = restart.candidate()
    valid = "hostname " + session.HOSTNAME + "\n" + restart.peer_config(rendered, False)
    queries = []

    def command(args, **kwargs):
        queries.append(args[-1])
        if len(queries) == 2:
            raise restart.subprocess.TimeoutExpired(args, kwargs["timeout"], output=valid)
        return restart.subprocess.CompletedProcess(args, 0, stdout=valid)

    monkeypatch.setattr(restart, "verify", lambda cid: None)
    monkeypatch.setattr(restart.subprocess, "run", command)
    monkeypatch.setattr(restart.time, "sleep", lambda seconds: None)
    restart.await_restore("guest", tmp_path, rendered)
    assert queries == ["show startup-config", "show running-config"] * 2
    first, second = json.loads((tmp_path / "readiness.json").read_text())
    assert first["running_responded"] is False
    assert "running_filters" not in first
    assert len(second) == 4 and all(second.values())


def test_third_trial_has_no_recovery_result_after_the_read_timeout():
    directory = CAPTURE / "trial-3"
    progress = replay_trial(directory, complete=False)
    assert_sender_check(directory / "before")
    assert restart.passed(progress["traffic"]["before"], True)
    assert restart.passed(progress["traffic"]["removed"], False)
    assert not (directory / "restored/readiness.json").exists()
    assert progress["prompt_matches_hostname"] == {"before": True, "removed": True}


def test_restore_never_counts_a_partial_timeout_as_success(tmp_path, monkeypatch):
    _, rendered = restart.candidate()
    valid = "hostname " + session.HOSTNAME + "\n" + restart.peer_config(rendered, False)

    def timeout(args, **kwargs):
        raise restart.subprocess.TimeoutExpired(args, kwargs["timeout"], output=valid)

    monkeypatch.setattr(restart, "verify", lambda cid: None)
    monkeypatch.setattr(restart.subprocess, "run", timeout)
    monkeypatch.setattr(restart.time, "sleep", lambda seconds: None)
    with pytest.raises(CampaignError, match="Did not observe saved IPv6 settings"):
        restart.await_restore("guest", tmp_path, rendered)
    history = json.loads((tmp_path / "readiness.json").read_text())
    assert history == [{"startup_responded": False}] * 25


def test_restored_peer_and_packets_match_the_first_boot():
    directory = CAPTURE / "trial-4"
    progress = replay_trial(directory, complete=True)
    assert_restored_config(directory)
    for boot in ("before", "restored"):
        assert_sender_check(directory / boot)
    for stage in ("before", "removed", "restored", "removed-again"):
        assert restart.passed(progress["traffic"][stage], stage in {"before", "restored"})
    assert set(progress["prompt_matches_hostname"]) == set(progress["traffic"])
