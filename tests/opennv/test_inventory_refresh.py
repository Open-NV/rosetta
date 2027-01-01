"""A fast inventory refresh must never silently reuse changed examples."""

import hashlib
import json
from pathlib import Path

import pytest

from tools import inventory


def test_reuse_only_matching_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(inventory, "BASE", tmp_path)
    folder = tmp_path / "fixtures/baseline"
    folder.mkdir(parents=True)
    cases = [{"id": name, "native": name + "\n"} for name in ("device", "session", "fragment")]
    snapshots = {
        c["id"]: {"native_sha256": hashlib.sha256(c["native"].encode()).hexdigest(), "typed": None}
        for c in cases
    }
    snapshots["device"]["typed"] = {"config": {}}
    snapshots["session"]["xr_session"] = {"candidate": {}}
    (folder / "iosxr.json").write_text(json.dumps(snapshots))
    assert list(inventory.saved_research_states({"iosxr": cases}).values()) == [
        "Typed",
        "Candidate only",
        "Inspect only",
    ]
    for bad in (
        cases[:2],
        cases + cases[:1],
        [*cases, {"id": "new", "native": "new"}],
        [*cases[:-1], dict(cases[-1], native="changed")],
    ):
        with pytest.raises(ValueError):
            inventory.saved_research_states({"iosxr": bad})


def test_saved_coverage_matches_the_full_generated_page(monkeypatch):
    def forbidden(*args):
        raise AssertionError("Fast inventory refresh ran the parser")

    monkeypatch.setattr(inventory, "research_state", forbidden)
    page = inventory.INV / "coverage.md"
    assert dict(inventory.generate(from_baselines=True))[page] == Path(page).read_text()
