"""Offline checks for the fixed, isolated cEOS ACL traffic controller."""

import json

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.link import acl
from lab.eos.link import acl_traffic as traffic

CID = "a" * 64


def running_config(phase):
    if phase == "unbound":
        return """interface Ethernet1
   no switchport
interface Ethernet2
   no switchport
"""
    bound = phase in {"attached", "reapplied"}
    return (
        f"{acl.ACL4}\n"
        + "".join(f" {line}\n" for line in acl.LINES4)
        + f"{acl.ACL6}\n"
        + "".join(f" {line}\n" for line in acl.LINES6)
        + f"{traffic.PORT1}\n   no switchport\n   {acl.MARKER}\n"
        + (f"   {acl.ATTACH4}\n   {acl.ATTACH6}\n" if bound else "")
        + "interface Ethernet2\n   no switchport\n"
    )


def test_selected_keeps_only_exact_expected_acl_state_for_each_phase():
    assert traffic.selected(running_config("unbound"), "unbound") == (
        "interface Ethernet1\n   no switchport\n"
    )
    attached = traffic.selected(running_config("attached"), "attached")
    assert acl.ACL4 in attached and acl.ACL6 in attached
    assert acl.ATTACH4 in attached and acl.ATTACH6 in attached
    detached = traffic.selected(running_config("detached"), "detached")
    assert acl.ACL4 in detached and acl.ACL6 in detached
    assert acl.ATTACH4 not in detached and acl.ATTACH6 not in detached
    assert traffic.selected(running_config("reapplied"), "reapplied") == attached


@pytest.mark.parametrize(
    "text,phase",
    [
        (running_config("attached").replace("permit tcp", "deny tcp", 1), "attached"),
        (
            running_config("attached").replace(
                "ip access-group WEB4 in", "ip access-group OTHER in"
            ),
            "attached",
        ),
        (
            running_config("detached") + "interface Ethernet2\n ip access-group WEB4 in\n",
            "detached",
        ),
        (running_config("unbound") + running_config("attached").split(acl.ACL4, 1)[1], "unbound"),
    ],
)
def test_selected_rejects_changed_or_unexpected_acl_content(text, phase):
    with pytest.raises(CampaignError):
        traffic.selected(text, phase)


def test_prepare_peers_clears_static_addresses_and_assigns_only_fixed_acl_peers(monkeypatch):
    prepared = []
    commands = []
    monkeypatch.setattr(traffic.static_paths, "prepare_peers", lambda cid: prepared.append(cid))
    monkeypatch.setattr(
        traffic.subprocess, "run", lambda args, **kwargs: commands.append((args, kwargs))
    )

    traffic.prepare_peers(CID)

    assert prepared == [CID]
    args, kwargs = commands[0]
    assert args[:4] == ["docker", "exec", CID, "nsenter"]
    assert kwargs["check"] and kwargs["timeout"] == 15
    script = args[-1]
    for peer in ("labdata0", "labaccess2", "labaccess3", "labaccess4", "labaccess5"):
        assert 'ip -4 addr flush dev "$peer"' in script
        assert 'ip -6 addr flush dev "$peer"' in script
    for address in sum((list(values) for values in traffic.PEERS.values()), []):
        assert address.split("/")[0] in script


class FakeCli:
    def __init__(self, _cid, _deadline):
        self.commands = []
        self.stage = "unbound"
        self.closed = False

    def command(self, command, mode, **_kwargs):
        self.commands.append((command, mode))
        if command == acl.ACL4:
            self.stage = "attached"
        elif command == "no " + acl.ATTACH4:
            self.stage = "detached"
        elif command == acl.ATTACH4 and self.stage == "detached":
            self.stage = "reapplied"
        if command == "show running-config":
            return running_config(self.stage)
        return ""

    def close(self):
        self.closed = True


def test_run_sets_up_fixed_topology_measures_each_phase_and_saves_report(monkeypatch, tmp_path):
    cli = FakeCli(CID, 0)
    measures = []
    monkeypatch.setattr(traffic, "verify_owned_container", lambda cid: None)
    monkeypatch.setattr(traffic, "prepare_peers", lambda cid: None)
    monkeypatch.setattr(traffic, "CampaignCli", lambda *args: cli)
    monkeypatch.setattr(traffic.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(traffic, "selected", lambda text, phase: f"selected:{phase}")

    def measure(cid, phase):
        measures.append((cid, phase))
        return {"ready": True, "counts": [3] * 20, "duplicates": False, "drops": 0}

    monkeypatch.setattr(traffic.acl_frames, "measure", measure)
    output = tmp_path / "report.json"

    traffic.run(CID, output)

    report = json.loads(output.read_text())
    assert report["complete"] and report["network_mode"] == "none"
    assert list(report["phases"]) == list(traffic.PHASES)
    assert [report["phases"][phase]["selected"] for phase in traffic.PHASES] == [
        f"selected:{phase}" for phase in traffic.PHASES
    ]
    assert measures == [(CID, phase) for phase in traffic.PHASES]
    assert cli.closed
    for command, mode in traffic.ROUTING_SETUP:
        assert (command, mode) in cli.commands
    assert all(
        (f"ping {ip} repeat 2 timeout 1", "exec") in cli.commands
        for ip in (
            "192.0.2.53",
            "2001:db8:2::10",
            "2001:db8:2::11",
            "198.51.100.10",
            "198.51.100.11",
            "2001:db8:1::53",
        )
    )
    assert cli.commands.count((acl.ATTACH4, "interface")) == 2
    assert cli.commands.count((acl.ATTACH6, "interface")) == 2
    assert cli.commands.count(("no " + acl.ATTACH4, "interface")) == 1
    assert cli.commands.count(("no " + acl.ATTACH6, "interface")) == 1


def test_run_writes_partial_phases_when_measurement_fails(monkeypatch, tmp_path):
    cli = FakeCli(CID, 0)
    monkeypatch.setattr(traffic, "verify_owned_container", lambda cid: None)
    monkeypatch.setattr(traffic, "prepare_peers", lambda cid: None)
    monkeypatch.setattr(traffic, "CampaignCli", lambda *args: cli)
    monkeypatch.setattr(traffic.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(traffic, "selected", lambda text, phase: f"selected:{phase}")
    calls = []

    def measure(_cid, phase):
        calls.append(phase)
        if phase == "attached":
            raise RuntimeError("measurement unavailable")
        return {"ready": True}

    monkeypatch.setattr(traffic.acl_frames, "measure", measure)
    output = tmp_path / "partial.json"
    with pytest.raises(RuntimeError, match="measurement unavailable"):
        traffic.run(CID, output)

    report = json.loads(output.read_text())
    assert not report["complete"]
    assert report["phases"]["unbound"]["traffic"] == {"ready": True}
    assert report["phases"]["attached"]["selected"] == "selected:attached"
    assert "traffic" not in report["phases"]["attached"]
    assert list(report["phases"]) == ["unbound", "attached"]
    assert calls == ["unbound", "attached"]
    assert cli.closed
