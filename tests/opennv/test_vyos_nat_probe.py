"""Check the guest's bounded topology, exact readback and fixed traffic contract offline."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.nat44 import probe, report
from lab.vyos.nat44_exempt import probe as exempt
from lab.vyos.nat44_ports import probe as ports
from opennv_rosetta import parse, translate
from opennv_rosetta.references import require_resolved
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/captures/vyos/nat44"
SHA = "1" * 64
STEPS = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
ROWS = [
    line.rsplit(" ", 1)[0] + " '" + line.rsplit(" ", 1)[1] + "'"
    for line in probe.CANDIDATE.splitlines()
]
MASKS = probe.encode_readback(ROWS)
SUCCESS = STEPS + f"readback {MASKS}\nflow snat\nflow control\nflow dnat\npass\n"


def test_trial_candidate_is_typed_and_closed():
    source = (FIXTURE / "candidate.set").read_text()
    assert source == probe.CANDIDATE
    assert len(require_valid(source).commands) == 11
    model = require_resolved(parse("vyos", source))
    assert parse("vyos", translate("vyos", model)) == model
    assert model == json.loads((FIXTURE / "expected.json").read_text())
    compile(probe.CLIENT, "client", "exec")
    compile(probe.SERVER, "server", "exec")
    with pytest.raises(probe.Failed, match="preflight"):
        probe.preflight()


def test_exact_readback_reconstruction_and_observations():
    assert probe.encode_readback(["unrelated", *reversed(ROWS)]) == MASKS
    result, readback = report.decode(SUCCESS, SHA, 0)
    assert readback.splitlines() == ROWS
    assert [r["verified_source_at_server"] for r in result["flows"]] == [
        "198.51.100.1",
        "192.0.2.3",
        "198.51.100.2",
    ]
    assert result["flows"][2]["server_endpoint"] == ["192.0.2.2", 2443]
    assert result["flows"][2]["requested"] == ["198.51.100.1", 8443]
    assert result["status"] == "pass"


@pytest.mark.parametrize(
    "rows",
    [
        ROWS[1:],
        ROWS + [ROWS[-1]],
        ROWS + ["set nat destination rule 210 disable"],
        ROWS[:-1] + [ROWS[-1].replace("2443", "2444")],
    ],
)
def test_missing_duplicate_or_modified_commands_never_count(rows):
    with pytest.raises(probe.Failed, match="readback"):
        probe.encode_readback(rows)


@pytest.mark.parametrize(
    "progress",
    [
        SUCCESS.replace("flow control\n", ""),
        SUCCESS.replace("flow snat", "flow dnat"),
        SUCCESS.replace("pass", "fail cleanup"),
        SUCCESS.replace(SHA, "e" * 64),
        SUCCESS.replace(MASKS, "9999," + MASKS),
        SUCCESS.replace(MASKS, MASKS + ",0"),
        SUCCESS.replace(MASKS, "unknown"),
        SUCCESS + "extra",
        SUCCESS.replace("flow snat", "flow snat\nflow snat"),
    ],
)
def test_forged_or_incomplete_trial_cannot_pass(progress):
    with pytest.raises(ValueError):
        report.decode(progress, SHA, 0)


def test_partial_traffic_failure_preserves_only_completed_checks():
    progress = SUCCESS.split("flow control")[0] + "fail control_address\n"
    record, readback = report.decode(progress, SHA, 1)
    assert record["status"] == "fail" and record["reason"] == "control_address"
    assert [r["case"] for r in record["flows"]] == ["snat"]
    assert record["matched_statements"] == len(readback.splitlines()) == 11
    with pytest.raises(ValueError):
        report.decode(STEPS + "fail unexpected", SHA, 1)


def test_incorrect_guest_identity_or_available_default_route_stops_probe():
    links = [{"ifname": "eth" + str(n), "address": f"52:54:00:12:34:{56 + n}"} for n in range(4)]
    probe.verify_topology(links, [], "")
    for args in [
        (links[:-1], [], ""),
        (links, [{"dev": "eth1", "gateway": "192.0.2.9"}], ""),
        (links, [], probe.WAN),
    ]:
        with pytest.raises(probe.Failed, match="isolation"):
            probe.verify_topology(*args)


@pytest.mark.skipif(not shutil.which("expect"), reason="needs Expect")
@pytest.mark.parametrize("fail", [True, False])
@pytest.mark.parametrize(
    ("phase", "spec"), [("nat44", probe), ("nat44-exempt", exempt), ("nat44-ports", ports)]
)
def test_four_nics_on_two_private_hubs_and_serial_allowlist(tmp_path, fail, phase, spec):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os,sys
args=sys.argv
assert [a for a in args if a.startswith("hubport,")]==[f"hubport,id=net{j},hubid={j%2}" for j in range(4)]
assert args.count("-netdev")==4
assert not any("tap," in a or "user," in a for a in args)
input("login: ")
input("Password: ")
assert "sudo -n" in input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("ROSETTA_STARTED")
print("discarded private output")
print(os.environ["SAMPLE"])
print("ROSETTA_EXIT")
"""
    )
    fake.chmod(0o700)
    (tmp_path / "vyos-password").write_text("console-placeholder\n")
    mask = spec.encode_readback(spec.CANDIDATE.splitlines())
    sample = f"ROSETTA_NAT_READBACK {mask}\n\n"
    flows = spec.FLOWS[:1] if fail else spec.FLOWS
    sample += "".join(f"ROSETTA_NAT_FLOW {flow[0]}\n\n" for flow in flows)
    reason = "p02_exchange" if spec is ports else "control_address"
    sample += "ROSETTA_NAT_RESULT " + ("fail " + reason if fail else "pass")
    proc = subprocess.run(
        [
            "expect",
            "-f",
            str(ROOT / "lab/vyos/macsec/run.exp"),
            "fake.iso",
            str(tmp_path),
            "disk",
            "3200",
            SHA,
            phase,
        ],
        capture_output=True,
        env=dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], SAMPLE=sample),
        timeout=8,
    )
    assert proc.returncode == int(fail)
    assert not proc.stdout and not proc.stderr
    progress = (tmp_path / "progress").read_text()
    assert "private" not in progress
    result, _ = report.decode(progress, SHA, proc.returncode, spec)
    assert result["status"] == ("fail" if fail else "pass")


