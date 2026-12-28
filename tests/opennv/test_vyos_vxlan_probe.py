"""Offline checks for the prepared VyOS VXLAN live probe; no guest is started."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.vxlan import probe, report
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.vyos_paths import require_valid

ROOT_DIR = Path(__file__).resolve().parents[2]
VXLAN_DIR = ROOT_DIR / "lab/vyos/vxlan"


def test_candidate_path_model_and_native_round_trip_are_exact():
    native = (VXLAN_DIR / "candidate.set").read_text(encoding="utf-8")
    metadata = json.loads((VXLAN_DIR / "cases.json").read_text(encoding="utf-8"))[0]
    assert metadata["native"] == native == probe.CANDIDATE
    assert metadata["feature"] == "VXLAN"
    path_result = require_valid(native)
    candidate = parse("vyos", native)
    translated = translate("vyos", candidate)
    assert parse("vyos", translated) == candidate
    assert require_valid(translated).valid
    assert candidate[ROOT]["vyos-vxlan"] == {
        "profile": "vyos",
        "vxlan": [
            {
                "name": "vxlan10",
                "vni": 10120,
                "port": 4789,
                "source-address": "192.0.2.1",
                "remote": ["192.0.2.2"],
                "address": ["198.51.100.1/30"],
            }
        ],
    }
    expected = json.loads((VXLAN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert expected["native_sha256"] == hashlib.sha256(native.encode()).hexdigest()
    assert len(path_result.commands) == len(native.splitlines())


def test_preflight_accepts_only_the_two_isolated_guest_ports():
    links = [
        {"ifname": "lo", "address": "00:00:00:00:00:00"},
        {"ifname": "eth0", "address": probe.LOCAL_MAC},
        {"ifname": "eth1", "address": probe.PEER_MAC},
    ]
    probe.verify_preflight(links, [], "", links)
    with pytest.raises(probe.Failed):
        probe.verify_preflight(
            links + [{"ifname": "eth2", "address": "52:54:00:00:00:02"}], [], "", links
        )
    with pytest.raises(probe.Failed):
        probe.verify_preflight(links, [{"type": "unicast", "dev": "eth0"}], "", links)
    with pytest.raises(probe.Failed):
        probe.verify_preflight(links, [], "rosetta-vxlan-peer (id: 2)\n", links)
    with pytest.raises(probe.Failed):
        probe.verify_preflight(
            links, [], "", links + [{"ifname": "vxlan10", "linkinfo": {"info_kind": "vxlan"}}]
        )
    probe.verify_preflight(
        links, [], "", links + [{"ifname": "tunl0", "linkinfo": {"info_kind": "ipip"}}]
    )


def test_configuration_readback_requires_every_candidate_row_and_rejects_extra_tunnel_rows():
    rows = probe.CANDIDATE.splitlines()
    assert probe.encode_readback(rows) == "0,0,0,0,0,0"
    for bad in (
        rows[:-1],
        rows + [rows[-1]],
        rows + ["set interfaces vxlan vxlan10 parameters ip key 9"],
        [rows[0], rows[1], rows[2], rows[3], "set interfaces vxlan vxlan10 address 203.0.113.1/30"],
    ):
        with pytest.raises(probe.Failed, match="readback"):
            probe.encode_readback(bad)


def test_ping_and_link_counters_require_typed_complete_values():
    assert probe.parse_ping("3 packets transmitted, 3 received, 0% packet loss, time 1ms") == (3, 3)
    with pytest.raises(ValueError):
        probe.parse_ping("3 packets transmitted, 2 received")
    assert probe.parse_counters(
        json.dumps([{"stats64": {"tx": {"packets": 7}, "rx": {"packets": 8}}}])
    ) == (7, 8)
    with pytest.raises(ValueError):
        probe.parse_counters(
            json.dumps([{"stats": {"tx": {"packets": True}, "rx": {"packets": 1}}}])
        )


def test_marker_is_closed_set_and_requires_all_four_positive_deltas():
    metrics = {
        "forward_ping_tx": 3,
        "forward_ping_rx": 3,
        "reverse_ping_tx": 3,
        "reverse_ping_rx": 3,
        "vyos_vxlan_tx_delta": 6,
        "vyos_vxlan_rx_delta": 6,
        "peer_vxlan_tx_delta": 6,
        "peer_vxlan_rx_delta": 6,
    }
    assert probe.marker("PASS", metrics).startswith("ROSETTA_VXLAN status=PASS ")
    assert (
        probe.marker("FAIL", "invalid arbitrary output")
        == "ROSETTA_VXLAN status=FAIL reason=internal"
    )
    with pytest.raises(ConfigError):
        parse("vyos", probe.CANDIDATE + "set interfaces vxlan vxlan10 parameters ip checksum\n")


def test_report_rejects_incomplete_or_nonallowlisted_progress():
    sha = "a" * 64
    steps = [f"start {sha}", "login", "shell", "verified", "started", "readback 0,0,0,0,0,0"]
    line = "ROSETTA_VXLAN status=PASS forward_ping_tx=3 forward_ping_rx=3 reverse_ping_tx=3 reverse_ping_rx=3 vyos_vxlan_tx_delta=6 vyos_vxlan_rx_delta=6 peer_vxlan_tx_delta=6 peer_vxlan_rx_delta=6"
    result = report.decode_progress("\n".join(steps + [line]), sha, 0)
    assert result["status"] == "pass"
    assert result["metrics"]["reverse_ping_rx"] == 3
    with pytest.raises(ValueError):
        report.decode_progress(
            "\n".join(steps + [line.replace("peer_vxlan_rx_delta=6", "secret=6")]), sha, 0
        )
    with pytest.raises(ValueError):
        report.decode_progress("\n".join(steps + ["raw console text"]), sha, 0)
    with pytest.raises(ValueError):
        report.decode_progress("\n".join(steps + ["raw console text"]), sha, 1)


def test_runner_declares_bounded_no_network_guest_and_isolated_qemu_hub():
    container = (ROOT_DIR / "lab/vyos/run-container.py").read_text(encoding="utf-8")
    wrapper = (ROOT_DIR / "lab/vyos/run-container.sh").read_text(encoding="utf-8")
    expect = (VXLAN_DIR.parent / "macsec/run.exp").read_text(encoding="utf-8")
    assert '"vxlan"' in container
    assert '"--network",\n            "none"' in container
    assert '"--cpus",\n            "1"' in container
    assert "hubport,id=net$index,hubid=$hub" in expect
    assert "-smp 1" in expect
    assert "ROSETTA_VXLAN status=PASS" in expect
    assert "-netdev user" not in expect
    assert "hostfwd" not in expect
    modes, body = (
        wrapper.split('case "${1:-basic}" in', 1)[1].split(";;", 1)[0].strip().split(")", 1)
    )
    assert {"vxlan", "macsec", "nat44", "gre", "failover", "dhcp-lease"} <= set(modes.split("|"))
    assert "probe=/scratch/probe.py" in body
    assert 'expect -f /lab/macsec/run.exp "$iso"' in body


def test_expected_readback_preserves_quotes_and_omits_only_stable_port_defaults():
    candidate = probe.CANDIDATE.splitlines()
    initial = [
        "set interfaces ethernet eth0",
        "set interfaces ethernet eth1 hw-id '52:54:00:12:34:57'",
    ]
    quoted = [line.rsplit(" ", 1)[0] + " '" + line.split()[-1] + "'" for line in candidate]
    final = quoted + [initial[1]]
    masks = probe.encode_readback(final[::-1], initial)
    assert report.decode_readback(masks) == "\n".join(quoted) + "\n"
    for changed in [
        quoted,
        [*final, "set interfaces ethernet eth0 mtu 1476"],
        [*final, "set interfaces vxlan vxlan10 remote '192.0.2.2"],
        [*quoted, initial[1].replace("57", "58")],
    ]:
        with pytest.raises(probe.Failed):
            probe.encode_readback(changed, initial)
    with pytest.raises(probe.Failed):
        probe.encode_readback(final, initial + [candidate[0]])


@pytest.mark.parametrize(
    "masks",
    ["-1,0,0,0,0,0", "1,256,1,1,1,1", "a,1,1,1,1,1", "1,2,3", "1,1,1,1,1,1,1", "00,0,0,0,0,0"],
)
def test_readback_quoting_cannot_encode_extra_values(masks):
    with pytest.raises(ValueError):
        report.decode_readback(masks)


def test_progress_requires_the_six_config_lines_and_six_tunnel_packets_per_direction():
    sha = "b" * 64
    prefix = f"start {sha}\nlogin\nshell\nverified\nstarted\n"
    record = "readback 0,0,0,0,0,0\n"
    good = {key: 3 if key in report.FIELDS[:4] else 6 for key in report.FIELDS}
    line = probe.marker("PASS", good)
    for invalid in [
        prefix + line,
        prefix + record + record + line,
        prefix + record + line.replace("delta=6", "delta=5", 1),
        prefix + record + line.replace("_rx=3", "_rx=2", 1),
        prefix + record + line + "\nforeign",
        prefix.replace("login\n", "") + record + line,
    ]:
        with pytest.raises(ValueError):
            report.decode_progress(invalid, sha, 0)
    for key in good:
        assert "status=FAIL" in probe.marker("PASS", {**good, key: good[key] - 1})
    failed = report.decode_progress(prefix + record + "fail ping_reverse", sha, 1)
    assert failed["readback"] == probe.CANDIDATE and failed["status"] == "fail"


@pytest.mark.skipif(not shutil.which("expect"), reason="needs Expect")
@pytest.mark.parametrize("fail", [True, False])
def test_vxlan_two_port_hub_and_sanitized_serial_report(tmp_path, fail):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(
        f"#!{sys.executable}\n"
        + """
