from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).parents[2]
PEER_DIR = ROOT / "lab" / "eos" / "peer"
sys.path.insert(0, str(PEER_DIR))

import invoke  # noqa: E402
import peer_worker  # noqa: E402
import prepare  # noqa: E402


def _completed(command: list[str], returncode: int = 0, stdout: str = ""):
    return subprocess.CompletedProcess(command, returncode, stdout, "")


def test_bgp_codec_round_trips_one_synthetic_prefix_and_withdrawal():
    encoded = peer_worker.encode_nlri(peer_worker.LOCAL_PREFIX)
    assert peer_worker.decode_nlri(encoded) == [peer_worker.LOCAL_PREFIX]

    update = peer_worker.make_update(peer_worker.LOCAL_PREFIX)
    withdrawn, announced = peer_worker.parse_update(update[19:])
    assert withdrawn == []
    assert announced == [peer_worker.LOCAL_PREFIX]

    withdrawal = peer_worker.make_withdrawal(peer_worker.LOCAL_PREFIX)
    withdrawn, announced = peer_worker.parse_update(withdrawal[19:])
    assert withdrawn == [peer_worker.LOCAL_PREFIX]
    assert announced == []


def test_open_is_fixed_to_our_documentation_peer_identity():
    wire = peer_worker.make_open(peer_worker.LOCAL_AS, peer_worker.PEER_IP)
    assert wire[18] == 1
    assert peer_worker.parse_open(wire[19:]) == (64513, 90, "192.0.2.102")


def test_eos_readback_requires_the_selected_path_from_our_peer():
    output = """BGP routing table information for VRF default
 *> 203.0.113.0/24 192.0.2.102 0 64513 i
 *  203.0.113.0/24 192.0.2.99 0 64514 i
 *> 198.51.100.0/24 0.0.0.0 0 64512 i
"""
    assert invoke.peer_best_row(output) == "*> 203.0.113.0/24 192.0.2.102 0 64513 i"
    assert len(invoke.best_route_rows(output, peer_worker.EOS_PREFIX)) == 1


def test_eos_detailed_route_readback_is_filtered_to_header_hop_and_best_path():
    output = """BGP routing table entry for 203.0.113.0/24
 Paths: 1 available
  64513
  192.0.2.102 from 192.0.2.102 (192.0.2.102)
  Origin IGP, metric 0, localpref 100
  valid, external, best
"""
    selected = invoke.peer_best_row(output)
    assert selected == (
        "BGP routing table entry for 203.0.113.0/24\n"
        "192.0.2.102 from 192.0.2.102 (192.0.2.102)\n"
        "valid, external, best"
    )
    assert (
        invoke.selected_route_readback(output.replace("best", "valid"), peer_worker.LOCAL_PREFIX)
        is None
    )


def test_detailed_readback_does_not_join_a_peer_hop_to_another_path_best_marker():
    output = """BGP routing table entry for 203.0.113.0/24
 Paths: 2 available
  64513
  192.0.2.102 from 192.0.2.102 (192.0.2.102)
  valid, external, not best
  64514
  192.0.2.99 from 192.0.2.99 (192.0.2.99)
  valid, external, best
"""
    assert invoke.peer_best_row(output) is None
    assert not invoke._affirmative_best_line("No best path is available")
    assert not invoke._affirmative_best_line("valid, external, not selected as best")


def test_cli_response_guard_accepts_table_result_but_rejects_cli_error():
    valid = "BGP routing table entry for 203.0.113.0/24\nNo paths available\n"
    invalid = "Invalid command: show ip bgp 203.0.113.0/24\n"
    assert invoke.valid_eos_response(valid, peer_worker.LOCAL_PREFIX)
    assert not invoke.valid_eos_response(invalid, peer_worker.LOCAL_PREFIX)


def test_event_reader_keeps_back_to_back_buffered_milestones():
    read_fd, write_fd = os.pipe()
    stream = os.fdopen(read_fd, "rb", buffering=0)

    class FakeProcess:
        stdout = stream

        @staticmethod
        def poll():
            return None

    try:
        os.write(write_fd, b"EVENT bgp_established\nEVENT peer_prefix_sent\n")
        reader = invoke.EventReader(FakeProcess())
        assert reader.line(1) == "EVENT bgp_established"
        assert reader.line(1) == "EVENT peer_prefix_sent"
    finally:
        stream.close()
        os.close(write_fd)


