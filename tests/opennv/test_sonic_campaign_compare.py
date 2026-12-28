"""Fresh exports cannot replace frozen evidence or hide file differences."""

import json
from pathlib import Path

import pytest

from lab.sonic import compare_campaign as compare


@pytest.mark.parametrize("mutation", ["none", "bytes", "absent", "extra", "error"])
def test_comparison_uses_disposable_output_and_preserves_original(tmp_path, monkeypatch, mutation):
    monkeypatch.setattr(compare, "CAPTURES", tmp_path)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"campaign_id": "sonic-sample"}))
    original = tmp_path / "sonic-sample"
    original.mkdir()
    (original / "manifest.json").write_bytes(b"{}\n")
    output = []

    def export(command, *, cwd, check):
        assert command[:3] == ["bash", "lab/sonic/run.sh", "export-campaign"]
        assert check and cwd == compare.ROOT
        fresh = Path(command[-1])
        assert fresh != original and fresh.is_relative_to(tmp_path)
        output.append(fresh)
        fresh.mkdir()
        if mutation == "error":
            raise OSError
        if mutation != "absent":
            (fresh / "manifest.json").write_bytes(b"{}" if mutation == "bytes" else b"{}\n")
        if mutation == "extra":
            (fresh / "extra.json").write_text("{}")

    monkeypatch.setattr(compare.subprocess, "run", export)
    if mutation == "none":
        compare.compare(plan)
    else:
        with pytest.raises(OSError if mutation == "error" else ValueError):
            compare.compare(plan)
    assert output and not output[0].parent.exists()
    assert (original / "manifest.json").read_bytes() == b"{}\n"
