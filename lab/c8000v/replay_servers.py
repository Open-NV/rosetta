"""Strict replay verifier for sanitized IOS XE DHCP and RPKI captures."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from opennv_rosetta import ROOT, ConfigError, parse, translate

INPUT = "Synthetic CLI input confirmed by IOS XE prompts:"
BASE = "Allowlisted DHCP baseline lines matched:"
FINAL = "Allowlisted DHCP and RPKI lines matched:"
RPKI_CHECKPOINT = "Allowlisted RPKI checkpoint lines matched:"
DHCP_LINES = [
    "interface GigabitEthernet2",
    " description LAB-DHCP-SERVER-LAN",
    " ip address 198.51.100.1 255.255.255.0",
    "ip dhcp excluded-address 198.51.100.1 198.51.100.20",
    "ip dhcp pool LAB-CLIENTS",
    " network 198.51.100.0 255.255.255.0",
    " default-router 198.51.100.1",
    " dns-server 192.0.2.53 192.0.2.54",
    " option 150 ip 192.0.2.60",
    " lease 0 8",
]
RPKI_LINES = [
    "router bgp 64512",
    " bgp rpki server tcp 192.0.2.200 port 3323 refresh 600",
]
DHCP_MODEL = {
    "profile": "iosxe",
    "excluded-address": [{"start": "198.51.100.1", "end": "198.51.100.20"}],
    "pool": [
        {
            "name": "LAB-CLIENTS",
            "network": "198.51.100.0/24",
            "default-router": ["198.51.100.1"],
            "dns-server": ["192.0.2.53", "192.0.2.54"],
            "option-150": ["192.0.2.60"],
            "lease": "0 8",
        }
    ],
}
LAN_INTERFACE_MODEL = {
    "interface": [
        {
            "name": "GigabitEthernet2",
            "config": {
                "name": "GigabitEthernet2",
                "description": "LAB-DHCP-SERVER-LAN",
                "address": ["198.51.100.1/24"],
            },
        }
    ]
}
RPKI_MODEL = {
    "profile": "iosxe",
    "cache": [
        {
            "id": "192.0.2.200",
            "address": "192.0.2.200",
            "port": 3323,
            "refresh": 600,
        }
    ],
}
BASE_COMMANDS = [
    "configure terminal",
    "hostname ROSETTA-C8000V",
    "interface GigabitEthernet2",
    "description LAB-DHCP-SERVER-LAN",
    "ip address 198.51.100.1 255.255.255.0",
    "no shutdown",
    "exit",
    "ip dhcp excluded-address 198.51.100.1 198.51.100.20",
    "ip dhcp pool LAB-CLIENTS",
    "network 198.51.100.0 255.255.255.0",
    "default-router 198.51.100.1",
    "dns-server 192.0.2.53 192.0.2.54",
    "option 150 ip 192.0.2.60",
    "lease 0 8",
    "exit",
    "end",
    "terminal length 0",
]
FINAL_COMMANDS = BASE_COMMANDS + [
    "configure terminal",
    "router bgp 64512",
    "bgp rpki server tcp 192.0.2.200 port 3323 refresh 600",
    "end",
    "terminal length 0",
]
RPKI_CHECKPOINT_COMMANDS = BASE_COMMANDS + [
    "configure terminal",
    "router bgp 64512",
    "bgp rpki server tcp 192.0.2.200 port 3323 refresh 600",
    "end",
]
STATUSES = {
    "runner-qemu-exit",
    "runner-overall-timeout",
    "runner-terms-prompt",
    "runner-interactive-credential-prompt",
    "boot-timeout",
    "command-rejected",
    "command-error",
    "command-timeout",
    "base-control-sequence",
    "base-cli-error-or-pagination",
    "base-data-after-end-marker",
    "base-incomplete-target-pool",
    "base-incomplete-ethernet-lan",
    "base-unexpected-bgp-in-dhcp-checkpoint",
    "base-missing-dhcp-target",
    "base-rpki-present-before-probe",
    "base-unterminated-banner",
    "base-duplicate-dhcp-exclusion",
    "base-unexpected-dhcp-scope",
    "base-unexpected-or-duplicate-dhcp-pool-line",
    "base-unexpected-or-duplicate-ethernet-lan-line",
    "base-duplicate-ethernet-lan",
    "base-incomplete-running-config-response",
    "base-readback-timeout",
    "base-duplicate-bgp-process",
    "base-missing-bgp-process",
    "base-missing-rpki-cache",
    "base-unexpected-bgp-process",
    "base-unexpected-or-duplicate-bgp-line",
    "final-control-sequence",
    "final-cli-error-or-pagination",
    "final-data-after-end-marker",
    "final-incomplete-target-pool",
    "final-incomplete-ethernet-lan",
    "final-unexpected-bgp-in-dhcp-checkpoint",
    "final-missing-dhcp-target",
    "final-missing-rpki-cache",
    "final-unexpected-or-duplicate-bgp-line",
    "final-unexpected-or-duplicate-dhcp-pool-line",
    "final-unexpected-or-duplicate-ethernet-lan-line",
    "final-duplicate-ethernet-lan",
    "final-duplicate-bgp-process",
    "final-unexpected-bgp-process",
    "final-duplicate-dhcp-exclusion",
    "final-unexpected-dhcp-scope",
    "final-incomplete-running-config-response",
    "final-readback-timeout",
    "final-missing-bgp-process",
    "final-rpki-present-before-probe",
    "final-unterminated-banner",
    "rpki-checkpoint-readback-timeout",
    "candidate-parent-mismatch",
    "rpki-command-rejected",
    "rpki-command-error",
    "rpki-command-timeout",
    "rpki-rejection-timeout",
    "rpki-error-prompt-mismatch",
    "rpki-unexpected-status",
    "complete",
}


def _sections(capture: bytes, heading: str, expected_commands: list[str]) -> list[str]:
    if len(capture) > 4096 or not capture.isascii():
        raise ConfigError("Unexpected XE server capture size or encoding")
    text = capture.decode("ascii")
    if "PRIVATE-CANARY" in text or "username " in text or "secret " in text:
        raise ConfigError("Unexpected private console content")
    if not text.endswith("\n") or any(c != "\n" and not c.isprintable() for c in text):
        raise ConfigError("Malformed XE server evidence framing")
    lines = text.splitlines()
    if not lines or lines[0] != INPUT:
        raise ConfigError("Missing synthetic input heading")
    try:
        index = lines.index(heading)
    except ValueError:
        raise ConfigError("Missing expected XE server evidence section") from None
    if lines[1:index] != expected_commands:
        raise ConfigError("Synthetic command sequence differs from the allowlist")
    return lines[index + 1 :]


def _matched_blocks(lines: list[str], *, final: bool) -> str:
    """Match one of each known block and child, then parse the observed text."""
    pending = {
        DHCP_LINES[0]: set(DHCP_LINES[1:3]),
        DHCP_LINES[3]: set(),
        DHCP_LINES[4]: set(DHCP_LINES[5:]),
    }
    if final:
        pending[RPKI_LINES[0]] = {RPKI_LINES[1]}
    children: set[str] = set()
    parent = None
    for line in lines:
        if line.startswith(" "):
            child = line
            if parent == DHCP_LINES[4] and line.startswith("   "):
                child = line[2:]
            if child not in children:
                raise ConfigError("Unmatched, misplaced or duplicate XE server child")
            children.remove(child)
        else:
            if children or line not in pending:
                raise ConfigError("Incomplete or unexpected XE server block")
            parent = line
            children = pending.pop(parent)
    if children or pending:
        raise ConfigError("Missing XE server readback data")
    native = "".join(line + "\n" for line in lines)
    model = parse("iosxe", native)
    device = model[ROOT]
    if (
        device.get("cisco-dhcp") != DHCP_MODEL
        or device.get("rpki") != (RPKI_MODEL if final else None)
        or device.get("interfaces") != LAN_INTERFACE_MODEL
    ):
        raise ConfigError("Unexpected typed DHCP, LAN or cache model")
    if parse("iosxe", translate("iosxe", model)) != model:
        raise ConfigError("XE server readback does not survive package render")
    return native


def verify_dhcp(capture: bytes) -> str:
    return _matched_blocks(_sections(capture, BASE, BASE_COMMANDS), final=False)


def verify_final(capture: bytes) -> str:
    return _matched_blocks(_sections(capture, FINAL, FINAL_COMMANDS), final=True)


def verify_rpki_checkpoint(capture: bytes) -> str:
    lines = _sections(capture, RPKI_CHECKPOINT, RPKI_CHECKPOINT_COMMANDS)
    if lines != RPKI_LINES:
        raise ConfigError("Unexpected RPKI-only checkpoint lines")
    model = parse("iosxe", "router bgp 64512\n" + RPKI_LINES[1] + "\n")
    if model[ROOT].get("rpki") != RPKI_MODEL:
        raise ConfigError("Unexpected typed RPKI checkpoint")
    return "".join(line + "\n" for line in lines)


def verify_checkpoint_status(capture: bytes) -> str:
    if len(capture) > 128 or not capture.isascii():
        raise ConfigError("Unexpected RPKI checkpoint status size or encoding")
    status = capture.decode("ascii").strip()
    if (
        status not in {"complete", "readback-mismatch", "readback-timeout"}
        or capture.decode("ascii") != status + "\n"
    ):
        raise ConfigError("Invalid RPKI checkpoint status")
    return status


def verify_status(capture: bytes) -> str:
    if len(capture) > 128 or not capture.isascii():
        raise ConfigError("Unexpected XE server status size or encoding")
    status = capture.decode("ascii").strip()
    if status not in STATUSES or capture.decode("ascii") != status + "\n":
        raise ConfigError("Invalid XE server status")
    return status


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--baseline", action="store_true")
    mode.add_argument("--rpki-checkpoint", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--checkpoint-status", action="store_true")
    args = cli.parse_args()
    try:
        capture = args.capture.read_bytes()
        if args.status:
            result = verify_status(capture)
            print(f"Sanitized IOS XE DHCP/RPKI status verified: {result}")
        elif args.checkpoint_status:
            result = verify_checkpoint_status(capture)
            print(f"Sanitized IOS XE RPKI checkpoint status verified: {result}")
        elif args.baseline:
            verify_dhcp(capture)
            print("Sanitized DHCP checkpoint verified.")
        elif args.rpki_checkpoint:
            verify_rpki_checkpoint(capture)
            print("Sanitized independent RPKI checkpoint verified.")
        else:
            verify_final(capture)
            print("Sanitized DHCP and RPKI readback verified.")
    except (OSError, ConfigError, ValueError):
        cli.exit(1, "Absent or invalid filtered IOS XE DHCP/RPKI artifact.\n")


if __name__ == "__main__":
    main()
