"""Offline checks for configured link thresholds, the effective MTU and DF forwarding."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import validate_report
from lab.eos.mtu import probe, worker
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

EOS = Path(__file__).parents[2] / "fixtures/captures/eos"
SETTINGS = EOS / "ethernet-limits"
PATH = EOS / "mtu-path/trial-1"
REPORT = json.loads((PATH / "observations.json").read_bytes())
GROUP = """link tracking group ROSETTA
 links minimum 2
interface Ethernet5
 link tracking group ROSETTA upstream
interface Ethernet6
 link tracking group ROSETTA upstream
interface Ethernet7
 link tracking group ROSETTA downstream
"""
WINDOW = "errdisable flap-setting cause link-flap max-flaps 15 time 30"


@pytest.mark.parametrize("folder,code", [(SETTINGS, 1), (PATH, 0)])
def test_published_evidence_and_cleanup(folder, code):
    meta = json.loads((folder / "provenance.json").read_bytes())
    assert meta["version"] == "cEOSarm-lab 4.35.8M"
    assert meta["container"] == {
        "cpus": 1,
        "memory_gib": 3,
        "network": "none",
        "host_mounts": False,
    }
    assert meta["removed"] and meta["exit_code"] == code
    for filename, digest in meta["artifact_sha256"].items():
        assert hashlib.sha256((folder / filename).read_bytes()).hexdigest() == digest


def test_exact_cli_miss_remains_distinct_from_normalized_observation():
    path = SETTINGS / "trial-1.json"
    results = {name: status for name, status, *_ in validate_report(path)}
    assert len(results) == 16
    assert {k: v for k, v in results.items() if v != "passed"} == {
        "link-debounce-symmetric": "readback_mismatch"
    }
    for record in json.loads(path.read_bytes())["cases"]:
        if record["status"] == "passed":
            requested, received = ("\n".join(record[k]) for k in ("expected_readback", "readback"))
            assert parse("eos", requested) == parse("eos", received)
        else:
            assert record["cli_status"] == "accepted"
            assert record["missing"] == ["   link-debounce time 10000"]
    observed = "\n".join(REPORT["stages"][0]["readback"])
    assert "link-debounce time 10000 10000" in observed
    request = observed.replace("10000 10000", "10000")
    assert parse("eos", request) != parse("eos", observed)
    assert "10000 10000" not in translate("eos", parse("eos", request))
    assert check_device("eos", request, readback=observed).comparison == "equivalent-model"
    assert (
        check_device("eos", request, readback=observed.replace("10000 10000", "10000 0")).comparison
        == "different"
    )


def test_probe_counts_and_rollback_have_independent_size_expectations():
    assert REPORT["complete"]
    assert REPORT["worker_sha256"] == hashlib.sha256(probe.worker_source()).hexdigest()
    series = REPORT["stages"]
    assert [s["phase"] for s in series] == ["initial", "reduced", "jumbo", "restored"]
    delivered = feedback = 0
    for stage, configured, effective in zip(
        series, (9216, 1492, 9000, 9216), (9214, 1492, 9000, 9214), strict=True
    ):
        assert stage["operational_mtu"] == [9214, effective]
        assert stage["accepted"] == (
            [line for _, line in probe.START]
            if stage["phase"] == "initial"
            else ["interface Ethernet3", f"mtu {configured}", "exit"]
        )
        cfg = "\n".join(stage["readback"]) + "\n"
        assert probe.select_config(cfg) == stage["readback"]
        model = parse("eos", cfg)
        assert parse("eos", translate("eos", model)) == model
        ports = {p["name"]: p["config"] for p in model[ROOT]["interfaces"]["interface"]}
        assert ports["Ethernet2"]["mtu"] == 9216 and ports["Ethernet3"]["mtu"] == configured
        assert "eos-ip-mtu-above-documented-limit" in check_device("eos", cfg).candidate.issues
        traffic = probe.counters(stage["traffic"])
        assert traffic["status"] == "measured" and not traffic["errors"]
        for row, size in zip(
            traffic["sizes"], (128, 1492, 1493, 1500, 1501, 9000, 9001, 9214, 9216), strict=True
        ):
            assert row == {
                "bytes": size,
                "sent": 3,
                "forwarded": 3 if size <= effective else 0,
                "mtu_feedback": [] if size <= effective else [effective] * 3,
            }
            delivered += row["forwarded"]
            feedback += len(row["mtu_feedback"])
    assert (delivered, feedback) == (72, 36)
    for key in ("readback", "operational_mtu", "traffic"):
        assert series[0][key] == series[-1][key]


def test_measurement_boundaries_and_filters(monkeypatch):
    monkeypatch.delenv("ROSETTA_EOS_MTU", raising=False)
    with pytest.raises(ValueError):
        worker.observe(None)
    for size in worker.SIZES:
        pkt = worker.datagram(size, 4321, 64)
        assert len(pkt) == int.from_bytes(pkt[2:4], "big") == size
        assert pkt[6:9] == b"\x40\x00\x40"
        assert worker.checksum(pkt[:20]) == worker.checksum(pkt[20:]) == 0
    assert probe.operational("Ethernet MTU 9214 bytes") is None
    assert probe.operational("  IP MTU 9214 bytes") == 9214
    assert probe.operational("IP MTU 9000 bytes\nIP MTU 9214 bytes") is None
    assert probe.select_config(
        "interface Ethernet2\n description confidential\n mtu 9216\ninterface Ethernet8\n mtu 9000"
    ) == ["interface Ethernet2", " mtu 9216"]
    for key, bad in [("forwarded", 4), ("sent", True), ("bytes", 0), ("mtu_feedback", [65536])]:
        data = deepcopy(REPORT["stages"][0]["traffic"])
        data["sizes"][0][key] = bad
        with pytest.raises(ValueError):
            probe.counters(data)


@pytest.mark.parametrize(
    "text",
    [
        "interface Ethernet2\n link-debounce time 30001",
        "interface Ethernet2\n link-debounce time 0 30001",
        "interface Ethernet2\n link-debounce time 03",
        "interface Ethernet2\n link-debounce time 3 4 5",
        "interface Ethernet2\n link-debounce time 5\n link-debounce time 6",
        "interface Vlan10\n link-debounce time 5",
        "links minimum 2",
        "link tracking group A\n links minimum 0",
        "link tracking group A\n links minimum 100001",
        "link tracking group A\n links minimum 2\n links minimum 1",
        "interface Ethernet1\n links minimum 2",
        WINDOW.replace("15", "0"),
        WINDOW.replace("15", "101"),
        WINDOW.replace("30", "0"),
        WINDOW.replace("30", "1801"),
        "errdisable recovery interval 29",
        "errdisable recovery interval 86401",
        "errdisable recovery cause link-flap\nno errdisable recovery cause link-flap",
        "interface Ethernet2\n errdisable recovery cause link-flap",
    ],
)
def test_reject_bad_scopes_duplicates_and_ranges(text):
    with pytest.raises(ConfigError):
        parse("eos", text)


@pytest.mark.parametrize(
    "text",
    [
        "interface Ethernet1\n link-debounce time 0",
        "interface Ethernet1\n link-debounce time 0 30000",
        "link tracking group ACCESS\n links minimum 100000",
        "no errdisable recovery cause link-flap",
        WINDOW,
    ],
)
def test_eos_specific_controls_cannot_change_profile(text):
    model = parse("eos", text)
    assert parse("eos", translate("eos", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe", text)


@pytest.mark.parametrize("seconds", [30, 86400])
def test_shared_timer_syntax_does_not_allow_a_profile_change(seconds):
    text = f"errdisable recovery interval {seconds}"
    eos = parse("eos", text)
    xe = parse("iosxe", text)
    assert eos != xe
    for source, target, model in (("eos", "iosxe", eos), ("iosxe", "eos", xe)):
        assert parse(source, translate(source, model)) == model
        with pytest.raises(ConfigError):
            translate(target, model)


def test_insufficient_upstream_members_and_structured_threshold_rejected():
    issue = "eos-tracking-insufficient-upstreams"
    assert issue not in check_device("eos", GROUP).candidate.issues
    assert issue in check_device("eos", GROUP.replace("minimum 2", "minimum 3")).candidate.issues
    assert (
        "eos-tracking-no-downstream"
        in check_device("eos", GROUP.split("interface Ethernet7")[0]).candidate.issues
    )
    model = parse("eos", GROUP)
    cfg = model[ROOT]["system"]["config"]["ethernet"]
    assert cfg["tracking-threshold"] == [{"name": "ROSETTA", "minimum-links": 2}]
    cfg["tracking-threshold"][0]["name"] = "OTHER"
    with pytest.raises(ConfigError):
        validate(model)


def test_ip_mtu_risks_are_scoped_to_eos():
    prefix = "interface Ethernet2\n"
    assert (
        "eos-ip-mtu-on-switched-port-review-required"
        in check_device("eos", prefix + " switchport mode access\n mtu 9000").candidate.issues
    )
    v6 = prefix + " mtu 1280\n ipv6 address 2001:db8::1/64"
    assert "eos-ipv6-mtu-activation-review-required" in check_device("eos", v6).candidate.issues
    assert (
        "eos-ip-mtu-above-documented-limit"
        not in check_device("eos", prefix + " mtu 9214").candidate.issues
    )
    assert (
        "eos-ip-mtu-above-documented-limit"
        not in check_device("nxos", "interface Ethernet1/1\n mtu 9216").candidate.issues
    )
