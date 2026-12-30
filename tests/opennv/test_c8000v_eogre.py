"""Serial simulation never starts QEMU or touches an existing guest."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_eogre as lab

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "lab/c8000v"
CONSOLE = r"""#!/usr/bin/env python3
import os
scenario = os.environ["EOGRE_SCENARIO"]
def cmd(p):
    print(p,end="",flush=True)
    return input()
assert cmd("Router#")=="configure terminal"
assert cmd("Router(config)#")=="hostname ROSETTA-C8000V"
state="(config)"
parent=""
config={}
read=0
while True:
    command=cmd("ROSETTA-C8000V"+state+"#")
    if command=="end":
        state=parent=""
    elif command=="configure terminal": state="(config)"
    elif command.startswith("terminal "): continue
    elif command.startswith("interface "):
        parent=command
        state="(config-if)"
        config[parent]=[]
    elif command=="show running-config | section ^interface":
        read+=1
        if scenario=="repaint": print("\x1b[2Kconsole repaint")
        if scenario=="prefix":print("hostname BAD")
        if scenario=="reject-show":print("% Invalid input detected at marker")
        if scenario=="nested":print("interface GigabitEthernet1")
        print("interface GigabitEthernet1")
        if scenario=="initial-control" and read==1:print("\x08bad serial fragment")
        if scenario=="control":print("\x08bad serial fragment")
        if scenario=="retry" and read==2:
            print("interface Tunnel120")
            print(" tunnel vlan 120")
            continue
        if scenario!="incomplete" or read<3:print("interface GigabitEthernet2")
        if scenario=="dirty" and read==1: print("interface Tunnel120")
        for p,rows in config.items():
            print(p)
            if p=="interface Tunnel120" and scenario=="wrong":print("interface Tunnel999")
            for row in rows:
                if row=="tunnel vlan 120":
                    if scenario=="missing" or (scenario=="changed" and read==3):continue
                    if scenario=="duplicate": print(" "+row)
                print(" "+row.replace("2001:db8:", "2001:DB8:"))

    elif parent:
        if command=="tunnel vlan 120" and scenario in ("reject","error","drift"):
            print("% Invalid input detected at marker" if scenario!="error" else "% Cannot configure this feature")
            if scenario=="drift": state="(config)"
        else: config[parent].append(command)
    else: raise AssertionError
"""


@pytest.mark.parametrize(
    "scenario",
    [
        "pass",
        "reject",
        "error",
        "wrong",
        "changed",
        "missing",
        "duplicate",
        "dirty",
        "incomplete",
        "drift",
        "nested",
        "prefix",
        "reject-show",
        "retry",
        "repaint",
        "initial-control",
        "control",
    ],
)
def test_eogre_console(tmp_path, scenario):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(CONSOLE)
    mock.chmod(0o700)
    path = tmp_path / "projection"
    result = subprocess.run(
        ["expect", "-f", str(D / "run-c8000v.exp"), "image", str(path)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + ":" + os.environ["PATH"],
            "EOGRE_SCENARIO": scenario,
            "ROSETTA_C8000V_READBACK": "eogre",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert "banner motd" not in result.stdout + result.stderr
    if scenario in {
        "duplicate",
        "dirty",
        "incomplete",
        "drift",
        "nested",
        "prefix",
        "control",
        "reject-show",
    }:
        assert result.returncode != 0 and not path.exists()
        return
    assert result.returncode == 0, result.stderr
    if scenario in {"initial-control", "retry"}:
        assert result.stderr.count("discarded") == 1
    if scenario in {"initial-control", "retry", "repaint"}:
        scenario = "pass"
    report = lab.replay(path.read_bytes())
    rows = report["by_parent"]["interface Tunnel120"]
    assert rows["t120-vlan"] == {"pass": "matched", "reject": "rejected", "wrong": "missing"}.get(
        scenario, scenario
    )
    assert len(report["matched_tunnels"]) == (6 if scenario == "pass" else 5)
    assert sum(report["counts"].values()) == 37


def test_tunnel_plans_are_stored_variations():
    cases = json.loads((ROOT / "fixtures/supplements/iosxe-eogre.json").read_text())["cases"]
    by_header = {}
    for _, parent, command in lab.rows():
        if parent.startswith("interface Tunnel"):
            by_header.setdefault(parent, []).append(" " + command)
    assert len(by_header) == 6
    for header, commands in by_header.items():
        native = "\n".join([header, *commands, ""])
        assert sum(case["native"] == native for case in cases) == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b + b,
        lambda b: b[:-1],
        lambda b: b.replace(b"|1|1", b"|0|1|1", 1),
        lambda b: b.replace(b"accepted", b"rejected", 1),
        lambda b: b.replace(b"accepted", b"error", 1),
        lambda b: b.replace(b"underlay4", b"underlay6", 1),
        lambda b: b.replace(b"accepted", b"unqualified", 1),
    ],
)
def test_replay_rejects_unexpected_records(change):
    payload = "".join(f"{key}|accepted|1|1\n" for key, _, _ in lab.rows()).encode("ascii")
    assert lab.replay(payload)["counts"] == {"matched": 37}
    with pytest.raises(ValueError):
        lab.replay(change(payload))
