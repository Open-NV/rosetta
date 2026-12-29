from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from lab.vyos.bridgepolicy import bundle, probe, report


def boot(events: list[str]) -> str:
    return "\n".join(
        [
            "start " + hashlib.sha256(bundle.archive()).hexdigest(),
            "login",
            "shell",
            "verified",
            "started",
            *events,
        ]
    )


def quote_mask(lines: list[str]) -> str:
    return probe.encode_readback(lines)


def success(*, flows=(1, 1, 0, 1), counters_a="1 1 0 0", counters_b="1 1 1 1") -> str:
    events = [
        "preflight",
        "set_ok",
        "committed",
        "readback " + quote_mask(probe.CANDIDATE.splitlines()),
        "topology",
        "arp 1 1",
    ]
    for direction, counter in (("a", counters_a), ("b", counters_b)):
        events.extend(
            f"flow {direction} {case} {received}"
            for case, received in zip(probe.CASES, flows, strict=True)
        )
        events.append(f"counters {direction} {counter}")
    events.extend(["cleanup", "complete", "exit 0"])
    return boot(events)


def test_bundle_is_deterministic_and_contains_only_probe_and_fixed_helper():
    payload = bundle.archive()
    assert payload == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert archive.namelist() == ["__main__.py", "fixed.py"]
        assert archive.read("__main__.py") == (bundle.ROOT / "probe.py").read_bytes()
        assert archive.read("fixed.py") == (bundle.BASE / "probe.py").read_bytes()


def test_candidate_is_complete_and_public_quote_masks_roundtrip():
    from pathlib import Path

    candidate = Path(__file__).resolve().parents[2] / "lab/vyos/bridgepolicy/candidate.set"
    lines = candidate.read_text("ascii").splitlines()
    assert lines == probe.CANDIDATE.splitlines()
    mask = probe.encode_readback(lines)
    assert len(mask) <= 192
    assert report.decode_mask(mask) == "\n".join(lines) + "\n"
    quoted = [line.replace("bridge", "'bridge'", 1) for line in lines]
    assert probe.encode_readback(quoted) != mask


@pytest.mark.parametrize(
    "bad",
    [
        "set firewall bridge forward filter rule 20 action reject",
        "set firewall bridge forward filter rule 20 destination port 65536",
        "set firewall bridge forward filter rule 20 source port 41001",
        "set firewall bridge forward filter rule 20 inbound-interface name eth0",
        "set interfaces bridge br70 member interface eth2",
    ],
)
def test_readback_rejects_changed_or_unmodeled_candidate_rows(bad):
    lines = list(probe.CANDIDATE.splitlines())
    target = next(i for i, line in enumerate(lines) if line.endswith("rule 20 action drop"))
    lines[target] = bad
    with pytest.raises(probe.Failed):
        probe.encode_readback(lines)
    with pytest.raises(probe.Failed):
        probe.encode_readback([*probe.CANDIDATE.splitlines(), bad])


def nft_chain(counters=(1, 1, 0, 0)):
    entries = []
    for number, value in zip(probe.RULES, counters, strict=True):
        entries.append(
            {
                "rule": {
                    "family": "bridge",
                    "table": "vyos_filter",
                    "chain": "VYOS_FORWARD_filter",
                    "comment": f"FWD-filter-{number}",
                    "expr": [{"counter": {"packets": value, "bytes": 64}}],
                }
            }
        )
    entries.append(
        {
            "rule": {
                "family": "bridge",
                "table": "vyos_filter",
                "chain": "VYOS_FORWARD_filter",
                "comment": "FWD-filter default-action accept",
                "expr": [{"counter": {"packets": 4, "bytes": 256}}],
            }
        }
    )
    return {"nftables": entries}


def test_counter_reader_pins_expected_rules_and_bounds_counts():
    assert probe.counter_values(nft_chain()) == (1, 1, 0, 0)
    for malformed in (
        nft_chain((1, 1, -1, 0)),
        nft_chain((1, 1, True, 0)),
        nft_chain((1, 1, 100001, 0)),
        {
            "nftables": [
                {"rule": {"family": "ip", "table": "vyos_filter", "chain": "VYOS_FORWARD_filter"}}
            ]
        },
        {"nftables": []},
    ):
        with pytest.raises(probe.Failed):
            probe.counter_values(malformed)


