"""Offline checks for the same-port EOS IS-IS passive peer lifecycle."""

from __future__ import annotations

import json
import struct
from pathlib import Path

import pytest

from lab.eos.isis.passive import invoke, worker

ROOT = Path(__file__).parents[2]


def test_passive_trial_uses_one_port_and_two_recovery_paths():
    assert invoke.IFACE == "Ethernet1"
    assert invoke.HOLD_SECONDS == 9
    assert invoke.PASSIVE_WAIT_SECONDS > invoke.HOLD_SECONDS
    assert invoke.ACTIVE_STABILITY_SECONDS > invoke.HOLD_SECONDS
    assert invoke.CASE_SET == "eos-isis-peer-v1"
    assert invoke.STAGES == (
        "campaign",
        "baseline-readback",
        "peer-prepare",
        "peer-start",
        "baseline-positive",
        "interface-passive-config",
        "interface-passive-expiry",
        "interface-recovery-config",
        "interface-recovery-peer",
        "interface-recovery-stable",
        "process-passive-config",
        "process-passive-expiry",
        "process-recovery-config",
        "process-recovery-peer",
        "process-recovery-stable",
        "peer-stop",
    )


def test_configuration_projection_requires_exact_eth1_lines():
    source = """interface Ethernet0
 ip address 192.0.2.1/30
!
interface Ethernet1
 no switchport
 ip address 192.0.2.101/30
 isis enable EOS-ISIS-LAB
 isis network point-to-point
 isis metric 45
!
interface Ethernet2
 shutdown
"""
    rows = invoke.exact_interface(source, False)
    assert set(rows) == invoke.BASE_INTERFACE
    explicit = source.replace("isis metric 45", "isis metric 45\n no isis passive")
    assert "no isis passive" in invoke.exact_interface(explicit, False, recovery=True)
    with pytest.raises(invoke.TrialError):
        invoke.exact_interface(explicit, False)
    with pytest.raises(invoke.TrialError):
        invoke.exact_interface(explicit, True, recovery=True)
    assert invoke.exact_interface(
        source.replace("isis metric 45", "isis metric 45\n isis passive"), True
    )
    with pytest.raises(invoke.TrialError):
        invoke.exact_interface(
            source.replace("isis metric 45", "isis metric 45\n description extra"), False
        )
    with pytest.raises(invoke.TrialError):
        invoke.interface_block(
            source.replace("interface Ethernet1\n", "interface Ethernet1\ninterface Ethernet1\n")
        )


def test_process_reset_diagnostics_never_retain_other_interface_values():
    report = invoke.recovery_projection(
        "interface Ethernet1\n  no switchport\n  description PRIVATE-CANARY\n!\n"
    )
    assert report["selected"] == ["interface Ethernet1", "no switchport"]
    assert report["unrecognized_count"] == 1
    assert "isis enable EOS-ISIS-LAB" in report["missing"]
    assert "CANARY" not in json.dumps(report)


def _eos_hello(state: int) -> bytes:
    fields = worker.tlv(1, b"\x03\x49\x00\x01")
    fields += worker.tlv(129, b"\xcc") + worker.tlv(132, worker.EOS_ADDRESS)
    fields += worker.tlv(240, struct.pack("!BI6sI", state, 101, worker.LOCAL, worker.CIRCUIT))
    while len(fields) < 1477:
        fields += worker.tlv(8, bytes(min(255, 1475 - len(fields))))
    pdu = worker.HEADER + struct.pack("!B6sHHB", 2, worker.EOS, worker.HOLD, 1497, 101) + fields
    return worker.ALL_IS + worker.LOCAL + struct.pack("!H", 1500) + worker.LLC + pdu


@pytest.mark.parametrize("state", [0, 1, 2])
def test_peer_worker_decodes_fixed_eos_handshake_states(state):
    assert worker.receive(_eos_hello(state)) == (state, 101)


def test_worker_has_explicit_reset_for_same_peer_recovery():
    source = (ROOT / "lab/eos/isis/passive/worker.py").read_text()
    assert 'command == "RESET"' in source
    assert 'command == "EXIT"' in source
    assert 'event("down")' in source and 'event("up")' in source
    assert "240" in source


def test_report_writer_emits_only_sanitized_mode_0600_json(tmp_path):
    path = tmp_path / "trial.json"
    report = {
        "case_set_id": "eos-isis-passive-peer-v1",
        "cases": [{"id": "baseline-positive", "status": "passed", "neighbor_samples": [True]}],
        "raw_cli_retained": False,
    }
    invoke.save(path, report)
    assert json.loads(path.read_text()) == report
    assert path.stat().st_mode & 0o777 == 0o600


