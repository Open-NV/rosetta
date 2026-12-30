"""Offline checks for the tagged EOS interface VRF transition capture."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.rip.tagged import run, transition

CAPTURE = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/rip-tagged/trial-5.json"


def capture():
    data = json.loads(CAPTURE.read_text())
    assert data["worker_sha256"] == hashlib.sha256(transition.run.worker_source()).hexdigest()
    assert data["network"] == "none" and data["release"] == "4.35.8M"
    return data


def test_replays_commands_and_readback_while_exposing_the_failed_vrf_move():
    data = capture()
    baseline = run.plan(True)
    baseline_commands = []
    for command, _ in baseline:
        if command.startswith("ip prefix-list "):
            break
        baseline_commands.append(command)
    baseline_commands.extend(("vrf instance PARTNER", "exit", "ip routing vrf PARTNER"))
    expected_applied = baseline_commands + [
        "interface Ethernet2.17",
        "shutdown",
        "vrf PARTNER",
        "ip address 192.0.2.2/24",
        "no shutdown",
        "exit",
        "interface Ethernet3",
        "shutdown",
        "vrf PARTNER",
        "ip address 203.0.113.1/24",
        "no shutdown",
        "exit",
    ]
    expected_applied += [
        "interface Ethernet2.17",
        "shutdown",
        "no vrf PARTNER",
        "ip address 192.0.2.2/24",
        "no shutdown",
        "exit",
        "interface Ethernet3",
        "shutdown",
        "no vrf PARTNER",
        "ip address 203.0.113.1/24",
        "no shutdown",
        "exit",
    ]
    assert data["applied"] == expected_applied
    assert len(data["phases"]) == 3 and data["complete"]
    for phase in data["phases"]:
        raw = "\n".join(phase["readback"]["lines"]) + "\n"
        assert phase["readback"]["unmatched"] == 0
        assert run.readback(raw) == phase["readback"]
        assert phase["applied_through"] <= len(data["applied"])
        assert phase["traffic"]["connected"] == phase["traffic"]["reverse"] == run.COUNT
        assert phase["traffic"]["wrong_vlan"] == phase["traffic"]["wrong_l2"] == 0
    baseline, moved, restored = data["phases"]
    assert baseline["matched"] and not moved["matched"] and restored["matched"]
    assert moved["traffic"]["connected"] == moved["traffic"]["reverse"] == run.COUNT
    for sample in moved["samples"]:
        assert sample == {"default": [run.TRANSIT, run.LAN], "PARTNER": []}
    assert all(p["partner"] for p in moved["interfaces"].values())
    assert all(not p["partner"] for p in restored["interfaces"].values())


def test_route_state_accepts_only_the_expected_connected_routes():
    table = {
        run.TRANSIT: {"routeType": "connected", "vias": [{"interface": run.SUB}]},
        run.LAN: {"routeType": "connected", "vias": [{"interface": "Ethernet3"}]},
    }
    assert transition.route_state(table) == [run.TRANSIT, run.LAN]
    for bad in (
        {**table, run.TRANSIT: {"routeType": "RIP", "vias": [{"interface": run.SUB}]}},
        {**table, run.LAN: {"routeType": "connected", "vias": [{"interface": run.SUB}]}},
        {**table, run.TRANSIT: {"routeType": "connected", "vias": []}},
        {**table, run.TRANSIT: {"routeType": "connected", "vias": [{"interface": run.SUB}] * 2}},
    ):
        with pytest.raises(CampaignError):
            transition.route_state(bad)


def test_transition_plan_and_report_are_isolated_and_phase_scoped():
    data = capture()
    assert list(transition.moves(True)) == [
        (command, prompt)
        for name, address in transition.PORTS.items()
        for command, prompt in (
            ("interface " + name, "interface"),
            ("shutdown", "interface"),
            ("vrf PARTNER", "interface"),
            ("ip address " + address, "interface"),
            ("no shutdown", "interface"),
            ("exit", "global"),
        )
    ]
    assert data["network"] == "none"
    assert all(
        phase["guest"]["diagnostics"] == ["%PROCMGR-3-PROCESS_DELAYRESTART"]
        for phase in data["phases"]
    )
    assert all("transcript" not in phase and "stdout" not in phase for phase in data["phases"])


def test_agent_probes_are_limited_to_known_files_and_return_only_counts():
    calls = []

    def read(*args):
        calls.append(args)
        if args[0] == "ls":
            return "Ira-1\nIra-2\nIra-../../private\nAnother-2\n"
        return "PRIVATE setupProcSysNet(Arnet::NamespaceName): Assertion PRIVATE"

    log = "PROCESS_TERMINATED: 'Ira'\nPROCESS_DELAYRESTART: 'Ira'\n"
    assert transition.agent_observation(read, log) == {
        "ira_terminations": 1,
        "ira_delayed_restart": True,
        "ira_namespace_setup_assertion": 2,
    }
    assert calls == [
        ("ls", "/var/log/agents"),
        ("head", "-300", "/var/log/agents/Ira-1"),
        ("head", "-300", "/var/log/agents/Ira-2"),
    ]


def test_snapshot_replay_saves_only_the_selected_fields(monkeypatch):
    report = json.loads(CAPTURE.with_name("trial-6.json").read_text())
    phase = report["phases"][1]
    expected = phase["snapshot"]
    responses = {
        "show vrf | json": json.loads(json.dumps(expected["membership"])),
        "show ip route vrf all | json": json.loads(json.dumps(expected["routing"])),
    }
    for doc in responses.values():
        doc["vrfs"]["default"]["extra"] = "PRIVATE"
    responses["show ip route vrf all | json"]["vrfs"]["default"]["routes"]["192.0.2.1/32"] = {
        "routeType": "static",
        "other": "PRIVATE",
    }
    owners = []
    monkeypatch.setattr(run, "verify_owned_container", owners.append)

    def fake(cmd, **kwargs):
        assert owners == ["owned"]
        assert cmd[:-1] == ["docker", "exec", "owned", "Cli", "-p", "15", "-c"]
        assert kwargs["check"] and kwargs["timeout"] <= 12
        return transition.subprocess.CompletedProcess(cmd, 0, json.dumps(responses[cmd[-1]]))

    monkeypatch.setattr(transition.subprocess, "run", fake)
    assert transition.snapshot("owned") == expected
    responses["show vrf | json"]["vrfs"]["default"]["interfacesV4"].append("PRIVATE")
    owners.clear()
    with pytest.raises(CampaignError, match="unexpected IPv4 member"):
        transition.snapshot("owned")
