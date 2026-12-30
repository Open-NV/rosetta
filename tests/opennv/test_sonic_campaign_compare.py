"""Fresh exports cannot replace frozen evidence or hide file differences."""

import json
import subprocess
from pathlib import Path

import pytest

from lab.sonic import compare_campaign as compare


@pytest.mark.parametrize("failed", [0, 1])
@pytest.mark.parametrize(
    "mutation",
    [
        "none",
        "bytes",
        "case",
        "absent",
        "extra",
        "error",
        "status",
        "aborted",
        "missing-frozen",
        "bad-count",
    ],
)
def test_comparison_uses_disposable_output_and_preserves_original(
    tmp_path, monkeypatch, mutation, failed
):
    monkeypatch.setattr(compare, "CAPTURES", tmp_path)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"campaign_id": "sonic-sample", "source_fixture_ids": ["a"]}))
    original = tmp_path / "sonic-sample"
    original.mkdir()
    expected = json.dumps(
        {
            "campaign_id": "sonic-sample",
            "failed": 1 - failed if mutation == "bad-count" else failed,
            "passed": 1 - failed,
            "cases": [{"case_id": "a", "status": "failed" if failed else "passed"}],
        }
    ).encode()
    (original / "manifest.json").write_bytes(expected)
    if mutation != "missing-frozen":
        (original / "a.json").write_bytes(b"{}\n")
    output = []

    def export(command, *, cwd, check):
        assert command[:3] == ["bash", "lab/sonic/run.sh", "export-campaign"]
        assert not check and cwd == compare.ROOT
        fresh = Path(command[-1])
        assert fresh != original and fresh.is_relative_to(tmp_path)
        output.append(fresh)
        fresh.mkdir()
        if mutation == "error":
            raise OSError
        if mutation != "absent":
            (fresh / "manifest.json").write_bytes(
                expected + (b"\n" if mutation == "bytes" else b"")
            )
        (fresh / "a.json").write_bytes(b"{}" if mutation == "case" else b"{}\n")
        if mutation == "extra":
            (fresh / "extra.json").write_text("{}")
        return subprocess.CompletedProcess(
            command, {"aborted": 2, "status": 1 - failed}.get(mutation, failed)
        )

    monkeypatch.setattr(compare.subprocess, "run", export)
    if mutation == "none":
        compare.compare(plan)
    else:
        with pytest.raises(OSError if mutation == "error" else ValueError):
            compare.compare(plan)
    if mutation in {"missing-frozen", "bad-count"}:
        assert not output
    else:
        assert output and not output[0].parent.exists()
    assert (original / "manifest.json").read_bytes() == expected
    if mutation != "missing-frozen":
        assert (original / "a.json").read_bytes() == b"{}\n"
