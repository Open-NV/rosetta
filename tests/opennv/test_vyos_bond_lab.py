from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
BOND = REPO / "lab/vyos/bond"
RUNNER = REPO / "lab/vyos/run-vyos-config.exp"
CONTAINER = REPO / "lab/vyos/run-container.py"
SHELL_RUNNER = REPO / "lab/vyos/run.sh"
CONTAINER_SHELL = REPO / "lab/vyos/run-container.sh"
CANDIDATE = BOND / "candidate.set"
SANITIZER = BOND / "sanitize.py"
MAC0 = "52:54:00:12:34:50"
MAC1 = "52:54:00:12:34:51"


def candidate_text() -> str:
    return CANDIDATE.read_text(encoding="utf-8")


def raw_readback(
    expected: list[str],
    *,
    initial_eth1: bool = True,
    version: str = "VyOS 2026.12.24-0014-rolling",
    extra: list[str] | None = None,
    duplicate: str | None = None,
    changed_mac: bool = False,
    end_marker: str = "ROSETTA_BOND_READBACK_END",
) -> str:
    initial = [f"set interfaces ethernet eth0 hw-id {MAC0}"]
    if initial_eth1:
        initial.append(f"set interfaces ethernet eth1 hw-id {MAC1}")
    defaults = [f"set interfaces ethernet eth0 hw-id {MAC0}"]
    changed = "52:54:00:12:34:52" if changed_mac else MAC1
    defaults.append(f"set interfaces ethernet eth1 hw-id {changed}")
    lines = [
        "ROSETTA_BOND_INITIAL_START",
        "show configuration commands",
        *initial,
        "ROSETTA_BOND_INITIAL_END",
        f"Version: {version}",
        "ROSETTA_BOND_READBACK_START",
        "show configuration commands",
        *defaults,
        *expected,
        *(extra or []),
    ]
    if duplicate:
        lines.append(duplicate)
    lines.extend([end_marker, ""])
    return "\n".join(lines)


def sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def setup_scratch(tmp_path: Path, *, raw: str | None = None) -> tuple[Path, Path]:
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    scratch.mkdir()
    (scratch / "bond.set").write_text(candidate_text(), encoding="utf-8")
    if raw is not None:
        (scratch / "bond.raw.txt").write_text(raw, encoding="utf-8")
    return scratch, capture


def test_candidate_is_one_two_member_active_backup_bond_and_round_trips():
    native = candidate_text()
    assert len(require_valid(native).commands) == 7
    model = parse("vyos", native)
    assert parse("vyos", translate("vyos", model)) == model
    interface = next(
        row for row in model[ROOT]["interfaces"]["interface"] if row["name"] == "bond0"
    )
    bond = interface["config"]["vyos-bonding"]
    assert bond["mode"] == "active-backup"
    assert bond["bond-member"] == [{"interface": "eth0"}, {"interface": "eth1"}]
    system = model[ROOT]["system"]["config"]
    assert system["vyos-commit-revisions"] == 25
    assert system["vyos-commit-confirm-action"] == "reload"


def test_runner_uses_two_separate_private_guest_hubs_and_no_confirm_command():
    runner = RUNNER.read_text(encoding="utf-8")
    container = CONTAINER.read_text(encoding="utf-8")
    assert 'if {$phase eq "bond"}' in runner
    assert "-netdev hubport,id=net0,hubid=0" in runner
    assert "-device virtio-net-pci,netdev=net0" in runner
    assert "-netdev hubport,id=net1,hubid=1" in runner
    assert "-device virtio-net-pci,netdev=net1" in runner
    assert "run ip -o link show" not in runner
    assert "if {$phase in {igp multicast discovery wan bond}}" in runner
    assert "string toupper $phase" in runner
    assert 'issue "commit" $cfg_prompt' in runner
    assert 'issue "commit-confirm' not in runner
    assert '"--network",' in container and '"none",' in container
    assert '"--cpus",' in container and '"1",' in container
    assert '"--memory",' in container and '"3g",' in container
    assert "bond)" in SHELL_RUNNER.read_text(encoding="utf-8")
    assert "bond)" in CONTAINER_SHELL.read_text(encoding="utf-8")


def test_sanitizer_accepts_exact_readback_and_removes_private_raw(tmp_path):
    expected = candidate_text().splitlines()
    scratch, capture = setup_scratch(tmp_path, raw=raw_readback(expected))
    result = sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "bond.raw.txt").exists()
    readback = (capture / "running-readback.set").read_text(encoding="utf-8")
    assert readback == candidate_text()
    assert MAC0 not in readback and MAC1 not in readback
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == "bond"
    assert provenance["guest_interfaces"] == ["eth0", "eth1"]
    assert provenance["bond_member_count"] == 2
    assert provenance["commit_readback_confirmed"] is True
    assert provenance["commit_confirm_experiment"] is False
    assert provenance["watchdog_or_reset_configured"] is False
    assert provenance["hardware_or_failover_behavior_asserted"] is False


@pytest.mark.parametrize(
    "mutation",
    [
        "missing-interface",
        "wrong-version",
        "unexpected-bond",
        "unexpected-recovery-setting",
        "duplicate-candidate",
        "changed-hardware-id",
        "bad-marker",
        "missing-candidate",
    ],
)
def test_sanitizer_fails_closed_on_incomplete_or_unexpected_results(tmp_path, mutation):
    expected = candidate_text().splitlines()
    kwargs: dict[str, object] = {}
    extra: list[str] = []
    if mutation == "missing-interface":
        kwargs["initial_eth1"] = False
    elif mutation == "wrong-version":
        kwargs["version"] = "VyOS 2026.12.23-0014-rolling"
    elif mutation == "unexpected-bond":
        extra.append("set interfaces bonding bond9 mode active-backup")
    elif mutation == "unexpected-recovery-setting":
        extra.append("set system config-management commit-revisions 26")
    elif mutation == "duplicate-candidate":
        kwargs["duplicate"] = expected[-1]
    elif mutation == "changed-hardware-id":
        kwargs["changed_mac"] = True
    elif mutation == "bad-marker":
        kwargs["end_marker"] = "BAD_END"
    raw = raw_readback(
        expected[:-1] if mutation == "missing-candidate" else expected,
        extra=extra,
        **kwargs,
    )
    scratch, capture = setup_scratch(tmp_path, raw=raw)
    result = sanitize(scratch, capture)
    assert result.returncode != 0
    assert not capture.exists()


@pytest.mark.parametrize("kind", ["duplicate-identity", "overlap", "alternate-spacing"])
def test_existing_candidate_or_unexpected_rows_cannot_certify_a_new_trial(tmp_path, kind):
    lines = candidate_text().splitlines()
    raw = raw_readback(lines)
    if kind == "duplicate-identity":
        raw = raw.replace(MAC1, MAC0)
    if kind == "overlap":
        raw = raw.replace("ROSETTA_BOND_INITIAL_END", lines[0] + "\nROSETTA_BOND_INITIAL_END")
    if kind == "alternate-spacing":
        raw = raw.replace(
            "ROSETTA_BOND_READBACK_END",
            "set    system  config-management commit-revisions 6\nROSETTA_BOND_READBACK_END",
        )
    scratch, capture = setup_scratch(tmp_path, raw=raw)
    assert sanitize(scratch, capture).returncode != 0
    assert not capture.exists()
