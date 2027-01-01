"""Verify offline predictions against selected switch and router observations."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import acl_delivery as delivery
from lab.c8000v import acl_portable_peer as peer
from lab.eos.campaign.run import CampaignError
from opennv_rosetta import check_acl_flows

ROOT = Path(__file__).resolve().parents[2]
DEVICES = ROOT / "fixtures/devices/acl"
CAPTURES = ROOT / "fixtures/captures"
EOS = CAPTURES / "eos/link/acl-traffic/observations.json"
IOSXE = CAPTURES / "iosxe/c8000v-acl-portable/projection.txt"
SONIC = CAPTURES / "sonic/acl-portable/traffic/trial.json"
FLOWS = (DEVICES / "flows.json").read_text()


def test_traffic_examples_match_the_packets_on_both_links():
    from ipaddress import ip_address

    examples = iter(json.loads(FLOWS))
    for family in peer.FAMILIES:
        for case in peer.CASES:
            if case == "reverse":
                continue
            row = next(examples)
            packet = peer.probe("attached", family, case, 1)[14:]
            if family == "ipv4":
                src, dst, proto, segment = packet[12:16], packet[16:20], packet[9], packet[20:]
            else:
                src, dst, proto, segment = packet[8:24], packet[24:40], packet[6], packet[40:]
            assert row["source"] == str(ip_address(src))
            assert row["destination"] == str(ip_address(dst))
            assert row["protocol"] == {6: "tcp", 17: "udp"}[proto]
            assert row["source-port"] == int.from_bytes(segment[:2], "big")
            assert row["destination-port"] == int.from_bytes(segment[2:4], "big")
    assert next(examples, None) is None


def _assert_predictions(observations):
    for phase in delivery.BOUND.intersection(observations):
        config = f"ordering/ios-{phase}.cfg" if phase in {"early", "late"} else "ios.cfg"
        prediction = check_acl_flows(
            "ios", (DEVICES / config).read_text(), FLOWS, interface="GigabitEthernet0/1"
        )
        expected = [3 if row["actual"] == "permit" else 0 for row in prediction["results"]]
        v4, v6 = expected[:9], expected[9:]
        assert observations[phase]["counts"] == [*v4, 3, *v6, 3]
        assert prediction["passed_known_checks"] == (phase != "early")
        assert not prediction["forwarding_verified"]


def test_eos_forwarding_and_rule_order():
    observations = delivery.eos(EOS.read_text())
    assert delivery.compare(observations) == {"sent": 420, "received": 258, "differences": []}
    _assert_predictions(observations)
    assert observations["early"]["counts"] != observations["late"]["counts"]
    assert observations["attached"] == observations["reapplied"] == observations["restored"]


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "extra",
        "dropped",
        "not-ready",
        "duplicated",
        "boolean-count",
        "binding",
        "extra-command",
        "missing-port",
    ],
)
def test_incomplete_samples_cannot_pass(fault):
    raw = json.loads(EOS.read_text())
    phases = raw["phases"]
    sample = phases["attached"]["traffic"]
    if fault == "missing":
        del phases["late"]
    elif fault == "extra":
        phases["unknown"] = phases["attached"]
    elif fault == "dropped":
        sample["drops"] = 1
    elif fault == "not-ready":
        sample["ready"] = False
    elif fault == "duplicated":
        sample["duplicates"] = True
    elif fault == "boolean-count":
        sample["counts"][0] = False
    elif fault == "binding":
        row = phases["reapplied"]
        row["selected"] = row["selected"].replace("WEB6 out", "WEB6 in")
    elif fault == "missing-port":
        phases["unbound"]["selected"] = ""
    else:
        phases["attached"]["selected"] += "private-text\n"
    with pytest.raises((CampaignError, ValueError)):
        delivery.compare(delivery.eos(json.dumps(raw)))


def test_replay_reports_the_exact_mismatch_and_fails_closed(tmp_path, capsys):
    raw = json.loads(EOS.read_text())
    raw["phases"]["early"]["traffic"]["counts"][1] = 1
    path = tmp_path / "trial.json"
    path.write_text(json.dumps(raw))
    assert delivery.main(["eos", str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["differences"] == [
        {"case": "udp-5300", "phase": "early", "family": "ipv4", "expected": 0, "received": 1}
    ]
    path.write_text('{"secret":true,"secret":false}')
    assert delivery.main(["eos", str(path)]) == 2
    output = capsys.readouterr()
    assert "secret" not in output.out + output.err


def test_sonic_active_rows_are_not_proof_of_enforcement(capsys):
    from lab.sonic.acl_portable import traffic

    raw = SONIC.read_text()
    record = json.loads(raw)
    assert record["inputs_sha256"] == traffic.digests()
    assert record["build"] == traffic.PIN["build_label"]
    result = delivery.compare(delivery.sonic(raw))
    assert result["received"] == result["sent"] == 240
    assert len(result["differences"]) == 20
    assert all(row["expected"] == 0 and row["received"] == 3 for row in result["differences"])
    assert {row["phase"] for row in result["differences"]} == {"attached", "reapplied"}
    for phase, details in record["observation"]["phases"].items():
        assert details["entries"] == (6 if phase in delivery.BOUND else 0)
        assert details["cpu_port"] == {"ingress": 60, "egress": 60}
    assert delivery.main(["sonic", str(SONIC)]) == 1
    assert json.loads(capsys.readouterr().out) == result


@pytest.mark.parametrize("change", ["link", "activation", "entries", "transit", "duplicates"])
def test_sonic_trial_rejects_missing_evidence(change):
    sample = json.loads(SONIC.read_text())
    observed = sample["observation"]
    active = observed["phases"]["reapplied"]
    if change == "link":
        del observed["interfaces"]["INTERFACE"]["Ethernet0"]
    elif change == "activation":
        observed["installation"]["state_db"]["rules"]["WEB4|RULE_90"]["status"] = "Inactive"
    elif change == "entries":
        active["entries"] = 0
    elif change == "transit":
        active["cpu_port"]["ingress"] = 59
    else:
        active["traffic"]["duplicates"] = True
    with pytest.raises(ValueError):
        delivery.compare(delivery.sonic(json.dumps(sample)))


@pytest.mark.parametrize("path", [EOS, SONIC, IOSXE])
def test_capture_is_the_recorded_isolated_trial(path):
    info = json.loads(path.with_name("provenance.json").read_text())
    assert info["network"] == "none" and info["cpus"] == 1 and info["removed"] is True
    assert info["capture_file"] == path.name
    assert info["capture_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert "lab/c8000v/acl_portable_peer.py" in info["runner_sha256"]


def test_iosxe_traffic_passed_but_the_first_attached_read_is_incomplete(capsys):
    observations = delivery.iosxe(IOSXE.read_text())
    report = delivery.compare(observations)
    assert report["sent"] == 240 and report["received"] == 180
    assert not report["differences"]
    _assert_predictions(observations)
    assert report["incomplete_reads"] == {
        "attached": [
            "ipv6 traffic-filter WEB6 out",
            "permit udp host 2001:db8:1::53 any range 5300 5310 sequence 20",
            "deny ipv6 any any sequence 90",
        ]
    }
    assert delivery.main(["iosxe", str(IOSXE)]) == 2
    assert json.loads(capsys.readouterr().out) == report


@pytest.mark.parametrize("label", ["attached-late", "reapplied", "reapplied-late"])
def test_complete_cisco_reads_can_be_checked_directly(label):
    # Reconstruct just the observed ACL sections and bindings, without filling any gaps.
    lines = IOSXE.read_text().split(f"read|{label}|ok\n", 1)[1].splitlines()
    config = []
    for line in lines:
        if line.startswith("bind|1|"):
            if not config:
                config.append("interface GigabitEthernet1")
            config.append(line.split("|", 2)[2])
        elif line.startswith(("head|", "ace|")):
            config.append(line.split("|", 1)[1])
        else:
            break
    report = check_acl_flows("iosxe", "\n".join(config) + "\n", FLOWS, "GigabitEthernet1")
    assert report["passed_known_checks"] and report["binding_checked"]
