"""Original FDB trial input retained for offline replay."""

from .probe import IP, IP6, LINK, LINK_PORT, MC, SETUP, UC

PHASES = {
    "baseline": SETUP,
    "one": (
        (UC + " interface Ethernet4",),
        (MC + " interface Ethernet3",),
        (LINK + " global",),
        (LINK_PORT, LINK),
    ),
    "separated": (
        (UC + " drop",),
        (MC + " interface ethernet 3 ethernet 5",),
        ("no " + LINK + " global",),
        (LINK_PORT, "no " + LINK),
    ),
    "range": (
        (MC + " interface ethernet 3-5",),
        (IP + " interface ethernet 3,5",),
        (IP6 + " interface Ethernet4",),
    ),
    "list": ((MC + " interface ethernet 3,5",), (UC + " interface Ethernet5",)),
    "compact": (
        (MC + " interface Ethernet5 Ethernet4",),
        (IP + " interface port-channel 21 port-channel 22",),
    ),
    "mixed": ((IP + " interface ethernet 3 port-channel 21",), (MC + " interface Ethernet4",)),
    "removed": (("no " + UC,), ("no " + MC,), ("no " + IP,), ("no " + IP6,)),
}
