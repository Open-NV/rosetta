"""Keep the isolated EOS export controls identical except for community transmission."""

import json
from pathlib import Path

import pytest

from lab.eos.policy import continue_policy, invoke, session
from opennv_rosetta import ROOT, parse, translate

BASE = Path(__file__).parents[2]
CONTROL = BASE / "fixtures/captures/eos/policy-med/med.cfg"
COMMUNITY = "   set community 64512:120 additive\n"
TAGS = bytes.fromhex("c0 08 04 fc 00 00 78")
MED = bytes.fromhex("80 04 04 00 00 00 4b")


def selected(selector):
    config = CONTROL.read_text().replace("   set metric 75\n", "   set metric 75\n" + COMMUNITY)
    return config + "   " + continue_policy.selector_line(selector) + "\n"


@pytest.mark.parametrize("selector", ["standard", "extended"])
def test_changes_are_pinned_to_the_last_outbound_permit_and_neighbor(selector):
    mode = "policy-" + selector
    assert continue_policy.MODES[mode] == selector
    plan = continue_policy.steps(session.STEPS, med=True, selector=selector)
    base = continue_policy.steps(session.STEPS, med=True)
    option = (continue_policy.selector_line(selector), "bgp")
    setter = (COMMUNITY.strip(), "route-map")
    assert plan.index(option) == plan.index(("address-family ipv4", "bgp-af")) - 1
    assert plan.index(setter) == plan.index(("set metric 75", "route-map")) + 1
    assert [step for step in plan if step not in (option, setter)] == base
    scoped = selected(selector)
    assert continue_policy.selected_config(scoped, med=True, selector=selector) == scoped
    model = parse("eos", scoped)
    assert parse("eos", translate("eos", model)) == model
    (peer,) = model[ROOT]["routing"]["bgp"]["neighbor"]
    assert peer["config"]["peer-controls"]["eos-send-community"] == [selector]
    for bad in [
        scoped.replace(COMMUNITY, ""),
        scoped.replace(COMMUNITY, COMMUNITY * 2),
        scoped.replace(COMMUNITY, "").replace("   continue 30\n", COMMUNITY + "   continue 30\n"),
        scoped.replace("64512:120", "64512:121"),
        scoped.replace(option[0], "   " + option[0]),
        scoped.replace("send-community " + selector, "send-community large"),
        scoped + f"   {option[0]}\n",
    ]:
        with pytest.raises(RuntimeError):
            continue_policy.selected_config(bad, med=True, selector=selector)
    lines = (BASE / "lab/eos/run.sh").read_text().splitlines()
    assert any(f"{mode}) start_container {mode} ;;" in line for line in lines)
    for line in lines:
        if """ "$mode" == 'policy-med'""" in line:
            assert f""" "$mode" == '{mode}'""" in line


def assemble(selector):
    code = invoke.worker_source(med=True, selector=selector)
    scope = {"__name__": "synthetic_peer"}
    exec(compile(code, "<disposable community peer>", "exec"), scope)
    return scope


@pytest.mark.parametrize("selector", ["standard", "extended"])
def test_assembled_worker_requires_med_and_exact_attribute_on_each_update(selector):
    scope = assemble(selector)
    prefix = scope["POLICY_ALLOWED_OUT"]
    raw = scope["make_update_many"]([prefix])[19:]
    length = int.from_bytes(raw[2:4], "big")

    def message(extra):
        return raw[:2] + (length + len(extra)).to_bytes(2, "big") + extra + raw[4:]

    wanted = MED + TAGS if selector == "standard" else MED
    wrong = MED if selector == "standard" else MED + TAGS
    assert scope["policy_update"](message(wanted)) == ([], [prefix])
    for extra in (wrong, TAGS, MED + TAGS * 2, MED + TAGS[:-1] + b"\x79", MED * 2, b""):
        with pytest.raises(scope["BgpError"]):
            scope["policy_update"](message(extra))
    assert scope["policy_update"](scope["make_withdrawals"]([prefix])[19:]) == ([prefix], [])
    assert scope["policy_update"](b"\0" * 4) == ([], [])
    assert scope["policy_update"](message(wanted)) == ([], [prefix])


def test_capture_modes_are_isolated_and_selector_is_not_free_form(monkeypatch, tmp_path):
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path))
    for selector in ("standard", "extended"):
        path = invoke.save_evidence({"community_selector": selector, "exported_med": 75})
        assert path.parent == tmp_path / ("policy-" + selector)
        assert json.loads(path.read_text())["checks"]["community_selector"] == selector
    for selector in ("all", "standard extended", "../x", ""):
        with pytest.raises(invoke.PolicyError):
            invoke.worker_source(med=True, selector=selector)
        with pytest.raises(invoke.PolicyError):
            invoke.save_evidence({"community_selector": selector})
        with pytest.raises(ValueError):
            continue_policy.steps(session.STEPS, med=True, selector=selector)
    with pytest.raises(invoke.PolicyError):
        invoke.worker_source(selector="standard")
    with pytest.raises(ValueError):
        continue_policy.steps(session.STEPS, selector="extended")
