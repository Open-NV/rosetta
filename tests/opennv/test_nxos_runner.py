"""Exercise the NX-OS serial state machine using a fake QEMU process."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

RUNNER = Path(__file__).parents[2] / "lab/nxos/run-nxos.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

FAKE_QEMU = r"""#!/usr/bin/env python3
import os
import sys

assert "-no-reboot" not in sys.argv
assert any("snapshot=on" in arg for arg in sys.argv)
scenario = os.environ["TEST_CONSOLE"]
if scenario == "interactive_terms":
    print("Do you accept the software license terms? [yes/no]: ", end="", flush=True)
elif scenario == "static_banner":
    print("Use of this software implies acceptance of license terms.", flush=True)
    print("Linux version synthetic-test", flush=True)
elif scenario == "kernel_panic":
    print("Linux version synthetic-test", flush=True)
    print("Kernel panic - not syncing: synthetic test", flush=True)
elif scenario in ("warm_restart", "warm_loop"):
    for _ in range(2 if scenario == "warm_loop" else 1):
        print("Linux version synthetic-test", flush=True)
        print("systemd-shutdown: Rebooting", flush=True)
        print("BdsDxe: boot order", flush=True)
        print("BdsDxe: booting", flush=True)
    print("Linux version synthetic-test", flush=True)
elif scenario == "poweroff":
    print("Linux version synthetic-test", flush=True)
    print("reboot: Power down", flush=True)
elif scenario == "loader":
    print("loader>", end="", flush=True)
elif scenario == "prompt_then_eof":
    print("Linux version synthetic-test", flush=True)
    print("switch#", end="", flush=True)
else:
    print("Linux version synthetic-test", flush=True)
sys.exit(0)
"""


@pytest.mark.parametrize(
    "scenario,expected_failure,expected_stage",
    [
        (
            "static_banner",
            "serial console ended before the NX-OS prompt",
            "Linux startup output detected",
        ),
        (
            "interactive_terms",
            "interactive license or terms prompt detected",
            "QEMU TCG started with OVMF",
        ),
        (
            "kernel_panic",
            "Linux kernel or root filesystem startup failure detected",
            "QEMU TCG started with OVMF",
        ),
        (
            "warm_restart",
            "serial console ended before the NX-OS prompt",
            "first warm restart detected after Linux startup",
        ),
        (
            "warm_loop",
            "guest repeatedly returned to firmware following Linux startup",
            "first warm restart detected after Linux startup",
        ),
        (
            "poweroff",
            "guest powered off before the NX-OS prompt appeared",
            "QEMU TCG started with OVMF",
        ),
        (
            "loader",
            "guest stopped at a boot loader prompt",
            "boot loader prompt detected; no boot command sent",
        ),
        (
            "prompt_then_eof",
            "serial console ended during configuration (QEMU process exited normally)",
            "NX-OS CLI prompt reached",
        ),
    ],
)
def test_startup_failure_is_sanitized(tmp_path, scenario, expected_failure, expected_stage):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(FAKE_QEMU)
    emulator.chmod(0o700)
    vars_source = tmp_path / "OVMF_VARS.fd"
    vars_source.write_bytes(b"synthetic vars")
    status = tmp_path / "status.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(status)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "TEST_CONSOLE": scenario,
            "NXOS_OVMF_VARS_SOURCE": str(vars_source),
            "NXOS_OVMF_VARS_FILE": str(tmp_path / "run/OVMF_VARS.fd"),
            "NXOS_OVMF_CODE": str(vars_source),
        },
        text=True,
        capture_output=True,
        timeout=5,
    )
    evidence = status.read_text()
    assert result.returncode != 0
    assert expected_failure in evidence, result.stderr
    assert expected_stage in evidence
    assert "synthetic-test" not in evidence + result.stdout + result.stderr
    assert "Aa1!" not in evidence + result.stdout + result.stderr


def test_normal_ovmf_and_firmware_menu_text_are_not_terms_or_boot_commands(tmp_path):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(
        FAKE_QEMU.replace(
            'elif scenario == "static_banner":',
            'elif scenario == "firmware_menu":\n'
            '    print("Use of this software implies acceptance of license terms.", flush=True)\n'
            '    print("Press ESC to enter boot manager", flush=True)\n'
            '    print("Linux version synthetic-test", flush=True)\n'
            'elif scenario == "static_banner":',
        )
    )
    emulator.chmod(0o700)
    vars_source = tmp_path / "OVMF_VARS.fd"
    vars_source.write_bytes(b"synthetic vars")
    status = tmp_path / "status.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(status)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "TEST_CONSOLE": "firmware_menu",
            "NXOS_OVMF_VARS_SOURCE": str(vars_source),
            "NXOS_OVMF_VARS_FILE": str(tmp_path / "run/OVMF_VARS.fd"),
            "NXOS_OVMF_CODE": str(vars_source),
        },
        text=True,
        capture_output=True,
        timeout=5,
    )
    evidence = status.read_text()
    assert result.returncode != 0
    assert "firmware boot-menu text observed; no key sent" in evidence
    assert "Linux startup output detected" in evidence
    assert "interactive license or terms prompt detected" not in evidence
    assert "boot loader prompt detected" not in evidence
