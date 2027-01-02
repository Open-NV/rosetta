"""Guard the focused split-horizon lab profile and evidence parser."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from lab.vyos.rip_horizon import bundle, probe, report, rip_peer
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT

LAB = Path(__file__).resolve().parents[2] / "lab/vyos"
CANDIDATE = (LAB / "rip_horizon/candidate.set").read_text(encoding="ascii")
RUNNER = LAB / "macsec/run.exp"
SHA = "e" * 64
MASKS = probe.encode_readback(CANDIDATE, [])


def test_candidate_round_trips_two_contrasting_rip_interface_modes():
    assert CANDIDATE == probe.CANDIDATE
    model = parse("vyos", CANDIDATE)
    assert model == parse("vyos", translate("vyos", model))
    rip = model[ROOT]["rip"]["rip-process"][0]
    modes = {row["name"]: row.get("split-horizon-mode") for row in rip["rip-interface"]}
    assert modes == {"eth0": "poison-reverse", "eth2": "disable"}
    assert {row["address"] for row in rip["rip-network"]} == {"192.0.2.0/30", "192.0.2.4/30"}
    assert len(probe.EXPECTED) == 37


def test_peer_packet_and_reflection_metrics_are_strict():
    packet = rip_peer.packet(["203.0.113.0/24"])
    assert rip_peer.parse(packet) == (2, [("203.0.113.0/24", 1)])
    assert rip_peer.parse(
        bytes.fromhex("01020000" + "0000000000000000000000000000000000000010")
    ) == (1, [])
    assert rip_peer.verify_advertisement("eth1", [("203.0.113.0/24", 16)])
    assert rip_peer.verify_advertisement("eth3", [("198.51.100.0/24", 2)])
    assert not rip_peer.verify_advertisement("eth1", [])
    with pytest.raises(ValueError, match="poison_metric"):
        rip_peer.verify_advertisement("eth1", [("203.0.113.0/24", 2)])
    with pytest.raises(ValueError, match="disabled_metric"):
        rip_peer.verify_advertisement("eth3", [("198.51.100.0/24", 16)])
    with pytest.raises(ValueError, match="denied_route_leaked"):
        rip_peer.verify_advertisement("eth1", [("203.0.113.0/24", 16), (probe.DENIED, 1)])


def test_archive_and_report_bind_the_exact_candidate_and_readback(tmp_path):
    packed = bundle.archive()
    assert packed == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(packed)) as archive:
        assert archive.namelist() == ["__main__.py", "rip_peer.py"]
        assert archive.read("__main__.py") == (LAB / "rip_horizon/probe.py").read_bytes()
        assert CANDIDATE in archive.read("__main__.py").decode("ascii")
    (tmp_path / "probe.py").write_bytes(packed)
    digest = hashlib.sha256(packed).hexdigest()
    (tmp_path / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\nreadback {MASKS}\npass\n",
        encoding="ascii",
    )
    result, native = report.evidence(tmp_path, 0)
    assert result["status"] == "pass"
    assert result["iso"] == {
        "name": report.ISO,
        "sha256": report.ISO_SHA,
        "signature_verified": True,
    }
    assert result["observations"] == dict.fromkeys(report.CLAIMS, True)
    assert result["readback_statements"] == 37
    assert native == CANDIDATE
    (tmp_path / "progress").write_text(
        f"start {digest}\nlogin\nshell\nverified\nstarted\nfail denied_route\n",
        encoding="ascii",
    )
    failed, readback = report.evidence(tmp_path, 1)
    assert failed["status"] == "fail" and failed["observations"] == {}
    assert readback is None


@pytest.mark.skipif(not shutil.which("expect"), reason="Expect unavailable")
def test_guest_only_runner_pairs_two_ports_on_each_private_hub(tmp_path):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os, sys
args = sys.argv[1:]
assert [arg for arg in args if arg.startswith("hubport,")] == [
    "hubport,id=net0,hubid=0", "hubport,id=net1,hubid=0",
    "hubport,id=net2,hubid=1", "hubport,id=net3,hubid=1"]
assert args.count("-netdev") == 4
assert "tap," not in " ".join(args) and "user," not in " ".join(args)
input("login: ")
input("Password: ")
root = input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "sudo -n" in root
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("ROSETTA_STARTED")
print("ROSETTA_RIP_HORIZON_READBACK " + os.environ["MASKS"])
print("ROSETTA_RIP_HORIZON PASS")
print("ROSETTA_EXIT 0")
"""
    )
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("console-placeholder\n", encoding="ascii")
    env = dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], MASKS=MASKS)
    result = subprocess.run(
        [
            "expect",
            "-f",
            str(RUNNER),
            "test.iso",
            str(tmp_path),
            "disk",
            "1000",
            SHA,
            "rip-horizon",
        ],
        env=env,
        capture_output=True,
        timeout=6,
        check=False,
    )
    assert result.returncode == 0
    assert not result.stdout and not result.stderr
    assert (tmp_path / "progress").read_text(encoding="ascii").splitlines() == [
        f"start {SHA}",
        "login",
        "shell",
        "verified",
        "started",
        f"readback {MASKS}",
        "pass",
    ]


def test_public_capture_matches_the_signed_guest_and_exact_probe():
    import json

    folder = LAB.parents[1] / "fixtures/captures/vyos/rip-horizon"
    raw = (folder / "trial.json").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "2dcf0c527e35e43eb4316be7fd50e7df126de9b692689d1d6cc01df0ed51f8a9"
    )
    result = json.loads(raw)
    assert result["iso"] == {
        "name": report.ISO,
        "sha256": report.ISO_SHA,
        "signature_verified": True,
    }
    assert result["status"] == "pass" and result["observations"] == dict.fromkeys(
        report.CLAIMS, True
    )
    assert result["archive_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert result["candidate_sha256"] == hashlib.sha256(CANDIDATE.encode()).hexdigest()
    assert result["readback_statements"] == 37
    assert result["packet_forwarding_tested"] is False
    captured = (folder / "running-readback.set").read_text()
    assert captured == report.decode_readback(probe.encode_readback(captured, []))
    assert parse("vyos", captured) == parse("vyos", CANDIDATE)
