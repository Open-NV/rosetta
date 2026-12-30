"""Keep the cEOS readback cases scoped to independent unbound IPv6 ACLs."""

import json
from pathlib import Path

from lab.eos.campaign.run import filter_readback, get_case_set, prompt_matches
from opennv_rosetta import parse, translate

ROOT = Path(__file__).resolve().parents[2]
PLAN = "eos-icmp6-v1"


def test_independent_ethernet_lab_acl_prompts_and_allowlists():
    _, cases, markers = get_case_set(PLAN)
    assert [case["id"] for case in cases] == ["neighbors", "host", "range", "code", "names", "size"]
    assert len(set(markers)) == len(cases)
    examples = {
        c["id"]: c["native"] for c in json.loads((ROOT / "fixtures/research/eos.json").read_text())
    }
    for case, header in zip(cases, markers, strict=True):
        steps = case["steps"]
        assert header.startswith("ipv6 access-list EDGE-")
        assert steps[0] == {"command": "configure", "mode": "global"}
        assert steps[1]["command"] == header == case["expected"][0]
        mode = steps[1]["mode"]
        assert prompt_matches("lab", f"lab(config-ipv6-acl-{header.split()[-1]})#", mode)
        assert not prompt_matches("lab", "lab(config-ipv6-acl-OTHER)#", mode)
        assert all(step["mode"] == mode for step in steps[1:])
        assert all(step["command"].split()[0].isdecimal() for step in steps[2:])
        assert [" " + step["command"] for step in steps[2:]] == case["expected"][1:]
        native = "\n".join(case["expected"]) + "\n"
        assert filter_readback(native.replace(header, header + "OTHER"), case["expected"])[0] == []
        if case["id"] in {"neighbors", "host"}:
            assert native == examples["eos-acl-ipv6-icmp6-" + case["id"]]
        if case["id"] in {"neighbors", "host", "range"}:
            doc = parse("eos", native)
            assert parse("eos", translate("eos", doc)) == doc