def test_success_reports_both_directions_and_full_evidence():
    result, files = report.decode(success(), 0)
    assert result["status"] == "matched"
    assert result["mismatch"] == 0
    assert result["counters"]["a"]["rule_packets"] == {"10": 1, "20": 1, "30": 0, "40": 0}
    assert result["counters"]["b"]["rule_packets"] == {"10": 1, "20": 1, "30": 1, "40": 1}
    assert [flow["received"] for flow in result["flows"]] == [1, 1, 0, 1] * 2
    assert files["running-readback.set"].splitlines() == probe.CANDIDATE.splitlines()


def test_behavioral_mismatch_is_preserved_and_counter_unavailable_is_nonfatal():
    events = success(flows=(1, 1, 1, 1)).splitlines()
    mismatch, _ = report.decode("\n".join(events), 0)
    assert mismatch["status"] == "mismatch"
    assert mismatch["mismatch"] == 1
    assert mismatch["flows"][2]["received"] == 1

    unavailable, _ = report.decode(success(counters_a="unavailable", counters_b="unavailable"), 0)
    assert unavailable["status"] == "unconfirmed"
    assert unavailable["mismatch"] == 0
    assert unavailable["counters"]["a"]["status"] == "unavailable"


def test_counter_mismatch_is_preserved_separately_from_packet_delivery():
    result, _ = report.decode(success(counters_a="2 1 0 0"), 0)
    assert result["status"] == "mismatch"
    assert result["mismatch"] == 1
    assert [flow["received"] for flow in result["flows"]] == [1, 1, 0, 1] * 2


def test_report_rejects_order_drift_bad_masks_and_unverified_success():
    with pytest.raises(ValueError):
        report.decode(success().replace("flow a allow 1", "flow a drop 1"), 0)
    with pytest.raises(ValueError):
        report.decode(success().replace("arp 1 1", "arp 1 0"), 0)
    with pytest.raises(ValueError):
        report.decode(success().replace("readback ", "readback 999,"), 0)
    with pytest.raises(ValueError):
        report.decode(success().replace("exit 0", "exit 1"), 0)


def test_guest_and_boot_failures_have_closed_reasons():
    failed, _ = report.decode(boot(["fail arp"]), 1)
    assert failed["status"] == "incomplete" and failed["reason"] == "arp"
    boot_failure = "\n".join(
        ["start " + hashlib.sha256(bundle.archive()).hexdigest(), "login", "shell", "fail digest"]
    )
    assert report.decode(boot_failure, 1)[0]["reason"] == "digest"
    with pytest.raises(ValueError):
        report.decode(boot(["fail shell"]), 1)


@pytest.mark.parametrize("number", (10, 20, 30, 40))
def test_nft_namespace_anchored_to_one_bridge_chain(number):
    example = nft_chain()
    rule = next(
        x["rule"] for x in example["nftables"] if x["rule"]["comment"] == f"FWD-filter-{number}"
    )
    rule["comment"] = f"bri-FWD-filter-{number}"
    assert probe.counter_values(example) == (1, 1, 0, 0)
    for comment in [
        f"ipv6-FWD-filter-{number}",
        f"bri-FWD-filter-{number}-duplicate",
        f"bri-IN-filter-{number}",
    ]:
        rule["comment"] = comment
        with pytest.raises(probe.Failed):
            probe.counter_values(example)


def test_every_observation_required_including_controls_and_counters():
    lines = success().splitlines()
    for i in range(len(lines)):
        with pytest.raises(ValueError):
            report.decode("\n".join(lines[:i] + lines[i + 1 :]), 0)
        with pytest.raises(ValueError):
            report.decode(
                "\n".join(lines[:i] + lines[i - 1 : i] + lines[i:])
                if i
                else "unknown\n" + success(),
                0,
            )


@pytest.mark.parametrize(
    "existing", ["rosetta-br-a", "rosetta-br-b (id: 1)", "other\nrosetta-br-a (id: 3)\n"]
)
def test_preflight_requires_unused_bridge_peer_names(existing):
    with pytest.raises(probe.Failed, match="isolation"):
        probe.check_namespaces(existing)
    probe.check_namespaces("other (id: 1)\nrosetta-br-ab\n")
