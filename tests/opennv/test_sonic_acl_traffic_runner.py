"""Mock Docker boundaries for the private SONiC ACL traffic runner."""

import json
from types import SimpleNamespace

import pytest

from lab.sonic.acl_portable import traffic


def container_row(status="created"):
    boot = traffic.BOOT.read_text()
    return {
        "Image": traffic.IMAGE,
        "State": {"Status": status},
        "Config": {"Entrypoint": ["/bin/bash"], "Cmd": ["-ec", boot]},
        "HostConfig": {
            "NetworkMode": "none",
            "Privileged": False,
            "Binds": [],
            "PortBindings": {},
            "Devices": [
                {
                    "PathOnHost": "/dev/net/tun",
                    "PathInContainer": "/dev/net/tun",
                    "CgroupPermissions": "rw",
                }
            ],
            "SecurityOpt": ["no-new-privileges"],
            "CapAdd": ["NET_ADMIN"],
            "NanoCpus": 1_000_000_000,
            "PidsLimit": 400,
            "Memory": 3 * 1024**3,
            "MemorySwap": 3 * 1024**3,
            "Sysctls": traffic.SYSCTLS.copy(),
        },
        "Mounts": [],
    }


def test_verify_requires_the_exact_linked_container_and_both_forwarding_sysctls():
    row = container_row()
    traffic.verify(row, traffic.BOOT.read_text())
    for sysctls in (
        {},
        {"net.ipv4.ip_forward": "1"},
        traffic.SYSCTLS | {"net.ipv4.conf.all.rp_filter": "0"},
    ):
        row["HostConfig"]["Sysctls"] = sysctls
        with pytest.raises(ValueError):
            traffic.verify(row, traffic.BOOT.read_text())


@pytest.mark.parametrize(
    "worker_result",
    [
        (0, '{"forwarding_tested":true}', "private debug\n"),
        (1, "private output", "private debug\n"),
    ],
)
def test_trial_uses_owned_isolated_guest_and_transfers_only_fixed_files(
    tmp_path, monkeypatch, worker_result
):
    cid = "a" * 64
    state = {"running": False, "removed": False}
    docker_calls = []
    subprocess_calls = []

    def docker(*args, timeout=15):
        docker_calls.append((args, timeout))
        if args[0] == "create":
            return cid
        if args[0] == "start":
            state["running"] = True
        if args[0] == "rm":
            state["removed"] = True
        if args[0] == "ps":
            return ""
        return ""

    def owned(got_cid, token, label):
        assert got_cid == cid and label == traffic.LABEL and len(token) == 32
        assert not state["removed"]
        return container_row("running" if state["running"] else "created")

    def process(args, **kwargs):
        subprocess_calls.append((args, kwargs))
        if args[:3] == ["docker", "exec", "-i"]:
            assert kwargs["input"] is not None
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        code, out, err = worker_result
        return SimpleNamespace(returncode=code, stdout=out, stderr=err)

    monkeypatch.setattr(traffic, "docker", docker)
    monkeypatch.setattr(traffic, "owned", owned)
    monkeypatch.setattr(traffic.subprocess, "run", process)
    output = tmp_path / "private"
    output.mkdir(mode=0o700)
    if worker_result[0]:
        with pytest.raises(ValueError):
            traffic.trial({"fixed": True}, output)
        assert not (output / "trial.json").exists()
    else:
        observation = traffic.trial({"fixed": True}, output)
        assert observation == {"forwarding_tested": True}

    create_args = next(args for args, _ in docker_calls if args[0] == "create")
    assert create_args[create_args.index("--name") + 1] == traffic.NAME
    assert create_args[create_args.index("--label") + 1].startswith(traffic.LABEL + "=")
    assert create_args[create_args.index("--network") + 1] == "none"
    assert create_args.count("--sysctl") == 2
    sysctl_values = [create_args[i + 1] for i, arg in enumerate(create_args) if arg == "--sysctl"]
    assert sysctl_values == ["net.ipv4.ip_forward=1", "net.ipv6.conf.all.forwarding=1"]
    assert create_args[create_args.index("--device") + 1] == "/dev/net/tun:/dev/net/tun:rw"
    assert create_args[create_args.index("--cpus") + 1] == "1"
    assert create_args[create_args.index("--memory") + 1] == "3g"

    copies = [
        (args, kwargs["input"])
        for args, kwargs in subprocess_calls
        if args[:3] == ["docker", "exec", "-i"]
    ]
    assert len(copies) == len(traffic.GUEST_FILES) + 1
    copied_paths = [args[-1].split("cat > ", 1)[-1] for args, _ in copies[1:]]
    assert copied_paths == [f"{traffic.GUEST_DIR}/{name}" for name, _ in traffic.GUEST_FILES]
    assert [payload for _, payload in copies[1:]] == [
        path.read_bytes() for _, path in traffic.GUEST_FILES
    ]
    worker_args = next(
        args
        for args, _ in subprocess_calls
        if args[:3] == ["docker", "exec", cid] and "python3" in args
    )
    assert worker_args[worker_args.index("python3") + 1 : worker_args.index("python3") + 3] == [
        "-I",
        f"{traffic.GUEST_DIR}/forward.py",
    ]
    assert json.loads(worker_args[-1]) == {"fixed": True}
    assert (output / "guest.stderr.log").read_text() == worker_result[2]
    assert (output / "guest.stderr.log").stat().st_mode & 0o777 == 0o600
    assert state["removed"]
    assert any(args[:2] == ("rm", "--force") for args, _ in docker_calls)


def test_run_writes_only_private_json_record(tmp_path, monkeypatch):
    monkeypatch.setattr(traffic.acl_run, "inputs", lambda: {"fixed": True})
    monkeypatch.setattr(traffic, "trial", lambda plan, directory: {"forwarding_tested": True})
    monkeypatch.setattr(traffic, "digests", lambda: {"fixed": "digest"})
    target = tmp_path / "trial"
    path = traffic.run(target)
    record = json.loads(path.read_text())
    assert path.name == "trial.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert record["network"] == "none" and record["removed"] is True
    assert record["forwarding_tested"] is True
    assert record["observation"] == {"forwarding_tested": True}
    assert record["image_config_id"] == traffic.IMAGE
    assert record["archive_sha256"] == traffic.PIN["artifact_sha256"]
    assert record["inputs_sha256"] == {"fixed": "digest"}
