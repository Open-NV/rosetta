from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PHASE = "v3links"
FIXTURE = ROOT / "lab/vyos/v3links/candidate.set"
SANITIZER = ROOT / "lab/vyos/sanitize-config-capture.py"
VERSION = "VyOS 2026.12.24-0014-rolling"
ETH_PARENT = "set interfaces ethernet eth0"
ETH_HW_ID = "set interfaces ethernet eth0 hw-id 02:00:00:00:00:43"
LO_PARENT = "set interfaces loopback lo"


def _candidate() -> list[str]:
    return [line for line in FIXTURE.read_text(encoding="utf-8").splitlines() if line]


def _raw(
    final: list[str] | None = None,
    *,
    initial: list[str] | None = None,
    version: str = VERSION,
    initial_start: str = "ROSETTA_V3LINKS_INITIAL_START",
    initial_end: str = "ROSETTA_V3LINKS_INITIAL_END",
    start: str = "ROSETTA_V3LINKS_READBACK_START",
    end: str = "ROSETTA_V3LINKS_READBACK_END",
    fr_lines: list[str] | None = None,
) -> str:
    rows = [initial_start, "show configuration commands", *(initial or []), initial_end]
    rows.extend(
        [f"Version: {version}", start, "show configuration commands", *(final or _candidate()), end]
    )
    if fr_lines is not None:
        rows.extend(["ROSETTA_V3LINKS_FRR_START", *fr_lines, "ROSETTA_V3LINKS_FRR_END"])
    return "\n".join(rows) + "\n"


def _sanitize(scratch: Path, capture: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SANITIZER), str(scratch), str(capture), PHASE],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


def _write_scratch(scratch: Path, *, candidate: list[str] | None = None, raw: str | None = None):
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "v3links.set").write_text(
        "\n".join(_candidate() if candidate is None else candidate) + "\n",
        encoding="utf-8",
    )
    (scratch / "v3links.raw.txt").write_text(
        _raw() if raw is None else raw,
        encoding="utf-8",
    )


