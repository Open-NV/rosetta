"""Exercise the complete Expect session with a disposable serial stand-in."""

import os
import subprocess

import pytest

from lab.c8000v import replay_routing as routing

STUB = r"""#!/usr/bin/env python3
import os

scenario = os.environ["SCENARIO"]
rows = [line.rstrip("\n").split("|") for line in open(os.environ["PLAN"])]
base = ["hostname ROSETTA-C8000V", "interface GigabitEthernet1", "interface GigabitEthernet2"]
names = {"policy":"route-map","session":"router-stmp","peer-policy":"router-ptmp",
         "ipv4":"router-af","ipv6":"router-af"}
transport = os.environ["ROSETTA_C8000V_READBACK"] == "transport"
if transport:
    names = {"wan":"if", "loop":"if", "vrf":"vrf-def", "vrf-v4":"vrf-def-af",
             "vrf-v6":"vrf-def-af", "bmp":"router-bmpsrvr", "vpn4":"router-af",
             "vpn6":"router-af", "ls":"router-af"}
    base.append("ip cef")
shown = {}
depths = {"-": -1}
parent = "-"
reads = 0
def prompt(s):
    print(s, end="", flush=True)
    return input()

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
state = "Router#"
while True:
    cmd = prompt(state)
    if cmd == "configure terminal":
        assert state.endswith("#") and "(" not in state
        state = state[:-1] + "(config)#"
    elif cmd == "hostname ROSETTA-C8000V":
        state = "ROSETTA-C8000V(config)#"
    elif cmd in {"terminal length 0", "terminal width 200", "end"}:
        state = "ROSETTA-C8000V#"
        parent = "-"
    elif cmd == "show running-config":
        reads += 1
        print("Current configuration : 4096 bytes")
        for line in base:
            if line not in shown.values():
                print(line)
        print("banner motd ^C")
        print("NEVER-EXPORT")
        print("router bgp 64512")
        print("^C")
        if scenario == "baseline":
            print("router bgp 65001")
        for key,line in shown.items():
            if key == "export" and scenario == "wrong-af":
                print(" address-family ipv6 vrf BLUE")
            if key == "limit6" and scenario == "missing" and reads == 3:
                continue
            if key == "client6" and scenario == "duplicate":
                print(line.lower())
            if key == "v4-import" and scenario == "wrong-af":
                print(" address-family ipv6 multicast")
            if key == "bmp-host" and scenario == "duplicate":
                print(line)
            print(line)
        print("end")
    else:
        key, ctx, kind, _, alias = next(r for r in rows if (parent, cmd) == (r[1],r[3]))
        if key == "ipv6" and scenario == "no-transition":
            print("% Family unavailable")
            continue
        if key in {"peer-policy", "bmp", "ldp-id"} and scenario == "reject":
            print("% Invalid input detected")
            continue
        if key == "ospf-export" and scenario == "reject":
            print("% Incomplete command.")
            continue
        depth = depths[key] = depths[ctx] + 1
        shown[key] = " " * depth + (alias or cmd)
        if kind == "mode":
            parent = key
            state = "ROSETTA-C8000V(config-" + names.get(key, "router") + ")#"
        if key == "reflect6" and scenario == "drift":
            state = "ROSETTA-C8000V(config-router)#"
"""


