"""A fixed bidirectional test that distinguishes stopping, falling through and jumping."""

from collections import Counter

PREFIXES = (
    "ip prefix-list LAB-PEER-IN seq 10 permit 203.0.113.0/25",
    "ip prefix-list LAB-PEER-IN seq 20 permit 203.0.113.128/25",
    "ip prefix-list LAB-DENY-IN seq 10 permit 203.0.113.128/25",
    "ip prefix-list LAB-EOS-OUT seq 10 permit 198.51.100.0/25",
    "ip prefix-list LAB-EOS-OUT seq 20 permit 198.51.100.128/25",
    "ip prefix-list LAB-DENY-OUT seq 10 permit 198.51.100.128/25",
)
IN_BOTH = "match ip address prefix-list LAB-PEER-IN"
OUT_BOTH = "match ip address prefix-list LAB-EOS-OUT"
MAPS = {
    "route-map LAB-PEER-IN permit 10": (IN_BOTH, "continue 30"),
    "route-map LAB-PEER-IN deny 20": (IN_BOTH,),
    "route-map LAB-PEER-IN deny 30": ("match ip address prefix-list LAB-DENY-IN",),
    "route-map LAB-PEER-IN permit 40": (IN_BOTH,),
    "route-map LAB-EOS-OUT permit 10": (OUT_BOTH, "continue"),
    "route-map LAB-EOS-OUT deny 20": ("match ip address prefix-list LAB-DENY-OUT",),
    "route-map LAB-EOS-OUT permit 30": (OUT_BOTH,),
}
ATTACHMENTS = (
    "neighbor 192.0.2.102 remote-as 64513",
    "neighbor 192.0.2.102 route-map LAB-PEER-IN in",
    "neighbor 192.0.2.102 route-map LAB-EOS-OUT out",
)


MODES = {"policy-standard": "standard", "policy-extended": "extended"}


def selector_line(selector):
    if selector not in MODES.values():
        raise ValueError("Invalid community transmission experiment")
    return "neighbor 192.0.2.102 send-community " + selector


def maps(med=False, selector=None):
    if selector is not None:
        selector_line(selector)
        if not med:
            raise ValueError("Community trials must include the control MED")
        return {
            **MAPS,
            "route-map LAB-EOS-OUT permit 30": (
                OUT_BOTH,
                "set metric 75",
                "set community 64512:120 additive",
            ),
        }
    if not med:
        return MAPS
    # The original export filter continues from 10 to 20. Only the
    # surviving prefix reaches permit 30 and receives the new MED.
    return {**MAPS, "route-map LAB-EOS-OUT permit 30": (OUT_BOTH, "set metric 75")}


def steps(base, med=False, selector=None):
    start = next(i for i, (cmd, _) in enumerate(base) if cmd.startswith("ip prefix-list "))
    end = base.index(("router bgp 64512", "bgp"))
    policy = [(cmd, "global") for cmd in PREFIXES]
    for header, children in maps(med, selector).items():
        policy.append((header, "route-map"))
        policy.extend((child, "route-map") for child in children)
        policy.append(("exit", "global"))
    result = base[:start] + policy + base[end:]
    if selector is not None:
        result.insert(
            result.index(("address-family ipv4", "bgp-af")), (selector_line(selector), "bgp")
        )
    return result


def selected_config(running, med=False, selector=None):
    """Only return exact, scoped, unique policy lines for this disposable guest."""
    wanted = [(None, line) for line in PREFIXES]
    for header, children in maps(med, selector).items():
        wanted.append((None, header))
        wanted.extend((header, child) for child in children)
    bgp = "router bgp 64512"
    wanted.append((None, bgp))
    wanted.extend((bgp, child) for child in ATTACHMENTS)
    if selector is not None:
        wanted.append((bgp, selector_line(selector)))
    return scoped_policy(running, wanted)


def scoped_policy(running, wanted):
    """Require exact policy lines under the expected parent, regardless of stanza order."""
    seen = []
    parent = None
    for raw in running.splitlines():
        raw = raw.rstrip(" ")
        cmd = raw.strip()
        if not cmd:
            continue
        if not raw[0].isspace():
            parent = cmd
            if cmd.startswith(("ip prefix-list ", "route-map ", "router bgp ")):
                seen.append((None, cmd))
        elif cmd.startswith("!"):
            continue
        elif parent and parent.startswith(("route-map ", "ip prefix-list ")):
            if raw != "   " + cmd:
                index = wanted.index((parent, cmd)) if (parent, cmd) in wanted else -1
                depth = len(raw) - len(raw.lstrip())
                raise RuntimeError(f"unexpected continuation policy depth {depth} at index {index}")
            seen.append((parent, cmd))
        elif cmd in ATTACHMENTS or (
            cmd.startswith("neighbor ") and (" route-map " in cmd or " send-community" in cmd)
        ):
            if raw != "   " + cmd:
                raise RuntimeError("unexpected continuation attachment depth")
            seen.append((parent, cmd))
    if Counter(seen) != Counter(wanted):
        missing = [i for i, key in enumerate(wanted) if key not in seen]
        extras = sum((Counter(seen) - Counter(wanted)).values())
        raise RuntimeError(
            f"continuation policy mismatch, missing indices {missing}, {extras} extra"
        )
    return "".join(("   " if parent else "") + cmd + "\n" for parent, cmd in seen)
