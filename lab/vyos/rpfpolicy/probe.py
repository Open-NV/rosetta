"""Paired global and interface source-validation rules in one isolated VyOS guest."""

from __future__ import annotations

import sys

if __package__:
    from ..urpf import probe as transit
else:
    import transit

# Values are global IPv4, global IPv6, eth0 IPv4, eth0 IPv6.
POLICIES = {
    "global": ("strict", "strict", "disable", "disable"),
    "override": ("strict", "loose", "loose", "strict"),
    "swapped": ("loose", "strict", "strict", "loose"),
    "off": ("disable", "disable", "disable", "disable"),
}
MODES = tuple(POLICIES)
RESULTS = {
    "global": {4: "3003", 6: "3003"},
    "override": {4: "3303", 6: "3003"},
    "swapped": {4: "3003", 6: "3303"},
    "off": {4: "3333", 6: "3333"},
}


def candidate(mode):
    g4, g6, p4, p6 = POLICIES[mode]
    return "\n".join(
        [
            *transit.BASE.splitlines()[:6],
            f"set firewall global-options source-validation {g4}",
            f"set firewall global-options ipv6-source-validation {g6}",
            f"set interfaces ethernet eth0 ip source-validation {p4}",
            f"set interfaces ethernet eth0 ipv6 source-validation {p6}",
            "",
        ]
    )


def encode_readback(lines, mode):
    return transit.encode_readback(lines, mode, inputs=candidate)


def expected(mode, family):
    return RESULTS[mode][family]


if __name__ == "__main__":
    sys.exit(transit.main(modes=MODES, inputs=candidate))
