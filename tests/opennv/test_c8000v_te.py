"""Serial replay and readback scoping tests. The mock never starts QEMU."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_te
from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "lab/c8000v"

CONSOLE = r"""#!/usr/bin/env python3
import os

def cmd(p):
    print(p,end="",flush=True)
    return input()

scenario=os.environ["TE_SCENARIO"]
if scenario=="boot":
    import time
    print("boot <discard>",end="",flush=True)
    time.sleep(0.1)
    print("\nwarning: Router>",end="",flush=True)
    time.sleep(0.1)
    assert cmd("\nRouter>")=="enable"
    print("Router>\r\n",flush=True)
assert cmd("Router#")=="configure terminal"
assert cmd("Router(config)#")=="hostname ROSETTA-C8000V"
state="(config)"
parent=""
running=["hostname ROSETTA-C8000V"]
while True:
    command=cmd("ROSETTA-C8000V"+state+"#")
    if command=="end":
        state=parent=""
    elif command=="configure terminal": state="(config)"
    elif command.startswith("terminal "): continue
    elif command.startswith("interface ") or command=="router ospf 120":
        parent=command
        state="(config-if)" if command.startswith("interface") else "(config-router)"
    elif command=="show running-config":
        print("Building configuration...")
        for line in running: print(line)
        if scenario=="duplicate": print("mpls traffic-eng tunnels")
        if scenario!="incomplete": print("end")
    elif command=="mpls traffic-eng tunnels" and not parent and scenario=="reject":
        print("% Invalid input detected at marker")
    elif command=="ip rsvp bandwidth 1000" and scenario=="missing":
        print("done")
    elif parent:
        if scenario=="wrong" and command=="ip rsvp bandwidth 1000": parent="interface GigabitEthernet2"
        running.extend([parent," "+command])
    else: running.append(command)
"""


@pytest.mark.parametrize(
    "mode", ["boot", "pass", "wrong", "reject", "missing", "duplicate", "incomplete"]
)
def test_te_console(tmp_path, mode):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(CONSOLE)
    mock.chmod(0o700)
    path = tmp_path / "report"
    result = subprocess.run(
        ["expect", "-f", str(D / "run-c8000v.exp"), "image", str(path)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + ":" + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "te",
            "ROSETTA_C8000V_SETTLE": "0",
            "TE_SCENARIO": mode,
        },
        capture_output=True,
        text=True,
        timeout=7,
    )
    if mode in {"duplicate", "incomplete"}:
        assert result.returncode and not path.exists()
        return
    assert result.returncode == 0, result.stderr
    counts, expected, actual = replay_te.replay(path.read_text())
    if mode in {"pass", "boot"}:
        assert expected == actual and counts == {"matched": 19}
    elif mode == "reject":
        assert counts == {"matched": 18, "rejected": 1}
    else:
        assert counts == {"matched": 18, "missing": 1}
        assert "ip rsvp bandwidth" not in actual


def _matched_rows():
    return [row.split("|")[0] + "|accepted|1" for row in (D / "te.psv").read_text().splitlines()]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r[1:],
        lambda r: [*r, r[-1]],
        lambda r: [r[1], r[0], *r[2:]],
        lambda r: [r[0], r[0], *r[2:]],
        lambda r: ["loopback|accepted|1|extra", *r[1:]],
        lambda r: ["loopback|rejected|1", *r[1:]],
        lambda r: ["loopback|error|1", *r[1:]],
        lambda r: ["loopback|unknown|0", *r[1:]],
        lambda r: ["loopback|accepted|01", *r[1:]],
    ],
)
def test_replay_rejects_ambiguous_or_incomplete_results(mutate):
    with pytest.raises(ValueError):
        replay_te.replay("\n".join(mutate(_matched_rows())))


def test_same_command_in_different_modes_has_independent_readback():
    text = "\n".join(_matched_rows()).replace("te-global|accepted|1", "te-global|rejected|0")
    counts, candidate, observed = replay_te.replay(text)
    assert counts == {"matched": 18, "rejected": 1}
    assert "mpls traffic-eng tunnels" in candidate.splitlines()
    assert "mpls traffic-eng tunnels" not in observed.splitlines()
    assert " mpls traffic-eng tunnels" in observed.splitlines()


def test_live_traffic_engineering_replay():
    root = ROOT / "fixtures/captures/iosxe/c8000v-te"
    meta = json.loads((root / "provenance.json").read_text())
    assert meta["profile"] == "iosxe"
    assert meta["image"] == "Catalyst 8000V 17.18.05"
    assert "EXPECTED_SHA512='" + meta["image_sha512"] + "'" in (D / "run.sh").read_text()
    assert meta["plan_sha256"] == replay_te.PLAN
    assert meta["attempts"][0]["configuration_sent"] is False
    assert not any(meta[k] for k in ["peer_established", "forwarding_tested", "failover_tested"])
    trial = meta["attempts"][-1]
    data = (root / "results.txt").read_bytes()
    assert trial["results_sha256"] == hashlib.sha256(data).hexdigest()
    counts, candidate, observed = replay_te.replay(data.decode("ascii"))
    assert counts == trial["counts"] == {"matched": 8, "rejected": 11}
    assert candidate == (root / "candidate.cfg").read_text()
    assert observed == (root / "readback.cfg").read_text()
    assert " tunnel mode mpls traffic-eng" not in observed.splitlines()
    assert " ip rsvp bandwidth 1000" in observed.splitlines()
    # A destination and an unnumbered source cannot establish a TE mode.
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe", observed)
    baseline = observed.split("interface Tunnel120\n", 1)[0]
    for name, native in [("expected", candidate), ("baseline", baseline)]:
        expected = json.loads((root / (name + ".json")).read_text())
        assert parse("iosxe", native) == expected
        assert parse("iosxe", translate("iosxe", expected)) == expected
