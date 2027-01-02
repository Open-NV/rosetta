"""Replay the isolated FRR experiment without Docker, networks or guest credentials."""

import hashlib
import json
import socket
import struct
from pathlib import Path

import pytest

from lab.sonic.rip.horizon import guest, peer, run
from lab.sonic.rip.partner import peer as link
from opennv_rosetta.extranet import check_extranet
from opennv_rosetta.sonic_frr_rip import parse, render

BASE = Path(__file__).resolve().parents[2]
TRIAL = BASE / "fixtures/captures/sonic/rip/horizon"
PIN = "dd59fa0a61dcb57b4da22197125ed057603fe9ff7acbc637dd731cd6cf212c5c"


def record():
    return json.loads((TRIAL / "observations.json").read_bytes())


def test_scoped_dual_stack_readback_and_all_peer_observations():
    assert hashlib.sha256((TRIAL / "observations.json").read_bytes()).hexdigest() == PIN
    saved = json.loads((TRIAL / "provenance.json").read_bytes())
    assert saved == json.loads(json.dumps(run.provenance(record())))
    assert saved["complete_updates"] == 26
    assert not saved["normal_startup"] and not saved["config_db_applied"]
    assert not saved["forwarding_tested"] and saved["removed"]
    assert run.args()[3] == run.source("base.cfg")
    for name, phase in record()["phases"].items():
        config = parse(phase["reads"][0])
        assert parse(render(config)) == config
        assert ("split-horizon" in phase["reads"][0]) == (name in {"poison4", "poison6"})
    assert guest.MODES["restored"] == ("ip rip split-horizon", "ipv6 ripng split-horizon")


@pytest.mark.parametrize(
    "problem", ["metric", "read", "installed", "missing", "withdraw", "order", "type"]
)
def test_ledger_rejects_changes_to_evidence(problem):
    report = record()
    phase = report["phases"]["poison4"]
    if problem == "metric":
        phase["metrics"]["ipv4"][1] = 2
    if problem == "read":
        phase["reads"][1] = report["phases"]["baseline"]["reads"][1]
    if problem == "installed":
        phase["routes"][1] = 7
    if problem == "missing":
        phase["metrics"]["ipv6"] = []
    if problem == "withdraw":
        report["after"] = 5
    if problem == "order":
        report["phases"]["baseline"] = report["phases"].pop("baseline")
    if problem == "type":
        report["phases"]["baseline"]["metrics"]["ipv4"][0] = False
    with pytest.raises(ValueError):
        run.verify(report)


@pytest.mark.parametrize("v6", [True, False])
def test_omission_requires_real_controls_and_unknown_or_repeated_routes_never_count(v6):
    offers = link.offer(v6, 1)
    control = offers.replace(
        b"\x20\x01\x0d\xb8\x00\x01" if v6 else socket.inet_aton("192.0.2.0"),
        b"\x20\x01\x0d\xb8\x00\x02" if v6 else socket.inet_aton("198.51.100.0"),
    ).replace(
        b"\x20\x01\x0d\xb8\x00\x11" if v6 else socket.inet_aton("198.18.0.0"),
        b"\x20\x01\x0d\xb8\x00\x22" if v6 else socket.inet_aton("198.19.0.0"),
    )
    assert peer.inspect(v6, control[:24]) is None
    assert peer.inspect(v6, control) == 0
    assert peer.inspect(v6, control + link.offer(v6, 16)[4:24]) == 16
    assert peer.inspect(v6, control + link.offer(v6, 1)[4:24]) == 1
    with pytest.raises(ValueError):
        peer.inspect(v6, control + offers[24:])
    with pytest.raises(ValueError):
        peer.inspect(v6, control + control[4:24])
    with pytest.raises(ValueError):
        peer.inspect(v6, control + struct.pack("!B", 0))


@pytest.mark.parametrize(
    "command, expected",
    [
        ("ip rip split-horizon", ()),
        ("no ip rip split-horizon", ("right-rip-split-horizon-disabled",)),
        (
            "ip rip split-horizon poisoned-reverse",
            ("right-rip-poison-reverse-peer-review-required",),
        ),
    ],
)
def test_extranet_cannot_silently_drop_a_reflection_change(command, expected):
    folder = BASE / "docs/examples/extranet-eos-sonic"
    agreement, eos, sonic, frr = [
        (folder / name).read_text()
        for name in ("agreement.json", "eos.cfg", "config_db.json", "frr.conf")
    ]
    frr += f"!\ninterface Ethernet0\n {command}\n"
    result = check_extranet(agreement, eos, sonic, right_frr=frr)
    assert result.issues == expected
    assert result.passed_agreement_checks == (not expected)


def test_negated_poison_has_different_outcomes_by_family():
    from opennv_rosetta.sonic_rip_check import check_sonic_frr_rip

    folder = TRIAL / "remove"
    raw = (folder / "observations.json").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "4e8791ce974a5622be537085ab5f0ab5ac70a974e60c9efa6d8d5aea84cd3e2f"
    )
    saved = json.loads((folder / "provenance.json").read_bytes())
    data = json.loads(raw)
    assert saved == json.loads(json.dumps(run.provenance(data, remove=True)))
    assert saved["complete_updates"] == 25
    assert run.args(remove=True)[2] != run.args()[2]
    phases = data["phases"]
    desired = phases["baseline"]["reads"][0]
    drift = phases["negated"]["reads"][0]
    assert desired == phases["restored"]["reads"][1]
    assert " no ipv6 ripng split-horizon\n" in drift
    assert " ip rip split-horizon" not in drift
    daemons = "zebra mgmtd ripd ripngd"
    for stage in ("startup", "running"):
        files = {"startup": desired, "running": desired, stage: drift}
        result = check_sonic_frr_rip(desired, **files, daemons=daemons)
        assert result["issues"] == [stage + "-split-horizon-different"]
        assert not result["passed_observation_checks"]


def test_published_frr_portable_example():
    folder = BASE / "docs/examples/extranet-sonic"
    source = (folder / "horizon.conf").read_text()
    model = json.loads((folder / "horizon.json").read_bytes())
    assert parse(source) == model
    assert render(model) == source