def test_evidence_is_private_and_contains_only_supplied_sanitized_rows(tmp_path, monkeypatch):
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path / "eos-cache"))
    evidence_path = invoke.save_evidence({"peer_route": "*> 203.0.113.0/24 192.0.2.102"})
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert evidence_path.stat().st_mode & 0o777 == 0o600
    assert evidence["sanitized_eos_readback"] == {"peer_route": "*> 203.0.113.0/24 192.0.2.102"}
    assert evidence["raw_cli_output_retained"] is False


def test_namespace_setup_moves_only_peer_endpoint_and_checks_state():
    outputs = [
        _completed([], stdout="/opennv-rosetta-lab|none|lab-eos\n"),
        _completed([], stdout=""),
        _completed([], stdout="4: labdata0: <BROADCAST,UP> mtu 1500\n"),
        _completed([], stdout="4: labdata0 inet 192.0.2.102/30 scope global labdata0\n"),
        *[_completed([]) for _ in range(6)],
        _completed([], stdout="7: labdata0 inet 192.0.2.102/30 scope global labdata0\n"),
        _completed([], stdout="7: labdata0: <BROADCAST,UP,LOWER_UP> mtu 1500\n"),
    ]
    with patch.object(prepare, "_run", side_effect=outputs) as command:
        prepare.prepare("owned-id")

    calls = [entry.args[0] for entry in command.call_args_list]
    assert calls[0][0:2] == ["docker", "inspect"]
    assert calls[1] == ["docker", "exec", "owned-id", "ip", "netns", "list"]
    assert calls[2] == ["docker", "exec", "owned-id", "ip", "-o", "link", "show", "dev", "labdata0"]
    assert calls[3] == [
        "docker",
        "exec",
        "owned-id",
        "ip",
        "-4",
        "-o",
        "addr",
        "show",
        "dev",
        "labdata0",
    ]
    assert [
        "docker",
        "exec",
        "owned-id",
        "ip",
        "addr",
        "del",
        "192.0.2.102/30",
        "dev",
        "labdata0",
    ] in calls
    assert ["docker", "exec", "owned-id", "ip", "netns", "add", "rosetta-peer"] in calls
    assert [
        "docker",
        "exec",
        "owned-id",
        "ip",
        "link",
        "set",
        "dev",
        "labdata0",
        "netns",
        "rosetta-peer",
    ] in calls
    assert [
        "docker",
        "exec",
        "owned-id",
        "ip",
        "-n",
        "rosetta-peer",
        "addr",
        "add",
        "192.0.2.102/30",
        "dev",
        "labdata0",
    ] in calls


def test_peer_launcher_checks_owned_network_none_guest_and_endpoint():
    responses = [
        _completed([], stdout="/opennv-rosetta-lab|none|lab-eos\n"),
        _completed([], stdout="rosetta-peer (id: 0)\n"),
        _completed([], stdout="7: labdata0 inet 192.0.2.102/30 scope global\n"),
        _completed([], stdout="7: labdata0: <BROADCAST,UP,LOWER_UP> mtu 1500\n"),
    ]
    with patch.object(invoke, "docker", side_effect=responses) as command:
        invoke.verify_container("owned-id")
    assert command.call_count == 4


@pytest.mark.parametrize(
    "identity",
    [
        "/other|none|lab-eos\n",
        "/opennv-rosetta-lab|bridge|lab-eos\n",
        "/opennv-rosetta-lab|none|not-lab-eos\n",
    ],
)
def test_peer_launcher_refuses_wrong_guest_boundary(identity):
    with patch.object(invoke, "docker", return_value=_completed([], stdout=identity)) as command:
        with pytest.raises(invoke.CheckError):
            invoke.verify_container("container-id")
    assert command.call_count == 1


