"""No network OS is started. Test command scoping and exact disclosure boundaries."""

from types import SimpleNamespace

import pytest

from lab.eos.management import probe


def test_only_allowlisted_commands_and_known_parents_leave_console():
    config = "\n".join(
        [
            "show running-config",
            "! version",
            "banner motd",
            "role LAB-OBSERVER",
            "   " + probe.INSERT,
            "EOF",
            "username NEVER-EXPORT",
            "role unrelated",
            "   " + probe.INSERT,
            probe.ROLE,
            *["   " + c for c in probe.RULES],
            "   40 deny mode exec command NEVER-EXPORT",
            "!",
            probe.NFS,
            "   " + probe.TARGET,
            "!",
            probe.CONSOLE,
            "end",
        ]
    )
    assert probe.select(config) == {
        "selected": [
            probe.ROLE,
            *["   " + c for c in probe.RULES],
            probe.NFS,
            "   " + probe.TARGET,
            probe.CONSOLE,
        ],
        "unknown": 1,
    }


@pytest.mark.parametrize(
    "text",
    [
        "banner login\nend",
        "end\nunexpected",
        "show running-config",
        "role LAB-OBSERVER\nrole LAB-OBSERVER\nend",
        "aaa authentication login console local\naaa authentication login console local\nend",
    ],
)
def test_reject_truncated_and_duplicate_readbacks(text):
    with pytest.raises(ValueError):
        probe.select(text)


def fake(monkeypatch, responses):
    writes = []
    monkeypatch.setattr(probe.os, "write", lambda _, data: writes.append(data.decode().strip()))
    replies = iter(responses)
    cli = SimpleNamespace(
        hostname="switch",
        deadline=probe.time.monotonic() + 60,
        command=lambda cmd, *args, **kw: writes.append(cmd),
        pty=SimpleNamespace(master=3, wait_prompt=lambda timeout: next(replies)),
    )
    return cli, writes


def test_parent_error_skips_children_and_returns_to_exec(monkeypatch):
    cli, actions = fake(monkeypatch, [("switch(config)#", "% Invalid input")])
    assert probe.configure(cli, probe.PHASES["role"][0]) == [
        "diagnostic",
        "skipped",
        "skipped",
        "skipped",
    ]
    assert actions == ["configure", probe.ROLE, "end"]


def test_invalid_prompt_stops_before_child_or_second_step(monkeypatch):
    cli, actions = fake(monkeypatch, [("switch(config)#", "")])
    with pytest.raises(probe.CampaignError):
        probe.configure(cli, probe.PHASES["role"][0])
    assert actions == ["configure", probe.ROLE, "end"]


def test_unrelated_commands_cannot_be_supplied(monkeypatch):
    cli, actions = fake(monkeypatch, [])
    with pytest.raises(ValueError):
        probe.configure(cli, ("role OTHER", probe.INSERT))
    assert not actions


def test_preflight_collision_stops_all_changes():
    attempts = []

    def command(line, mode, retries):
        attempts.append(line)
        return "aaa authentication login default group LAB local\nend"

    with pytest.raises(probe.CampaignError):
        probe.experiment(SimpleNamespace(command=command), {})
    assert attempts == ["terminal length 0", "show running-config"]


def test_unassigned_role_and_local_only_login():
    commands = {cmd for blocks in probe.PHASES.values() for block in blocks for cmd in block}
    assert all(not c.startswith(("username ", "copy ", "write ")) for c in commands)
    assert {c for c in commands if c.startswith("aaa ")} == {probe.CONSOLE, probe.DEFAULT}
    assert all(c.endswith(" local") for c in (probe.CONSOLE, probe.DEFAULT))
    assert all("flash:" not in c for c in commands)
