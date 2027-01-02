"""Check the public quick start and keep unsupported items out of the OS tables."""

import csv
import json
import re
import sys
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS
from opennv_rosetta.cli import main
from tools.readme_features import END, LAB_END, LAB_START, NAMES, START, readme_tables

ROOT = Path(__file__).resolve().parents[2]


def test_readme_examples_match_output(tmp_path, monkeypatch, capsys):
    text = (ROOT / "README.md").read_text()
    monkeypatch.chdir(tmp_path)

    def run(*args):
        assert ".venv/bin/rosetta " + " ".join(args) in text
        paths = [str(ROOT / a) if a.startswith("examples/") else a for a in args]
        monkeypatch.setattr(sys, "argv", ["rosetta", *paths])
        main()
        return capsys.readouterr().out

    eos_before, eos_after, xe, xr = re.findall(r"```text\n(.*?)```", text, re.S)
    system, loopback, xr_loopback = [
        json.loads(s) for s in re.findall(r"```json\n(.*?)```", text, re.S)
    ]
    assert eos_before == (ROOT / "examples/eos-system.cfg").read_text()
    assert xe == (ROOT / "examples/iosxe-loopback.cfg").read_text()
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (tmp_path / "leaf.cfg").write_text(eos_before)
    monkeypatch.chdir(checkout)
    audit = json.loads(run("audit", "eos", "../leaf.cfg"))
    assert audit["input_round_tripped"] and audit["unsupported_stanzas"] == 0
    assert "leaf-01" not in json.dumps(audit)
    monkeypatch.chdir(tmp_path)
    for source, path, name, expected in [
        ("eos", "examples/eos-system.cfg", "system.json", system),
        ("iosxe", "examples/iosxe-loopback.cfg", "loopback.json", loopback),
    ]:
        assert f"parse {source} {path} --openconfig > {name}" in text
        actual = run("parse", source, path, "--openconfig")
        assert json.loads(actual) == expected
        (tmp_path / name).write_text(actual)

    assert run("translate", "eos", "system.json", "--openconfig") == eos_before == eos_after
    translated = run("translate", "iosxr", "loopback.json", "--openconfig")
    assert translated == xr
    (tmp_path / "iosxr.cfg").write_text(translated)
    observed = run("parse", "iosxr", "iosxr.cfg", "--openconfig")
    assert json.loads(observed) == xr_loopback == loopback
    assert observed == (tmp_path / "loopback.json").read_text()
    assert "diff -u loopback.json iosxr.json" in text


def test_openconfig_flag_validates_without_changing_default_model(tmp_path, monkeypatch, capsys):
    from opennv_rosetta import ROOT as DEVICE

    source = str(ROOT / "examples/eos-system.cfg")

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *args])
        main()
        return json.loads(capsys.readouterr().out)

    assert DEVICE in run("parse", "eos", source)
    raw = run("parse", "eos", source, "--openconfig")
    path = tmp_path / "system.json"
    path.write_text(json.dumps(raw))
    assert run("validate", str(path), "--openconfig") == raw
    for args in [
        ("validate", str(path)),
        ("translate", "eos", str(path)),
        ("parse", "eos", str(ROOT / "examples/leaf.cfg"), "--openconfig"),
    ]:
        with pytest.raises(SystemExit) as exit_status:
            run(*args)
        assert exit_status.value.code == 2 and capsys.readouterr().out == ""


def test_virtual_lab_statement_counts_each_feature_once():
    # A readback on one OS supports the feature-level claim, not every OS or variant.
    with (ROOT / "inventory/gaps.csv").open(encoding="utf-8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["lab_plan"] not in {"-", "N"}]
    observed = {
        row["feature"] for row in rows if "local-readback" in row["local_observations"].split()
    }
    families = {row["feature"] for row in rows}
    traffic = {
        row["feature"]
        for row in rows
        if "local-software-forwarding" in row["local_observations"].split()
    }
    assert len(observed) * 2 > len(families)
    readme = (ROOT / "README.md").read_text()
    assert (
        f"[{len(observed)} of {len(families)} feature families](inventory/qualification.md)"
        in readme
    )
    assert f"We checked traffic forwarding for {len(traffic)}." in readme
    summary = (ROOT / "inventory/qualification.md").read_text()
    assert f"Across {len(families)} feature families" in summary
    assert f"at least one setting on a virtual device for {len(observed)}." in summary
    assert f"packet forwarding in software for {len(traffic)} families." in summary


def test_os_tables_keep_only_supported_examples_and_preserve_prose():
    inventory = """platform,domain,feature,primary_case,lab_plan
iosxe,Routing,RIP and RIPng,typed fragment,V
iosxe,Security,MACsec,typed fragment,H
iosxe,Services,Unverified,missing,?
iosxe,Routing,Text only,native example,P
iosxe,Services,Limited,typed fragment,N
iosxe,Services,Excluded,typed fragment,-
"""
    template = f"Introduction\n{START}\nOld tables\n{END}\nMore information"
    page = readme_tables(template, inventory)
    assert set(NAMES) == set(PLATFORMS)
    assert page.count("<details>") == page.count("</details>") == len(PLATFORMS)
    assert page.startswith("Introduction\n") and page.endswith("\nMore information")
    assert "RIP and RIPng" in page and "MACsec" in page
    assert all(
        v not in page for v in ("Old tables", "Unverified", "Text only", "Limited", "Excluded")
    )
    assert readme_tables(page, inventory) == page
    with pytest.raises(ValueError):
        readme_tables(template.replace(END, ""), inventory)


def test_nxos_geneve_label_only_describes_the_hardware_control():
    inventory = """platform,domain,feature,primary_case,lab_plan
nxos,Overlay,GENEVE and GRETAP,typed fragment,H
vyos,Overlay,GENEVE and GRETAP,typed fragment,V
"""
    page = readme_tables(START + END, inventory)
    assert "| Cisco NX-OS | `nxos` | 1 |" in page
    nexus = page.split("<strong>Cisco NX-OS</strong>")[1].split("</details>")[0]
    assert "GENEVE hardware setting" in nexus and "GRETAP" not in nexus
    assert "GENEVE and GRETAP" in page.split("<strong>VyOS</strong>")[1]


def test_lab_counts_refresh_without_double_counting_shared_features():
    text = f"For {LAB_START}old{LAB_END} Keep this.\n{START}tables{END}"
    inventory = """platform,domain,feature,lab_plan,primary_case,local_observations
ios,IP,NAT44,V,typed fragment,local-readback local-software-forwarding
iosxe,IP,NAT44,V,typed fragment,local-readback local-software-forwarding
eos,IP,IPv4 addressing,V,,local-readback
sonic,IP,Other,N,,local-software-forwarding
"""
    page = readme_tables(text, inventory)
    assert "[2 of 2 feature families]" in page
    assert f"We checked traffic forwarding for 1.{LAB_END} Keep this." in page
    assert readme_tables(page, inventory) == page
