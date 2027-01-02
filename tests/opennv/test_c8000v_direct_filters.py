"""Exercise real nested readback code on a synthetic routing transcript."""

import shutil
import subprocess

import pytest

from lab.c8000v import replay_direct_filters as lab

DIR = lab.PLAN.parent


def test_direct_filter_plan_is_pinned_and_same_as_source():
    assert lab.assemble(None) == lab.SOURCE.read_text()
    assert lab.SHA256 in (DIR / "run-container.sh").read_text()
    for name in (
        "Dockerfile",
        "run.sh",
        "run-container.sh",
        "run-c8000v.exp",
        "run-c8000v-routing.exp",
    ):
        assert "bgp-direct-filters" in (DIR / name).read_text()


def sample():
    return "".join(
        f"{key}|accepted|absent|{got}|{got}\n"
        for key, _, _, _, alias in lab.plan()
        for got in ["alias" if alias else "input"]
    )


def test_replay_changes_spelling_only(tmp_path):
    path = tmp_path / "result.psv"
    path.write_text(sample())
    text, grades, cases = lab.verify(path)
    assert cases == 10 and grades["alias"] == 7
    assert "neighbor 2001:DB8:FFFF::2 prefix-list DIRECT-VRF-OUT out" in text
    assert " address-family ipv4\n" in text


@pytest.mark.parametrize(
    "old, new",
    [
        ("export4|accepted|absent|input|input", "export4|accepted|absent|input|absent"),
        ("import6|accepted|absent|alias|alias", "import6|rejected|absent|absent|absent"),
        ("remote4|accepted|absent", "remote4|accepted|input"),
        ("activate6|", "import4|"),
        ("ipv6|accepted|absent|input|input", "ipv6|accepted|absent|absent|absent"),
    ],
)
def test_replay_requires_clean_baseline_and_stable_scoped_commands(tmp_path, old, new):
    path = tmp_path / "result.psv"
    assert old in sample()
    path.write_text(sample().replace(old, new))
    with pytest.raises(ValueError):
        lab.verify(path)


def test_iosxe_uses_ancestor_scope_in_both_unicast_families(tmp_path):
    tclsh = shutil.which("tclsh")
    if not tclsh:
        pytest.skip("Tcl interpreter unavailable")
    helper = DIR / "run-c8000v-routing.exp"
    script = tmp_path / "trial.tcl"
    script.write_text(f"""
proc te_line {{raw}} {{}}
source {{{helper}}}
set te_banner ""
set te_end 0
set route_path {{}}
set ids [routing_plan {{{lab.PLAN}}}]
te_line "router bgp 64512"
te_line " address-family ipv4"
te_line "  neighbor 2001:DB8:FFFF::2 prefix-list DIRECT-VRF-IN in"
if {{[info exists te_seen(alias:import6)]}} {{error "wrong family accepted"}}
te_line "  neighbor 192.0.2.2 prefix-list DIRECT-GLOBAL-IN in"
te_line " !"
te_line " address-family ipv6 vrf BLUE"
te_line "  neighbor 2001:DB8:FFFF::2 prefix-list DIRECT-VRF-IN in"
if {{![info exists te_seen(input:import4)] || ![info exists te_seen(alias:import6)]}} {{
    error "missing expected attachment"
}}
if {{![catch {{te_line "  neighbor 2001:DB8:FFFF::2 prefix-list DIRECT-VRF-IN in"}}]}} {{
    error "duplicate attachment accepted"
}}
puts "ok"
""")
    result = subprocess.run([tclsh, str(script)], text=True, capture_output=True, check=True)
    assert result.stdout.strip() == "ok"


def test_consecutive_readings_never_combine_partial_commands(tmp_path):
    tclsh = shutil.which("tclsh")
    if not tclsh:
        pytest.skip("Tcl interpreter unavailable")
    helper = DIR / "run-c8000v-routing.exp"
    script = tmp_path / "scans.tcl"
    script.write_text(
        "proc te_line {raw} {}\nsource {"
        + str(helper)
        + "}\n"
        + """
proc eogre_settle {args} {}
proc fixed_read {args} {
    global scans n
    return [lindex $scans [incr n]]
}
set n -1
set scans {{input:x} {alias:y} {input:x alias:y} {input:x alias:y} {input:x}}
set result [direct_readings {x y}]
if {$n != 3 || $result ne [lrange $scans 2 3]} {error "wrong consecutive pair"}
set n -1
set scans {{input:x} {alias:y} {alias:x input:y} {input:x input:y} {alias:y}}
set result [direct_readings {x y}]
if {$n != 4 || $result ne [lrange $scans 3 4]} {error "unstable pair was lost"}
puts "ok"
"""
    )
    assert (
        subprocess.run(
            [tclsh, str(script)], text=True, capture_output=True, check=True
        ).stdout.strip()
        == "ok"
    )
