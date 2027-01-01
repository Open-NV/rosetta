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