def test_cli_mutations_are_fixed_and_cover_both_passive_scopes(monkeypatch):
    calls = []

    class FakeSession:
        def __init__(self, _cid, _deadline):
            pass

        def command(self, command, mode, retries):
            calls.append((command, mode, retries))

        def close(self):
            pass

    monkeypatch.setattr(invoke.campaign, "CampaignCli", FakeSession)
    invoke.configure_interface("container", True, "interface-passive-config")
    invoke.configure_interface("container", False, "interface-recovery-config")
    invoke.configure_process("container", True, "process-passive-config")
    invoke.configure_process("container", False, "process-recovery-config")
    commands = [row[0] for row in calls]
    assert commands.count("isis passive") == 1
    assert commands.count("no isis passive") == 1
    assert commands.count("passive ethernet 1") == 1
    assert commands.count("no passive ethernet 1") == 1
    assert all(retries == 0 for _, _, retries in calls)


def test_output_failures_are_fixed_codes_not_exception_text():
    error = invoke.TrialError("readback-mismatch")
    assert str(error) == "readback-mismatch"
    assert str(invoke.TrialError("unknown private output")) == "trial-check"
    assert invoke.TrialError("campaign").code == "campaign"
    assert invoke.TrialError("deadline").code == "deadline"


@pytest.mark.parametrize("silence_proved", [True, False])
@pytest.mark.parametrize("reset", [True, False])
def test_isis_campaign_json_and_same_peer_recovery(tmp_path, monkeypatch, silence_proved, reset):
    from io import BytesIO
    from types import SimpleNamespace

    trial = ROOT / "fixtures/captures/eos/isis/trial-1.json"
    setup = json.loads(trial.read_text())
    rows = next(c["readback"] for c in setup["cases"] if c["id"] == "isis-peer-link")
    monkeypatch.setattr(invoke.campaign, "run_campaign", lambda cid, case: (0, trial))
    monkeypatch.setattr(invoke.prepare, "prepare", lambda cid: None)
    monkeypatch.setattr(invoke.peer, "verify_container", lambda cid: None)
    monkeypatch.setattr(invoke.peer, "peer_command", lambda cid, text: ["simulate"])
    times = iter(range(1000))
    monkeypatch.setattr(
        invoke, "time", SimpleNamespace(monotonic=times.__next__, sleep=lambda _: None)
    )
    proc = SimpleNamespace(
        stdin=BytesIO(), poll=lambda: None if events else 0, wait=lambda timeout: 0
    )
    monkeypatch.setattr(invoke.subprocess, "Popen", lambda *args, **kw: proc)
    events = (
        ["ready", "down", "up"]
        + ["armed", "measuring", "suppressed" if silence_proved else "stopped", "down", "up"] * 2
        + ["stopped"]
    )
    monkeypatch.setattr(
        invoke.peer,
        "EventReader",
        lambda p: SimpleNamespace(line=lambda timeout: "EVENT " + events.pop(0)),
    )
    enabled = []

    def cli(*args, **kwargs):
        def command(line, mode, retries):
            if "passive" in line:
                enabled.append(not line.startswith("no "))
            if line == "show running-config":
                return (
                    "\n".join(rows + (["   isis passive"] if enabled and enabled[-1] else []))
                    + "\n!\n"
                )

        return SimpleNamespace(command=command, close=lambda: None)

    monkeypatch.setattr(invoke.campaign, "CampaignCli", cli)
    probes = []

    def docker(*args, **kwargs):
        assert args[-1] == "show isis neighbors vrf all | json"
        neighbors = {}
        if probes and not (enabled and enabled[-1]):
            neighbors[invoke.adjacency.SYSTEM] = {
                "adjacencies": [{"interfaceName": "Ethernet1", "state": "up"}]
            }
        probes.append(bool(neighbors))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {"vrfs": {"default": {"isisInstances": {"EOS-ISIS-LAB": {"neighbors": neighbors}}}}}
            ),
        )

    monkeypatch.setattr(invoke.peer, "docker", docker)
    assert invoke.run("lab", tmp_path, interface_reset=reset) == (0 if silence_proved else 1)
    report = json.loads(next(tmp_path.glob("passive*.json")).read_text())
    assert report["matched"] is silence_proved
    assert report["process_reset_mode"] == ("interface" if reset else "process")
    if silence_proved:
        assert len(report["cases"]) == 5
        assert enabled == [True, False, True, False]
        assert proc.stdin.getvalue() == b"ARM\nMEASURE\nRESET\nARM\nMEASURE\nRESET\nEXIT\n"
    else:
        assert report["failure_code"] == "interface-passive-expiry"
        assert [r["status"] for r in report["cases"]] == ["passed", "failed"]