def test_verified_vyos_live_nat_capture_matches_the_public_probe():
    import hashlib
    from datetime import datetime

    from opennv_rosetta import check_device

    saved = json.loads((FIXTURE / "trial-1.json").read_text())
    digest = hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
    assert saved["probe_sha256"] == digest
    assert datetime.fromisoformat(saved.pop("capture_time_utc")).tzinfo is not None
    native = (FIXTURE / "running-readback.set").read_text()
    verified = check_device("vyos", probe.CANDIDATE, readback=native)
    assert verified.passed_offline_checks and verified.comparison == "equivalent-model"
    assert parse("vyos", native) == json.loads((FIXTURE / "expected.json").read_text())
    bitmap = probe.encode_readback(native.splitlines())
    progress = (
        STEPS.replace(SHA, digest)
        + f"readback {bitmap}\nflow snat\nflow control\nflow dnat\npass\n"
    )
    expected, decoded = report.decode(progress, digest, 0)
    assert native == decoded and saved == expected
    assert saved["matched_statements"] == 11
    assert [row["tcp_reply_verified"] for row in saved["flows"]] == [True, True, True]
    assert saved["flows"][0]["verified_source_at_server"] == "198.51.100.1"
    assert saved["flows"][1]["verified_source_at_server"] == "192.0.2.3"
    assert saved["flows"][2]["requested"] == ["198.51.100.1", 8443]
    assert saved["flows"][2]["server_endpoint"] == ["192.0.2.2", 2443]
