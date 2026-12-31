"""Identify files that have a separate checker without accepting them as device config."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta.audit import audit
from opennv_rosetta.cli import main
from opennv_rosetta.manager import audit_preview
from tools.case_review import CAPTURE_PLANS, CHANGE_MARKERS

FIXTURES = Path(__file__).parents[2] / "fixtures"


@pytest.mark.parametrize(
    "profile,collection,identifier,issue",
    [
        *((p, "research", i, "separate-capture-setup") for p, i in sorted(CAPTURE_PLANS)),
        *((p, "research", i, "separate-change-marker") for p, i in sorted(CHANGE_MARKERS)),
        ("iosxr", "research", "iosxr-replace-delimiters", "separate-xr-session"),
        ("iosxe_sdwan", "hardware", "iosxe-sdwan-system-preview", "separate-sdwan-session"),
        ("iosxe_sdwan", "hardware", "iosxe-sdwan-policy-tag-count", "separate-controller-policy"),
        ("nxos", "research", "nxos-checkpoint-create", "nxos-checkpoint-format-unrecognized"),
        ("ios", "hardware", "ios-lab-iosv-otv-unsupported-command", "ios-otv-check-image-support"),
        (
            "iosxe_sdwan",
            "research",
            "iosxe-sdwan-urpf-cli-addon-defect-reproducer",
            "managed-urpf-check-device-readback",
        ),
    ],
)
def test_unsupported_file_guidance(profile, collection, identifier, issue):
    cases = json.loads((FIXTURES / collection / f"{profile}.json").read_bytes())
    native = next(case["native"] for case in cases if case["id"] == identifier)
    result = audit(profile, native)
    assert result.issues == (issue,)
    assert result.input_status == "unsupported"
    assert not result.accepted and not result.input_round_tripped
    assert result.unsupported_stanzas > 0
    if issue.startswith("separate-"):
        mixed = audit(profile, native + "\nunknown PRIVATE\n")
        assert not mixed.accepted and not mixed.issues
        assert "PRIVATE" not in json.dumps(asdict(mixed))


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", "configure session PRIVATE\ncommit"),
        ("nxos", "configure session PRIVATE"),
        ("ios", "checkpoint PRIVATE"),
        ("iosxe", "monitor capture PRIVATE start"),
        ("iosxr", "hostname PRIVATE\ncommit confirmed 90"),
        ("iosxr", "hostname PRIVATE\ncommit\ncommit"),
        ("iosxe_sdwan", "policy\n data-policy PRIVATE\n  bad match"),
        ("iosxe_sdwan", "config-transaction\n abort"),
        ("iosxe_sdwan", "unknown\n description ip verify unicast source reachable-via any"),
        ("ios", "interface Overlay1\n description otv control-group PRIVATE"),
    ],
)
def test_wrong_profile_malformed_and_incidental_text_get_no_suggestion(profile, native):
    result = audit(profile, native)
    assert not result.issues
    assert "PRIVATE" not in json.dumps(asdict(result))


@pytest.mark.parametrize("example,side", [("addon", "proposed"), ("omitted", "existing")])
def test_manager_readback_warning_is_attached_only_to_affected_side(example, side):
    preview = audit_preview((FIXTURES / "manager" / f"urpf-cli-{example}.json").read_text())
    assert not preview.accepted
    for name in ("existing", "proposed"):
        expected = ("managed-urpf-check-device-readback",) if side == name else ()
        assert getattr(preview, name).issues == expected
    assert "GigabitEthernet" not in json.dumps(asdict(preview))


def test_saved_xr_commit_stays_separate_and_private(tmp_path, monkeypatch, capsys):
    path = tmp_path / "PRIVATE_FILE"
    path.write_bytes(b"hostname PRIVATE-NAME\r\n commit\r\n")
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit", "iosxr", str(path)])
    with pytest.raises(SystemExit) as status:
        main()
    assert status.value.code == 1
    output = capsys.readouterr()
    assert json.loads(output.out)["issues"] == ["separate-xr-session"]
    assert "PRIVATE" not in output.out and not output.err

    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-xr-session", str(path)])
    main()
    output = capsys.readouterr()
    assert json.loads(output.out) == {
        "round_trip": True,
        "explicit_commit": True,
        "deployment_blocked": True,
        "reviews": ["device-commit-state-unverified"],
    }
    assert not output.err


@pytest.mark.parametrize("action", [("audit", "iosxr"), ("audit-xr-session",), ("audit-preview",)])
def test_audit_errors_omit_private_path_and_input(action, tmp_path, monkeypatch, capsys):
    path = tmp_path / "PRIVATE_LOCATION"
    monkeypatch.setattr(sys, "argv", ["rosetta", *action, str(path)])
    for content in (None, b"\xff", b"unknown SECRET_VALUE\ncommit\n"):
        if content is not None:
            path.write_bytes(content)
        with pytest.raises(SystemExit) as status:
            main()
        assert status.value.code == (
            1 if action[0] == "audit" and content and content.isascii() else 2
        )
        out, err = capsys.readouterr()
        assert "PRIVATE" not in out + err and "SECRET_VALUE" not in out + err