import os,sys
args=sys.argv
assert [a for a in args if a.startswith("hubport,")]==[f"hubport,id=net{j},hubid=0" for j in range(2)]
assert args.count("-netdev")==2
assert not any("tap," in a or "user," in a for a in args)
assert input("login: ")=="vyos"
assert input("Password: ")=="private-placeholder"
assert "sudo -n" in input("vyos@vyos:~$ ")
print("ROSETTA_ROOT")
assert "/dev/vda" in input("# ")
print("ROSETTA_DISK")
assert "sha256sum" in input("# ")
print("ROSETTA_READY")
assert "timeout 320 python3" in input("# ")
print("ROSETTA_STARTED")
print("discarded private output")
print("ROSETTA_VXLAN_READBACK 0,0,0,0,0,0")
print()
print(os.environ["SAMPLE"])
print("ROSETTA_EXIT")
"""
    )
    fake.chmod(0o700)
    shutil.copyfile(VXLAN_DIR / "probe.py", tmp_path / "probe.py")
    sha = hashlib.sha256((tmp_path / "probe.py").read_bytes()).hexdigest()
    (tmp_path / "vyos-password").write_text("private-placeholder\n")
    sample = (
        probe.marker("FAIL", "ping_reverse")
        if fail
        else probe.marker("PASS", {k: 3 if k in report.FIELDS[:4] else 6 for k in report.FIELDS})
    )
    proc = subprocess.run(
        [
            "expect",
            "-f",
            str(VXLAN_DIR.parent / "macsec/run.exp"),
            "fake.iso",
            str(tmp_path),
            "disk",
            "3200",
            sha,
            "vxlan",
        ],
        capture_output=True,
        env=dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], SAMPLE=sample),
        timeout=8,
    )
    assert proc.returncode == int(fail) and not proc.stdout and not proc.stderr
    assert "private" not in (tmp_path / "progress").read_text()
    result = report.build_report(tmp_path, proc.returncode)
    assert result["status"] == ("fail" if fail else "pass")
    assert result["readback"] == probe.CANDIDATE
    dest = tmp_path / "results"
    output = subprocess.run(
        [
            sys.executable,
            str(VXLAN_DIR / "report.py"),
            str(tmp_path),
            str(dest),
            str(proc.returncode),
        ],
        capture_output=True,
        timeout=5,
    )
    assert output.returncode == int(fail)
    assert (dest / "running-readback.set").read_text() == probe.CANDIDATE
    assert json.loads((dest / "vxlan.json").read_text())["probe_sha256"] == sha


def test_signed_guest_vxlan_readback_and_two_way_counters():
    from opennv_rosetta import check_device

    saved = ROOT_DIR / "fixtures/captures/vyos/vxlan"
    candidate = (saved / "candidate.set").read_text()
    observed = (saved / "running-readback.set").read_text()
    record = json.loads((saved / "trial-1.json").read_text())
    assert record["case_id"] == report.CASE_ID
    assert record["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert record["iso"] == {
        "name": report.ISO_NAME,
        "sha256": report.ISO_SHA256,
        "signature_verified": True,
    }
    assert record["status"] == "pass" and record["last_step"] == "complete"
    assert candidate == probe.CANDIDATE
    assert (
        hashlib.sha256(candidate.encode()).hexdigest()
        == record["native_sha256"]
        == report.NATIVE_SHA256
    )
    assert (
        record["probe_sha256"] == "9e572daad3b81666694a43e3932f9172f77737c387aef18e90f3d26c2d51b466"
    )
    assert report.decode_readback(probe.encode_readback(observed.splitlines())) == observed
    comparison = check_device("vyos", candidate, readback=observed)
    assert comparison.comparison == "equivalent-model"
    assert not comparison.passed_offline_checks
    assert not comparison.candidate.unresolved
    assert comparison.candidate.issues == ("fabric-underlay-and-forwarding-review-required",)
    assert comparison.candidate.statements == comparison.readback.statements == 6
    changed = observed.replace("192.0.2.2'", "192.0.2.3'")
    assert check_device("vyos", candidate, readback=changed).comparison == "different"
    metrics = record["metrics"]
    assert set(metrics) == set(report.FIELDS)
    assert all(metrics[name] == 3 for name in report.FIELDS[:4])
    expected = json.loads((VXLAN_DIR / "expected.json").read_text())
    for name in report.FIELDS[4:]:
        assert metrics[name] >= expected["expected"][name + "_min"] == 6
    assert metrics["vyos_vxlan_tx_delta"] == metrics["peer_vxlan_rx_delta"] == 7
    assert metrics["peer_vxlan_tx_delta"] == metrics["vyos_vxlan_rx_delta"] == 12
    assert record["vni"] == 10120 and record["udp_port"] == 4789
    assert record["evpn_control_plane_tested"] is False


@pytest.mark.parametrize("device,source", [("vxlan10", "192.0.2.1"), ("vtep-peer", "192.0.2.2")])
def test_endpoint_must_report_the_right_vni_address_and_udp_port(device, source):
    data = {"local": source, "port": 4789, "id": 10120}

    def detail(values, kind="vxlan"):
        return json.dumps(
            [{"ifname": device, "linkinfo": {"info_kind": kind, "info_data": values}}]
        )

    probe.verify_vtep(detail(data), device, source)
    for bad in [
        "[]",
        "{}",
        "not JSON",
        detail({}),
        detail(data, "geneve"),
        detail(dict(data, local="192.0.2.4")),
        detail(dict(data, port=8472)),
        detail(dict(data, id=10121)),
    ]:
        with pytest.raises(probe.Failed, match="vtep_validation"):
            probe.verify_vtep(bad, device, source)
