"""Bind the saved commands, observed server addresses and offline NAT decisions."""

import hashlib
import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.nat44 import report
from lab.vyos.nat44_exempt import probe as exempt
from lab.vyos.nat44_ports import bundle
from lab.vyos.nat44_ports import probe as ports
from opennv_rosetta import check_device, check_nat_flows, parse
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"


@pytest.mark.parametrize("spec", [exempt, ports])
def test_unexpected_or_duplicate_commands_and_wrong_probe_id_are_rejected(spec):
    failure = exempt.Failed if spec is exempt else ports.base.Failed
    lines = spec.CANDIDATE.splitlines()
    for bad in (
        lines[1:],
        lines + [lines[-1]],
        lines + ["set nat source rule 10 disable"],
        lines + ["set nat source rule 10 translation address masquerade"],
    ):
        with pytest.raises(failure, match="readback"):
            spec.encode_readback(bad)
    with pytest.raises(ValueError, match="identity"):
        report.decode("start " + "e" * 64, "f" * 64, 0, spec)
    with pytest.raises(failure, match="preflight"):
        spec.preflight()


def test_pinned_payload_uses_only_local_guest_modules():
    archive = bundle.archive()
    assert archive == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(archive)) as blob:
        assert blob.namelist() == ["__main__.py", "base_probe.py"]
        for name, path in bundle.MEMBERS:
            assert blob.read(name) == path.read_bytes()
    compile(ports.SERVER, "server", "exec")
    compile(ports.REQUEST, "client", "exec")


@pytest.mark.parametrize(
    ("mode", "spec", "case_name", "source"),
    [
        ("exempt", exempt, "vyos-nat-exempt", ROOT / "lab/vyos/nat44_exempt/candidate.set"),
        ("ports", ports, "vyos-partner-nat", EXAMPLES / "vyos-partner-nat.set"),
    ],
)
def test_saved_packet_results_and_offline_rule_decisions_agree(mode, spec, case_name, source):
    folder = ROOT / "fixtures/captures/vyos" / ("nat44-" + mode)
    saved = json.loads((folder / "trial-1.json").read_text())
    payload = Path(spec.__file__).read_bytes() if spec is exempt else bundle.archive()
    sha = hashlib.sha256(payload).hexdigest()
    assert saved["probe_sha256"] == sha
    assert datetime.fromisoformat(saved.pop("capture_time_utc")).tzinfo is not None
    raw = (folder / "running-readback.set").read_text()
    assert source.read_text() == spec.CANDIDATE
    assert len(require_valid(raw).commands) == saved["matched_statements"]
    checked = check_device("vyos", spec.CANDIDATE, readback=raw)
    assert checked.passed_offline_checks and checked.comparison == "equivalent-model"
    assert parse("vyos", raw) == json.loads((folder / "expected.json").read_text())
    mask = spec.encode_readback(raw.splitlines())
    log = f"start {sha}\nlogin\nshell\nverified\nstarted\nreadback {mask}\n"
    log += "".join("flow " + flow[0] + "\n" for flow in spec.FLOWS) + "pass\n"
    assert report.decode(log, sha, 0, spec) == (saved, raw)
    omitted = log.replace("flow " + spec.FLOWS[1][0] + "\n", "")
    with pytest.raises(ValueError):
        report.decode(omitted, sha, 0, spec)
    text = (EXAMPLES / (case_name + "-flows.json")).read_text()
    result = check_nat_flows("vyos", raw, text)
    assert result["passed_known_checks"]
    cases = json.loads(text)
    # The final negative example on the ports lab has no server and is offline only.
    if mode == "ports":
        assert cases[-1]["expected"] == {"kind": "no-match"}
        cases = cases[:-1]
    for flow, observed in zip(cases, saved["flows"], strict=True):
        target = flow["expected"]
        assert observed["client_address"] == flow["source"]
        if mode == "ports":
            assert observed["client_port"] == flow["source-port"]
        assert observed[flow["protocol"] + "_reply_verified"] is True
        assert observed["requested"] == [flow["destination"], flow["destination-port"]]
        if flow["direction"] == "inbound":
            assert observed["server_endpoint"] == [target["address"], target["port"]]
            assert observed["verified_source_at_server"] == flow["source"]
        else:
            assert observed["server_endpoint"] == observed["requested"]
            assert observed["verified_source_at_server"] == target.get("address", flow["source"])
