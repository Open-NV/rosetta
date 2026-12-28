"""Synthetic replay controls. Real-device evidence is recorded separately."""

import pytest

from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_rip import SOURCE, input_commands, verify
from opennv_rosetta import ConfigError


def simulated():
    source = SOURCE.read_text()
    lines = [line for line in source.splitlines() if line not in ("!", " no shutdown")]
    return (
        "\n".join([INPUT, *input_commands(), "terminal length 0", OUTPUT, *lines]) + "\n"
    ).encode("ascii")


def test_replay_scopes_and_accepts_native_line_order():
    capture = simulated()
    raw = verify(capture)
    assert len(raw.splitlines()) == 19
    reordered = raw.replace(" version 2\n no auto-summary\n", " no auto-summary\n version 2\n")
    assert reordered != raw
    assert verify(capture.replace(raw.encode(), reordered.encode())) == reordered


@pytest.mark.parametrize(
    "kind",
    ["misplaced", "wrong-command", "duplicate", "extra", "incomplete", "oversize", "bad-encoding"],
)
def test_reject_inconsistent_or_sensitive_artifacts(kind):
    capture = simulated()
    prefix, body = capture.split((OUTPUT + "\n").encode("ascii"))
    if kind == "misplaced":
        description = b" description Partner Ethernet handoff\n"
        body = body.replace(description, b"").replace(
            b"interface GigabitEthernet2\n", b"interface GigabitEthernet2\n" + description
        )
    elif kind == "wrong-command":
        prefix = prefix.replace(b"192.0.2.2", b"192.0.2.3")
    elif kind == "duplicate":
        body += b"router rip\n"
    elif kind == "extra":
        body += b"PRIVATE-CANARY\n"
    elif kind == "incomplete":
        body = body[:-1]
    elif kind == "oversize":
        body += b"0" * 4097
    elif kind == "bad-encoding":
        body += bytes([255])
    with pytest.raises(ConfigError) as exc:
        verify(prefix + (OUTPUT + "\n").encode("ascii") + body)
    assert "PRIVATE-CANARY" not in str(exc.value)


def test_trial_six_did_not_reach_the_privileged_prompt():
    import json
    from pathlib import Path

    trial = Path(__file__).parents[2] / "fixtures/captures/iosxe/c8000v-trial-6"
    record = json.loads((trial / "result.json").read_text())
    assert record["evidence"] == "incomplete" and record["commands"] == []
    assert record["readback"] == {"outcome": "not-attempted", "verified_lines": []}
    assert record["failure"] == "unexpected-setup-prompt"
    assert record["planned_input"] == "lab/c8000v/rip.cfg"
    assert not (trial / "running-readback.cfg").exists()


def test_trial_seven_rebuilds_the_exact_filtered_result_without_inferring_port_state():
    import hashlib
    import json
    from pathlib import Path

    from opennv_rosetta import ROOT, check_device, parse
    from opennv_rosetta.extranet import check_extranet

    fixtures = Path(__file__).parents[2] / "fixtures"
    trial = fixtures / "captures/iosxe/c8000v-trial-7"
    pair = fixtures / "devices/extranet"
    record = json.loads((trial / "result.json").read_text())
    prior = json.loads((trial.parent / "c8000v-trial-5/result.json").read_text())
    assert record["evidence"] == "local-readback"
    assert record["release"] == "17.18.5" and record["platform"] == "iosxe"
    assert record["image_sha512"] == prior["image_sha512"]
    source = (trial / "input.cfg").read_text()
    assert source == SOURCE.read_text()
    commands = [item["command"] for item in record["commands"]]
    assert all(item["confirmation"] for item in record["commands"])
    assert commands == input_commands() and len(commands) == 25
    body = (trial / "running-readback.cfg").read_text()
    selected = record["readback"]
    assert selected["command"] == "show running-config"
    assert selected["outcome"] == "matched-projection"
    assert selected["verified_lines"] == body.splitlines()
    assert len(selected["verified_lines"]) == 19
    block = "\n".join([INPUT, *commands, "terminal length 0", OUTPUT]) + "\n" + body
    assert hashlib.sha256(block.encode("ascii")).hexdigest() == record["filtered_artifact_sha256"]
    assert verify(block.encode("ascii")) == body
    result = check_device("iosxe", source, readback=body)
    assert result.comparison == selected["full_candidate_comparison"] == "different"
    assert result.candidate.passed and result.readback.passed and not result.passed_offline_checks
    model = parse("iosxe", body)[ROOT]
    assert all("enabled" not in row["config"] for row in model["interfaces"]["interface"])
    assert len(selected["outside_projection"]) == 2
    assert not any(
        record[k]
        for k in (
            "routing_exchange_verified",
            "saved_configuration_verified",
            "controller_delivery_verified",
        )
    )
    agreement = (pair / "agreement.json").read_text()
    left = (pair / "ios.cfg").read_text()
    assert check_extranet(agreement, left, source).issues == ("right-passive-port-filter-missing",)
    assert check_extranet(agreement, left, (pair / "iosxe.cfg").read_text()).passed_agreement_checks
    assert check_extranet(agreement, left, body).issues == (
        "right-interface-not-explicitly-enabled",
        "right-passive-port-filter-missing",
    )
