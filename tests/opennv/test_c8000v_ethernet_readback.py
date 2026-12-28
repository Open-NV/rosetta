def test_c8000v_trial_nine_replays_ethernet_projection_and_optional_rejections():
    import hashlib
    import json
    from pathlib import Path

    from lab.c8000v.replay_ethernet import INPUT, OUTPUT, PROBES, SOURCE, input_commands, verify
    from opennv_rosetta import check_device, parse
    from opennv_rosetta.render import normalized

    trial = Path(__file__).parents[2] / "fixtures/captures/iosxe/c8000v-trial-9"
    record = json.loads((trial / "result.json").read_text(encoding="utf-8"))
    prior = json.loads((trial.parent / "c8000v-trial-7/result.json").read_text(encoding="utf-8"))
    source = (trial / "input.cfg").read_text(encoding="ascii")
    body = (trial / "running-readback.cfg").read_text(encoding="ascii")
    assert source == SOURCE.read_text(encoding="ascii")
    assert record["image_sha512"] == prior["image_sha512"]
    assert record["platform"] == "iosxe" and record["release"] == "17.18.5"
    assert record["evidence"] == "local-readback"
    assert set(record["probe_outcomes"]) == set(PROBES)
    assert set(record["probe_outcomes"].values()) <= {"confirmed", "rejected"}

    rejected = {
        PROBES[key] for key, outcome in record["probe_outcomes"].items() if outcome == "rejected"
    }
    commands = [row["command"] for row in record["commands"]]
    assert commands == [line for line in input_commands() if line not in rejected]
    capture = (
        "\n".join(
            [
                *(f"Probe {key} {record['probe_outcomes'][key]}" for key in PROBES),
                INPUT,
                *commands,
                "terminal length 0",
                OUTPUT,
            ]
        )
        + "\n"
        + body
    ).encode("ascii")
    assert hashlib.sha256(capture).hexdigest() == record["filtered_artifact_sha256"]
    assert record["probe_outcomes"] == {"urpf": "confirmed", "mpls": "rejected", "ldp": "rejected"}
    assert (
        check_device("iosxe", source, readback=body).comparison
        == record["readback"]["full_candidate_comparison"]
        == "different"
    )
    outcomes, verified = verify(capture)
    assert outcomes == record["probe_outcomes"] and verified == body
    assert record["readback"]["verified_lines"] == body.splitlines()

    expected_lines = []
    for line in source.splitlines():
        if line.strip() == "no shutdown" or line.strip() in rejected or line == "!":
            continue
        expected_lines.append(line)
    expected = parse("iosxe", "\n".join(expected_lines) + "\n")
    observed = parse("iosxe", body)
    assert normalized(expected) == normalized(observed)
    assert record["readback"]["outside_projection"] == [
        "interface Loopback102 / no shutdown",
        "interface GigabitEthernet1 / no shutdown",
    ]
    assert not any(
        record[key]
        for key in (
            "forwarding_verified",
            "routing_exchange_verified",
            "saved_configuration_verified",
            "controller_delivery_verified",
        )
    )
