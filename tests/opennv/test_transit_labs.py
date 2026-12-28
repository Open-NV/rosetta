"""Pin both successful and unsuccessful bounded EOS and VyOS experiments."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from lab.vyos.ethernet_tunnels import bundle, probe, report
from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures"
TUNNELS = CAPTURES / "vyos/ethernet_tunnels"


@pytest.mark.parametrize(
    "number,passed,mismatch,rejected",
    [(1, 1, 5, 0), (2, 4, 0, 3), (3, 5, 0, 2), (4, 8, 0, 0), (5, 13, 0, 0), (6, 16, 0, 0)],
)
def test_captured_eos_flow_and_station_trials(number, passed, mismatch, rejected):
    path = CAPTURES / f"eos/flowspec/trial-{number}.json"
    summaries = validate_report(path)
    statuses = [row[1] for row in summaries]
    assert statuses.count("passed") == passed
    assert statuses.count("readback_mismatch") == int(number == 5)
    assert statuses.count("prompt_mismatch") == mismatch
    assert statuses.count("cli_rejected") == rejected
    record = json.loads(path.read_text())
    assert record["network_mode"] == "none" and not record["raw_cli_output_retained"]
    _, plans, _ = get_case_set(f"eos-flowspec-v{number}")
    for result, plan in zip(record["cases"], plans, strict=True):
        assert result["id"] == plan["id"]
        if result["status"] == "cli_rejected":
            rejected_steps = [
                step for step in result["commands"] if step["status"] == "cli_rejected"
            ]
            (step,) = rejected_steps
            if plan["id"].startswith("poll-"):
                assert step["command"] == "flow-spec counters poll interval 60 seconds"
                assert step["cli_reason"] == "invalid_input"
            else:
                assert step["command"] == "monitoring bgp"
                assert step["cli_reason"] == "incomplete_command"
        elif result["status"] == "passed":
            assert result["readback"] == plan["expected"] and not result["missing"]


def test_eos_combined_process_and_ethernet_are_grounded_in_trial_four():
    record = json.loads((CAPTURES / "eos/flowspec/trial-4.json").read_text())
    observed = {line for result in record["cases"] for line in result["readback"]}
    cases = {
        r["id"]: r["native"] for r in json.loads((BASE / "fixtures/research/eos.json").read_text())
    }
    native = (
        "ip routing\n"
        + cases["eos-flowspec-mixed-family"]
        + cases["eos-bmp-lab-passive-keepalive"].split("\n", 1)[1]
    )
    assert set(native.splitlines()) == observed
    candidate = parse("eos", native)
    assert not check_references(candidate)
    rendered = translate("eos", candidate)
    assert parse("eos", rendered) == candidate
    assert rendered.count("router bgp ") == 1 and rendered.count("interface Ethernet1") == 1
    assert rendered.index("no switchport") < rendered.index("flow-spec ipv4 ipv6")
    assert candidate[ROOT]["routing"]["bmp"]["bmp-target"][0]["eos-mode"] == "passive"
    check = check_device("eos", native, readback=rendered)
    assert check.candidate.round_trip and not check.passed_offline_checks
    assert "flowspec-validation-actions-and-capacity-review-required" in check.candidate.issues
    assert "eos-bmp-station-connectivity-and-export-review-required" in check.candidate.issues


def _exchange():
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    readback = (TUNNELS / "running-readback.set").read_text()
    masks = probe.readback(readback.splitlines())
    progress = [
        "start " + digest,
        "login",
        "shell",
        "verified",
        "started",
        "readback " + masks,
        "result geneve 3 3",
        "result gretap 3 3",
        "result wrong-vni 0 0",
        "result gretap-control 3 3",
        "result restored 3 3",
        "pass",
    ]
    return "\n".join(progress) + "\n", digest, readback


def test_vyos_guest_geneve_and_gretap_readback_is_exact_and_order_independent():
    expected = json.loads((TUNNELS / "expected.json").read_text())
    _, _, readback = _exchange()
    assert not check_references(expected)
    for native in [probe.CANDIDATE, readback, translate("vyos", expected)]:
        require_valid(native)
        assert parse("vyos", native) == expected
    assert probe.readback(reversed(readback.splitlines())) == probe.readback(readback.splitlines())
    for altered in [
        readback.splitlines()[1:],
        readback.splitlines() * 2,
        readback.splitlines() + ["set interfaces tunnel tun42 disable"],
    ]:
        with pytest.raises(probe.Failed):
            probe.readback(altered)
    check = check_device("vyos", probe.CANDIDATE, readback=readback)
    assert check.candidate.round_trip and not check.passed_offline_checks
    assert "fabric-underlay-and-forwarding-review-required" in check.candidate.issues
    without_source = parse("vyos", "\n".join(readback.splitlines()[1:]) + "\n")
    assert [issue.code for issue in check_references(without_source)] == ["gretap-local-source"]


def test_vyos_guest_report_replays_bundle_and_negative_control():
    progress, digest, readback = _exchange()
    derived, readings = report.decode(progress, digest, 0)
    captured = json.loads((TUNNELS / "trial-1.json").read_text())
    assert captured.pop("capture_time_utc").endswith("+00:00")
    assert captured == derived
    assert readings == {"running-readback": readback}
    assert captured["minisign_verified"] and not captured["tests_hardware"]
    assert [c["peer_geneve_vni"] for c in captured["checks"]] == [10120, 10120, 10121, 10121, 10120]
    assert [c["forward_replies"] for c in captured["checks"]] == [3, 3, 0, 3, 3]
    assert [c["reverse_replies"] for c in captured["checks"]] == [3, 3, 0, 3, 3]


@pytest.mark.parametrize(
    "old,new",
    [
        ("verified\n", ""),
        ("readback ", "readback 99999,"),
        ("result geneve 3 3", "result geneve 2 3"),
        ("result gretap 3 3", "result gretap 4 3"),
        ("result wrong-vni 0 0", "result wrong-vni 1 0"),
        ("result gretap-control 3 3\n", ""),
        ("result restored 3 3", "result restored 3 1"),
        ("pass", "pass\nunknown"),
        ("pass", "fail delivery"),
    ],
)
def test_guest_cannot_report_success_on_incomplete_or_unsafe_records(old, new):
    progress, digest, _ = _exchange()
    with pytest.raises(ValueError):
        report.decode(progress.replace(old, new), digest, 0)


def test_mismatched_endpoint_or_wrong_network_id_cannot_pass():
    detail = {"id": 10120, "port": 6082, "remote": "192.0.2.2"}
    row = {
        "ifname": "gnv120",
        "mtu": 1400,
        "flags": ["UP"],
        "linkinfo": {"info_kind": "geneve", "info_data": detail},
    }
    probe.verify_link([row], "geneve", False, 10120)
    for key, value in (("remote", "192.0.2.5"), ("port", 6081), ("id", 10121)):
        old = detail[key]
        detail[key] = value
        with pytest.raises(probe.Failed):
            probe.verify_link([row], "geneve", False, 10120)
        detail[key] = old


def test_eos_scoped_snapshot_matches_all_observed_paths_and_omits_unrequested_activation():
    directory = CAPTURES / "eos/flowspec"
    candidate = (directory / "trial-6-candidate.cfg").read_text()
    snapshot = (directory / "trial-6-scoped.cfg").read_text()
    expected = json.loads((directory / "trial-6-expected.json").read_text())
    record = json.loads((directory / "trial-6.json").read_text())
    assert set(snapshot.splitlines()) == {
        line for row in record["cases"] for line in row["readback"]
    }
    assert {step["command"] for row in record["cases"] for step in row["commands"]} - {
        "configure",
        "end",
    } == {s.strip() for s in candidate.splitlines()}
    for row in record["cases"]:
        assert filter_readback(snapshot, row["readback"]) == (row["readback"], [])
    rendered = translate("eos", expected)
    assert rendered.count("isis enable ") == 1
    assert "interface Ethernet2\n isis passive\n!" in rendered
    assert rendered.count("router isis ") == rendered.count("router bgp ") == 1
    assert parse("eos", candidate) == parse("eos", snapshot) == parse("eos", rendered) == expected
    result = check_device("eos", candidate, readback=snapshot)
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    assert "isis-adjacency-and-transit-impact-review-required" in result.candidate.issues
