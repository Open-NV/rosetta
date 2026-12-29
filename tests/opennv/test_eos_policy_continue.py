"""Detect direction, indentation, duplicate, and jumped-clause mistakes before lab use."""

from pathlib import Path

import pytest

from lab.eos.policy import continue_policy as plan
from lab.eos.policy import session
from opennv_rosetta import parse, translate


def running_fixture():
    return (
        "!\n".join(
            [line + "\n" for line in plan.PREFIXES]
            + [key + "\n   " + "\n   ".join(values) + "\n" for key, values in plan.MAPS.items()]
        )
        + "!\nrouter bgp 64512\n   "
        + "\n   ".join(plan.ATTACHMENTS)
        + "\n"
    )


def test_policy_plan_and_scoped_readback():
    commands = [line for line, _ in plan.steps(session.STEPS)]
    assert commands.count("continue 30") == commands.count("continue") == 1
    assert commands.count(plan.IN_BOTH) == 3 and commands.count(plan.OUT_BOTH) == 2
    filtered = plan.selected_config("hostname IGNORED\n" + running_fixture())
    assert "IGNORED" not in filtered
    assert plan.selected_config(running_fixture().replace("continue\n", "continue  \n")) == filtered
    model = parse("eos", filtered)
    assert parse("eos", translate("eos", model)) == model
    runner = (Path(__file__).resolve().parents[2] / "lab/eos/run.sh").read_text()
    assert "policy-continue) start_container policy-continue ;;" in runner
    assert 'policy/session.py" "$cid" "$policy_dir" "$mode"' in runner
    assert 'policy/invoke.py" "$cid" "$mode"' in runner


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("   continue 30", "   continue"),
        ("   continue 30", "   continue 30\n   continue 30"),
        ("   continue 30", "   continue 30\n   set metric 20"),
        ("   continue 30", "      continue 30"),
        ("   continue 30", "!\nroute-map UNRELATED permit 10\n   continue 30"),
        (plan.IN_BOTH, "match ip address prefix-list LAB-DENY-IN"),
        ("route-map LAB-PEER-IN deny 20", "route-map LAB-PEER-IN deny 21"),
        ("   " + plan.ATTACHMENTS[1], "      " + plan.ATTACHMENTS[1]),
        ("router bgp 64512", "router bgp 64512\nrouter bgp 64514"),
        ("LAB-EOS-OUT out", "LAB-EOS-OUT in"),
        (plan.PREFIXES[0], plan.PREFIXES[0] + "\n" + plan.PREFIXES[0]),
    ],
)
def test_malformed_or_wrongly_scoped_config_fails_closed(before, after):
    fixture = running_fixture()
    assert before in fixture
    with pytest.raises(RuntimeError):
        plan.selected_config(fixture.replace(before, after, 1))


def test_peer_exchange_and_actual_policy_are_pinned_together():
    import json

    from opennv_rosetta import ROOT

    root = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/policy-continue"
    actual = (root / "continuation.cfg").read_text()
    assert plan.selected_config(actual) == actual
    device = parse("eos", actual)
    assert parse("eos", translate("eos", device)) == device
    expected = parse("eos", plan.selected_config(running_fixture()))
    # EOS sorts named definitions, while rule order inside each definition matters.
    for model in (device, expected):
        for kind in ("route-map", "prefix-list"):
            model[ROOT]["routing-policy"][kind].sort(key=lambda row: row["name"])
    assert device == expected
    maps = device[ROOT]["routing-policy"]["route-map"]
    assert {
        (row["name"], item["sequence"]): item["on-match"]
        for row in maps
        for item in row["statement"]
        if "on-match" in item
    } == {
        ("LAB-PEER-IN", 10): {"profile": "eos", "goto": 30},
        ("LAB-EOS-OUT", 10): {"profile": "eos", "next": True},
    }
    report = json.loads((root / "readback.json").read_bytes())
    assert report["container_network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["synthetic_policy"] == {
        "accepted_inbound": "203.0.113.0/25",
        "denied_inbound": "203.0.113.128/25",
        "accepted_outbound": "198.51.100.0/25",
        "denied_outbound": "198.51.100.128/25",
    }
    assert report["checks"] == {
        "inbound_rechecked_after_export": True,
        "inbound_allowed_selected_via_peer": True,
        "inbound_denied_absent": True,
        "both_export_candidates_selected_locally": True,
        "outbound_exact_set": ["198.51.100.0/25"],
        "outbound_denied_absent": True,
        "accepted_inbound_absent_after_withdrawal": True,
        "local_allowed_export_still_present": True,
        "local_denied_export_still_present": True,
    }
