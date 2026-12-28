"""Exercise the entire sealed NAT64 console path without booting a guest."""

import os
import shutil
import subprocess

import pytest

from lab.c8000v.replay_nat64 import LAB, PLANS, verify

FAKE = r"""#!/usr/bin/env python3
import os
import time
import termios
case=os.environ["CASE"]
def ask(msg):
    print(msg,end="",flush=True)
    return input()
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ")=="no"
assert ask("Would you like to terminate autoinstall? [yes]: ")=="yes"
assert ask("Press RETURN to get started!")==""
assert ask("Router>")=="enable"
prompt="Router#"
applied=[]
shows=0
while True:
    cmd=ask(prompt)
    if case in ("no-echo","stale","post-echo","false-prompt") and not termios.tcgetattr(0)[3] & termios.ECHO:
        if cmd=="exit" and prompt.endswith("-ipv6-acl)#"):
            if case in ("no-echo","stale","false-prompt"):
                print(prompt if case!="false-prompt" else "ROSETTA-C8000V(config-if)#",end="",flush=True)
                time.sleep(0.12)
            if case!="no-echo": print(cmd,flush=True)
            if case=="post-echo":
                print(prompt,end="",flush=True)
                time.sleep(0.12)
        else:
            print(cmd,flush=True)
    if cmd=="configure terminal": prompt=prompt.removesuffix("#")+"(config)#"
    elif cmd=="hostname ROSETTA-C8000V": prompt="ROSETTA-C8000V(config)#"
    elif cmd=="end": prompt="ROSETTA-C8000V#"
    elif cmd=="terminal width 160":
        assert prompt=="ROSETTA-C8000V#"
        if case in ("no-echo","stale","post-echo","false-prompt"):
            opts=termios.tcgetattr(0)
            opts[3] &= ~termios.ECHO
            termios.tcsetattr(0,termios.TCSANOW,opts)
    elif cmd=="terminal length 0": pass
    elif cmd=="show running-config":
        shows+=1
        print("Building configuration...")
        print("Current configuration : 12345 bytes")
        print("hostname ROSETTA-C8000V")
        print("banner login ^C")
        print("nat64 prefix stateful NEVER-EXPORT")
        if case!="banner": print("^C")
        if shows==1:
            print("interface GigabitEthernet1\n shutdown\n!\ninterface GigabitEthernet2\n shutdown\n!")
            if case=="preexisting":print("nat64 prefix stateful 2001:db8:64::/96")
        else:
            for text in applied:
                if case=="omit" and "v6v4 static" in text: continue
                if case=="wrong-interface" and "GigabitEthernet1" in text:
                    text="interface GigabitEthernet3"
                if case.startswith("form-") and text.strip().startswith("permit ipv6 "):
                    assert text.endswith(" sequence 10")
                    text=text.removesuffix(" sequence 10")
                    form=case.removeprefix("form-")
                    prefix={"unnumbered":"","prefix":"sequence 10 ","bare":"10 ","other":"11 "}[form]
                    text=" "+prefix+text.strip()
                print(text.replace("DB8","db8"))
            if case=="extra":print("nat64 unknown NEVER-EXPORT")
            if case=="duplicate":print("nat64 prefix stateful 2001:db8:64::/96")
        if not (case=="incomplete" and shows>1):print("end")
    elif cmd=="exit":
        assert prompt.endswith(("-if)#","-ipv6-acl)#"))
        applied.append("!")
        prompt="ROSETTA-C8000V(config)#"
    elif cmd.startswith("interface "):
        if case=="reject-interface" and cmd.endswith("2"):
            print("% Invalid input detected at '^' marker.")
        else:
            applied.append(cmd)
            prompt="ROSETTA-C8000V(config-if)#"
    elif cmd.startswith("ipv6 access-list "):
        applied.append(cmd)
        prompt="ROSETTA-C8000V(config-ipv6-acl)#"
    elif cmd.endswith("prefix-length 24") and case!="allowed":
        print("% Invalid input detected at '^' marker.")
    elif cmd=="nat64 enable" and case=="diagnostic":
        print("% NAT64 unsupported NEVER-EXPORT")
    else:
        applied.append(("" if prompt.endswith("(config)#") else " ")+cmd)
"""


