"""Synthetic guards for SONiC startup control and static route inputs."""

import json

import pytest

from lab.sonic.rip.startup import run


def control_row(boot):
    tun = {
        "PathOnHost": "/dev/net/tun",
        "PathInContainer": "/dev/net/tun",
        "CgroupPermissions": "rw",
    }
    return {
        "Image": run.IMAGE,
        "State": {"Status": "created"},
        "HostConfig": {
            "NetworkMode": "none",
            "PidMode": "",
            "Privileged": False,
            "IpcMode": "private",
            "Binds": [],
            "PortBindings": {},
            "Devices": [tun],
            "SecurityOpt": ["no-new-privileges"],
            "CapAdd": ["NET_ADMIN", "SYS_ADMIN"],
            "NanoCpus": 1_000_000_000,
            "PidsLimit": 400,
            "Memory": 3 * 1024**3,
            "MemorySwap": 3 * 1024**3,
        },
        "Mounts": [],
        "Config": {"Entrypoint": ["/bin/bash"], "Cmd": ["-ec", boot]},
    }


def test_runner_verifies_isolation_and_exact_control_device_before_start():
    boot = (run.BOOT).read_text()
    row = control_row(boot)
    run.verify_control(row, boot)
    host = row["HostConfig"]
    tun = host["Devices"][0]
    for change in (
        {"NetworkMode": "host"},
        {"PidMode": "host"},
        {"Privileged": True},
        {"IpcMode": "container:other"},
        {"Binds": ["private"]},
        {"PortBindings": {"179/tcp": []}},
        {"Devices": []},
        {"Devices": [tun, tun]},
        {"Devices": [tun | {"PathOnHost": "/dev/other"}]},
        {"SecurityOpt": []},
        {"CapAdd": ["NET_ADMIN"]},
        {"CapAdd": ["SYS_ADMIN", "NET_ADMIN", "NET_RAW"]},
        {"NanoCpus": 2_000_000_000},
        {"Memory": 2 * 1024**3},
        {"MemorySwap": 4 * 1024**3},
        {"PidsLimit": 401},
    ):
        with pytest.raises(ValueError):
            run.verify_control(row | {"HostConfig": host | change}, boot)
    for changed in (
        row | {"Mounts": [{"Type": "bind"}]},
        row | {"Image": "sha256:" + "0" * 64},
        row | {"State": {"Status": "running"}},
        row | {"Config": {"Entrypoint": ["/bin/bash"], "Cmd": ["-ec", boot + "\n"]}},
    ):
        with pytest.raises(ValueError):
            run.verify_control(changed, boot)


def test_routing_control_inputs_and_existing_input_modes():
    ordinary = run.inputs()
    split = run.inputs(split_unified=True)
    controlled = run.inputs(split_unified=True, routing_control=True)
    assert set(ordinary) == set(split) == {"plain", "tagged"}
    assert all(set(item) == {"db", "frr"} for item in ordinary.values())
    assert all(set(item) == {"db", "frr"} for item in split.values())
    assert "DEVICE_METADATA" not in ordinary["plain"]["db"]
    assert (
        split["plain"]["db"]["DEVICE_METADATA"]["localhost"]["docker_routing_config_mode"]
        == "split-unified"
    )
    assert set(controlled) == {"plain", "tagged", "withdrawn"}
    assert all(
        isinstance(item["db"], dict) and isinstance(item["frr"], str)
        for item in controlled.values()
    )

    static = json.loads((run.BASE / "static-control.json").read_text())
    assert static == {
        "plain": {
            "STATIC_ROUTE": {"198.51.100.128/25": {"nexthop": "203.0.113.2", "ifname": "Ethernet4"}}
        },
        "tagged": {
            "STATIC_ROUTE": {"198.51.100.128/25": {"nexthop": "203.0.113.3", "ifname": "Ethernet4"}}
        },
        "withdrawn": {},
    }
    assert controlled["plain"]["db"]["STATIC_ROUTE"] == static["plain"]["STATIC_ROUTE"]
    assert controlled["tagged"]["db"]["STATIC_ROUTE"] == static["tagged"]["STATIC_ROUTE"]
    assert "STATIC_ROUTE" not in controlled["withdrawn"]["db"]
    assert "STATIC_ROUTE" not in ordinary["plain"]["db"]
    assert "STATIC_ROUTE" not in split["plain"]["db"]


@pytest.mark.parametrize("source,empty", [("zebra", "{}"), ("linux", "[]")])
def test_table_query_failures_cannot_count_as_withdrawals(source, empty):
    from lab.sonic.rip.startup import guest

    assert guest.read_routes(0, empty, source) == []
    for rc, response in ((1, empty), (0, "unknown command"), (0, "null"), (0, "")):
        assert guest.read_routes(rc, response, source) is None


