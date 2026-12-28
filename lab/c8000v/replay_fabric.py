"""Strict replay verifier for the sanitized C8000V BGP EVPN/NVE trial."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ConfigError

INPUT = "Synthetic CLI input confirmed by IOS XE prompts:"
CHECKPOINT = "BGP checkpoint matched before optional NVE probes:"
BASE_CHECKPOINT = "BGP global and interface baseline matched before EVPN entry:"
PROBES = "NVE probe results:"
FINAL = "Allowlisted final running-config lines matched:"
BASELINE = [
    "hostname ROSETTA-C8000V",
    "interface GigabitEthernet1",
    " description LAB-EVPN-UNDERLAY",
    " ip address 192.0.2.0 255.255.255.254",
    "interface Loopback103",
    " description LAB-EVPN-VTEP",
    " ip address 198.51.100.103 255.255.255.255",
    "router bgp 64512",
    " bgp router-id 198.51.100.103",
    " neighbor 192.0.2.1 remote-as 64513",
    " neighbor 192.0.2.1 update-source GigabitEthernet1",
    " address-family l2vpn evpn",
    "  neighbor 192.0.2.1 activate",
    "  neighbor 192.0.2.1 send-community both",
    " exit-address-family",
]
NVE_LINES = {
    "source": " source-interface Loopback103",
    "reachability": " host-reachability protocol bgp",
    "member": " member vni 39103 ingress-replication",
}


def _check_projection(lines: list[str], status: dict[str, str] | None = None) -> None:
    blocks: dict[str, list[str]] = {}
    active: str | None = None
    for line in lines:
        if line.startswith(" "):
            if active is None:
                raise ConfigError("Indented fabric evidence has no parent")
            blocks[active].append(line)
            continue
        if line in blocks:
            raise ConfigError("Duplicate top-level fabric stanza")
        active = line
        blocks[active] = []

    expected_keys = {
        "hostname ROSETTA-C8000V",
        "interface GigabitEthernet1",
        "interface Loopback103",
        "router bgp 64512",
    }
    if status is not None and status["interface"] == "accepted":
        expected_keys.add("interface nve1")
    if set(blocks) != expected_keys:
        raise ConfigError("Fabric readback has missing or unexpected target blocks")
    if blocks["hostname ROSETTA-C8000V"]:
        raise ConfigError("Hostname block unexpectedly has children")
    if blocks["interface GigabitEthernet1"] != [
        " description LAB-EVPN-UNDERLAY",
        " ip address 192.0.2.0 255.255.255.254",
    ]:
        raise ConfigError("Underlay interface differs from the allowlist")
    if blocks["interface Loopback103"] != [
        " description LAB-EVPN-VTEP",
        " ip address 198.51.100.103 255.255.255.255",
    ]:
        raise ConfigError("VTEP loopback differs from the allowlist")

    bgp = blocks["router bgp 64512"]
    prefix = [
        " bgp router-id 198.51.100.103",
        " neighbor 192.0.2.1 remote-as 64513",
        " neighbor 192.0.2.1 update-source GigabitEthernet1",
    ]
    evpn_afs = [
        [
            " address-family l2vpn evpn",
            "  neighbor 192.0.2.1 activate",
            "  neighbor 192.0.2.1 send-community both",
            " exit-address-family",
        ],
        [
            " address-family l2vpn evpn",
            "  neighbor 192.0.2.1 send-community both",
            "  neighbor 192.0.2.1 activate",
            " exit-address-family",
        ],
    ]
    ipv4_afs = [
        [],
        [
            " address-family ipv4",
            "  neighbor 192.0.2.1 activate",
            " exit-address-family",
        ],
        [
            " address-family ipv4 unicast",
            "  neighbor 192.0.2.1 activate",
            " exit-address-family",
        ],
    ]
    if not any(bgp == prefix + ipv4 + evpn for ipv4 in ipv4_afs for evpn in evpn_afs):
        raise ConfigError("BGP EVPN stanza differs from the exact allowlist")

    if status is not None and status["interface"] == "accepted":
        nve = blocks["interface nve1"]
        expected_nve = []
        if " no ip address" in nve:
            expected_nve.append(" no ip address")
        for key in ("source", "reachability", "member"):
            if status[key] == "accepted":
                expected_nve.append(NVE_LINES[key])
        if nve != expected_nve:
            raise ConfigError("NVE block differs from accepted probe statuses")


def _cfg_commands() -> list[str]:
    commands = ["configure terminal", "hostname ROSETTA-C8000V"]
    for line in Path(__file__).with_name("fabric.cfg").read_text(encoding="ascii").splitlines():
        commands.append("exit" if line == "!" else line.strip())
    commands.extend(["exit", "end", "terminal length 0"])
    return commands


def input_commands(status: dict[str, str], *, prior_runner: bool = False) -> list[str]:
    commands = _cfg_commands()
    # Only the second runner interrupts configuration for a pre-EVPN readback.
    if not prior_runner:
        evpn_index = commands.index("address-family l2vpn evpn")
        commands[evpn_index:evpn_index] = [
            "exit",
            "end",
            "terminal length 0",
            "configure terminal",
            "router bgp 64512",
        ]
    commands.append("configure terminal")
    if status["interface"] != "skipped":
        commands.append("interface nve 1")
        if status["interface"] == "accepted":
            commands.extend(
                [
                    "source-interface Loopback103",
                    "host-reachability protocol bgp",
                    "member vni 39103 ingress-replication",
                ]
            )
    commands.extend(["end", "terminal length 0"])
    return commands


def _parse_status(lines: list[str]) -> dict[str, str]:
    expected_keys = ["interface", "source", "reachability", "member"]
    if len(lines) != len(expected_keys):
        raise ConfigError("Incomplete NVE probe status")
    result = {}
    for line, key in zip(lines, expected_keys, strict=True):
        parts = line.split(" ")
        if (
            len(parts) != 2
            or parts[0] != key
            or parts[1] not in {"accepted", "rejected", "skipped"}
        ):
            raise ConfigError("Invalid NVE probe status")
        result[key] = parts[1]
    if result["interface"] == "rejected":
        if any(result[key] != "skipped" for key in expected_keys[1:]):
            raise ConfigError("NVE child probes ran after the interface was rejected")
    elif result["interface"] == "accepted":
        if any(result[key] == "skipped" for key in expected_keys[1:]):
            raise ConfigError("Accepted NVE interface has incomplete child probe statuses")
    else:
        raise ConfigError("NVE interface probe cannot be skipped")
    return result


def verify(capture: bytes, *, prior_runner: bool = False) -> str:
    if len(capture) > 8192 or not capture.isascii():
        raise ConfigError("Unexpected fabric capture size or encoding")
    text = capture.decode("ascii")
    if "PRIVATE-CANARY" in text or "username " in text or "secret " in text:
        raise ConfigError("Unexpected private console content")
    lines = text.splitlines()
    if not lines or lines[0] != INPUT:
        raise ConfigError("Missing synthetic input heading")
    try:
        checkpoint_index = lines.index(CHECKPOINT)
        probes_index = lines.index(PROBES)
        final_index = lines.index(FINAL)
    except ValueError:
        raise ConfigError("Missing required fabric evidence section") from None
    if not lines.index(INPUT) < checkpoint_index < probes_index < final_index:
        raise ConfigError("Fabric evidence sections are out of order")
    command_lines = lines[1:checkpoint_index]
    status_lines = lines[probes_index + 1 : final_index]
    status = _parse_status(status_lines)
    if command_lines != input_commands(status, prior_runner=prior_runner):
        raise ConfigError("Synthetic command sequence does not match probe statuses")
    checkpoint = lines[checkpoint_index + 1 : probes_index]
    _check_projection(checkpoint)
    actual = lines[final_index + 1 :]
    _check_projection(actual, status)
    return "".join(line + "\n" for line in actual)


def verify_checkpoint(capture: bytes) -> str:
    if len(capture) > 2048 or not capture.isascii():
        raise ConfigError("Unexpected checkpoint size or encoding")
    lines = capture.decode("ascii").splitlines()
    if not lines or lines[0] != CHECKPOINT:
        raise ConfigError("BGP checkpoint differs from the allowlist")
    projection = lines[1:]
    _check_projection(projection)
    return "".join(line + "\n" for line in projection)


def verify_base(capture: bytes) -> str:
    if len(capture) > 2048 or not capture.isascii():
        raise ConfigError("Unexpected base checkpoint size or encoding")
    text = capture.decode("ascii")
    if "PRIVATE-CANARY" in text or "username " in text or "secret " in text:
        raise ConfigError("Unexpected private console content")
    lines = text.splitlines()
    if not lines or lines[0] != BASE_CHECKPOINT:
        raise ConfigError("BGP global baseline differs from the allowlist")
    blocks: dict[str, list[str]] = {}
    active: str | None = None
    for line in lines[1:]:
        if line.startswith(" "):
            if active is None:
                raise ConfigError("Indented baseline evidence has no parent")
            blocks[active].append(line)
            continue
        if line in blocks:
            raise ConfigError("Duplicate top-level baseline stanza")
        active = line
        blocks[active] = []
    expected = {
        "hostname ROSETTA-C8000V",
        "interface GigabitEthernet1",
        "interface Loopback103",
        "router bgp 64512",
    }
    if set(blocks) != expected or blocks["hostname ROSETTA-C8000V"]:
        raise ConfigError("Baseline has missing or unexpected target blocks")
    if blocks["interface GigabitEthernet1"] != [
        " description LAB-EVPN-UNDERLAY",
        " ip address 192.0.2.0 255.255.255.254",
    ]:
        raise ConfigError("Underlay baseline differs from the allowlist")
    if blocks["interface Loopback103"] != [
        " description LAB-EVPN-VTEP",
        " ip address 198.51.100.103 255.255.255.255",
    ]:
        raise ConfigError("VTEP loopback baseline differs from the allowlist")
    prefix = [
        " bgp router-id 198.51.100.103",
        " neighbor 192.0.2.1 remote-as 64513",
        " neighbor 192.0.2.1 update-source GigabitEthernet1",
    ]
    optional_ipv4 = [
        [],
        [
            " address-family ipv4",
            "  neighbor 192.0.2.1 activate",
            " exit-address-family",
        ],
        [
            " address-family ipv4 unicast",
            "  neighbor 192.0.2.1 activate",
            " exit-address-family",
        ],
    ]
    if blocks["router bgp 64512"] not in [prefix + af for af in optional_ipv4]:
        raise ConfigError("BGP global baseline differs from the allowlist")
    return "".join(line + "\n" for line in lines[1:])


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--checkpoint", action="store_true")
    mode.add_argument("--base", action="store_true")
    mode.add_argument(
        "--prior-runner",
        action="store_true",
        help="Replay the original pre-trial-11 command sequence",
    )
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            capture = stream.read(2049 if args.checkpoint or args.base else 8193)
            if args.checkpoint:
                verify_checkpoint(capture)
            elif args.base:
                verify_base(capture)
            else:
                verify(capture, prior_runner=args.prior_runner)
    except (OSError, ConfigError, ValueError):
        cli.exit(1, "Absent or invalid filtered C8000V fabric artifact.\n")
    if args.checkpoint:
        print("BGP EVPN checkpoint verified from sanitized IOS XE readback.")
    elif args.base:
        print("Pre-EVPN BGP and interface baseline verified from sanitized IOS XE readback.")
    else:
        print("BGP EVPN checkpoint and NVE probe statuses verified from sanitized IOS XE readback.")


if __name__ == "__main__":
    main()
