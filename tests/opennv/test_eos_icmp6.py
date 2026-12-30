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


def test_original_commands_and_all_three_comparisons_replay():
    from hashlib import sha256

    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import check_device

    _, original, _ = get_case_set(PLAN)
    failed = [["neighbors", "host", "code"], ["neighbors"], []]
    for i, missing in enumerate(failed, 1):
        folder = ROOT / f"fixtures/captures/eos/icmp6/trial-{i}"
        path = folder / "observations.json"
        data = json.loads(path.read_bytes())
        meta = json.loads((folder / "provenance.json").read_text())
        assert meta["artifact_sha256"] == {
            "observations.json": sha256(path.read_bytes()).hexdigest()
        }
        assert meta["container"]["network"] == "none" and meta["removed"]
        assert meta["case_set"] == data["case_set_id"] == f"eos-icmp6-v{i}"
        assert meta["exit_status"] == int(bool(missing))
        summary = validate_report(path)
        assert [name for name, status, *_ in summary if status != "passed"] == missing
        _, plans, _ = get_case_set(meta["case_set"])
        for first, plan, result in zip(original, plans, data["cases"], strict=True):
            assert first["steps"] == plan["steps"]
            assert result["cli_status"] == "accepted"
            assert result["expected_readback"] == plan["expected"]
            if result["id"] in missing:
                assert result["missing"]
                continue
            assert result["readback"] == plan["expected"]
            src = "\n".join(first["expected"]) + "\n"
            dst = "\n".join(result["readback"]) + "\n"
            for left, right in ((src, dst), (dst, src)):
                check = check_device("eos", left, readback=right)
                assert check.comparison == ("identical" if left == right else "equivalent-model")
                assert check.passed_offline_checks
                assert translate("eos", parse("eos", left)) == left + "!\n"


def test_known_names_cannot_hide_changes_to_codes_scope_or_action():
    from opennv_rosetta import check_device

    src = "ipv6 access-list V6\n 10 permit icmpv6 any any 2\n 20 deny icmpv6 any any 1 4\n"
    named = src.replace("any 2\n", "any packet-too-big\n").replace(
        "any 1 4", "any port-unreachable"
    )
    assert check_device("eos", src, readback=named).passed_offline_checks
    for rule in ("2 0", "1", "1 0", "echo-request", "128", "port-unreachable"):
        assert (
            check_device("eos", src, readback=named.replace("packet-too-big", rule)).comparison
            == "different"
        )
    for old, new in (
        ("permit", "deny"),
        (" 10 ", " 11 "),
        ("1 4", "1"),
        ("1 4", "1 3"),
        ("any any", "any host 2001:db8::1"),
        ("V6", "V60"),
    ):
        assert check_device("eos", named, readback=src.replace(old, new)).comparison == "different"
    assert (
        check_device(
            "eos", src, readback=named + "ipv6 access-list V7\n 10 deny ipv6 any any\n"
        ).comparison
        == "different"
    )
