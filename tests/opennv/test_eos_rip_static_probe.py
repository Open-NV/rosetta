"""Offline mocked tests for the cEOS static RIP command."""

from lab.eos.rip.static_probe import ProbeError, load_cases, run_probe


class FakeCli:
    def __init__(self, *, initial=(), reject=(), omit_readback=()):
        self.lines = list(initial)
        self.reject = set(reject)
        self.omit_readback = set(omit_readback)
        self.mode = "exec"
        self.reads = 0
        self.closed = False

    def command(self, command, mode):
        if command in self.reject:
            raise ProbeError("cli_rejected")
        if command == "show running-config":
            self.reads += 1
            return "\n".join(
                "   " + line.strip() if line[:1].isspace() else line
                for line in self.lines
                if line.strip() not in self.omit_readback
            )
        if command == "terminal length 0":
            return ""
        if command == "configure":
            self.mode = "global"
            return ""
        if command == "end":
            self.mode = "exec"
            return ""
        if command == "exit":
            self.mode = "global"
            return ""
        if command == "ip routing" or command == "no ip routing":
            self.lines = [
                line for line in self.lines if line.strip() not in {"ip routing", "no ip routing"}
            ]
            self.lines.append(command)
            return ""
        if command.startswith("no router rip"):
            self.lines = self._remove_scope("router rip")
            return ""
        if command.startswith("no ip route "):
            self.lines = [line for line in self.lines if line.strip() != command[3:]]
            return ""
        if command.startswith("no route-map "):
            name = command.split()[2]
            self.lines = self._remove_scope_prefix("route-map " + name)
            return ""
        if command.startswith("no ip prefix-list "):
            name = command.split()[3]
            self.lines = [
                line
                for line in self.lines
                if not line.strip().startswith("ip prefix-list " + name + " ")
            ]
            return ""
        if command.startswith("default interface "):
            self.lines = self._remove_scope(command.removeprefix("default "))
            return ""
        if command.startswith("route-map "):
            self.mode = "route-map"
            self.lines.append(command)
        elif command.startswith("interface "):
            self.mode = "interface"
            self.lines = self._remove_scope(command)
            self.lines.append(command)
        elif command == "router rip":
            self.mode = "rip"
            self.lines.append(command)
        elif self.mode in {"route-map", "interface", "rip"}:
            self.lines.append(" " + command)
        else:
            self.lines.append(command)
        return ""

    def _remove_scope(self, header):
        result = []
        dropping = False
        for line in self.lines:
            if line.strip() == header:
                dropping = True
                continue
            if line and not line.startswith(" "):
                dropping = False
            if not dropping:
                result.append(line)
        return result

    def _remove_scope_prefix(self, prefix):
        header = next(
            (line.strip() for line in self.lines if line.strip().startswith(prefix)), prefix
        )
        return self._remove_scope(header)

    def close(self):
        self.closed = True


def test_fixed_public_candidates_roundtrip_in_isolated_serial_sequence(tmp_path):
    cases = load_cases()
    created = []

    def make_cli(_):
        cli = FakeCli(
            initial=(
                "ip routing",
                "interface Ethernet1",
                " shutdown",
                "interface Ethernet2",
                " shutdown",
                "interface Ethernet3",
                " shutdown",
            )
        )
        created.append(cli)
        return cli

    status, report = run_probe(
        "owned-cid",
        tmp_path / "observations.json",
        session_factory=make_cli,
        ownership_check=lambda _: None,
    )
    assert status == 0
    assert [item["id"] for item in report["candidate_cases"]] == [case["id"] for case in cases]
    assert [item["status"] for item in report["candidate_cases"]] == ["passed", "passed"]
    assert all(item["baseline"]["status"] == "clear" for item in report["candidate_cases"])
    assert all(item["readback"]["status"] == "matched" for item in report["candidate_cases"])
    assert all(item["cleanup_verified"] for item in report["candidate_cases"])
    assert report["ip_routing_initial"] == "ip routing"
    assert created[0].closed
    assert report["raw_cli_output_retained"] is False


