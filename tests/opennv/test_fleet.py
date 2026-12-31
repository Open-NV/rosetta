"""Full-profile regression and safe handling of incomplete batches."""

import json
import os
import sys
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ConfigError
from opennv_rosetta.cli import main
from opennv_rosetta.fleet import check_fleet

MANIFEST = Path(__file__).parents[2] / "fixtures/devices/fleet.json"
TEXT = "hostname PRIVATE\ninterface GigabitEthernet1\n description PRIVATE-LINE\n no shutdown\n"
ENTRY = {"platform": "iosxe", "candidate": "private.cfg", "readback": "state.cfg"}


def write(tmp, rows):
    path = tmp / "manifest.json"
    path.write_text(json.dumps({"input_kind": "sanitized", "devices": rows}))
    (tmp / "private.cfg").write_text(TEXT)
    (tmp / "state.cfg").write_text(TEXT)
    return path


def test_all_eight_independent_variants_are_compared():
    result = check_fleet(MANIFEST, require_all_profiles=True)
    assert result.input_kind == "synthetic"
    assert result.checked == result.passed == 8
    assert result.failed == 0 and result.passed_offline_checks
    assert not result.missing_profiles
    assert {row.platform for row in result.rows} == set(PLATFORMS)
    assert {row.comparison for row in result.rows} == {"equivalent-model"}
    assert not any(row.issues for row in result.rows)


def test_peer_as_change_has_a_safe_schema_path_on_every_profile(tmp_path):
    fleet = json.loads(MANIFEST.read_text())
    for row in fleet["devices"]:
        for kind in ("candidate", "readback"):
            text = (MANIFEST.parent / row[kind]).read_text()
            if kind == "readback":
                assert text.count("64513") == 1
                text = text.replace("64513", "64515")
            target = tmp_path / f"{row['platform']}-{kind}.txt"
            target.write_text(text)
            row[kind] = target.name
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps(fleet))
    result = check_fleet(path, require_all_profiles=True)
    assert result.failed == 8 and not result.missing_profiles
    for row in result.rows:
        assert row.comparison == "different"
        expected = (
            "routing/bgp/vrf-afi-safi"
            if row.platform == "iosxe_sdwan"
            else "routing/bgp/neighbor/config/remote-as"
        )
        assert row.changed_fields == (expected,)
        assert "64513" not in str(row) and "64515" not in str(row)


def test_xr_control_excludes_only_the_hardware_specific_mtu():
    root = MANIFEST.parent
    for original, control in (
        ("iosxr.cfg", "iosxr.cfg"),
        ("variants/iosxr.cfg", "iosxr-readback.cfg"),
    ):
        source = (root / original).read_text()
        assert source.count(" mtu 1500\n") == 1
        assert (root / "fleet" / control).read_text() == source.replace(" mtu 1500\n", "")


def test_partial_fleet_can_require_all_profiles(tmp_path):
    path = write(tmp_path, [ENTRY])
    single = check_fleet(path)
    assert single.rows[0].comparison == "identical" and single.passed_offline_checks
    complete = check_fleet(path, require_all_profiles=True)
    assert not complete.passed_offline_checks and complete.passed == 1
    assert set(complete.missing_profiles) == set(PLATFORMS) - {"iosxe"}


def test_bad_entries_do_not_hide_following_devices(tmp_path):
    path = write(
        tmp_path,
        [
            {**ENTRY, "readback": "changed.cfg"},
            {**ENTRY, "readback": "unknown.cfg"},
            {**ENTRY, "platform": "PRIVATE-PLATFORM"},
            {**ENTRY, "readback": "missing.cfg"},
            {**ENTRY, "readback": "bad-encoding.cfg"},
            {**ENTRY, "extra": "PRIVATE-PARAMETER"},
            ENTRY,
        ],
    )
    (tmp_path / "changed.cfg").write_text(TEXT.replace("no shutdown", "shutdown"))
    (tmp_path / "unknown.cfg").write_text(TEXT + "unknown PRIVATE-INPUT\n")
    (tmp_path / "bad-encoding.cfg").write_bytes(b"\xff")
    result = check_fleet(path)
    assert (result.checked, result.passed, result.failed) == (7, 1, 6)
    assert not result.passed_offline_checks
    assert result.rows[0].issues == ("configuration-drift",)
    assert result.rows[0].changed_fields == ("interfaces/interface/config/enabled",)
    assert all(not row.changed_fields for row in result.rows[1:])
    assert "readback-invalid-or-unsupported-configuration" in result.rows[1].issues
    assert result.rows[2].platform == "unknown"
    assert result.rows[-1].number == 7 and result.rows[-1].passed_offline_checks
    for term in ("private", "missing.cfg", "gigabitethernet", str(tmp_path)):
        assert term not in repr(result).lower()


