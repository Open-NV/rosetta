"""The EOS transaction probe exposes only fixed selected state and hashes."""

from lab.eos.transactions import probe


def test_project_selects_only_fixed_synthetic_descriptions():
    config = """hostname LAB
interface Ethernet6
   description LAB-SESSION-COMMITTED
   ip address 192.0.2.6/24
interface Ethernet7
   description LAB-SESSION-NORMAL
   shutdown
interface Ethernet8
   description arbitrary-secret
"""
    assert probe.project(config) == {
        "Ethernet6": "Ethernet6-commit",
        "Ethernet7": "Ethernet7",
    }
    assert probe.project(
        "hostname LAB\ninterface Ethernet6\n   description arbitrary-secret\n"
    ) == {
        "Ethernet6": "other",
        "Ethernet7": None,
    }


def test_plan_is_fixed_and_signature_stable():
    assert probe.PLAN["session_command"] == (
        "configure session LAB-CHECK description documentation-only"
    )
    assert len(probe.signature()) == 64
    assert probe.signature() == probe.signature()


def test_report_record_never_accepts_raw_output():
    report = {"stages": {}}
    assert not probe._record(report, "example", "cli_rejected_invalid_input", "a" * 64)
    assert report == {
        "stages": {
            "example": {
                "outcome": "cli_rejected_invalid_input",
                "output_sha256": "a" * 64,
            }
        }
    }


def test_mocked_probe_orders_abort_commit_stale_snapshot_and_cleanup(monkeypatch, tmp_path):
    commands = []
    running = {"Ethernet6": None, "Ethernet7": None}
    sessions = {}
    active = {"name": None, "port": None, "normal": False}

    class FakeCli:
        deadline = 10**9

        def __init__(self, *_):
            pass

        def close(self):
            pass

    def send(_cli, command, prompt_kind="exec"):
        commands.append(command)
        if command == "configure session LAB-CHECK abort":
            sessions.pop("LAB-CHECK", None)
            active["name"] = None
        elif command == "configure session LAB-COMMIT commit":
            running.update(sessions.pop("LAB-COMMIT"))
            active["name"] = None
        elif command.startswith("configure session LAB-STALE") and command.endswith("commit"):
            running.update(sessions.pop("LAB-STALE"))
            active["name"] = None
        elif command.startswith("configure session LAB-CHECK"):
            sessions["LAB-CHECK"] = dict(running)
            active["name"] = "LAB-CHECK"
        elif command.startswith("configure session LAB-COMMIT"):
            sessions["LAB-COMMIT"] = dict(running)
            active["name"] = "LAB-COMMIT"
        elif command.startswith("configure session LAB-STALE"):
            sessions["LAB-STALE"] = dict(running)
            active["name"] = "LAB-STALE"
        elif command == "configure terminal":
            active["name"] = None
            active["normal"] = True
        elif command.startswith("interface Ethernet"):
            active["port"] = command.removeprefix("interface ")
        elif command.startswith("description "):
            target = running if active["normal"] else sessions[active["name"]]
            target[active["port"]] = command.removeprefix("description ")
        elif command == "no description":
            running[active["port"]] = None
        elif command == "end":
            active["normal"] = False
            active["port"] = None
        elif command.startswith("show running-config interfaces "):
            port = command.rsplit(" ", 1)[-1]
            value = running[port]
            output = f"interface {port}\n" + (f"   description {value}\n" if value else "")
            return "ok", "b" * 64, output
        return "ok", "a" * 64, ""

    monkeypatch.setattr(probe, "verify_owned_container", lambda _: None)
    monkeypatch.setattr(probe, "CampaignCli", FakeCli)
    monkeypatch.setattr(probe, "_send", send)
    output = tmp_path / "observations.json"
    probe.run("a" * 64, output)
    report = __import__("json").loads(output.read_text())
    assert report["complete"] is True
    assert report["observations"]["abort_before_abort"]["first"] == {
        "Ethernet6": None,
        "Ethernet7": None,
    }
    assert report["observations"]["after_commit"]["first"]["Ethernet6"] == "Ethernet6-commit"
    assert report["observations"]["stale_before_commit"]["first"]["Ethernet7"] == "Ethernet7"
    assert report["observations"]["stale_after_commit"]["first"] == {
        "Ethernet6": "Ethernet6-stale",
        "Ethernet7": None,
    }
    assert report["observations"]["cleanup_readback"]["first"] == {
        "Ethernet6": None,
        "Ethernet7": None,
    }
    assert commands.index("configure session LAB-STALE commit") > commands.index(
        "description LAB-SESSION-NORMAL"
    )


def test_prompt_must_match_current_mode_and_host(monkeypatch):
    from types import SimpleNamespace

    def send(prompt, mode, output=""):
        cli = SimpleNamespace(
            deadline=probe.time.monotonic() + 60,
            hostname="LAB",
            pty=SimpleNamespace(master=12, wait_prompt=lambda timeout: (prompt, output)),
        )
        return probe._send(cli, "interface Ethernet6", mode)[0]

    monkeypatch.setattr(probe.os, "write", lambda *args: None)
    assert send("LAB(config-s-LAB-CH-if-Et6)#", "session") == "ok"
    assert send("LAB(config-if-Et6)#", "config") == "ok"
    assert send("LAB(config-if-Et6)#", "session") == "unexpected_prompt"
    assert send("OTHER#", "exec") == "unexpected_prompt"
    assert send("LAB#", "session") == "unexpected_prompt"
    assert send("LAB#", "exec", "% Invalid input").startswith("cli_rejected_")
