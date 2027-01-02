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
ARCHIVED_RUNNER_SHA256 = {
    "lab/eos/policy/invoke.py": "6610c07a327be54b09333e8e9af941dad87ca53fe003659f161517968f24117e",
    "lab/eos/policy/session.py": "46d2c33c80680d1f1e84be3c78049992281d46eabeb5263138ccba499ab527d9",
    "lab/eos/policy/continue_policy.py": "b16da2ade5694d0128473972873262a4b218db7a3ea2e6539b6138e45debc406",
    "lab/eos/peer/peer_worker.py": "d24d261d970cd6b81bb7ad309e5aa25130b238271c449c4eb3dfac870ae50cc9",
    "lab/eos/run.sh": "0c7aeee619a7535a5733e80d5df59e9ea6606ec95741810001105e30c856454c",
}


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


@pytest.mark.parametrize("selector", ["standard", "extended"])
def test_saved_exchange_checks_the_allowed_prefix_on_the_expected_peer(selector):
    import hashlib
    from datetime import datetime

    mode = "policy-" + selector
    root = BASE / "fixtures/captures/eos" / mode
    (trial,) = list(root.glob("trial-*.json"))
    record = json.loads(trial.read_text())
    assert record["platform"] == "eos" and record["release"] == "4.35.8M"
    assert (
        record["selector"] == selector
        and not record["forwarding_tested"]
        and not record["persistence_tested"]
    )
    assert record["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert record["runner_revision"] == "8775467d47045f5a55e0a147dac751559d3ec48b"
    assert set(record["runner_sha256"]) == {
        "lab/eos/" + name
        for name in (
            "run.sh",
            "cli_session.py",
            "peer/peer_worker.py",
            "peer/prepare.py",
            "peer/invoke.py",
            "policy/continue_policy.py",
            "policy/session.py",
            "policy/invoke.py",
            "policy/med_wire.py",
            "policy/community_wire.py",
            "policy/peer_worker.py",
        )
    }
    for name, digest in record["runner_sha256"].items():
        if name in ARCHIVED_RUNNER_SHA256:
            assert digest == ARCHIVED_RUNNER_SHA256[name]
        else:
            assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == digest
    assert record["artifacts"] == {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ("candidate.txt", "communities.cfg", "exchange.json")
    }
    cli = (root / "candidate.txt").read_text().splitlines()
    assert [command.replace("interface Ethernet1/1", "interface Ethernet1") for command in cli] == [
        cmd for cmd, _ in continue_policy.steps(session.STEPS, med=True, selector=selector)
    ]
    observed = (root / "communities.cfg").read_text()
    assert observed == continue_policy.selected_config(observed, med=True, selector=selector)
    assert parse("eos", observed) == parse("eos", selected(selector))
    event = json.loads((root / "exchange.json").read_text())
    assert (
        datetime.fromisoformat(record["started_utc"])
        < datetime.fromisoformat(event["captured_utc"]).replace(microsecond=0)
        <= datetime.fromisoformat(record["finished_utc"])
    )
    assert event["container_network_mode"] == "none" and event["peer_namespace"] == "rosetta-peer"
    assert not event["raw_cli_output_retained"]
    assert event["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    checks = event["checks"]
    assert checks["community_selector"] == selector
    assert checks["exported_med"] == 75
    assert checks["exported_standard_communities"] == (
        ["64512:120"] if selector == "standard" else []
    )
    assert checks["other_community_attributes"] is False
    assert checks["outbound_exact_set"] == ["198.51.100.0/25"]
    for key in (
        "inbound_rechecked_after_export",
        "inbound_allowed_selected_via_peer",
        "inbound_denied_absent",
        "both_export_candidates_selected_locally",
        "outbound_denied_absent",
        "accepted_inbound_absent_after_withdrawal",
        "local_allowed_export_still_present",
        "local_denied_export_still_present",
    ):
        assert checks[key] is True
