"""Strict replay checks for the isolated autonomous IOS XE OSPFv3 trial."""

import re
from pathlib import Path

from opennv_rosetta import ConfigError, parse, translate

INPUT = "Synthetic IOS XE OSPFv3 candidate:"
BASELINE = "Pre-configuration readback: target processes and interface attachments absent"
OUTPUT = "Allowlisted OSPFv3 lines matched in final running-config:"
EXPECTED = [
    ("global", "ipv6 unicast-routing"),
    ("router-classic", "ipv6 router ospf 201"),
    ("router-classic", " router-id 192.0.2.201"),
    ("interface-classic", "interface GigabitEthernet1"),
    ("interface-classic", " ipv6 address 2001:db8:8000:2::201/64"),
    *[
        ("interface-classic", line)
        for line in [
            " ipv6 ospf 201 area 0",
            " ipv6 ospf hello-interval 5",
            " ipv6 ospf dead-interval 20",
            " ipv6 ospf retransmit-interval 6",
            " ipv6 ospf transmit-delay 2",
            " ipv6 ospf priority 0",
            " ipv6 ospf cost 35",
            " ipv6 ospf network point-to-point",
        ]
    ],
    ("router-modern", "router ospfv3 203"),
    ("router-modern", " router-id 192.0.2.203"),
    ("router-modern", " address-family ipv6 unicast"),
    ("router-modern", " exit-address-family"),
    ("interface-modern", "interface GigabitEthernet2"),
    ("interface-modern", " ipv6 address 2001:db8:8000:3::203/64"),
    *[
        ("interface-modern", line)
        for line in [
            " ospfv3 203 ipv6 area 0",
            " ospfv3 203 hello-interval 7",
            " ospfv3 203 dead-interval 28",
            " ospfv3 203 retransmit-interval 8",
            " ospfv3 203 transmit-delay 3",
            " ospfv3 203 priority 0",
            " ospfv3 203 cost 47",
            " ospfv3 203 network point-to-point",
        ]
    ],
]


# The public candidate lists configuration commands without modal exit/end.
COMMANDS = [line.strip() for _, line in EXPECTED]


def verify(raw: bytes) -> str:
    """Check every statement under its parent before replaying the observed configuration."""
    if not raw.isascii() or not raw.endswith(b"\n") or b"\r" in raw:
        raise ConfigError("Invalid OSPFv3 artifact encoding")
    lines = raw.decode("ascii").splitlines()
    header = [INPUT, *COMMANDS, BASELINE, OUTPUT]
    if lines[: len(header)] != header:
        raise ConfigError("Unexpected OSPFv3 candidate commands")
    if Path(__file__).with_name("ospfv3.cfg").read_text(encoding="ascii").splitlines() != COMMANDS:
        raise ConfigError("Fixed OSPFv3 candidate changed")
    observed = []
    for record in lines[len(header) :]:
        block, sep, line = record.partition("\t")
        if not sep or not line.isprintable() or not line.strip():
            raise ConfigError("Malformed OSPFv3 projection")
        observed.append((block, line))

    def normalize(rows):
        return sorted((block, line.lower()) for block, line in rows)

    if normalize(observed) != normalize(EXPECTED):
        raise ConfigError("Unexpected OSPFv3 readback projection")
    parent = None
    for block, line in observed:
        if not line.startswith(" "):
            parent = block
        elif block != parent:
            raise ConfigError("Misplaced OSPFv3 child")
    native = "\n".join(line for _, line in observed) + "\n"
    model = parse("iosxe", native)
    device = model["opennv-rosetta:device"]
    interfaces = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    classic = interfaces["GigabitEthernet1"]["ospfv3"]
    modern = interfaces["GigabitEthernet2"]["ospfv3"]
    if classic.get("process") != "201" or classic.get("area") != 0:
        raise ConfigError("Classic interface attachment mismatch")
    if modern.get("process") != "203" or modern.get("area") != 0:
        raise ConfigError("Address-family interface attachment mismatch")
    if interfaces["GigabitEthernet1"].get("address") != ["2001:db8:8000:2::201/64"]:
        raise ConfigError("Classic interface address mismatch")
    if interfaces["GigabitEthernet2"].get("address") != ["2001:db8:8000:3::203/64"]:
        raise ConfigError("Address-family interface address mismatch")
    classic_options = {
        key: classic.get(key)
        for key in (
            "hello-interval",
            "dead-interval",
            "retransmit-interval",
            "transmit-delay",
            "priority",
            "cost",
            "network-type",
        )
    }
    modern_options = modern.get("ospfv3-options", [{}])[0]
    if classic_options != {
        "hello-interval": 5,
        "dead-interval": 20,
        "retransmit-interval": 6,
        "transmit-delay": 2,
        "priority": 0,
        "cost": 35,
        "network-type": "point-to-point",
    }:
        raise ConfigError("Classic OSPFv3 interface controls mismatch")
    if modern_options != {
        "scope": "process",
        "process": "203",
        "hello-interval": 7,
        "dead-interval": 28,
        "retransmit-interval": 8,
        "transmit-delay": 3,
        "priority": 0,
        "cost": 47,
        "network-type": "point-to-point",
    }:
        raise ConfigError("Process-scoped OSPFv3 interface controls mismatch")
    device_config = device.get("system", {}).get("config", {})
    processes = {row["id"]: row for row in device["routing"]["ospfv3-process"]}
    if device_config.get("ipv6-unicast-routing") is not True:
        raise ConfigError("IPv6 unicast routing was not typed")
    if processes["203"].get("ipv6-unicast") is not True:
        raise ConfigError("OSPFv3 IPv6 AF was not typed")
    if parse("iosxe", translate("iosxe", model)) != model:
        raise ConfigError("OSPFv3 typed round trip mismatch")
    return native


def verify_status(raw: bytes) -> str:
    if not raw.isascii() or not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise ConfigError("Invalid OSPFv3 result status")
    status = raw.decode("ascii")[:-1]
    if status == "complete" or re.fullmatch(r"timeout (?:[1-9]|[12][0-9]|3[01])", status):
        return status
    if re.fullmatch(
        r"rejected (?:[1-9]|[12][0-9]|3[01]) (?:invalid-input|incomplete-command|ambiguous-command|command-error)",
        status,
    ):
        return status
    if status in {
        "readback-mismatch control-sequence",
        "readback-mismatch unexpected-framing",
        "readback-mismatch cli-error-or-pagination",
        "readback-mismatch baseline-target-process-present",
        "readback-mismatch baseline-target-interface-present",
        "readback-mismatch baseline-routing-enabled",
        "readback-mismatch duplicate-routing-enable",
        "readback-mismatch duplicate-target-process",
        "readback-mismatch unexpected-or-duplicate-process-child",
        "readback-mismatch unexpected-or-duplicate-interface-child",
        "readback-mismatch incomplete-target-block",
        "readback-mismatch candidate-not-fixed",
    }:
        return status
    raise ConfigError("Unknown OSPFv3 result category")


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", action="store_true")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        raw = args.path.read_bytes()
        if args.status:
            verify_status(raw)
        else:
            verify(raw)
    except (OSError, ConfigError, KeyError, TypeError, ValueError):
        parser.exit(1, "Absent or invalid independent OSPFv3 artifact.\n")
    print("Verified OSPFv3 status." if args.status else "Verified IOS XE OSPFv3 readback.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
