"""Fail-closed checks for the selected C8000V CDP TLV filter trial."""

import pytest

from lab.c8000v.replay_cdp_filter import ROWS, replay, select_readback


def projection(statuses=None, first=(), repeat=()):
    statuses = statuses or {item: "accepted" for item, _ in ROWS}
    rows = [f"command|{item}|{statuses[item]}" for item, _ in ROWS]
    rows += [f"read|first|{','.join(first)}", f"read|repeat|{','.join(repeat)}"]
    return "\n".join(rows) + "\n"


def test_replay_keeps_command_acceptance_and_scoped_reads_separate():
    ids = ("global-list", "global-platform", "global-capability", "global-cos", "global-apply")
    result = replay(projection(first=ids, repeat=ids))
    assert result["by_status"]["accepted"] == [item for item, _ in ROWS]
    assert result["readback"] == {"first": list(ids), "repeat": list(ids)}


def test_rejected_list_skips_its_children_and_exit_but_keeps_global_apply():
    states = dict.fromkeys((item for item, _ in ROWS), "accepted")
    states.update(
        {
            "global-list": "rejected",
            "global-platform": "skipped",
            "global-capability": "skipped",
            "global-cos": "skipped",
            "global-exit": "skipped",
        }
    )
    result = replay(projection(states))
    assert result["by_status"]["rejected"] == ["global-list"]
    assert result["by_status"]["skipped"] == [
        "global-platform",
        "global-capability",
        "global-cos",
        "global-exit",
    ]


def test_child_cannot_claim_acceptance_after_rejected_parent():
    states = dict.fromkeys((item for item, _ in ROWS), "accepted")
    states["global-list"] = "rejected"
    with pytest.raises(ValueError):
        replay(projection(states))


def test_readback_requires_exact_line_in_expected_configuration_parent():
    text = """platform
cdp tlv-list LAB-GLOBAL
 platform
 capability
 cos
!
cdp filter-tlv-list LAB-GLOBAL
!
cdp tlv-list LAB-EDGE
 version
 native-vlan
 mgmt-address
!
interface GigabitEthernet1
 cdp filter-tlv-list LAB-EDGE
!
"""
    assert select_readback(text) == [
        "global-list",
        "global-platform",
        "global-capability",
        "global-cos",
        "global-apply",
        "edge-list",
        "edge-version",
        "edge-native-vlan",
        "edge-mgmt-address",
        "interface",
        "interface-apply",
    ]


def test_wrong_scope_or_nonexact_lines_do_not_count():
    text = """platform
interface GigabitEthernet1
 cdp filter-tlv-list LAB-GLOBAL
!
cdp tlv-list LAB-GLOBAL
 platform extra
!
"""
    assert select_readback(text) == ["interface", "global-list"]


@pytest.mark.parametrize("bad", ["", "command|unknown|accepted\n", "command|global-list|maybe\n"])
def test_invalid_projection_rejected(bad):
    with pytest.raises(ValueError):
        replay(bad)


def test_plan_drift_and_extra_projection_rows_rejected(monkeypatch, tmp_path):
    from lab.c8000v import replay_cdp_filter

    original = replay_cdp_filter.PLAN
    changed = tmp_path / "cdp-filter.psv"
    changed.write_text("changed\n")
    monkeypatch.setattr(replay_cdp_filter, "PLAN", changed)
    with pytest.raises(ValueError):
        replay(projection())
    monkeypatch.setattr(replay_cdp_filter, "PLAN", original)
    with pytest.raises(ValueError):
        replay(projection() + "raw console text\n")


def test_disposable_guest_probe_skips_children_after_rejected_list(tmp_path):
    import shutil
    import subprocess

    from lab.c8000v.replay_cdp_filter import PLAN

    if not shutil.which("tclsh"):
        pytest.skip("Tcl is required for the offline branch test")
    source = PLAN.with_name("run-c8000v-cdp-filter.exp").read_text()
    shutil.copy(PLAN, tmp_path / PLAN.name)
    script = tmp_path / "offline.tcl"
    script.write_text(
        source.replace("after 2000", "after 0")
        + """
proc cdp_filter_probe {id command before enters expected_scope} {
    if {$id eq "global-list"} {return rejected}
    if {$id in {global-platform global-capability global-cos global-exit}} {exit 55}
    return accepted
}
proc cdp_filter_readback {stage} {return {global-apply}}
proc checked_command {args} {}
set capture result
cdp_filter_run
"""
    )
    subprocess.run(["tclsh", script.name], cwd=tmp_path, timeout=5, check=True)
    result = replay((tmp_path / "result").read_text())
    assert result["by_status"]["skipped"] == [
        "global-platform",
        "global-capability",
        "global-cos",
        "global-exit",
    ]
    assert result["readback"]["repeat"] == ["global-apply"]