@pytest.mark.parametrize(
    "responses",
    [
        [_completed([], stdout="/other|none|lab-eos\n")],
        [
            _completed([], stdout="/opennv-rosetta-lab|bridge|lab-eos\n"),
        ],
        [
            _completed([], stdout="/opennv-rosetta-lab|none|lab-eos\n"),
            _completed([], stdout="rosetta-peer (id: 0)\n"),
        ],
        [
            _completed([], stdout="/opennv-rosetta-lab|none|lab-eos\n"),
            _completed([]),
            _completed([], returncode=1),
        ],
        [
            _completed([], stdout="/opennv-rosetta-lab|none|lab-eos\n"),
            _completed([]),
            _completed([], stdout="4: labdata0: <BROADCAST,UP> mtu 1500\n"),
            _completed([], stdout="4: labdata0 inet 192.0.2.99/30 scope global labdata0\n"),
        ],
    ],
)
def test_namespace_setup_refuses_mismatched_or_incomplete_boundaries(responses):
    with patch.object(prepare, "_run", side_effect=responses) as command:
        with pytest.raises(prepare.SetupError):
            prepare.prepare("container-id")
    assert not any(entry.args[0][3:6] == ["ip", "netns", "add"] for entry in command.call_args_list)
    assert not any(entry.args[0][3:6] == ["ip", "addr", "del"] for entry in command.call_args_list)


def test_runner_help_exposes_peer_as_opt_in_mode_without_starting_docker():
    result = subprocess.run(
        ["bash", str(ROOT / "lab" / "eos" / "run.sh"), "help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "peer     run routing mode" in result.stdout


def test_sanitized_peer_failure_messages():
    assert invoke.worker_outcome(b"ERROR EOS rejected the BGP OPEN") == "OPEN rejected"
    assert invoke.worker_outcome(b"Traceback RESTRICTED") == "unclassified failure"
    assert "RESTRICTED" not in invoke.worker_outcome(b"SyntaxError RESTRICTED")


def test_guest_namespace_exec_requires_address_probe():
    with patch.object(
        invoke, "docker", side_effect=[_completed([], 1), _completed([], 0, "peer-address-ok")]
    ):
        cmd = invoke.peer_command("owned", "print(1)")
        assert cmd[0:4] == ["docker", "exec", "-i", "owned"]
        assert "--net=/run/netns/rosetta-peer" in cmd
        assert cmd[-3:] == ["python3", "-c", "print(1)"]
    with patch.object(invoke, "docker", return_value=_completed([], 1)):
        with pytest.raises(invoke.CheckError):
            invoke.peer_command("owned", "print(1)")


def test_withdrawal_needs_a_live_table_and_absent_peer_row():
    header = "BGP routing table information for VRF default\n"
    local = " * >    198.51.100.0/24 0.0.0.0 - - 0 i\n"
    learned = " * >Ec  203.0.113.0/24 192.0.2.102 - 100 0 64513 i\n"
    assert invoke.confirmed_withdrawal(header + local)
    assert not invoke.confirmed_withdrawal(header)
    assert not invoke.confirmed_withdrawal(header + local + learned)
    assert not invoke.confirmed_withdrawal(header + local + learned.replace(">Ec", "   "))
    assert not invoke.confirmed_withdrawal(header + local + "Invalid command")
    assert invoke.peer_best_row(header + local + learned) == learned.strip()


def test_saved_peer_trial_matches_routing_candidate_and_live_table_rows():
    from hashlib import sha256

    eos = ROOT / "fixtures" / "captures" / "eos"
    evidence = json.loads((eos / "peer" / "readback.json").read_text())
    candidate = (eos / "routing" / "candidate.txt").read_bytes()
    assert (
        sha256(candidate).hexdigest()
        == "6361f4a42fe23887e128972af2ec4692cfd415272b9cdae6b0acc95442cb756a"
    )
    assert evidence["container_network_mode"] == "none"
    assert evidence["bgp_peer"] == {
        "eos": "192.0.2.101",
        "peer": "192.0.2.102",
        "remote_as": 64512,
        "local_as": 64513,
    }
    assert evidence["vrf"] == "default"
    rows = evidence["sanitized_eos_readback"]
    learned = rows["peer_learned_prefix"]
    advertised = rows["eos_advertised_prefix"]
    assert invoke.peer_best_row(learned) == learned
    assert invoke.selected_route_readback(advertised, "198.51.100.0/24") == advertised
    assert rows["peer_prefix_after_withdrawal"] == "no best BGP route for 203.0.113.0/24"
    assert not invoke.confirmed_withdrawal(rows["peer_prefix_after_withdrawal"])
    assert evidence["raw_cli_output_retained"] is False
