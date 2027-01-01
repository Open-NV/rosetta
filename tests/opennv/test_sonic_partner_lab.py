"""Replay the archived direct-FRR observations and exercise the owner/cleanup guards."""

import datetime as dt
import json
import subprocess
from pathlib import Path

import pytest

from lab.sonic import frr_lab
from lab.sonic.rip.partner import guest, peer, run
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/rip/partner"
CID = "a" * 64


def observation(variant):
    record = json.loads((CAPTURES / f"partner-{variant}.json").read_text())
    result = {
        "phase": "complete",
        "scoped_config": (CAPTURES / f"partner-{variant}.cfg").read_bytes().decode("ascii"),
    }
    for field in run.MASKS:
        networks = peer.OUTBOUND if field in ("exported", "during_withdrawal") else peer.INBOUND
        result[field] = sum(1 << networks.index(p) for p in record[field])
    return result, record


@pytest.mark.parametrize("variant", ["a", "b"])
def test_two_way_observations_match_ingress_and_egress_filters(variant):
    observed, record = observation(variant)
    assert guest.NETS == peer.INBOUND and guest.LAN == peer.OUTBOUND
    when = dt.datetime.fromisoformat(record.pop("captured_utc"))
    assert when.tzinfo == dt.timezone.utc
    assert run.check(variant, observed) == record
    native = run.inputs(variant)[3]
    wanted = parse_frr_rip(native)
    assert parse_frr_rip(render_frr_rip(wanted)) == wanted
    assert parse_frr_rip(observed["scoped_config"]) == wanted
    assert record["installed"] == [
        net for net in peer.INBOUND if "PARTNER-IN seq 10 permit " + net + "\n" in native
    ]
    assert record["exported"] == [
        net for net in peer.OUTBOUND if "PARTNER-OUT seq 10 permit " + net + "\n" in native
    ]
    assert record["before"] == record["remaining"] == []
    assert (
        record["normal_startup"]
        is record["config_db_applied"]
        is record["forwarding_tested"]
        is False
    )


def test_reversing_the_policy_reverses_both_route_sets():
    a, b = [observation(v)[1] for v in ("a", "b")]
    assert a["captured_utc"] < b["captured_utc"]
    for field, universe in (("installed", peer.INBOUND), ("exported", peer.OUTBOUND)):
        assert not set(a[field]) & set(b[field])
        assert set(a[field] + b[field]) == set(universe)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("phase", "learned"),
        ("before", 1),
        ("before", False),
        ("installed", 1),
        ("installed", 15),
        ("exported", 4),
        ("exported", 10),
        ("remaining", 4),
        ("during_withdrawal", 2),
        ("during_withdrawal", -1),
        ("during_withdrawal", 16),
        ("exported", 5.0),
        ("other", "unreviewed"),
        ("scoped_config", "router rip\n version 2\n"),
    ],
)
def test_reject_partial_foreign_or_inconsistent_results(key, value):
    result, _ = observation("a")
    result[key] = value
    with pytest.raises(ValueError):
        run.check("a", result)


def test_partial_periodic_update_window_cannot_contain_rejected_exports():
    result, _ = observation("a")
    for mask in (0, 1, 4, 5):
        assert run.check("a", {**result, "during_withdrawal": mask})["matched"]


def test_reject_crossed_revisions_and_arbitrary_command_lines(tmp_path, monkeypatch):
    result, _ = observation("a")
    with pytest.raises(ValueError):
        run.check("b", result)
    with pytest.raises(ValueError):
        run.check(
            "a", {**result, "scoped_config": "hostname unexpected\n" + result["scoped_config"]}
        )
    with pytest.raises(ValueError):
        run.inputs("../partner-b")
    (tmp_path / "guest.py").write_text("unexpected")
    monkeypatch.setattr(run, "BASE", tmp_path)
    with pytest.raises(ValueError):
        run.inputs("a")


def container(args, owner):
    return {
        "Id": CID,
        "Name": "/" + frr_lab.NAME,
        "Image": run.IMAGE,
        "Mounts": [],
        "State": {"Status": "created"},
        "Config": {
            "Labels": {run.OWNER: owner},
            "User": "0:0",
            "Entrypoint": ["/usr/bin/python3"],
            "Cmd": args,
        },
        "HostConfig": {
            "NetworkMode": "none",
            "PidMode": "",
            "IpcMode": "private",
            "Binds": [],
            "Devices": [],
            "PortBindings": {},
            "Privileged": False,
            "ReadonlyRootfs": True,
            "Tmpfs": frr_lab.TMPFS,
            "SecurityOpt": ["no-new-privileges"],
            "CapDrop": ["ALL"],
            "CapAdd": list(frr_lab.CAPS),
            "GroupAdd": ["frrvty", "frr"],
            "PidsLimit": 42,
            "NanoCpus": 500000000,
            "Memory": 512 * 1024**2,
            "MemorySwap": 512 * 1024**2,
        },
    }


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("NetworkMode", "bridge"),
        ("PidMode", "host"),
        ("IpcMode", "host"),
        ("Binds", ["unexpected"]),
        ("PortBindings", {"520/udp": [{}]}),
        ("Devices", [{}]),
        ("Privileged", True),
        ("ReadonlyRootfs", False),
        ("Tmpfs", {}),
        ("SecurityOpt", []),
        ("CapDrop", []),
        ("CapAdd", list(frr_lab.CAPS) + ["SYS_PTRACE"]),
        ("GroupAdd", ["frr"]),
        ("PidsLimit", 100),
        ("NanoCpus", 1000000000),
        ("Memory", 0),
        ("MemorySwap", -1),
    ],
)
def test_boundary_refuses_environment_drift(key, value):
    args = run.inputs("b")
    row = container(args, "test")
    row["HostConfig"][key] = value
    with pytest.raises(ValueError):
        frr_lab.verify(row, args)


