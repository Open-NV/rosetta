import subprocess
import sys

import pytest

from lab.c8000v import replay_bfd


def sample(statuses=None, observations=None):
    statuses = statuses or {}
    observations = observations or {}
    lines = [replay_bfd.MARKER]
    for row_id, parent, command in replay_bfd.rows():
        status = statuses.get(row_id, "accepted")
        baseline, first, repeat = observations.get(row_id, (False, True, True))
        if row_id.endswith("header"):
            baseline = True
        if row_id == "gi1-redirects":
            status = statuses.get(row_id, "preexisting")
            baseline, first, repeat = observations.get(row_id, (True, True, True))
        lines.append(f"{row_id}|{status}|{int(baseline)}|{int(first)}|{int(repeat)}")
    return ("\n".join(lines) + "\n").encode("ascii")


def test_fixed_plan_is_two_ethernet_ports_and_no_activation_commands():
    rows = replay_bfd.rows()
    assert [row[0] for row in rows] == [
        "gi1-header",
        "gi1-address",
        "gi1-redirects",
        "gi1-interval",
        "gi1-echo",
        "gi2-header",
        "gi2-address",
        "gi2-redirects",
        "gi2-interval",
        "gi2-echo",
    ]
    commands = [command for _, _, command in rows]
    assert "ip address 192.0.2.2 255.255.255.252" in commands
    assert "ip address 203.0.113.1 255.255.255.0" in commands
    assert commands.count("no ip redirects") == 2
    assert commands.count("bfd echo") == 1
    assert commands.count("no bfd echo") == 1
    assert not any(
        command in {"no shutdown", "router ospf 10", "router rip", "router eigrp 64512"}
        for command in commands
    )


def test_runner_uses_baseline_and_two_independent_post_reads_without_raw_capture():
    source = replay_bfd.SOURCE.with_name("run-c8000v-bfd.exp").read_text()
    assert source.count("fixed_read baseline BFD") == 1
    assert source.count("fixed_read first BFD") == 1
    assert source.count("fixed_read repeat BFD") == 1
    assert "handoff_command" in source
    assert "ROSETTA-C8000V BFD projection v1" in source
    assert "show running-config\r" not in source
    assert "catch {send" not in source


def test_stable_report_preserves_preexisting_prerequisite_and_command_states():
    outcomes, statuses = replay_bfd.verify(sample())
    assert outcomes["gi1-header"] == "observed-stable"
    assert outcomes["gi1-redirects"] == "preexisting-stable"
    assert outcomes["gi1-echo"] == "observed-stable"
    assert statuses["gi2-echo"] == "accepted"


def test_cli_rejection_is_reported_without_claiming_feature_unsupported():
    statuses = {"gi2-echo": "rejected"}
    observations = {"gi2-echo": (False, False, False)}
    outcomes, _ = replay_bfd.verify(sample(statuses, observations))
    assert outcomes["gi2-echo"] == "rejected"

    observations["gi2-echo"] = (False, True, True)
    outcomes, _ = replay_bfd.verify(sample(statuses, observations))
    assert outcomes["gi2-echo"] == "rejected-observed"


def test_accepted_default_echo_without_readback_stays_unconfirmed():
    outcomes, _ = replay_bfd.verify(sample(observations={"gi2-echo": (False, False, False)}))
    assert outcomes["gi2-echo"] == "accepted-unobserved"


def test_failed_interface_header_blocks_only_its_children():
    statuses = {"gi1-header": "rejected"}
    for row_id in ("gi1-address", "gi1-redirects", "gi1-interval", "gi1-echo"):
        statuses[row_id] = "parent-rejected"
    observations = {row_id: (False, False, False) for row_id in statuses if row_id != "gi1-header"}
    outcomes, _ = replay_bfd.verify(sample(statuses, observations))
    assert outcomes["gi1-header"] == "rejected-observed"
    assert outcomes["gi1-echo"] == "parent-rejected"
    assert outcomes["gi2-echo"] == "observed-stable"


@pytest.mark.parametrize("port", ["gi1", "gi2"])
@pytest.mark.parametrize("bits", ["0|1|1", "1|0|1", "1|1|0", "1|0|0"])
def test_replay_requires_the_same_interface_anchors_as_fixed_scan(port, bits):
    header = f"{port}-header|accepted|".encode()
    original = header + b"1|1|1"
    assert sample().count(original) == 1
    with pytest.raises(ValueError, match="interface anchor"):
        replay_bfd.verify(sample().replace(original, header + bits.encode()))


def test_failed_echo_prerequisite_must_be_reported_as_blocked():
    statuses = {"gi2-redirects": "rejected", "gi2-echo": "blocked-prerequisite"}
    observations = {
        "gi2-redirects": (False, False, False),
        "gi2-echo": (False, False, False),
    }
    outcomes, _ = replay_bfd.verify(sample(statuses, observations))
    assert outcomes["gi2-echo"] == "blocked-prerequisite"
    for impossible in ("accepted", "rejected", "error"):
        statuses["gi2-echo"] = impossible
        with pytest.raises(ValueError, match="prerequisite"):
            replay_bfd.verify(sample(statuses, observations))


def test_echo_already_present_was_skipped_even_if_the_requested_timer_failed():
    outcomes, _ = replay_bfd.verify(
        sample(
            {"gi2-interval": "rejected", "gi2-echo": "preexisting"},
            {"gi2-interval": (False, False, False), "gi2-echo": (True, True, True)},
        )
    )
    assert outcomes["gi2-echo"] == "preexisting-stable"
    with pytest.raises(ValueError, match="baseline"):
        replay_bfd.verify(sample({"gi1-redirects": "rejected"}))


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value + value,
        lambda value: value[:-1],
        lambda value: value.replace(b"gi1-address|accepted", b"gi1-address|unsupported", 1),
        lambda value: value.replace(
            b"gi1-address|accepted|0|1|1", b"gi1-address|accepted|1|1|1", 1
        ),
        lambda value: value.replace(
            b"gi1-redirects|preexisting|1|1|1", b"gi1-redirects|preexisting|0|1|1", 1
        ),
        lambda value: value.replace(
            b"gi2-echo|accepted|0|1|1", b"gi2-echo|blocked-prerequisite|0|0|0", 1
        ),
        lambda value: value.replace(b"gi2-interval", b"gi1-interval", 1),
        lambda value: value + b"unsafe raw output\n",
    ],
)
def test_replay_rejects_malformed_or_unscoped_reports(mutation):
    with pytest.raises(ValueError):
        replay_bfd.verify(mutation(sample()))


def test_module_cli_returns_nonzero_for_malformed_projection(tmp_path):
    capture = tmp_path / "private-projection"
    capture.write_bytes(b"untrusted\n")
    result = subprocess.run(
        [sys.executable, "-m", "lab.c8000v.replay_bfd", str(capture)],
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode != 0
    assert "Absent or invalid BFD projection" in result.stderr
