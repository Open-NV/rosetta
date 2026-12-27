from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
EOS_DIR = ROOT / "lab" / "eos"
POLICY_DIR = EOS_DIR / "policy"
sys.path.insert(0, str(POLICY_DIR))
sys.path.insert(0, str(EOS_DIR))
sys.path.insert(0, str(EOS_DIR / "peer"))

import session  # noqa: E402


def _load_policy_worker_namespace():
    base = (EOS_DIR / "peer" / "peer_worker.py").read_text(encoding="utf-8")
    base = base.split('\nif __name__ == "__main__":', 1)[0]
    policy = (POLICY_DIR / "peer_worker.py").read_text(encoding="utf-8")
    policy = policy.split('\nif __name__ == "__main__":', 1)[0]
    namespace: dict[str, object] = {"__name__": "policy_codec_test"}
    exec(compile(base + "\n" + policy, "policy_worker_test", "exec"), namespace)
    return namespace


def test_policy_config_has_exact_synthetic_allowlists_and_neighbor_attachments():
    candidate = [command for command, _mode in session.STEPS]
    assert {command for command in candidate if command in session.EXPECTED} == session.EXPECTED
    assert "ip prefix-list LAB-PEER-IN seq 10 permit 203.0.113.0/25" in candidate
    assert "ip prefix-list LAB-EOS-OUT seq 10 permit 198.51.100.0/25" in candidate
    assert "neighbor 192.0.2.102 route-map LAB-PEER-IN in" in candidate
    assert "neighbor 192.0.2.102 route-map LAB-EOS-OUT out" in candidate
    assert "network 198.51.100.128/25" in candidate
    assert all("password" not in command.lower() for command in candidate)


def test_policy_peer_codec_announces_two_inbound_prefixes_and_withdraws_them():
    ns = _load_policy_worker_namespace()
    make_update_many = ns["make_update_many"]
    make_withdrawals = ns["make_withdrawals"]
    parse_update = ns["parse_update"]
    allowed = "203.0.113.0/25"
    denied = "203.0.113.128/25"

    withdrawn, announced = parse_update(make_update_many([allowed, denied])[19:])
    assert withdrawn == []
    assert set(announced) == {allowed, denied}

    withdrawn, announced = parse_update(make_withdrawals([allowed, denied])[19:])
    assert set(withdrawn) == {allowed, denied}
    assert announced == []


def test_inbound_policy_readback_requires_accepted_route_from_expected_peer():
    spec = importlib.util.spec_from_file_location("eos_policy_invoke", POLICY_DIR / "invoke.py")
    assert spec is not None and spec.loader is not None
    policy_invoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy_invoke)
    accepted = (
        "BGP routing table information for VRF default\n * > 203.0.113.0/25 192.0.2.102 0 64513 i\n"
    )
    denied = "BGP routing table information for VRF default\n * > 203.0.113.128/25 192.0.2.102 0 64513 i\n"
    wrong_peer = (
        "BGP routing table information for VRF default\n * > 203.0.113.0/25 192.0.2.99 0 64513 i\n"
    )
    row, denied_present = policy_invoke.accepted_and_denied(accepted)
    assert row is not None and not denied_present
    row, denied_present = policy_invoke.accepted_and_denied(denied)
    assert row is None and denied_present
    row, denied_present = policy_invoke.accepted_and_denied(wrong_peer)
    assert row is None and not denied_present


def test_withdrawal_requires_live_table_local_route_and_both_peer_routes_absent():
    spec = importlib.util.spec_from_file_location(
        "eos_policy_invoke_withdraw", POLICY_DIR / "invoke.py"
    )
    assert spec is not None and spec.loader is not None
    policy_invoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy_invoke)
    local = (
        "BGP routing table information for VRF default\n"
        " * > 198.51.100.0/25 0.0.0.0 0 64512 i\n"
        " * > 198.51.100.128/25 0.0.0.0 0 64512 i\n"
    )
    assert policy_invoke.post_withdrawal_ok(local)
    assert policy_invoke.local_exports_selected(local)
    assert not policy_invoke.local_exports_selected(
        local.replace("198.51.100.128/25", "198.51.100.130/25")
    )
    assert not policy_invoke.post_withdrawal_ok("BGP routing table information for VRF default\n")
    assert not policy_invoke.post_withdrawal_ok(local + " * > 203.0.113.0/25 192.0.2.102 i\n")
    assert not policy_invoke.post_withdrawal_ok(local + " * > 203.0.113.128/25 192.0.2.102 i\n")


def test_worker_requires_exact_outbound_set_before_reporting_success():
    ns = _load_policy_worker_namespace()
    exact = ns["exact_export_set"]
    allowed = "198.51.100.0/25"
    denied = "198.51.100.128/25"
    assert exact({allowed}, {allowed})
    assert not exact(set(), set())
    assert not exact({allowed}, {allowed, denied})
    assert ns["POLICY_DENIED_OUT"] == denied


def test_policy_runner_is_opt_in_and_keeps_guest_boundary():
    wrapper = (POLICY_DIR / "run.sh").read_text(encoding="utf-8")
    base_runner = (EOS_DIR / "run.sh").read_text(encoding="utf-8")
    assert 'run.sh" policy' in wrapper
    assert "policy/invoke.py" in base_runner
    assert "--network none" in base_runner
    assert "opennv.rosetta.owner=lab-eos" in base_runner


def test_observed_policy_trial_matches_inputs_and_both_directions():
    import json

    folder = ROOT / "fixtures/captures/eos/policy"
    commands = (folder / "candidate.txt").read_text().splitlines()
    assert commands == [command for command, mode in session.STEPS]
    assert (folder / "verified-lines.txt").read_text().splitlines() == sorted(session.EXPECTED)
    report = json.loads((folder / "readback.json").read_text())
    assert report["container_network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    assert report["checks"] == {
        "inbound_allowed_selected_via_peer": True,
        "inbound_denied_absent": True,
        "both_export_candidates_selected_locally": True,
        "outbound_exact_set": ["198.51.100.0/25"],
        "outbound_denied_absent": True,
        "accepted_inbound_absent_after_withdrawal": True,
        "local_allowed_export_still_present": True,
        "local_denied_export_still_present": True,
    }