def run_console(tmp_path, scenario, plan=routing.PLAN):
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(STUB)
    mock.chmod(0o700)
    target = tmp_path / "selected.txt"
    runner = routing.PLAN.with_name("run-c8000v.exp")
    result = subprocess.run(
        ["expect", "-f", runner, "dummy.qcow2", target],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "SCENARIO": scenario,
            "PLAN": str(plan),
            "ROSETTA_C8000V_READBACK": plan.stem,
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    return result, target


@pytest.mark.parametrize("scenario", ["duplicate", "baseline", "drift"])
def test_abort(tmp_path, scenario):
    result, path = run_console(tmp_path, scenario)
    assert result.returncode and not path.exists()


@pytest.mark.parametrize("scenario", ["ok", "reject", "wrong-af", "missing"])
def test_routing(tmp_path, scenario):
    result, path = run_console(tmp_path, scenario)
    assert result.returncode == 0, result.stderr
    observed = routing.replay(path)
    assert len(observed) == 31
    assert observed["client6"]["observed"] == "neighbor 2001:DB8:100::2 remote-as 64512"
    assert observed["reflect"]["grade"] == "input"
    assert observed["reflect6"]["grade"] == "alias"
    assert observed["export"]["grade"] == ("unobserved" if scenario == "wrong-af" else "input")
    assert observed["limit6"]["grade"] == ("unstable" if scenario == "missing" else "alias")
    if scenario == "reject":
        assert observed["peer-policy"]["grade"] == "rejected"
        assert observed["inbound"]["grade"] == "skipped"
    elif scenario == "ok":
        assert all(item["observed"] for item in observed.values())


def test_replay_rejects_corruption(tmp_path):
    _, path = run_console(tmp_path, "ok")
    data = path.read_text()
    for bad in [
        data + "\n",
        data[:-1],
        data.replace("filter|", "policy|"),
        data.replace("absent", "input", 1),
        data.replace("input", "alias", 1),
        data.replace("accepted", "skipped", 1),
        data.replace("bgp|accepted|absent|input", "bgp|accepted|absent|absent"),
        data.replace("bgp|accepted", "bgp|error"),
    ]:
        path.write_text(bad)
        with pytest.raises(ValueError):
            routing.replay(path)
    path.write_text(data.replace("paths6|accepted", "paths6|error"))
    assert routing.replay(path)["paths6"] == {"grade": "conflict", "observed": None}


def test_no_mode_transition_still_reads_other_families(tmp_path):
    result, path = run_console(tmp_path, "no-transition")
    assert result.returncode == 0, result.stderr
    observed = routing.replay(path)
    assert observed["ipv6"]["grade"] == "error"
    assert observed["paths6"]["grade"] == "skipped"
    assert observed["export"]["grade"] == "input"
    assert observed["paths"]["grade"] == "input"
    assert observed["v6-routing"]["grade"] == "input"


@pytest.mark.parametrize("scenario", ["ok", "reject", "wrong-af", "duplicate", "baseline"])
def test_transport(tmp_path, scenario):
    result, path = run_console(tmp_path, scenario, routing.TRANSPORT)
    if scenario in {"duplicate", "baseline"}:
        assert result.returncode and not path.exists()
        return
    assert result.returncode == 0, result.stderr
    observed = routing.replay(path, transport=True)
    assert len(observed) == 49
    assert observed["cef"]["grade"] == observed["wan"]["grade"] == "preexisting"
    assert observed["wan-labels"]["observed"] == "mpls ip"
    assert observed["vpn6-peer"]["observed"] == "neighbor 192.0.2.2 activate"
    assert observed["v6-import"]["observed"] == "route-target import 64512:221"
    assert "NEVER-EXPORT" not in path.read_text()
    if scenario == "wrong-af":
        assert observed["v4-import"]["grade"] == "unobserved"
    elif scenario == "reject":
        assert observed["ldp-id"]["diagnostic"] == "invalid"
        assert observed["ospf-export"]["diagnostic"] == "incomplete"
        assert observed["bmp"]["grade"] == "rejected"
        assert observed["bmp-host"]["grade"] == "skipped"
        assert observed["monitor"]["observed"]
    else:
        assert all(item["observed"] for k, item in observed.items() if k not in {"wan", "cef"})
        original = path.read_text()
        for old, new in [
            ("|none", "|other"),
            ("wan|accepted|input", "wan|accepted|absent"),
            ("loop|accepted|absent", "loop|accepted|input"),
            ("vpn4|accepted|absent|alias", "vpn4|accepted|absent|absent"),
        ]:
            assert old in original
            path.write_text(original.replace(old, new, 1))
            with pytest.raises(ValueError):
                routing.replay(path, transport=True)
