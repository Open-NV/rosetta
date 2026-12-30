"""Small, syntax-only parser for documented IPv4 source bindings.

The bindings are modeled independently from DHCP snooping and IP source guard.
Callers must establish the platform's switchport, DHCP/DAI/IPSG and persistence
requirements before using these rows in a complete device candidate.
"""

from __future__ import annotations

import re
from ipaddress import AddressValueError, IPv4Address

from .model import ConfigError

_MAC = re.compile(r"(?i)([0-9a-f]{4})\.([0-9a-f]{4})\.([0-9a-f]{4})")
_VLAN = r"[0-9]{1,4}"
_IOS_IFACE = re.compile(
    r"(?i)(GigabitEthernet|FastEthernet|TenGigabitEthernet|FortyGigabitEthernet|"
    r"HundredGigE)((?:(?:0|[1-9][0-9]{0,4})/)?(?:0|[1-9][0-9]{0,4})/"
    r"[1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4})?)"
)
_NXOS_IFACE = re.compile(r"(?i)ethernet ?([1-9][0-9]{0,4}/[1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4})?)")
_EOS_IFACE = re.compile(r"(?i)ethernet ?([1-9][0-9]{0,4}(?:/[1-9][0-9]{0,4}){0,2})")
_IFACE_NAMES = {
    name.lower(): name
    for name in (
        "GigabitEthernet",
        "FastEthernet",
        "TenGigabitEthernet",
        "FortyGigabitEthernet",
        "HundredGigE",
    )
}


def _fail(message="Invalid IPv4 source binding"):
    raise ConfigError(message)


def host_ipv4(value: str) -> str:
    if not isinstance(value, str):
        _fail("Invalid host IPv4 address")
    try:
        address = IPv4Address(value)
    except AddressValueError:
        _fail("Invalid source binding IPv4 address")
    # Private and documentation addresses are valid endpoint identities. Reject
    # only address classes that cannot identify an individual unicast host.
    if address.is_multicast or address.is_loopback or address.is_reserved or address.packed[0] == 0:
        _fail("Source binding address must be unicast")
    return str(address)


def host_mac(value: str) -> str:
    match = _MAC.fullmatch(value) if isinstance(value, str) else None
    if not match:
        _fail("Invalid source binding MAC address")
    canonical = ".".join(group.lower() for group in match.groups())
    first_octet = int(canonical[:2], 16)
    if first_octet & 1 or int(canonical.replace(".", ""), 16) == 0:
        _fail("Source binding MAC address must be unicast")
    return canonical


def _interface(profile: str, value: str) -> str:
    if not isinstance(value, str):
        _fail("Invalid source binding interface")
    if profile in {"ios", "iosxe"}:
        match = _IOS_IFACE.fullmatch(value)
        if not match:
            _fail("Unsupported Catalyst physical interface")
        parts = [int(part) for part in match[2].split("/")]
        if (len(parts) == 2 and profile != "ios") or (len(parts) > 2 and not parts[0]):
            _fail("Unsupported Catalyst slot layout")
        if any(part > 4096 for part in parts):
            _fail("Catalyst physical interface number is outside the modeled range")
        return _IFACE_NAMES[match[1].lower()] + match[2]
    pattern = _NXOS_IFACE if profile == "nxos" else _EOS_IFACE
    match = pattern.fullmatch(value)
    if not match:
        _fail("Unsupported Ethernet physical interface")
    if any(int(part) > 4096 for part in match[1].split("/")):
        _fail("Ethernet physical interface number is outside the modeled range")
    return "Ethernet" + match[1]