@pytest.mark.parametrize("reject", [False, True])
def test_real_expect_prompt_and_scoped_readback(tmp_path, reject):
    """Run the unmodified prompt reader against a disposable serial console."""
    import shutil
    import subprocess
    import sys

    from lab.c8000v.replay_cdp_filter import PLAN, SCOPED_LINES

    if not shutil.which("expect"):
        pytest.skip("Expect is required to exercise the console reader")
    shutil.copy(PLAN, tmp_path / PLAN.name)
    (tmp_path / "fake.py").write_text(
        r"""
import sys
scope = "config"
reject = sys.argv[1] == "1"
print("READY", flush=True)
for raw in sys.stdin:
    line = raw.strip()
    if line == "cdp tlv-list LAB-GLOBAL" and reject:
        print("% Invalid input detected")
    elif line.startswith("cdp tlv-list "):
        scope = "config-tlv-list"
    elif line == "interface GigabitEthernet1":
        scope = "config-if"
    elif line == "exit":
        scope = "config"
    elif line == "end":
        scope = ""
    elif line == "show running-config":
        if not reject:
            print("cdp tlv-list LAB-GLOBAL\n platform\n capability\n cos")
        print("cdp filter-tlv-list LAB-GLOBAL")
        print("cdp tlv-list LAB-EDGE\n version\n native-vlan\n mgmt-address")
        print("interface GigabitEthernet1\n cdp filter-tlv-list LAB-EDGE")
        print("interface GigabitEthernet2\n cdp filter-tlv-list LAB-EDGE")
        print("other parent\n cdp filter-tlv-list LAB-GLOBAL\n cdp tlv-list LAB-EDGE")
    suffix = "(" + scope + ")" if scope else ""
    print("ROSETTA-C8000V" + suffix + "#", end="", flush=True)
"""
    )
    script = tmp_path / "offline.exp"
    script.write_text(
        PLAN.with_name("run-c8000v-cdp-filter.exp").read_text().replace("after 2000", "after 0")
        + r"""
set timeout 3
set terms_prompt_pattern {terms prompt}
set command_timeout_seconds 3
set readback_timeout_seconds 3
proc set_stage_timeout {args} {}
proc qemu_failure {args} {exit 77}
proc checked_command {command prompt label} {
    send -- "$command\r"
    expect -re $prompt
}
set capture result.psv
log_user 0
spawn -noecho [lindex $argv 0] -u fake.py [lindex $argv 1]
expect "READY"
cdp_filter_run
"""
    )
    subprocess.run(
        ["expect", "-f", script.name, sys.executable, str(int(reject))],
        cwd=tmp_path,
        timeout=12,
        check=True,
    )
    report = replay((tmp_path / "result.psv").read_text())
    expected = list(SCOPED_LINES)[4:] if reject else list(SCOPED_LINES)
    assert report["readback"] == {"first": expected, "repeat": expected}
    assert report["by_status"]["rejected"] == (["global-list"] if reject else [])


@pytest.mark.parametrize(
    "ids",
    [
        ("edge-version",),
        ("global-list", "edge-native-vlan"),
        ("edge-list", "edge-version", "global-apply", "edge-mgmt-address"),
        ("global-list", "global-list"),
        ("interface", "interface-apply", "global-platform"),
    ],
)
def test_readback_file_cannot_move_a_member_to_another_parent(ids):
    with pytest.raises(ValueError):
        replay(projection(first=ids))


def test_mixed_parents_and_indented_impostors_are_ignored():
    sample = """unknown parent
 cdp tlv-list LAB-EDGE
 version
 cdp filter-tlv-list LAB-GLOBAL
interface GigabitEthernet1
  cdp filter-tlv-list LAB-EDGE
interface GigabitEthernet2
 cdp filter-tlv-list LAB-EDGE
cdp tlv-list LAB-GLOBAL
 capability
!
 platform
"""
    assert select_readback(sample) == ["interface", "global-list", "global-capability"]


def test_probe_runs_the_checked_in_iosxe_override_example():
    import json
    from pathlib import Path

    from lab.c8000v.replay_cdp_filter import PLAN, SCOPED_LINES

    entries = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxe.json").read_bytes())
    config = next(case["native"] for case in entries if case["id"] == "iosxe-cdp-filter-override")
    assert select_readback(config) == list(SCOPED_LINES)
    setup = [line.split("|")[1] for line in PLAN.read_text().splitlines()]
    assert setup == ["exit" if line == "!" else line.strip() for line in config.splitlines()]