def test_accepts_complete_private_capture_and_preserves_candidate_order(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    parents = [ETH_PARENT, ETH_HW_ID, LO_PARENT]
    _write_scratch(scratch, raw=_raw(final=[ETH_HW_ID, *_candidate()], initial=parents))

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    assert not (scratch / "v3links.raw.txt").exists()
    assert (capture / "candidate.set").read_text(encoding="utf-8") == FIXTURE.read_text(
        encoding="utf-8"
    )
    assert (capture / "running-readback.set").read_text(
        encoding="utf-8"
    ).splitlines() == _candidate()
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["phase"] == PHASE
    assert provenance["readback_statement_count"] == 16
    assert provenance["prerequisites"] == ["eth0", "lo"]
    assert provenance["neighbor_adjacency_asserted"] is False
    assert provenance["ipv6_forwarding_asserted"] is False


@pytest.mark.parametrize(
    "mutation",
    [
        "missing-setting",
        "duplicate-setting",
        "unexpected-ospfv3-setting",
        "wrong-interface-scope",
        "changed-eth0-parent",
        "changed-loopback-parent",
    ],
)
def test_rejects_config_drift_duplicates_and_parent_identity_changes(tmp_path: Path, mutation: str):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    lines = _candidate()
    parents = [ETH_PARENT, ETH_HW_ID, LO_PARENT]
    final = [*parents, *lines]
    initial = parents
    if mutation == "missing-setting":
        final.remove("set protocols ospfv3 interface eth0 instance-id 7")
    elif mutation == "duplicate-setting":
        final.append("set protocols ospfv3 interface eth0 priority 0")
    elif mutation == "unexpected-ospfv3-setting":
        final.append("set protocols ospfv3 interface eth0 mtu-ignore")
    elif mutation == "wrong-interface-scope":
        final.append("set protocols ospfv3 interface eth1 area 0")
    elif mutation == "changed-eth0-parent":
        final.remove(ETH_HW_ID)
    elif mutation == "changed-loopback-parent":
        final.remove("set interfaces loopback lo address 2001:db8:3::3/128")
        final.append("set interfaces loopback lo address 2001:db8:3::33/128")
    _write_scratch(scratch, raw=_raw(final=final, initial=initial))

    assert _sanitize(scratch, capture).returncode != 0
    assert not capture.exists()


@pytest.mark.parametrize(
    "overrides",
    [
        {"initial_start": "WRONG_INITIAL_START"},
        {"initial_end": "WRONG_INITIAL_END"},
        {"start": "WRONG_READBACK_START"},
        {"end": "WRONG_READBACK_END"},
        {"version": "VyOS 2026.12.24-0015-rolling"},
    ],
)
def test_rejects_wrong_markers_and_release(tmp_path: Path, overrides: dict[str, str]):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    _write_scratch(scratch, raw=_raw(**overrides))
    assert _sanitize(scratch, capture).returncode != 0
    assert not capture.exists()


def test_rejects_duplicate_markers(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    raw = _raw().replace(
        "ROSETTA_V3LINKS_READBACK_START",
        "ROSETTA_V3LINKS_READBACK_START\nROSETTA_V3LINKS_READBACK_START",
    )
    _write_scratch(scratch, raw=raw)
    assert _sanitize(scratch, capture).returncode != 0
    assert not capture.exists()


def test_rejects_changed_private_candidate(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    modified = _candidate()
    modified[0] = "set system host-name changed-host"
    _write_scratch(scratch, candidate=modified)
    assert _sanitize(scratch, capture).returncode != 0
    assert not capture.exists()


def test_optional_frr_readback_keeps_only_exact_commands_in_correct_scopes(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    frr = [
        "interface eth0",
        " ipv6 ospf6 area 0.0.0.0",
        " ipv6 ospf6 network broadcast",
        " ipv6 ospf6 priority 0",
        " ipv6 ospf6 hello-interval 5",
        " ipv6 ospf6 dead-interval 20",
        " ipv6 ospf6 retransmit-interval 2",
        " ipv6 ospf6 transmit-delay 2",
        " ipv6 ospf6 ifmtu 1400",
        " ipv6 ospf6 instance-id 7",
        " ipv6 ospf6 cost 25",
        "interface eth1",
        " ipv6 ospf6 area 0.0.0.0",
        "interface lo",
        " ipv6 ospf6 area 0.0.0.0",
        " ipv6 ospf6 passive",
        "router ospf6",
        " ospf6 router-id 192.0.2.43",
        "!",
    ]
    _write_scratch(scratch, raw=_raw(fr_lines=frr))

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    matched = provenance["frr_matched_statements"]
    assert "interface eth1" not in matched
    assert matched["interface eth0"] == [
        "ipv6 ospf6 area 0.0.0.0",
        "ipv6 ospf6 network broadcast",
        "ipv6 ospf6 priority 0",
        "ipv6 ospf6 hello-interval 5",
        "ipv6 ospf6 dead-interval 20",
        "ipv6 ospf6 retransmit-interval 2",
        "ipv6 ospf6 transmit-delay 2",
        "ipv6 ospf6 ifmtu 1400",
        "ipv6 ospf6 instance-id 7",
        "ipv6 ospf6 cost 25",
    ]
    assert matched["interface lo"] == ["ipv6 ospf6 area 0.0.0.0", "ipv6 ospf6 passive"]
    assert matched["router ospf6"] == ["ospf6 router-id 192.0.2.43"]


def test_optional_frr_readback_duplicate_omits_all_matches(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    frr = [
        "interface eth0",
        " ipv6 ospf6 area 0.0.0.0",
        " ipv6 ospf6 area 0.0.0.0",
    ]
    _write_scratch(scratch, raw=_raw(fr_lines=frr))

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["frr_matched_statements"] == {}


def test_optional_frr_readback_missing_markers_is_omitted(tmp_path: Path):
    scratch, capture = tmp_path / "scratch", tmp_path / "capture"
    raw = _raw(fr_lines=["interface eth0", " ipv6 ospf6 area 0.0.0.0"])
    raw = raw.replace("ROSETTA_V3LINKS_FRR_END", "BAD_FRR_END")
    _write_scratch(scratch, raw=raw)

    result = _sanitize(scratch, capture)
    assert result.returncode == 0, result.stderr
    provenance = json.loads((capture / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["frr_matched_statements"] == {}