def validate(profile: str, rows: list[dict]) -> None:
    """Validate exact typed rows and prevent ambiguous bindings per VLAN."""
    if not isinstance(profile, str) or profile not in {"ios", "iosxe", "nxos", "eos"}:
        _fail("Unsupported source binding profile")
    if not isinstance(rows, list):
        _fail("Expected source binding rows")
    seen_rows = set()
    by_mac = set()
    by_ip = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"mac", "ipv4", "vlan", "interface"}:
            _fail("Invalid source binding row")
        mac = host_mac(row["mac"])
        ipv4 = host_ipv4(row["ipv4"])
        vlan = row["vlan"]
        if type(vlan) is not int or not 1 <= vlan <= 4094:
            _fail("Source binding VLAN is outside 1..4094")
        interface = _interface(profile, row["interface"])
        if row != {"mac": mac, "ipv4": ipv4, "vlan": vlan, "interface": interface}:
            _fail("Source binding row is not canonical")
        key = (mac, ipv4, vlan, interface)
        if key in seen_rows:
            _fail("Duplicate source binding")
        seen_rows.add(key)
        if (mac, vlan) in by_mac:
            _fail("Duplicate or conflicting MAC source binding in VLAN")
        if (ipv4, vlan) in by_ip:
            _fail("Duplicate or conflicting IPv4 source binding in VLAN")
        by_mac.add((mac, vlan))
        by_ip.add((ipv4, vlan))


def parse_line(profile: str, line: str) -> list[dict]:
    """Parse one documented `ip source binding` command; unrelated lines return [].

    EOS accepts a VLAN list/range and expands it to one typed row per VLAN.
    The cited IOS, IOS XE and NX-OS command references document one VLAN ID.
    """
    if not isinstance(profile, str) or profile not in {"ios", "iosxe", "nxos", "eos"}:
        _fail("Unsupported source binding profile")
    if not isinstance(line, str) or "\n" in line or "\r" in line:
        _fail("Expected one source binding command line")
    text = line.strip()
    if not re.match(r"(?i)^ip\s+source\s+binding(?:\s|$)", text):
        if re.match(r"(?i)^no\s+ip\s+source\s+binding(?:\s|$)", text):
            _fail("Removal commands are not source binding rows")
        return []

    if profile in {"ios", "iosxe"}:
        match = re.fullmatch(
            rf"(?i)ip\s+source\s+binding\s+(\S+)\s+vlan\s+({_VLAN})\s+"
            rf"(\S+)\s+interface\s+(\S+)",
            text,
        )
        if not match:
            _fail()
        mac_text, vlan_text, ip_text, interface_text = match.groups()
        vlans = [int(vlan_text)]
    elif profile == "nxos":
        match = re.fullmatch(
            rf"(?i)ip\s+source\s+binding\s+(\S+)\s+(\S+)\s+vlan\s+({_VLAN})\s+"
            rf"interface\s+(.+)",
            text,
        )
        if not match:
            _fail()
        ip_text, mac_text, vlan_text, interface_text = match.groups()
        vlans = [int(vlan_text)]
    else:
        match = re.fullmatch(
            r"(?i)ip\s+source\s+binding\s+(\S+)\s+(\S+)\s+vlan\s+(.+?)\s+"
            r"interface\s+(.+)",
            text,
        )
        if not match:
            _fail()
        ip_text, mac_text, vlan_text, interface_text = match.groups()
        from .l2_protection import parse_vlans

        vlans = list(parse_vlans(vlan_text))

    ipv4 = host_ipv4(ip_text)
    # cEOSarm 4.35.8M stores the configured dotted MAC as six colon-separated octets.
    if profile == "eos" and re.fullmatch(r"(?i)[0-9a-f]{2}(?::[0-9a-f]{2}){5}", mac_text):
        compact = mac_text.replace(":", "")
        mac_text = ".".join(compact[i : i + 4] for i in (0, 4, 8))
    mac = host_mac(mac_text)
    interface = _interface(profile, interface_text.strip())
    rows = [{"mac": mac, "ipv4": ipv4, "vlan": vlan, "interface": interface} for vlan in vlans]
    validate(profile, rows)
    return rows


def render(profile: str, rows: list[dict]) -> list[str]:
    """Render canonical unindented commands in the profile's documented order."""
    validate(profile, rows)
    commands = []
    for row in rows:
        if profile in {"ios", "iosxe"}:
            command = (
                f"ip source binding {row['mac']} vlan {row['vlan']} {row['ipv4']} "
                f"interface {row['interface']}"
            )
        else:
            command = (
                f"ip source binding {row['ipv4']} {row['mac']} vlan {row['vlan']} "
                f"interface {row['interface']}"
            )
        commands.append(command)
    return commands
