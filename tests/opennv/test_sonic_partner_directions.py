"""A single flipped family or direction must never pass partner verification."""

import json

import pytest

from lab.sonic.rip.partner import guest, run
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip

CASES = [
    ("cross-a", 9, 6),
    ("cross-b", 6, 9),
    ("passive4", 5, 4),
    ("passive6", 5, 1),
    ("passive-both", 5, 0),
]


def fake(name, inbound, outbound):
    candidate = run.inputs(name)[3]
    return {
        "phase": "complete",
        "scoped_config": guest.project(candidate, candidate),
        "before": 0,
        "installed": inbound,
        "exported": outbound,
        "during_withdrawal": 0,
        "remaining": 0,
    }


@pytest.mark.parametrize("name,inbound,outbound", CASES)
def test_selected_routes_are_independent(name, inbound, outbound):
    result = fake(name, inbound, outbound)
    assert run.check(name, result)["matched"]
    model = parse_frr_rip(result["scoped_config"])
    assert parse_frr_rip(render_frr_rip(model)) == model
    for key in ("installed", "exported"):
        for bit in (1, 2, 4, 8):
            with pytest.raises(ValueError):
                run.check(name, {**result, key: result[key] ^ bit})
    with pytest.raises(ValueError):
        run.check(name, {**result, "during_withdrawal": inbound})
    with pytest.raises(ValueError):
        run.check(name, {**result, "exported": True})


@pytest.mark.parametrize("name,inbound,outbound", CASES)
def test_candidate_selectors_against_masks(name, inbound, outbound):
    text = run.inputs(name)[3]
    first, second = text.split("!\n")
    for section, index in ((first, 0), (second, 2)):
        passive = " passive-interface Ethernet0\n" in section
        assert passive == (outbound & (3 << index) == 0)
        assert " passive-interface Ethernet4\n" in section
    for direction, nets, mask in (("IN", guest.NETS, inbound), ("OUT", guest.LAN, outbound)):
        for i, net in enumerate(nets):
            if name.startswith("cross-"):
                selector = "10 permit" if mask & (1 << i) else "5 deny"
                assert f"PARTNER-{direction} seq {selector} {net}\n" in text
    if name.startswith("passive"):
        assert text.replace(" passive-interface Ethernet0\n", "") == run.inputs("a")[3]


def test_verification_failure_keeps_only_masks(tmp_path, monkeypatch):
    result = fake("passive-both", 5, 1)
    result["scoped_config"] += "hostname PRIVATE\n"
    monkeypatch.setattr(run, "execute", lambda _: result)
    target = tmp_path / "results"
    with pytest.raises(ValueError):
        run.run(target, ("passive-both",))
    (record,) = target.iterdir()
    assert json.loads(record.read_text()) == {
        "phase": "verification",
        "masks": {k: result[k] for k in run.MASKS},
    }