def test_equal_unresolved_configurations_are_still_incomplete(tmp_path):
    path = write(tmp_path, [ENTRY])
    for filename in ("private.cfg", "state.cfg"):
        (tmp_path / filename).write_text(
            "router rip\n distribute-list prefix PRIVATE-FILTER in GigabitEthernet1\n"
        )
    result = check_fleet(path)
    assert result.rows[0].comparison == "identical"
    assert not result.passed_offline_checks
    assert set(result.rows[0].issues) == {
        "candidate-unresolved-rip-prefix-list",
        "readback-unresolved-rip-prefix-list",
        "candidate-unresolved-rip-interface",
        "readback-unresolved-rip-interface",
    }
    assert "PRIVATE-FILTER" not in repr(result)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "null",
        "[]",
        "{}",
        '{"input_kind":"sanitized","devices":[]}',
        '{"input_kind":"synthetic","devices":[{}],"devices":[{}]}',
        '{"input_kind":"PRIVATE","devices":[{}]}',
    ],
)
def test_invalid_manifest_never_counts_as_an_empty_success(tmp_path, value):
    path = tmp_path / "PRIVATE"
    path.write_text(value)
    with pytest.raises(ConfigError) as exc:
        check_fleet(path)
    assert "PRIVATE" not in str(exc.value)


@pytest.mark.parametrize(
    "mode",
    ["same", "hardlink", "duplicate", "absolute", "parent", "symlink", "directory", "named-pipe"],
)
def test_no_self_comparison_duplicate_evidence_or_unlisted_inputs(tmp_path, mode):
    entry = ENTRY.copy()
    entries = [entry]
    if mode == "duplicate":
        entries.append(entry)
    elif mode == "absolute":
        entry["readback"] = str(tmp_path / "state.cfg")
    elif mode == "parent":
        entry["readback"] = "../" + tmp_path.name + "/state.cfg"
    elif mode == "same":
        entry["readback"] = "private.cfg"
    else:
        entry["readback"] = "other"
    path = write(tmp_path, entries)
    other = tmp_path / "other"
    if mode == "hardlink":
        other.hardlink_to(tmp_path / "private.cfg")
    elif mode == "symlink":
        other.symlink_to(tmp_path / "state.cfg")
    elif mode == "directory":
        other.mkdir()
    elif mode == "named-pipe":
        os.mkfifo(other)
    result = check_fleet(path)
    assert not result.passed_offline_checks and result.failed == 1
    assert result.rows[-1].comparison == "unavailable"


@pytest.mark.parametrize("scenario", ["pass", "different", "missing-manifest", "incomplete"])
def test_fleet_cli_status_and_privacy(tmp_path, monkeypatch, capsys, scenario):
    path = write(tmp_path, [ENTRY])
    if scenario == "different":
        (tmp_path / "state.cfg").write_text(TEXT.replace("no shutdown", "shutdown"))
    if scenario == "missing-manifest":
        path = tmp_path / "PRIVATE-MANIFEST"
    args = ["rosetta", "check-fleet", str(path)]
    if scenario == "incomplete":
        args.append("--require-all-profiles")
    monkeypatch.setattr(sys, "argv", args)
    if scenario == "pass":
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == (2 if scenario == "missing-manifest" else 1)
    out, err = capsys.readouterr()
    assert "private" not in (out + err).lower()
    if out:
        assert json.loads(out)["passed_offline_checks"] == (scenario == "pass")
