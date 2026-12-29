"""Fixed dual-stack DHCP relay trial on two Ethernet ports."""

import json
import sys
from pathlib import Path

from lab.vyos.relayedge.preflight import check_fixed
from opennv_rosetta.model import ConfigError

EXPECTED = (
    "set interfaces ethernet eth0 address 198.51.100.1/24",
    "set interfaces ethernet eth0 address 2001:db8:100::1/64",
    "set interfaces ethernet eth1 address 192.0.2.1/24",
    "set interfaces ethernet eth1 address 2001:db8:200::1/64",
    "set service dhcp-relay listen-interface eth1",
    "set service dhcp-relay upstream-interface eth0",
    "set service dhcp-relay server 198.51.100.2",
    "set service dhcp-relay server 198.51.100.3",
    "set service dhcp-relay relay-options hop-count 5",
    "set service dhcp-relay relay-options relay-agents-packets discard",
    "set service dhcpv6-relay listen-interface eth1 address 2001:db8:200::1",
    "set service dhcpv6-relay upstream-interface eth0 address 2001:db8:100::2",
    "set service dhcpv6-relay max-hop-count 5",
    "set service dhcpv6-relay use-interface-id-option",
)
CANDIDATE_SHA256 = "b8771d197355eac0cf3425b67a8fab802308076df7dc896acd7a7e2b95a9d12c"
EXPECTED_MODEL = json.loads(Path(__file__).with_name("expected.json").read_bytes())


def validate(candidate: Path) -> tuple[str, ...]:
    return check_fixed(candidate, EXPECTED, CANDIDATE_SHA256, EXPECTED_MODEL)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        validate(Path(sys.argv[1]))
    except (OSError, ConfigError):
        print("VyOS DHCP relay preflight failed closed", file=sys.stderr)
        return 1
    print("Pinned VyOS DHCP relay candidate passed offline preflight.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
