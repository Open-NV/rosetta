"""Offline checks for the closed Catalyst accounting and view experiment."""

import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_audit as probe
from opennv_rosetta import parse, translate


def frame():
    commands = probe.commands()
    rows = ["ROSETTA-C8000V audit v1", *[f"{i}|prompt" for i in range(1, len(commands) + 1)]]
    for phase in ("first", "second"):
        rows.extend(f"{phase}|{line}" for line in [commands[0], *sorted(commands[1:])])
        rows.append(f"{phase}|unclassified|0")
    return "\n".join(rows) + "\n"


def test_only_scoped_lines_and_ordered_statuses_are_replayable():
    raw = frame()
    values = probe.decode(raw)
    assert len(values["steps"]) == 18
    assert values["first"] == values["second"]
    model = parse("iosxe", probe.PLAN.read_text())
    assert parse("iosxe", translate("iosxe", model)) == model
    for line in raw.splitlines(keepends=True):
        for replacement in ("", line + line, "first|unrelated\n"):
            if not replacement and ("|aaa accounting" in line or "|snmp-server view" in line):
                # A genuine missing readback must survive as a measured difference.
                missing = probe.decode(raw.replace(line, "", 1))
                assert missing["first"] != missing["second"]
                continue
            with pytest.raises(ValueError):
                probe.decode(raw.replace(line, replacement, 1))


@pytest.mark.skipif(not shutil.which("tclsh"), reason="Optional Tcl replay")
def test_readback_projection_handles_banners_and_unknown_redaction(tmp_path):
    destination = tmp_path / "projected.psv"
    script = r"""
source run-c8000v-te.exp
source run-c8000v-audit.exp
set capture $env(OUT)
set issued {}
proc checked_command {args} {}
proc eogre_settle {args} {}
proc fixed_read {step label ports} {
    global issued te_allow te_seen te_banner te_end te_parent
    set te_banner ""
    set te_end 0
    set te_parent ""
    array unset te_seen
    te_line "hostname ROSETTA-C8000V"
    foreach port $ports { te_line "interface $port" }
    te_line "banner motd ^C"
    te_line "aaa accounting exec LAB-OFF none"
    te_line "^C"
    te_line "snmp-server community do-not-export ro"
    te_line " other line"
    foreach cmd $issued {te_line $cmd}
    if {$step eq "second"} {te_line "aaa accounting commands 15 do-not-export"}
    te_line "end"
    return [array names te_seen]
}
proc audit_send {cmd index} {
    global issued
    lappend issued $cmd
    return prompt
}
if {[catch {audit_run}]} { exit 1 }
puts [join $issued "\n"]
"""
    run = subprocess.run(
        ["tclsh"],
        cwd=Path(__file__).parents[2] / "lab/c8000v",
        input=script,
        env={"OUT": str(destination)},
        text=True,
        capture_output=True,
        timeout=10,
        check=True,
    )
    assert run.stdout.splitlines() == probe.commands()
    exported = destination.read_text()
    assert "do-not-export" not in exported
    assert exported == frame().replace("second|unclassified|0", "second|unclassified|1")
    assert probe.decode(exported)["second"]["unclassified"] == 1