@pytest.mark.parametrize(
    "outcome", ["ok", "occupied", "wrong-owner", "wrong-image", "timeout", "bad-json", "oom"]
)
def test_only_claimed_guest_removed_before_next_run(monkeypatch, outcome):
    args = run.inputs("a")
    calls = []
    row = {}

    def docker(*command, timeout=15):
        calls.append(command[0])
        if command[0] == "ps":
            return CID if outcome == "occupied" else ""
        if command[0] == "create":
            assert (
                "--privileged" not in command
                and command[-6] == run.IMAGE
                and list(command[-5:]) == args
            )
            assert command[command.index("--network") + 1] == "none"
            assert command[command.index("--pull") + 1] == "never"
            owner = command[command.index("--label") + 1].split("=")[1]
            row.update(container(args, "other" if outcome == "wrong-owner" else owner))
            if outcome == "wrong-image":
                row["Image"] = "unrecognized"
            return CID
        assert command[-1] == CID
        if command[0] == "inspect":
            return json.dumps([row])
        if command[0] == "start":
            if outcome == "timeout":
                raise subprocess.TimeoutExpired("docker", timeout)
            row["State"] = {"Status": "exited", "ExitCode": 0, "OOMKilled": outcome == "oom"}
            return "!" if outcome == "bad-json" else json.dumps(observation("a")[0])
        assert command == ("rm", "--force", CID)

    monkeypatch.setattr(frr_lab, "docker", docker)
    if outcome == "ok":
        assert run.execute(args) == observation("a")[0]
    else:
        with pytest.raises((ValueError, subprocess.TimeoutExpired)):
            run.execute(args)
    assert calls.count("start") == int(outcome not in ("occupied", "wrong-owner", "wrong-image"))
    assert calls.count("rm") == int(outcome not in ("occupied", "wrong-owner"))
    if "rm" in calls:
        assert calls[-2:] == ["inspect", "rm"]


def test_trial_two_never_starts_after_trial_one_fails(tmp_path, monkeypatch):
    attempts = []

    def fail(args):
        attempts.append(args)
        return {"phase": "announce", "raw": "must not leave the lab"}

    monkeypatch.setattr(run, "execute", fail)
    with pytest.raises(ValueError):
        run.run(tmp_path / "test")
    assert attempts == [run.inputs("a")]
    assert json.loads((tmp_path / "test/partner-a.failed.json").read_text()) == {
        "phase": "announce"
    }


def test_forwarding_sysctls_are_specific_to_the_pbr_trial():
    args = run.inputs("a")
    row = container(args, "worker")
    with pytest.raises(ValueError):
        frr_lab.verify(row, args, pbr=True)
    row["HostConfig"]["Sysctls"] = {
        "net.ipv4.ip_forward": "1",
        "net.ipv4.conf.default.rp_filter": "0",
        "net.ipv4.conf.all.rp_filter": "0",
    }
    frr_lab.verify(row, args, pbr=True)
    with pytest.raises(ValueError):
        frr_lab.verify(row, args)
    row["HostConfig"]["Sysctls"]["net.ipv4.ip_forward"] = "0"
    with pytest.raises(ValueError):
        frr_lab.verify(row, args, pbr=True)


def test_bgp_replay_scopes_forwarding_and_proxy_socket_to_the_guest():
    args = run.inputs("b")
    row = container(args, "test")
    host = row["HostConfig"]
    host["Sysctls"] = {"net.ipv4.ip_forward": "1", "net.ipv6.conf.all.forwarding": "1"}
    host["Tmpfs"] = {**frr_lab.TMPFS, "/etc/frr": "rw,nosuid,nodev,noexec,size=2m"}
    frr_lab.verify(row, args, bgp_replay=True)
    with pytest.raises(ValueError):
        frr_lab.verify(row, args)
    with pytest.raises(ValueError):
        frr_lab.verify(row, args, pbr=True, bgp_replay=True)
    for key, value in (
        ("Sysctls", {}),
        ("Tmpfs", frr_lab.TMPFS),
        ("Privileged", True),
        ("NetworkMode", "host"),
        ("ReadonlyRootfs", False),
    ):
        with pytest.raises(ValueError):
            frr_lab.verify({**row, "HostConfig": {**host, key: value}}, args, bgp_replay=True)
