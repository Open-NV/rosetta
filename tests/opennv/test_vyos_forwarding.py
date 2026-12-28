"""Exact isolated UDP probe evidence across IPv4 and IPv6."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.forwarding import probe, report
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.references import require_resolved
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/captures/vyos/forwarding"
SHA = hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest()
STEPS = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
ROWS = [
    line.rsplit(" ", 1)[0] + " '" + line.rsplit(" ", 1)[1] + "'"
    for line in probe.CANDIDATE.splitlines()
]
MASKS = probe.encode_readback(ROWS)
EVENTS = [
    f"v{family}_{case} " + ("3 3 0" if case in ("before", "after") else "0 0 3")
    for family in (4, 6)
    for case in ("before", "source", "port", "after")
]
SUCCESS = STEPS + f"readback {MASKS}\n" + "".join(f"flow {step}\n" for step in EVENTS) + "pass\n"


def test_static_probe_contract():
    source = (ROOT / "lab/vyos/forwarding/candidate.set").read_text()
    assert source == probe.CANDIDATE
    assert len(require_valid(source).commands) == 22
    model = require_resolved(parse("vyos", source))
    assert parse("vyos", translate("vyos", model)) == model
    for program in (probe.CLIENT, probe.SERVER):
        compile(program, "isolated-endpoint", "exec")
    with pytest.raises(probe.Failed, match="preflight"):
        probe.preflight()
    assert len({(src, port + n) for _, src, _, _, port, _ in probe.FLOWS for n in range(3)}) == 24
    assert probe.encode_readback(["unrelated", *reversed(ROWS)]) == MASKS
    data, readback = report.decode(SUCCESS, SHA, 0)
    assert readback.splitlines() == ROWS
    assert [step["received_dscp"] for step in data["flows"]] == [
        46,
        None,
        None,
        46,
        34,
        None,
        None,
        34,
    ]


@pytest.mark.parametrize(
    "bad",
    [
        ROWS[1:],
        ROWS + [ROWS[-1]],
        ROWS + ["set firewall ipv6 forward filter rule 1 action accept"],
        ROWS + ["set interfaces ethernet eth0 address 'unexpected"],
        ROWS[:-1] + [ROWS[-1].replace("34", "35")],
    ],
)
def test_reject_changed_readback(bad):
    with pytest.raises(probe.Failed, match="readback"):
        probe.encode_readback(bad)


@pytest.mark.parametrize(
    "mutated",
    [
        SUCCESS.replace("verified\n", ""),
        SUCCESS.replace("flow v4_before", "flow v4_after"),
        SUCCESS.replace("flow v4_port 0 0 3\n", ""),
        SUCCESS.replace("v6_port 0 0 3", "v6_port 0 0 0"),
        SUCCESS.replace("v6_before 3 3 0", "v6_before 0 3 0"),
        SUCCESS.replace("pass\n", "pass\nextra\n"),
        SUCCESS.replace("pass\n", "fail cleanup\n"),
        SUCCESS.replace(MASKS, MASKS + ",0"),
        SUCCESS.replace(SHA, "1" * 64),
    ],
)
def test_no_passing_shortcuts(mutated):
    with pytest.raises(ValueError):
        report.decode(mutated, SHA, 0)


def test_preserve_only_completed_flows():
    partial = SUCCESS.split("flow v4_source")[0]
    trial, _ = report.decode(partial + "fail v4_source_delta\n", SHA, 1)
    assert [f["case"] for f in trial["flows"]] == ["v4_before"]
    assert trial["status"] == "fail"
    for invalid in ["v4_after_delta", "internal info", "topology", "isolation"]:
        with pytest.raises(ValueError):
            report.decode(partial + "fail " + invalid + "\n", SHA, 1)


@pytest.mark.parametrize(
    "family,chain", [("ip", "VYOS_FORWARD_filter"), ("ip6", "VYOS_IPV6_FORWARD_filter")]
)
def test_nft_counter_chain_identity(family, chain):
    rules = [
        {
            "rule": {
                "family": family,
                "table": "vyos_filter",
                "chain": chain,
                "expr": [{"counter": {"packets": n}}, {action: None}],
            }
        }
        for n, action in enumerate(("accept", "accept", "drop"))
    ]

    def extract(rows):
        return probe.counter_values({"nftables": [{"metainfo": {}}, *rows]}, family, chain)

    assert extract(rules) == (0, 1, 2)
    for invalid in [rules[:-1], rules + [rules[-1]], list(reversed(rules))]:
        with pytest.raises(probe.Failed, match="counters"):
            extract(invalid)
    for change in [
        {"table": "other"},
        {"family": "other"},
        {"chain": "wrong"},
        {"expr": [{"drop": None}]},
        {"expr": [{"counter": {"packets": True}}, {"drop": None}]},
    ]:
        with pytest.raises(probe.Failed, match="counters"):
            extract([*rules[:2], {"rule": dict(rules[-1]["rule"], **change)}])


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
def test_four_nics_on_two_private_hubs_and_serial_allowlist(tmp_path, fail):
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
    sample = f"ROSETTA_FW_READBACK {MASKS}\n\n"
    events = EVENTS[:1] if fail else EVENTS
    sample += "".join("ROSETTA_FW_FLOW " + event + "\n\n" for event in events)
    sample += "ROSETTA_FW_RESULT " + ("fail v4_source_delta" if fail else "pass")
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
            "forwarding",
        ],
        capture_output=True,
        env=dict(os.environ, PATH=str(tmp_path) + os.pathsep + os.environ["PATH"], SAMPLE=sample),
        timeout=8,
    )
    assert proc.returncode == int(fail)
    assert not proc.stdout and not proc.stderr
    progress = (tmp_path / "progress").read_text()
    assert "private" not in progress
    result, _ = report.decode(progress, SHA, proc.returncode)
    assert result["status"] == ("fail" if fail else "pass")


def test_replay_vyos_live_trial_and_independent_counter_expectations():
    saved = json.loads((FIXTURE / "trial-1.json").read_text())
    assert datetime.fromisoformat(saved.pop("capture_time_utc")).utcoffset().total_seconds() == 0
    assert (FIXTURE / "candidate.set").read_text() == probe.CANDIDATE
    actual = (FIXTURE / "running-readback.set").read_text()
    assert len(require_valid(actual).commands) == 22
    model = parse("vyos", actual)
    assert (
        model
        == parse("vyos", probe.CANDIDATE)
        == json.loads((FIXTURE / "expected.json").read_text())
    )
    observed = check_device("vyos", probe.CANDIDATE, readback=actual)
    assert observed.comparison in {"identical", "equivalent-model"}
    assert set(observed.readback.issues) == {
        "vyos-firewall-dscp-trust-and-marking-review-required",
        "vyos-firewall-forwarding-policy-review-required",
    }
    expected, matched = report.decode(
        SUCCESS.replace(MASKS, probe.encode_readback(actual.splitlines())), SHA, 0
    )
    assert actual == matched
    assert saved == expected
    assert sum(row["udp_sent"] for row in saved["flows"]) == 24
    assert sum(row["udp_received"] for row in saved["flows"]) == 12
    assert sum(row["rule_packet_delta"]["default"] for row in saved["flows"]) == 12
    assert sum(row["replies_received"] for row in saved["flows"]) == 12
