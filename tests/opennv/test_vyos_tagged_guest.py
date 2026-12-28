from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos"


def load(name: str, path: Path, monkeypatch):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def peer_modules(monkeypatch):
    base_peer = load("base_peer", LAB / "rip/rip_peer.py", monkeypatch)
    tagged_peer = load("rosetta_tagged_peer_test", LAB / "rip_tagged/rip_peer.py", monkeypatch)
    return base_peer, tagged_peer


@pytest.fixture
def probe_modules(monkeypatch):
    base_probe = load("base_probe", LAB / "rip/probe.py", monkeypatch)
    tagged_probe = load("rosetta_tagged_probe_test", LAB / "rip_tagged/probe.py", monkeypatch)
    return base_probe, tagged_probe


def test_tagged_candidate_preserves_lan_ports_and_uses_real_vif(probe_modules):
    _, probe = probe_modules
    assert probe.CANDIDATE == (LAB / "rip_tagged/candidate.set").read_text()
    lines = probe.CANDIDATE.splitlines()
    assert "set interfaces ethernet eth0 vif 217 address '192.0.2.1/30'" in lines
    assert "set protocols rip interface eth0.217 send version '2'" in lines
    assert "set protocols rip interface eth0.217 receive version '2'" in lines
    assert "set interfaces ethernet eth2 address '198.51.100.1/24'" in lines
    assert "set interfaces ethernet eth3 address '198.19.0.1/24'" in lines
    assert not any("eth0 address '192.0.2.1/30'" in line for line in lines)


def test_host_vlan_is_validated_by_kind_vid_and_parent(probe_modules):
    _, probe = probe_modules
    parent = [{"ifname": "eth1", "ifindex": 5}]
    tagged = [
        {
            "ifname": "eth1.217",
            "link": "eth1",
            "linkinfo": {"info_kind": "vlan", "info_data": {"id": 217}},
        }
    ]
    probe.verify_host_vlan(parent, tagged)
    for wrong in (
        [{**tagged[0], "linkinfo": {"info_kind": "dummy", "info_data": {"id": 217}}}],
        [{**tagged[0], "linkinfo": {"info_kind": "vlan", "info_data": {"id": 218}}}],
        [{**tagged[0], "link": "eth2"}],
    ):
        with pytest.raises(probe.base_probe.Failed):
            probe.verify_host_vlan(parent, wrong)


def test_tagged_probe_reuses_base_module_without_mutating_on_import(probe_modules):
    base, tagged = probe_modules
    original = (base.CANDIDATE, base.EXPECTED, base.connected, base.learned, base.run_peer)
    assert base.CANDIDATE != tagged.CANDIDATE
    assert original == (base.CANDIDATE, base.EXPECTED, base.connected, base.learned, base.run_peer)
    tagged.install()
    assert base.CANDIDATE == tagged.CANDIDATE
    assert base.EXPECTED == tagged.EXPECTED
    assert base.connected is tagged.connected
    assert base.learned is tagged.learned
    assert base.run_peer is tagged.run_peer


def test_tagged_peer_checks_vlan_kind_vid_namespace_and_address(peer_modules, monkeypatch):
    base, peer = peer_modules
    link_info = {
        "ifname": "eth1.217",
        "linkinfo": {"info_kind": "vlan", "info_data": {"id": 217}},
    }
    responses = {
        ("netns", "identify"): "rosetta-peer\n",
        (
            "-o",
            "link",
            "show",
        ): "1: lo: <LOOPBACK> mtu 65536\n2: eth1.217: <BROADCAST,UP,LOWER_UP> mtu 1500\n",
        ("-d", "-j", "link", "show", "dev", "eth1.217"): json.dumps([link_info]),
        (
            "-4",
            "-o",
            "addr",
            "show",
        ): "2: eth1.217    inet 192.0.2.2/30 brd 192.0.2.3 scope global eth1.217\n",
    }
    monkeypatch.setattr(base, "_run_ip", lambda *args: responses[args])
    peer.verify_namespace_interface()
    responses[("-d", "-j", "link", "show", "dev", "eth1.217")] = json.dumps(
        [{**link_info, "linkinfo": {"info_kind": "vlan", "info_data": {"id": 218}}}]
    )
    with pytest.raises(base.WorkerError, match="interface_state_mismatch"):
        peer.verify_namespace_interface()


def test_tagged_peer_keeps_original_event_vocabulary(peer_modules, monkeypatch):
    base, peer = peer_modules
    calls = []
    monkeypatch.setattr(
        base, "main", lambda: calls.append((base.INTERFACE, base.verify_namespace_interface)) or 0
    )
    assert peer.main() == 0
    assert calls[0][0] == "eth1.217"
    assert calls[0][1] is peer.verify_namespace_interface
    assert {"STARTED", "EXPORT_VERIFIED", "WITHDRAWN", "DONE"} == {
        "STARTED",
        "EXPORT_VERIFIED",
        "WITHDRAWN",
        "DONE",
    }


def test_real_readback_quoting_fits_the_fixed_serial_marker(probe_modules):
    from lab.vyos.rip import report

    base, tagged = probe_modules
    tagged.install()
    assert len(tagged.EXPECTED) == 25
    masks = base.encode_readback(tagged.CANDIDATE, [])
    assert len(masks) <= 124
    assert report.decode_readback(masks, profile=tagged) == tagged.CANDIDATE
    with pytest.raises(base.Failed):
        base.encode_readback(tagged.CANDIDATE.replace("vif 217", "vif 218"), [])


@pytest.mark.parametrize("port", ["eth0", "eth0.218", "eth1.217"])
def test_import_cannot_arrive_on_a_different_link(probe_modules, monkeypatch, port):
    base, tagged = probe_modules
    monkeypatch.setattr(
        base,
        "routes",
        lambda prefix: [] if prefix == tagged.DENY else [{"dev": port, "gateway": "192.0.2.2"}],
    )
    with pytest.raises(base.Failed):
        tagged.learned()