def test_route_evidence_distinguishes_unselected_or_unrelated_paths():
    from lab.sonic.rip.startup import guest

    prefix = guest.CONTROL_PREFIX
    row = {
        "protocol": "static",
        "selected": False,
        "nexthops": [
            {"ip": "203.0.113.2", "interfaceName": "Ethernet4", "active": True},
            {"ip": "203.0.113.2", "interfaceName": "Ethernet0", "active": True},
            {"ip": "203.0.113.3", "interfaceName": "Ethernet4", "active": False},
        ],
    }
    assert guest.read_routes(0, json.dumps({"198.51.100.0/24": [row]}), "zebra") == []
    assert guest.read_routes(0, json.dumps({prefix: [row]}), "zebra") == [
        {
            "static": True,
            "selected": False,
            "installed": False,
            "paths": [
                {"hop": "first", "active": True, "fib": False},
                {"hop": "other", "active": True, "fib": False},
                {"hop": "second", "active": False, "fib": False},
            ],
        }
    ]
    assert guest.read_routes(0, json.dumps({prefix: None}), "zebra") is None
    assert guest.read_routes(0, json.dumps({"error": "query failed"}), "zebra") is None
    assert guest.read_routes(0, json.dumps({prefix: [{"nexthops": ["invalid"]}]}), "zebra") is None
    unrelated = "SENTINEL_PRIVATE"
    paths = [{"dst": prefix, "gateway": unrelated, "dev": "Ethernet4"}]
    assert guest.read_routes(0, json.dumps(paths), "linux") == ["other"]


def test_staging_withdrawal_retains_the_same_routing_file(tmp_path, monkeypatch):
    from lab.sonic.rip.startup import guest

    plans = run.inputs(split_unified=True, routing_control=True)
    config, routing = tmp_path / "config_db.json", tmp_path / "frr.conf"
    monkeypatch.setattr(guest, "CONFIG", config)
    monkeypatch.setattr(guest, "PERSISTENT_CONFIG", tmp_path / "private-copy.json")
    monkeypatch.setattr(guest, "ROUTING", routing)
    config.write_text(
        json.dumps(
            {"DEVICE_METADATA": {"localhost": {}}, "PORT": {"Ethernet0": {}, "Ethernet4": {}}}
        )
    )
    guest.stage(plans, "plain", "")
    guest.stage(plans, "tagged", "plain")
    assert json.loads(config.read_text()) == plans["tagged"]["db"]
    before = routing.read_bytes()
    guest.stage(plans, "withdrawn", "tagged")
    assert json.loads(config.read_text()) == plans["withdrawn"]["db"]
    assert routing.read_bytes() == before
    assert guest.read_file(plans) == "tagged"


def test_traffic_only_control_requires_exact_forwarding_sysctl():
    boot = run.BOOT.read_text()
    row = control_row(boot)
    row["HostConfig"]["Sysctls"] = {"net.ipv4.ip_forward": "1"}
    run.verify_control(row, boot, traffic=True)
    with pytest.raises(ValueError):
        run.verify_control(row, boot)

    for sysctls in (
        {},
        {"net.ipv4.ip_forward": "0"},
        {
            "net.ipv4.ip_forward": "1",
            "net.ipv4.conf.all.forwarding": "1",
        },
    ):
        changed = row | {"HostConfig": row["HostConfig"] | {"Sysctls": sysctls}}
        with pytest.raises(ValueError):
            run.verify_control(changed, boot, traffic=True)


def test_comparison_leaves_integrated_file_absent_and_cannot_delete_one(tmp_path, monkeypatch):
    from lab.sonic.rip.startup import guest

    plans = run.inputs(split_unified=True, routing_control=True)
    config, routing = tmp_path / "config_db.json", tmp_path / "frr.conf"
    monkeypatch.setattr(guest, "CONFIG", config)
    monkeypatch.setattr(guest, "PERSISTENT_CONFIG", tmp_path / "private-copy.json")
    monkeypatch.setattr(guest, "ROUTING", routing)
    config.write_text(
        json.dumps(
            {"DEVICE_METADATA": {"localhost": {}}, "PORT": {"Ethernet0": {}, "Ethernet4": {}}}
        )
    )
    previous = ""
    for stage in plans:
        guest.stage(plans, stage, previous, omit_integrated=True)
        assert json.loads(config.read_text()) == plans[stage]["db"]
        assert not routing.exists()
        previous = stage

    saved = config.read_bytes()
    routing.write_text("keep this content")
    with pytest.raises(ValueError):
        guest.stage(plans, "plain", previous, omit_integrated=True)
    assert routing.read_text() == "keep this content" and config.read_bytes() == saved
