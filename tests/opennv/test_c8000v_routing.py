"""Exercise the complete Expect session with a disposable serial stand-in."""

import os
import subprocess

import pytest

from lab.c8000v import replay_routing as routing
from lab.c8000v import security_report

STUB = r"""#!/usr/bin/env python3
import os

scenario = os.environ["SCENARIO"]
rows = [line.rstrip("\n").split("|") for line in open(os.environ["PLAN"])]
base = ["hostname ROSETTA-C8000V", "interface GigabitEthernet1", "interface GigabitEthernet2"]
names = {"policy":"route-map","session":"router-stmp","peer-policy":"router-ptmp",
         "ipv4":"router-af","ipv6":"router-af"}
if os.environ["ROSETTA_C8000V_READBACK"] == "links":
    names = {row[0]: ("if" if row[0] in {"wan", "lan"} else "track") for row in rows}
transport = os.environ["ROSETTA_C8000V_READBACK"] == "transport"
if transport:
    names = {"wan":"if", "loop":"if", "vrf":"vrf-def", "vrf-v4":"vrf-def-af",
             "vrf-v6":"vrf-def-af", "bmp":"router-bmpsrvr", "vpn4":"router-af",
             "vpn6":"router-af", "ls":"router-af"}
    base.append("ip cef")
security = os.environ["ROSETTA_C8000V_READBACK"] == "security"
if security:
    names = {"lan":"if","wan":"if","policy":"pmap","web-rule":"pmap-c",
             "dns-rule":"pmap-c","streams-rule":"pmap-c","default-rule":"pmap-c"}
management = os.environ["ROSETTA_C8000V_READBACK"] == "management"
params=[]
packages = 0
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
    elif cmd == "show version | include Smart License":
        assert security and state == "ROSETTA-C8000V#"
        packages += 1
        print("SERIAL-DO-NOT-EXPORT")
        print("Smart License  Perpetual   network-advantage   network-essentials")
        if scenario == "unknown":
            print("Smart License  Subscription private-account token")
        elif scenario == "unstable" and packages == 2:
            print("Smart License  Subscription none none")
        else:
            print("Smart License  Subscription dna-advantage dna-essentials")
    elif management and cmd.startswith("monitor capture LAB-CAP "):
        assert state == "ROSETTA-C8000V#" and cmd.split()[3] in {"interface","match","buffer"}
        params.append(cmd)
    elif management and cmd == "show monitor capture LAB-CAP parameter":
        for line in params:
            print(line)
    elif management and cmd == "no monitor capture LAB-CAP":
        assert len(params)==3
        params.clear()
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
        if management and cmd.startswith("username LAB-OP privilege 5"):
            cmd, delimiter, token = cmd.partition(" secret 0 ")
            assert delimiter and len(token)==44
        key, ctx, kind, _, alias, *dependencies = next(r for r in rows if (parent, cmd) == (r[1],r[3]))
        if management and scenario == "blocked" and key=="sub":
            print("% Invalid input detected")
            continue
        if security and scenario == "blocked":
            if key in {"inside","web","proposal","transform","ike-profile"}:
                print("% Invalid input detected")
                continue
            assert key not in {"web-rule","pair","lan-zone","wan-zone","bind","ike-select","profile-transform"}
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
        if management and key=="notice":
            shown[key]=shown[key].replace("^C","\x03")
        if management and key=="operator" and scenario!="unprotected":
            shown[key]+=" secret 9 NEVER-EXPORT"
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


@pytest.mark.parametrize("scenario", ["ok", "blocked", "unknown", "unstable", "baseline"])
def test_security_console(tmp_path, scenario):
    result, path = run_console(tmp_path, scenario, routing.PLAN.with_name("security.psv"))
    if scenario == "baseline":
        assert result.returncode and not path.exists()
        return
    assert result.returncode == 0, result.stderr
    text = path.read_text()
    packages, observed = security_report.replay(path)
    assert len(packages) == 4
    assert observed["wan"]["grade"] == observed["lan"]["grade"] == "preexisting"
    summary = security_report.summary(path)
    assert summary["confirmed"] == sum(bool(row["observed"]) for row in observed.values())
    if scenario == "ok":
        assert summary["confirmed"] == 40
        assert "  drop log" in security_report.selected(path)
    for private in ("SERIAL-DO-NOT-EXPORT", "private-account", "token", "NEVER-EXPORT"):
        assert private not in text + result.stdout + result.stderr
    header, *rows = text.splitlines()
    assert len(rows) == 42
    if scenario == "unstable":
        assert header == "packages|unstable|unstable|unstable|unstable"
    elif scenario == "unknown":
        assert header.endswith("|unknown|unknown")
    else:
        assert (
            header == "packages|network-advantage|network-essentials|dna-advantage|dna-essentials"
        )
    assert "lan|accepted|input|input|input|none" in rows
    if scenario == "blocked":
        assert "proposal|rejected|absent|absent|absent|invalid" in rows
        assert "cipher|skipped|absent|absent|absent|parent" in rows
        for key in ("web-rule", "lan-zone", "wan-zone", "bind", "ike-select", "profile-transform"):
            assert key + "|skipped|absent|absent|absent|dependency" in rows
    else:
        assert "default-rule|accepted|absent|alias|alias|none" in rows
        assert "default-action|accepted|absent|input|input|none" in rows
        assert "streams-action|accepted|absent|input|input|none" in rows
        assert "lan-zone|accepted|absent|input|input|none" in rows
    for old, new in [
        ("packages|", "account|"),
        ("packages|" + packages[0], "packages|private-id"),
        ("lan|accepted|input", "lan|accepted|absent"),
        ("wan|accepted|input", "wan|skipped|input"),
        ("|none", "|invalid"),
        ("|accepted", "|bogus"),
    ]:
        assert old in text
        path.write_text(text.replace(old, new, 1))
        with pytest.raises(ValueError):
            security_report.replay(path)
    if scenario == "blocked":
        path.write_text(text.replace("|dependency", "|parent", 1))
        with pytest.raises(ValueError):
            security_report.replay(path)


@pytest.mark.parametrize("scenario", ["ok", "blocked", "unprotected"])
def test_management_console(tmp_path, scenario):
    result, path = run_console(tmp_path, scenario, routing.PLAN.with_name("management.psv"))
    assert result.returncode == 0, result.stderr
    text = path.read_text()
    assert "NEVER-EXPORT" not in text and "secret" not in text
    assert "notice|accepted|absent|alias|alias|none" in text
    if scenario == "unprotected":
        assert "operator|accepted|absent|absent|absent|none" in text
    else:
        assert "operator|accepted|absent|input|input|none" in text
    if scenario == "blocked":
        assert "receiver|skipped|absent|absent|absent|parent" in text
    else:
        assert "receiver|accepted|absent|input|input|none" in text
    assert "second|input|input|input|0|0" in text
    assert text.endswith("cleanup|accepted\n")


@pytest.mark.parametrize("scenario", ["accepted", "no-transition"])
def test_ethernet_track_lists_use_their_own_parents(tmp_path, scenario):
    from lab.c8000v import routing_report as report

    result, path = run_console(tmp_path, scenario, routing.LINKS)
    assert result.returncode == 0
    observations = routing.replay(path, links=True)
    assert len(observations) == 44
    for port in ("lan", "wan"):
        assert observations[port]["grade"] == "preexisting"
    selected = report.selected(path, links=True)
    assert "interface GigabitEthernet2\n ip address 198.51.100.1" in selected
    assert (
        "track 111 interface GigabitEthernet 1 line-protocol\n carrier-delay\n delay up 15 down 5\n"
        in selected
    )
    assert "track 123 list boolean and\n object 111\n object 112 not\n" in selected
    assert (
        "track 125 list threshold percentage\n object 111\n object 112\n threshold percentage up 75 down 25"
        in selected
    )
    if scenario == "accepted":
        assert report.summary(path, links=True)["confirmed"] == 42
        assert "track 114 interface GigabitEthernet 2 ipv6 routing\n delay down 6" in selected
    else:
        assert observations["ipv6"]["grade"] == "error"
        assert observations["ipv6-delay"]["grade"] == "skipped"
        assert " delay down 6" not in selected
    data = path.read_bytes()
    for damaged in (data[:-1], data + data, data.replace(b"all-primary|", b"wrong-parent|")):
        path.write_bytes(damaged)
        with pytest.raises(ValueError):
            routing.replay(path, links=True)
