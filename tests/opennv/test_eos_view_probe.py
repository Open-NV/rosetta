"""Offline tests for the fixed EOS SNMP view observation boundary."""

from types import SimpleNamespace

import pytest

from lab.eos.views import probe


def test_projects_only_fixed_view_lines_and_accepts_documented_oid_form():
    text = "\n".join(
        [
            "show running-config",
            "banner motd",
            "snmp-server view LAB-SYS system include",
            "EOF",
            "snmp-server community NEVER-EXPORT ro",
            "snmp-server view LAB-SYS 1.3.6.1.2.1.1 include",
            "snmp-server view LAB-SYS 1.3.6.1.2.1.1.2 exclude",
            "snmp-server view LAB-OID 1.3.6.1.2.1.1 include",
            "snmp-server view OTHER 1.2 include",
            "end",
        ]
    )
    assert probe.select(text) == {
        "views": [
            "snmp-server view LAB-SYS 1.3.6.1.2.1.1 include",
            "snmp-server view LAB-SYS 1.3.6.1.2.1.1.2 exclude",
            probe.OID_ROOT,
        ]
    }


@pytest.mark.parametrize(
    "text",
    [
        "banner login\nend",
        "end\nunexpected",
        "   end",
        "   snmp-server view LAB-SYS system include\nend",
        "snmp-server view LAB-SYS system include\nsnmp-server view LAB-SYS 1.3.6.1.2.1.1 include\nend",
    ],
)
def test_rejects_unframed_duplicate_or_unexpected_selected_lines(text):
    with pytest.raises(ValueError):
        probe.select(text)


def fake(monkeypatch, responses):
    actions = []
    monkeypatch.setattr(probe.os, "write", lambda _, data: actions.append(data.decode().strip()))
    replies = iter(responses)
    cli = SimpleNamespace(
        hostname="switch",
        deadline=probe.time.monotonic() + 60,
        command=lambda command, *args, **kwargs: actions.append(command),
        pty=SimpleNamespace(master=3, wait_prompt=lambda timeout: next(replies)),
    )
    return cli, actions


def test_configure_accepts_only_fixed_blocks_and_returns_to_exec(monkeypatch):
    cli, actions = fake(monkeypatch, [("switch(config)#", "")])
    assert probe.configure(cli, probe.PLAN["system_include"]) == ["prompt"]
    assert actions == ["configure", probe.SYS_ROOT, "end"]
    with pytest.raises(ValueError):
        probe.configure(cli, ("snmp-server community secret ro",))


def test_cli_diagnostic_is_sanitized_and_still_leaves_config_mode(monkeypatch):
    cli, actions = fake(monkeypatch, [("switch(config)#", "% Invalid input")])
    assert probe.configure(cli, probe.PLAN["system_include"]) == ["diagnostic"]
    assert actions == ["configure", probe.SYS_ROOT, "end"]


def test_experiment_reads_twice_each_phase_and_cleans_up(monkeypatch):
    states = [
        [],
        [probe.SYS_ROOT],
        [probe.SYS_ROOT],
        [probe.SYS_ROOT, probe.SYS_CHILD],
        [probe.SYS_ROOT, probe.SYS_CHILD],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT, probe.OID_CHILD],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT, probe.OID_CHILD],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT],
        [probe.SYS_ROOT, probe.SYS_CHILD, probe.OID_ROOT],
        [],
        [],
    ]
    states.extend([[probe.SYS_ROOT + "d", probe.SYS_CHILD + "d"]] * 2 + [[], []])
    commands = []

    def command(line, *args, **kwargs):
        commands.append(line)
        if line == "show running-config":
            return "\n".join([*states.pop(0), "end"])
        return ""

    monkeypatch.setattr(probe, "configure", lambda cli, block: ["prompt"] * len(block))
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)
    report = {"phases": {}, "complete": False}
    probe.experiment(SimpleNamespace(command=command), report)
    assert report["complete"]
    assert all(item["stable"] and item["matches_expected"] for item in report["phases"].values())
    assert all("immediate" in phase and "repeat" in phase for phase in report["phases"].values())
    assert len([line for line in commands if line == "show running-config"]) == 17


def test_plan_has_no_community_user_host_or_active_probe_commands():
    commands = [line for block in probe.PLAN.values() for line in block]
    assert all(
        not line.startswith(("snmp-server community", "snmp-server user", "snmp-server host"))
        for line in commands
    )
    assert all(line.startswith(("snmp-server view ", "no snmp-server view ")) for line in commands)


def test_missing_and_normalized_observations_are_distinct(monkeypatch):
    reads = iter([{"views": [probe.LINES[probe.SYS_ROOT][1]]}, {"views": []}])
    monkeypatch.setattr(probe.time, "sleep", lambda _: None)
    monkeypatch.setattr(probe, "snapshot", lambda _: next(reads))
    seen = {}
    probe.observe(None, probe.EXPECTED["system_include"], seen)
    assert seen["immediate"]["views"] == [probe.LINES[probe.SYS_ROOT][1]]
    assert not seen["stable"] and not seen["matches_expected"]


def test_only_recognized_subtrees_leave_the_guest():
    assert probe.select("snmp-server view LAB-SYS hiddenBranch include\nend") == {
        "views": [],
        "unknown": [["other", "include"]],
    }
    for text, canonical in probe.CANONICAL.items():
        assert probe.select(text + "\nend") == {"views": [text]}
        assert canonical in probe.EXPECTED["oid_exclude"]