@pytest.mark.parametrize(
    "case",
    [
        "allowed",
        "invalid",
        "diagnostic",
        "reject-interface",
        "extra",
        "omit",
        "banner",
        "duplicate",
        "preexisting",
        "incomplete",
        "wrong-interface",
        "stale",
        "no-echo",
        "post-echo",
        "false-prompt",
    ],
)
@pytest.mark.parametrize("numbered", [False, True])
def test_scoped_probe(tmp_path, case, numbered):
    _run_probe(tmp_path, case, numbered)


@pytest.mark.parametrize("form", ["unnumbered", "prefix", "bare", "other"])
def test_alternative_spellings_never_earn_exact_match(tmp_path, form):
    _run_probe(tmp_path, "form-" + form, True)


def _run_probe(tmp_path, case, numbered):
    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    mock = tmp_path / "qemu-system-x86_64"
    mock.write_text(FAKE)
    mock.chmod(0o700)
    path = tmp_path / "projection.txt"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "dummy.qcow2", str(path)],
        capture_output=True,
        text=True,
        timeout=12,
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "CASE": case,
            "ROSETTA_C8000V_SETTLE": "0",
            "ROSETTA_C8000V_READBACK": "nat64",
            "ROSETTA_C8000V_NAT64_NUMBERED": "1" if numbered else "0",
        },
    )
    assert "NEVER-EXPORT" not in result.stdout + result.stderr
    if case in {
        "banner",
        "duplicate",
        "preexisting",
        "incomplete",
        "no-echo",
        "post-echo",
        "false-prompt",
    }:
        assert result.returncode and not path.exists()
        return
    assert result.returncode == 0, result.stderr
    assert "NEVER-EXPORT" not in path.read_text()
    with pytest.raises(ValueError):
        verify(path.read_bytes(), numbered=not numbered)
    record = verify(path.read_bytes(), numbered=numbered)
    if case.startswith("form-"):
        form = case.removeprefix("form-")
        assert record["alternate_ace"] == ("none" if form == "other" else form)
        assert record["unmodeled"] == 1 and record["after"] == "11111111011110"
        for bad in ("unknown", "prefix 10", "", "none\nsecret"):
            with pytest.raises(ValueError):
                verify(
                    path.read_bytes().rsplit(b" ", 1)[0] + b" " + bad.encode() + b"\n",
                    numbered=True,
                )
    elif numbered:
        assert record["alternate_ace"] == "none"
    assert record["before"] == "01001000000000"
    assert record["outcomes"][-1] == ("accepted" if case == "allowed" else "invalid")
    if case == "reject-interface":
        assert record["outcomes"][5:9] == ["invalid", "skipped", "skipped", "skipped"]
    if case == "diagnostic":
        assert record["outcomes"][3] == record["outcomes"][7] == "diagnostic"
    if case == "wrong-interface":
        assert record["after"][1:4] == "000"
    if case == "omit":
        assert record["after"][-2:] == "00"
    if case in {"invalid", "extra", "stale"}:
        assert record["after"] == "1" * 13 + "0"
    if case == "allowed":
        assert record["after"] == "1" * 14
    if case == "extra":
        assert record["unmodeled"] == 1


def clean():
    headers = [f"{file} {digest}" for file, digest in PLANS.items()]
    return "\n".join(
        [
            "C8000V NAT64 projection v1",
            *headers,
            "before " + "0" * 14,
            "outcomes" + " accepted" * 17,
            "after " + "1" * 14,
            "unmodeled 0",
            "",
        ]
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("before 0", "before 1"),
        ("unmodeled 0", "unmodeled 1000"),
        ("outcomes accepted", "outcomes skipped"),
        ("after 1", "after 2"),
        ("after 11", "after 10"),
        ("outcomes accepted", "outcomes invalid"),
        (" accepted accepted", " accepted invalid"),
        ("accepted", "raw"),
        ("cfg ", "cfg: "),
        ("unmodeled 0", "unmodeled 0\nNEVER-EXPORT"),
    ],
)
def test_malformed_evidence_rejected(before, after):
    valid = clean()
    assert verify(valid.encode())["after"] == "1" * 14
    bad = valid.replace(before, after, 1)
    if before == "before 0":
        bad = bad.replace("before 1000", "before 0010")
    with pytest.raises(ValueError):
        verify(bad.encode())


def test_numbered_plan_changes_only_the_permit_sequence():
    from opennv_rosetta import parse, translate

    c = (LAB / "nat64-numbered.cfg").read_text()
    assert c == (LAB / "nat64.cfg").read_text().replace("::/64 any\n", "::/64 any sequence 10\n")
    model = parse("iosxe", c)
    assert parse("iosxe", translate("iosxe", model)) == model
