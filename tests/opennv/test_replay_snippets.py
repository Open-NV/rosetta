import json
from pathlib import Path

import pytest

from tools.replay_snippets import main, replay, select

ROOT = Path(__file__).resolve().parents[2]


def test_inventory_feature_selects_all_netconf_sources():
    cases = select(ROOT, ["NETCONF"], [], [])
    assert {(case["platform"], case["id"]) for case in cases}
    assert {case["collection"] for case in cases} == {"typed", "research"}


def test_legacy_fixture_feature_and_inventory_feature_replay():
    static = select(ROOT, ["routing-static"], [], [])
    assert static
    assert all(case["id"] for case in static)
    speed = select(ROOT, ["Port speed and duplex"], [], [])
    assert speed
    assert {case["platform"] for case in speed} == {
        "ios",
        "iosxe",
        "iosxe_sdwan",
        "nxos",
        "iosxr",
        "eos",
        "sonic",
        "vyos",
    }
    static_routes = select(ROOT, ["Static routes"], [], [])
    assert {case["platform"] for case in static_routes} == {
        "ios",
        "iosxe",
        "iosxe_sdwan",
        "nxos",
        "iosxr",
        "eos",
        "sonic",
        "vyos",
    }


def test_typed_vector_replays_with_normalized_model():
    case = next(case for case in select(ROOT, ["NETCONF"], [], []) if case["id"] == "netconf-ssh")
    assert replay(case) == []


def test_selection_rejects_unknown_id_and_empty_match():
    with pytest.raises(ValueError, match="unknown case ID"):
        select(ROOT, [], ["not-a-case"], [])
    with pytest.raises(ValueError, match="matched no"):
        select(ROOT, ["NETCONF", "not-a-feature"], [], [])
    with pytest.raises(ValueError, match="unknown case ID"):
        select(ROOT, ["NETCONF"], ["ios-static-route"], ["ios"])


def test_shared_ids_respect_platform_and_overlapping_filters():
    cases = select(ROOT, ["NETCONF", "NETCONF"], ["netconf-ssh"], ["ios"])
    assert [(c["platform"], c["id"]) for c in cases] == [("ios", "netconf-ssh")]
    cases[0]["expected"] = {}
    assert replay(cases[0]) == ["typed-model"]


def test_replay_distinguishes_partial_and_hardware_cases(capsys):
    assert (
        main(
            [
                "--case-id",
                "iosxr-system-clock-ntp",
                "--case-id",
                "ios-aaa-radius-server",
                "--case-id",
                "ios-ie4000-peer-clock",
            ]
        )
        == 0
    )
    assert "OK=1 MISMATCH=0 CANDIDATE-ONLY=1 INSPECT-ONLY=1" in capsys.readouterr().out


def test_all_uses_the_same_inventory_for_every_platform(monkeypatch):
    from tools import replay_snippets

    def collect(root, features, ids, platforms):
        assert not features and not ids
        assert set(platforms) == set(replay_snippets.PLATFORMS)
        return []

    monkeypatch.setattr(replay_snippets, "select", collect)
    assert main(["--all"]) == 0
    with pytest.raises(SystemExit):
        main(["--all", "--feature", "NETCONF"])


def test_distribution_cases_select_by_feature_case_id_and_sonic_platform():
    ospfv3 = select(ROOT, ["OSPFv3"], [], [])
    assert {case["id"] for case in ospfv3 if case["collection"] == "distribution"} == {
        case["id"]
        for case in select(ROOT, ["OSPFv3"], [], ["sonic"])
        if case["collection"] == "distribution"
    }
    red = select(ROOT, [], ["sonic-dell-ospfv3-red"], [])
    assert len(red) == 1 and red[0]["collection"] == "distribution"
    sonic = select(ROOT, [], [], ["sonic"])
    files = list((ROOT / "fixtures/distribution").glob("sonic-*.json"))
    ids = {case["id"] for f in files for case in json.loads(f.read_bytes())}
    assert {
        case["distribution_file"] for case in sonic if case["collection"] == "distribution"
    } == {path.stem for path in files}
    assert {c["id"] for c in sonic if c["collection"] == "distribution"} == ids
    from opennv_rosetta import PLATFORMS

    all_platforms = select(ROOT, [], [], list(PLATFORMS))
    assert {case["id"] for case in all_platforms if case["collection"] == "distribution"} == ids


def test_distribution_replay_checks_typed_model_and_render_roundtrip():
    cases = select(ROOT, ["OSPFv3"], [], ["sonic"])
    assert len(cases) == 21
    assert all(replay(case) == [] for case in cases)
    cases[0]["expected"] = {}
    assert replay(cases[0]) == ["typed-model"]


def test_distribution_selection_rejects_unknown_profile(monkeypatch):
    from tools import replay_snippets

    original = replay_snippets.json.loads

    def altered(payload):
        result = original(payload)
        if (
            isinstance(result, list)
            and result
            and result[0].get("id") == "sonic-dell-ospfv3-router-id-default"
        ):
            result[0]["profile"] = "unknown-profile"
        return result

    monkeypatch.setattr(replay_snippets.json, "loads", altered)
    with pytest.raises(ValueError, match="unknown distribution profile"):
        select(ROOT, ["OSPFv3"], [], ["sonic"])


def test_distribution_mismatch_affects_exit_code_and_counts(monkeypatch, capsys):
    from tools import replay_snippets

    case = select(ROOT, [], ["sonic-dell-ospfv3-red"], [])[0]
    case["expected"] = {}
    monkeypatch.setattr(replay_snippets, "select", lambda *args: [case])
    assert main(["--case-id", case["id"], "--jobs", "1"]) == 1
    output = capsys.readouterr().out
    assert "replayed 0 snippets:" in output
    assert "replayed 1 distribution snippets: OK=0 MISMATCH=1" in output
    assert "sonic/sonic-dell-ospfv3-red=typed-model" in output


def test_named_sessions_are_independent_of_persistent_examples(monkeypatch, capsys):
    from tools import replay_snippets

    cases = select(ROOT, ["Configuration transactions"], [], ["eos"])
    sessions = [c for c in cases if c["collection"] == "sessions"]
    assert len(sessions) == 18
    assert all(replay(c) == [] for c in sessions)
    (case,) = select(ROOT, [], ["eos-session-expiry"], [])
    assert case["expected"]["follow_up"] is None
    case["expected"]["follow_up"] = "commit"
    assert replay(case) == ["typed-model"]
    monkeypatch.setattr(replay_snippets, "select", lambda *args: [case])
    assert main(["--case-id", case["id"], "--jobs", "1"]) == 1
    assert "replayed 1 session snippets: OK=0 MISMATCH=1" in capsys.readouterr().out


def test_workflow_checks_fail_even_when_the_ordinary_syntax_fingerprint_matches(monkeypatch):
    from tools import case_review

    cases = select(
        ROOT, ["Configuration transactions", "Packet capture", "Central data policy"], [], []
    )
    workflows = [c for c in cases if c.get("workflow")]
    assert len({(c["platform"], c["workflow"]) for c in workflows}) == 8
    assert {c["workflow"] for c in workflows} == {
        "SD-WAN transaction",
        "XR transaction",
        "Change marker",
        "Capture setup",
        "Controller policy",
    }
    assert all(replay(case) == [] for case in workflows)
    monkeypatch.setattr(case_review, "check_special", lambda *_: "")
    assert replay(workflows[0]) == ["workflow-type"]

    def reject(*args):
        raise ValueError("synthetic failure")

    monkeypatch.setattr(case_review, "check_special", reject)
    assert replay(workflows[0]) == ["workflow-check"]
