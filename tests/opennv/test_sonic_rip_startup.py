"""Replay only the selected observations saved by the isolated SONiC VS startup tests."""

import json
from datetime import datetime

import pytest

from lab.sonic.rip.startup import guest, run
from opennv_rosetta.sonic_rip_check import check_sonic_frr_rip

CAPTURES = run.ROOT / "fixtures/captures/sonic/rip/startup"
BOOT = {
    "supervisord.conf": "d48759e265334e8808fbaa29c4a77e376d7a5a70348cfc9ca50abefa5c69ff59",
    "daemons": "96e2dea85b7979a1f95632296ee0e87592a646bdf858690d2cb6857a2c8bd8bd",
    "start.sh": "25adaa97b9f66486b8b8c5d7b94e24b140bde2fce28d267a969580c582c055b9",
    "configdb-load.sh": "6fc6e2a9c930302fb798f7f356db63a4a48dcba9adcd8c80a32efd22eb594bed",
}
ADDRESSES = {
    "baseline": [],
    "plain": ["Ethernet0", "Ethernet4"],
    "tagged": ["Ethernet4", "Ethernet0.217"],
}


@pytest.mark.parametrize("split", [False, True])
def test_restart_evidence_and_inputs(split):
    folder = CAPTURES / "split-unified" if split else CAPTURES
    meta = json.loads((folder / "provenance.json").read_bytes())
    path = folder / "observations.json"
    report = json.loads(path.read_bytes())
    assert run.digest(path) == meta["observations_sha256"]
    assert report["complete"] and report["removed"] and report["network"] == "none"
    assert report["image_config_id"] == run.IMAGE
    assert report["archive_sha256"] == run.PIN["artifact_sha256"]
    assert datetime.fromisoformat(report["started"]) < datetime.fromisoformat(report["finished"])
    assert all(meta[key] == report[key] for key in report.keys() - {"phases", "complete"})
    assert meta["runner_revision"] == (
        "ff8bedef648e1f47624eeb0dee9263a9beaab87d"
        if split
        else "37e6e24e356cc10723d8b495d5cb6d0f194b59c7"
    )
    inputs = run.inputs(split)
    hashes = {**run.HASHES, **({run.METADATA: run.METADATA_SHA} if split else {})}
    assert report["input_sha256"] == hashes
    assert list(report["phases"]) == list(ADDRESSES)
    for label, phase in report["phases"].items():
        assert phase["boot_files"] == BOOT
        assert phase["registered"] == ["mgmtd", "zebra", "staticd", "bgpd"]
        assert phase["rip_disabled"] == ["ripd", "ripngd"]
        assert phase.get("staged") == {"baseline": "plain", "plain": "tagged"}.get(label)
        first, sample = phase["first"], phase["repeat"]
        # The management process was absent from two repeat scans even though
        # supervisor reported it running. Keep both readings in the record.
        assert first["processes"] == ["mgmtd"]
        repeat_processes = [] if split and label != "baseline" else ["mgmtd"]
        assert sample == {**first, "processes": repeat_processes}
        assert sample["initialized"] and sample["mapped_ports"] == 32
        assert sample["linux_ipv4"] == ADDRESSES[label]
        assert sample["oper_up"] == ([] if label == "baseline" else ["Ethernet0", "Ethernet4"])
        for port in guest.PORTS:
            addressed = port in ADDRESSES[label]
            assert sample["config"][port] == {
                "admin": "up"
                if addressed or (port == "Ethernet0" and label == "tagged")
                else "unobserved",
                "interface": addressed,
                "prefix": addressed,
            }
            if addressed:
                key = "VLAN_SUB_INTERFACE" if "." in port else "INTERFACE"
                assert port + "|" + guest.LINKS[port] in inputs[label]["db"][key]
        assert sample["services"]["zebra"] == "EXITED"
        assert sample["services"]["mgmtd"] == "RUNNING"
        assert not sample["daemon_query_ok"] and not sample["running_query_ok"]
        assert sample["frr_file"] == ("absent" if label == "baseline" else label)
        if split:
            assert phase["routing_managers"] == ["bgpcfgd"]
            for flag in ("seen", "privs_init", "operation_not_permitted", "cap_sys_admin"):
                assert sample["zebra_log"][flag]
            if label == "baseline":
                assert set(sample["metadata"].values()) == {"absent"}
            else:
                assert sample["metadata"] == inputs[label]["db"]["DEVICE_METADATA"]["localhost"]


@pytest.mark.parametrize("label", ["plain", "tagged"])
def test_matching_startup_alone_cannot_pass(label):
    # Failed vtysh commands supply no evidence. Never substitute the saved file.
    expected = run.inputs()[label]["frr"]
    report = check_sonic_frr_rip(expected, startup=expected, running="", daemons="")
    assert report["startup"] == "matched"
    assert report["responding_daemons"] is None
    assert report["issues"] == ["daemon-list-unavailable", "running-empty"]
    assert not report["passed_observation_checks"]
