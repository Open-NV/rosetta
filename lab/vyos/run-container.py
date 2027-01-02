#!/usr/bin/env python3
"""Run one isolated, time-bounded VyOS live ISO guest via QEMU TCG."""

from __future__ import annotations

import getpass
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path


def bridge_launch_options():
    """Use this checkout's fixed launcher even with a cached pre-isolation runner."""
    base = Path(__file__).resolve().parent
    options = ["--entrypoint", "/bin/sh"]
    for relative in ("run-container.sh", "macsec/run.exp"):
        source = base / relative
        if not source.is_file() or source.is_symlink() or "," in str(source):
            raise ValueError("Invalid local bridge launcher path")
        options.extend(["--mount", f"type=bind,src={source},dst=/lab/{relative},readonly"])
    return options


def main() -> int:
    cache_dir = Path(sys.argv[1]).resolve()
    capture_dir = Path(sys.argv[2]).resolve()
    image_name, container_name = sys.argv[3:5]
    phase = sys.argv[5] if len(sys.argv) == 6 else "basic"
    if phase not in {
        "basic",
        "extra",
        "policy",
        "ospfv3",
        "bgpcontrols",
        "aflimits",
        "largecomm",
        "staticpaths",
        "updates",
        "reststrict",
        "restauth",
        "containerlog",
        "containerbridge",
        "containeridle",
        "ntpptp",
        "offload",
        "rings",
        "segment",
        "igp",
        "multicast",
        "discovery",
        "wan",
        "links",
        "bond",
        "evpnbond",
        "bridgevlans",
        "relayedge",
        "relaydual",
        "bgpedge",
        "macsec",
        "packet-monitor",
        "packet-directions",
        "vpn-policy",
        "vpn-role",
        "macsec-policy",
        "macsec-recovery",
        "qos",
        "ethernet-tunnels",
        "vrrp",
        "qinq",
        "forwarding",
        "nat44",
        "nat44-exempt",
        "nat44-ports",
        "gre",
        "vxlan",
        "failover",
        "lacp",
        "access",
        "pbr",
        "metric",
        "fabric",
        "edge-services",
        "webproxy",
        "ipoe",
        "mgmt",
        "nat64",
        "cgnat",
        "filter",
        "ipsec",
        "bgppolicy",
        "transit",
        "v3links",
        "aaa",
        "aaa-radius",
        "monitoring",
        "conntrack",
        "dhcp-rpki",
        "relayguard",
        "relayprobe",
        "dhcp-lease",
        "dns-probe",
        "pref64",
        "pref64-wire",
        "cdp-wire",
        "ospfpaths",
        "bridgeaging",
        "bridgepolicy",
        "bridgeisolation",
        "bridgeproxy",
        "observability",
        "ipfix",
        "qos-ethernet",
        "rpfpolicy",
        "urpf",
        "rip",
        "rip-horizon",
        "rip-tagged",
        "rip-guard",
        "rip-static",
        "rip-export",
        "bfd-static",
    } or len(sys.argv) not in {5, 6}:
        raise SystemExit("Unsupported VyOS lab phase")
    guest_probe = (
        "dns_probe"
        if phase == "dns-probe"
        else phase.replace("-", "_")
        if phase in {"nat44-exempt", "nat44-ports"}
        else phase
        if phase
        in {
            "macsec",
            "qos",
            "vrrp",
            "qinq",
            "forwarding",
            "nat44",
            "gre",
            "vxlan",
            "failover",
            "lacp",
            "relayguard",
            "relayprobe",
            "dhcp-lease",
            "pref64",
            "bridgeaging",
            "bridgepolicy",
            "bridgeisolation",
            "bridgeproxy",
            "observability",
            "rpfpolicy",
            "urpf",
            "rip",
            "rip-horizon",
            "rip-tagged",
            "rip-static",
        }
        else None
    )
    if phase == "ipfix":
        guest_probe = "observability"
    if phase == "ospfpaths":
        guest_probe = "ospfpaths"
    if phase == "cdp-wire":
        guest_probe = "cdp_wire"
    if phase == "pref64-wire":
        guest_probe = "pref64_wire"
    extra = phase == "extra"
    config_phase = (
        phase
        if phase
        in {
            "policy",
            "ospfv3",
            "bgpcontrols",
            "aflimits",
            "largecomm",
            "staticpaths",
            "updates",
            "reststrict",
            "restauth",
            "containerlog",
            "containerbridge",
            "containeridle",
            "ntpptp",
            "offload",
            "rings",
            "segment",
            "igp",
            "multicast",
            "discovery",
            "wan",
            "links",
            "bond",
            "evpnbond",
            "bridgevlans",
            "relayedge",
            "relaydual",
            "bgpedge",
            "access",
            "pbr",
            "metric",
            "fabric",
            "edge-services",
            "webproxy",
            "ipoe",
            "mgmt",
            "nat64",
            "cgnat",
            "filter",
            "ipsec",
            "bgppolicy",
            "transit",
            "v3links",
            "aaa",
            "aaa-radius",
            "monitoring",
            "conntrack",
        }
        else None
    )
    if phase == "dhcp-rpki":
        config_phase = phase
    phases = ("routing", "services") if extra else ()
    phase_args = [] if phase == "basic" else [phase]
    if phase == "ethernet-tunnels":
        guest_probe = "ethernet_tunnels"
    if phase == "packet-directions":
        guest_probe = "packet_directions"
        phase_args = ["packet-monitor"]
    if phase == "packet-monitor":
        guest_probe = "packet_monitor"
    if phase in {"vpn-policy", "vpn-role"}:
        guest_probe = "vpn_policy"
    if phase == "macsec-policy":
        guest_probe = "macsec_policy"
    if phase == "macsec-recovery":
        guest_probe = "macsec_recovery"
    if phase == "rip-guard":
        guest_probe = "rip_guard"
    if phase == "bfd-static":
        guest_probe = "bfd_static"
    if phase == "rip-export":
        guest_probe = "rip_export"
    if phase == "rip-static":
        guest_probe = "rip_static"
        phase_args = ["rip-static"]
    if phase == "qos-ethernet":
        guest_probe = "qos"
        phase_args = ["qos"]
    if phase == "rip-tagged":
        # Both trials use the same QEMU hubs and serial event protocol.
        # Only the digest-bound guest code and candidate differ.
        guest_probe = "rip_tagged"
        phase_args = ["rip"]
    if phase == "rip-horizon":
        guest_probe = "rip_horizon"
    iso_name = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
    iso_path = cache_dir / iso_name
    sig_path = cache_dir / f"{iso_name}.minisig"
    capture_dir.mkdir(parents=True, exist_ok=True)

    existing = subprocess.run(
        ["docker", "ps", "-a", "--filter", f"name=^{container_name}$", "--format", "{{.Names}}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    if container_name in existing:
        raise SystemExit(f"Refusing to replace existing container {container_name}")

    def interrupt(signum, frame):
        raise SystemExit(128 + signum)

    for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupt)
    scratch_dir = Path(tempfile.mkdtemp(prefix="vyos-lab-", dir=cache_dir))
    scratch_dir.chmod(0o700)
    raw_path = scratch_dir / "vyos-live-session.raw.txt"
    password_path = scratch_dir / "vyos-password"
    container_id: str | None = None
    start: subprocess.Popen[bytes] | None = None
    try:
        for phase in phases:
            candidate = (
                Path(__file__).resolve().parents[2]
                / "fixtures/captures/vyos"
                / phase
                / "candidate.set"
            )
            scratch_file = scratch_dir / f"{phase}.set"
            shutil.copyfile(candidate, scratch_file)
            scratch_file.chmod(0o600)
        if guest_probe in {"pref64", "pref64_wire"}:
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).parent / "pref64/validate.py"),
                    str(Path(__file__).parent / "pref64/candidate.set"),
                ],
                check=True,
            )
        if guest_probe in {
            "nat44_ports",
            "packet_directions",
            "ethernet_tunnels",
            "lacp",
            "pref64_wire",
            "cdp_wire",
            "ospfpaths",
            "bridgeaging",
            "bridgepolicy",
            "bridgeisolation",
            "bridgeproxy",
            "observability",
            "rpfpolicy",
            "urpf",
            "vrrp",
            "qos",
            "qinq",
            "rip",
            "rip_horizon",
            "rip_tagged",
            "relayguard",
            "rip_guard",
            "rip_static",
            "rip_export",
            "bfd_static",
            "macsec_policy",
            "macsec_recovery",
        }:
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).parent / guest_probe / "bundle.py"),
                    str(scratch_dir / "probe.py"),
                    *([phase] if phase in {"ipfix", "qos-ethernet"} else []),
                ],
                check=True,
            )
        elif guest_probe:
            probe = Path(__file__).parent / guest_probe / "probe.py"
            shutil.copyfile(probe, scratch_dir / "probe.py")
        if config_phase:
            if config_phase in {"aaa", "aaa-radius"}:
                plan = "candidate.set" if config_phase == "aaa" else "radius.set"
                candidate = Path(__file__).parent / "aaa" / plan
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "aaa/validate.py"),
                        str(candidate),
                        config_phase,
                    ],
                    check=True,
                )
            elif config_phase == "bond":
                candidate = Path(__file__).parent / "bond/candidate.set"
            elif config_phase == "evpnbond":
                candidate = Path(__file__).parent / "evpnbond/candidate.set"
            elif config_phase == "bridgevlans":
                candidate = Path(__file__).parent / "bridgevlans/candidate.set"
            elif config_phase == "relayedge":
                candidate = Path(__file__).parent / "relayedge/candidate.set"
            elif config_phase == "relaydual":
                candidate = Path(__file__).parent / "relaydual/candidate.set"
            elif config_phase == "bgpedge":
                candidate = Path(__file__).parent / "bgpedge/candidate.set"
            elif config_phase == "aflimits":
                candidate = Path(__file__).parent / "aflimits/candidate.set"
            elif config_phase == "staticpaths":
                candidate = Path(__file__).parent / "staticpaths/candidate.set"
            elif config_phase == "largecomm":
                candidate = Path(__file__).parent / "largecomm/candidate.set"
            elif config_phase == "access":
                candidate = Path(__file__).parent / "access/candidate.set"
            elif config_phase == "pbr":
                candidate = Path(__file__).parent / "pbr/candidate.set"
            elif config_phase == "metric":
                candidate = Path(__file__).parent / "metric/candidate.set"
            elif config_phase == "edge-services":
                candidate = Path(__file__).parent / "edge-services/candidate.set"
            elif config_phase == "webproxy":
                candidate = Path(__file__).parent / "webproxy/candidate.set"
            elif config_phase == "ipoe":
                candidate = Path(__file__).parent / "ipoe/candidate.set"
            elif config_phase in {
                "updates",
                "reststrict",
                "restauth",
                "containerlog",
                "containerbridge",
                "containeridle",
                "ntpptp",
                "offload",
                "rings",
                "mgmt",
                "nat64",
                "cgnat",
                "filter",
                "ipsec",
                "bgppolicy",
                "transit",
                "v3links",
            }:
                candidate = Path(__file__).parent / config_phase / "candidate.set"
            elif config_phase == "fabric":
                candidate = (
                    Path(__file__).resolve().parents[2]
                    / "fixtures/captures/vyos/fabric/candidate.set"
                )
            elif config_phase == "dhcp-rpki":
                candidate = Path(__file__).parent / "dhcp-rpki/candidate.set"
            elif config_phase == "segment":
                candidate = Path(__file__).parent / "segment/candidate.set"
            else:
                candidate = (
                    Path(__file__).resolve().parents[2]
                    / "fixtures/captures/vyos"
                    / config_phase
                    / "candidate.set"
                )
            if (
                config_phase == "rings"
                and hashlib.sha256(candidate.read_bytes()).hexdigest()
                != "b7fc0fd5a8d23a12a95f1991a8100594c07da284d2686b0c8a6848242489b6fa"
            ):
                raise ValueError("Unexpected ring buffer input")
            if config_phase == "segment":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "segment/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            elif config_phase == "evpnbond":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "evpnbond/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            elif config_phase == "bridgevlans":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "bridgevlans/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            elif config_phase == "relayedge":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "relayedge/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            elif config_phase == "relaydual":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "relaydual/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            elif config_phase == "bgpedge":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "bgpedge/preflight.py"),
                        str(candidate),
                    ],
                    check=True,
                )
            scratch_file = scratch_dir / f"{config_phase}.set"
            shutil.copyfile(candidate, scratch_file)
            scratch_file.chmod(0o600)
            if config_phase in {
                "updates",
                "reststrict",
                "restauth",
                "containerlog",
                "containerbridge",
                "containeridle",
            }:
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "validate-platform.py"),
                        config_phase,
                        str(scratch_file),
                    ],
                    check=True,
                )
            elif config_phase in {"ntpptp", "offload"}:
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / config_phase / "validate.py"),
                        str(scratch_file),
                    ],
                    check=True,
                )
            elif config_phase == "metric":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "metric/validate.py"),
                        str(scratch_file),
                    ],
                    check=True,
                )
            elif config_phase == "monitoring":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "monitoring/validate.py"),
                        str(scratch_file),
                    ],
                    check=True,
                )
            elif config_phase == "conntrack":
                subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).parent / "conntrack/validate.py"),
                        str(scratch_file),
                    ],
                    check=True,
                )
        if os.environ.get("ROSETTA_BATCH_PROFILE") == "vyos":
            password = sys.stdin.buffer.readline(514)
            if not password.endswith(b"\n") or len(password) < 2 or len(password) > 513:
                raise ValueError("Missing or invalid batch console input")
            password = password[:-1].decode("utf-8")
        else:
            password = getpass.getpass("VyOS live ISO console password (hidden input): ")
        fd = os.open(password_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as secret_file:
            secret_file.write(password)
            secret_file.write("\n")
        del password

        create = [
            "docker",
            "create",
            "--interactive",
            "--name",
            container_name,
            "--network",
            "none",
            "--cpus",
            "1",
            "--memory",
            "3g",
            "--memory-swap",
            "3g",
            "--pids-limit",
            "512",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=128m",
            "--mount",
            f"type=bind,src={iso_path},dst=/inputs/{iso_name},readonly",
            "--mount",
            f"type=bind,src={sig_path},dst=/inputs/{iso_name}.minisig,readonly",
            "--volume",
            f"{scratch_dir}:/scratch:rw",
            *(
                bridge_launch_options()
                if phase
                in {"bridgeisolation", "bridgeproxy", "cdp-wire", "ospfpaths", "packet-directions"}
                else []
            ),
            image_name,
            *(
                ["/lab/run-container.sh"]
                if phase
                in {"bridgeisolation", "bridgeproxy", "cdp-wire", "ospfpaths", "packet-directions"}
                else []
            ),
            *phase_args,
        ]
        container_id = subprocess.run(
            create, check=True, capture_output=True, text=True
        ).stdout.strip()

        start = subprocess.Popen(
            ["docker", "start", "--attach", container_id],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            return_code = start.wait(timeout=24 * 60)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "stop", "--time", "20", container_id], check=False)
            start.wait(timeout=30)
            return_code = 124
        if extra:
            # A later failed commit must not discard an earlier, complete readback.
            for phase in phases:
                result = subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).with_name("sanitize-extra-capture.py")),
                        str(scratch_dir),
                        str(capture_dir / phase),
                        phase,
                    ],
                    check=False,
                )
                if result.returncode:
                    return return_code or result.returncode
            print(f"Verified captures under {capture_dir.name}.")
        elif guest_probe:
            if not (scratch_dir / "progress").is_file():
                print("Guest stopped before the guest probe started.", file=sys.stderr)
                return return_code or 2
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).parent / guest_probe / "report.py"),
                    str(scratch_dir),
                    str(capture_dir),
                    str(return_code),
                    *([phase] if phase in {"ipfix", "qos-ethernet", "vpn-role"} else []),
                ],
                check=False,
            )
            if result.returncode:
                return result.returncode
            (scratch_dir / "progress").unlink()
        elif config_phase and return_code == 0:
            phase_raw = scratch_dir / f"{config_phase}.raw.txt"
            if not phase_raw.is_file():
                print("Guest finished without a fresh configuration transcript.", file=sys.stderr)
                return 2
            if config_phase == "dhcp-rpki":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "dhcp-rpki/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "bond":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "bond/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "evpnbond":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "evpnbond/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "bridgevlans":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "bridgevlans/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "relayedge":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "relayedge/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "relaydual":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "relaydual/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "bgpedge":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "bgpedge/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase == "metric":
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "metric/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                ]
            elif config_phase in {"aaa", "aaa-radius"}:
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).parent / "aaa/sanitize.py"),
                    str(scratch_dir),
                    str(capture_dir),
                    config_phase,
                ]
            else:
                sanitize_command = [
                    sys.executable,
                    str(Path(__file__).with_name("sanitize-config-capture.py")),
                    str(scratch_dir),
                    str(capture_dir),
                    config_phase,
                ]
            result = subprocess.run(sanitize_command, check=False)
            if result.returncode:
                return result.returncode
            print(f"Verified {config_phase} capture under {capture_dir.name}.")
        elif return_code == 0 and raw_path.is_file():
            sanitize = Path(__file__).with_name("sanitize-capture.py")
            result = subprocess.run(
                [sys.executable, str(sanitize), str(scratch_dir), str(capture_dir)], check=False
            )
            if result.returncode:
                return result.returncode
        elif return_code == 0:
            print("Guest finished without a fresh console transcript.", file=sys.stderr)
            return 2
        return return_code
    finally:
        for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
            signal.signal(signum, signal.SIG_IGN)
        # All cleanup steps must run even if the Docker daemon goes away.
        # The launcher propagates removal failures to keep the lab slot closed.
        with ExitStack() as cleanup:
            cleanup.callback(_finish_scratch, scratch_dir, raw_path, config_phase, phases)
            cleanup.callback(_finish_attachment, start)
            if container_id:
                cleanup.callback(
                    subprocess.run,
                    ["docker", "rm", "--force", container_id],
                    check=True,
                    capture_output=True,
                    timeout=40,
                )
            if guest_probe:
                cleanup.callback((scratch_dir / "probe.py").unlink, missing_ok=True)
            cleanup.callback(password_path.unlink, missing_ok=True)


def _finish_attachment(start):
    if start is not None and start.poll() is None:
        start.terminate()
        try:
            start.wait(timeout=30)
        except subprocess.TimeoutExpired:
            start.kill()
            start.wait()


def _finish_scratch(scratch_dir, raw_path, config_phase, phases):
    if raw_path.is_file():
        raw_path.chmod(0o600)
    else:
        if config_phase and not (scratch_dir / f"{config_phase}.raw.txt").is_file():
            (scratch_dir / f"{config_phase}.set").unlink(missing_ok=True)
        for phase in phases:
            (scratch_dir / f"{phase}.set").unlink(missing_ok=True)
        if not any(scratch_dir.iterdir()):
            scratch_dir.rmdir()


if __name__ == "__main__":
    raise SystemExit(main())
