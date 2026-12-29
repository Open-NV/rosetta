"""Exercise the same policy, peer decoder and configuration scope used by cEOS."""

import json
from pathlib import Path

import pytest

from lab.eos.policy import continue_policy, invoke, session
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]
MED = "   set metric 75\n"


def _config():
    before = (BASE / "fixtures/captures/eos/policy-continue/continuation.cfg").read_text()
    line = "route-map LAB-EOS-OUT permit 30\n   match ip address prefix-list LAB-EOS-OUT\n"
    assert before.count(line) == 1
    return before.replace(line, line + MED)


def test_med_variant_extends_only_final_permit_and_keeps_policy_direction():
    steps = continue_policy.steps(session.STEPS, med=True)
    commands = [text for text, _ in steps]
    index = commands.index("set metric 75")
    assert commands[index - 2 : index + 2] == [
        "route-map LAB-EOS-OUT permit 30",
        continue_policy.OUT_BOTH,
        "set metric 75",
        "exit",
    ]
    assert steps[:index] + steps[index + 1 :] == continue_policy.steps(session.STEPS)
    expected = _config()
    assert continue_policy.selected_config("hostname OTHER\n" + expected, med=True) == expected
    data = parse("eos", expected)
    assert parse("eos", translate("eos", data)) == data
    outbound = next(
        item for item in data[ROOT]["routing-policy"]["route-map"] if item["name"] == "LAB-EOS-OUT"
    )
    assert outbound["statement"][-1]["set-metric"] == {
        "profile": "eos",
        "operation": "replace",
        "value": 75,
    }
    assert (
        check_device(
            "eos", expected, readback=expected.replace("metric 75", "metric 76")
        ).comparison
        == "different"
    )


@pytest.mark.parametrize(
    "change",
    ["duplicate", "missing", "wrong-parent", "number", "foreign", "prefix", "depth", "attachment"],
)
def test_conditional_readback_is_exact(change):
    native = _config()
    modified = {
        "duplicate": native.replace(MED, MED * 2),
        "missing": native.replace(MED, ""),
        "wrong-parent": native.replace(MED, "").replace(
            "   continue 30\n", "   continue 30\n" + MED
        ),
        "number": native.replace(MED, "   set metric 76\n"),
        "foreign": native.replace(MED, MED + "   set local-preference 75\n"),
        "prefix": native.replace("198.51.100.0/25", "198.51.100.0/26"),
        "depth": native.replace(MED, "   " + MED),
        "attachment": native.replace("LAB-EOS-OUT out", "LAB-EOS-OUT in"),
    }[change]
    with pytest.raises(RuntimeError):
        continue_policy.selected_config(modified, med=True)


def worker(med):
    source = invoke.worker_source(med=med)
    scope = {"__name__": "test_policy_worker"}
    exec(compile(source, "<isolated EOS policy peer>", "exec"), scope)
    return scope


def test_actual_worker_assembly_demands_the_attribute_on_every_announcement():
    active = worker(True)
    control = worker(False)
    prefix = active["POLICY_ALLOWED_OUT"]
    original = active["make_update_many"]([prefix])[19:]
    assert control["policy_update"](original) == ([], [prefix])
    with pytest.raises(active["BgpError"], match="MED"):
        active["policy_update"](original)
    length = int.from_bytes(original[2:4], "big")
    med = bytes.fromhex("80 04 04 00 00 00 4b")
    body = original[:2] + (length + len(med)).to_bytes(2, "big") + med + original[4:]
    assert active["policy_update"](body) == ([], [prefix])
    for wrong in (body.replace(med, med[:-1] + b"\x4a"), original):
        with pytest.raises(active["BgpError"], match="MED"):
            active["policy_update"](wrong)
    assert active["policy_update"](active["make_withdrawals"]([prefix])[19:]) == ([prefix], [])
    assert active["policy_update"](b"\x00" * 4) == ([], [])


def test_med_mode_uses_its_own_capture_and_completion_marker(monkeypatch, tmp_path):
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path))
    saved = invoke.save_evidence({"inbound_rechecked_after_export": True, "exported_med": 75})
    assert saved.parent == tmp_path / "policy-med"
    assert json.loads(saved.read_text())["checks"]["exported_med"] == 75
    assert "export_med_75_verified" in invoke.peer_invoke.WORKER_EVENTS
    assert "policy-med) start_container policy-med ;;" in (BASE / "lab/eos/run.sh").read_text()