def test_explicitly_disabled_ip_routing_is_temporarily_enabled_and_restored(tmp_path):
    created = []

    def make_cli(_):
        cli = FakeCli(initial=("no ip routing",))
        created.append(cli)
        return cli

    status, report = run_probe(
        "owned-cid",
        tmp_path / "routing-state.json",
        session_factory=make_cli,
        ownership_check=lambda _: None,
    )
    assert status == 0
    assert report["ip_routing_initial"] == "no ip routing"
    assert all(
        item["ip_routing_after_cleanup"] == "no ip routing" for item in report["candidate_cases"]
    )
    assert created[0].lines == ["no ip routing"]


def test_rejected_command_and_scoped_readback_difference_are_nonpassing(tmp_path):
    rejected_id = load_cases()[0]["expected"][-1].strip()
    status, report = run_probe(
        "owned-cid",
        tmp_path / "rejected.json",
        session_factory=lambda _: FakeCli(reject=(rejected_id,)),
        ownership_check=lambda _: None,
    )
    assert status == 1
    assert report["candidate_cases"][0]["status"] == "mismatches"
    assert any(row["status"] == "cli_rejected" for row in report["candidate_cases"][0]["commands"])
    assert len(report["candidate_cases"]) == 1

    omitted = "network 192.0.2.12/30"
    status, report = run_probe(
        "owned-cid",
        tmp_path / "different.json",
        session_factory=lambda _: FakeCli(omit_readback=(omitted,)),
        ownership_check=lambda _: None,
    )
    assert status == 1
    assert report["candidate_cases"][0]["readback"]["status"] == "different"
    assert omitted in "\n".join(report["candidate_cases"][0]["readback"]["missing_lines"])


def test_fixture_digest_mismatch_fails_closed(monkeypatch, tmp_path):
    source = tmp_path / "eos.json"
    source.write_text("[]\n")
    monkeypatch.setattr("lab.eos.rip.static_probe.SOURCE", source)
    try:
        load_cases(source)
    except ProbeError as exc:
        assert str(exc) == "fixed_candidate_missing"
    else:
        raise AssertionError("missing fixed candidate source was accepted")


def test_extra_redistribution_in_readback_stops_second_case_without_disclosure(tmp_path):
    class ExtraCli(FakeCli):
        def command(self, command, mode):
            reply = super().command(command, mode)
            if command == "show running-config" and self.reads == 3:
                return reply + "\n   redistribute connected route-map UNEXPECTED\n"
            return reply

    path = tmp_path / "extra.json"
    status, report = run_probe(
        "owned-cid", path, session_factory=lambda _: ExtraCli(), ownership_check=lambda _: None
    )
    assert status == 1
    (first,) = report["candidate_cases"]
    assert first["readback"]["extra_count"] == 1
    assert first["readback"]["status"] == "different"
    assert "UNEXPECTED" not in path.read_text()
    assert first["cleanup_verified"]


def test_only_routing_readiness_can_retry(monkeypatch):
    from lab.eos.rip import static_probe as runner

    class Busy:
        def command(self, command, mode):
            raise ProbeError("unavailable_command")

    pauses = []
    monkeypatch.setattr(runner.time, "sleep", pauses.append)
    for cmd, expected in (("ip routing", 6), ("no ip routing", 0), ("router rip", 0)):
        pauses.clear()
        rows = runner._run_steps(Busy(), [(cmd, "global")], runner.time.monotonic() + 150)
        assert rows == [
            {"index": 0, "status": "unavailable_command", "unavailable_retries": expected}
        ]
        assert pauses == [15] * expected


def test_additional_rip_shutdown_is_observed_separately(tmp_path):
    class DefaultShutdown(FakeCli):
        def command(self, command, mode):
            reply = super().command(command, mode)
            if command == "show running-config" and "\nrouter rip\n" in reply:
                return reply + "\n   shutdown\n"
            return reply

    status, report = run_probe(
        "owned-cid",
        tmp_path / "default.json",
        session_factory=lambda _: DefaultShutdown(),
        ownership_check=lambda _: None,
    )
    assert status == 0 and len(report["candidate_cases"]) == 2
    for row in report["candidate_cases"]:
        assert row["readback"]["status"] == "matched-with-rip-shutdown"
        assert row["readback"]["additional_settings"] == [
            {"scope": "router", "command": "shutdown"}
        ]
        assert row["readback"]["extra_count"] == 1
        assert row["cleanup_verified"]
