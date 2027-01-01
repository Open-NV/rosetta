"""Exercise IPv4 and IPv6 source and destination selection on one guest-only link."""

if __name__ == "__main__":
    import __main__ as harness
else:
    from lab.vyos.packet_monitor import probe as harness

ENDPOINTS = (("192.0.2.10", "192.0.2.1", 3), ("2001:db8:1::20", "2001:db8:1::1", 2))
DIRECTIONS = {"live-a": "src", "file-a": "dst", "live-b": "dst", "file-b": "src"}


def selection(slot):
    index = harness.SLOTS.index(slot) % 2
    peer = ENDPOINTS[index][0]
    proto = ("icmp", "icmp6")[index]
    save = f" save {harness.FILE}" if slot.startswith("file-") else ""
    return (
        f"monitor traffic interface eth0{save} filter '{proto} and {DIRECTIONS[slot]} host {peer}'"
    )


def setup_link():
    call, ns = harness.run, harness.NS
    call("ip", "link", "set", "eth1", "netns", ns)
    call("ip", "-n", ns, "link", "set", "lo", "up")
    for index, (peer, local, _) in enumerate(ENDPOINTS):
        mask = ("/24", "/64")[index]
        flags = ("nodad",) if index else ()
        call("ip", "address", "add", local + mask, "dev", "eth0", *flags)
        call("ip", "-n", ns, "address", "add", peer + mask, "dev", "eth1", *flags)
    call("ip", "link", "set", "eth0", "up")
    call("ip", "-n", ns, "link", "set", "eth1", "up")
    # Do not count neighbor discovery as part of the test echo traffic.
    peer, local, _ = ENDPOINTS[1]
    call(
        "ip",
        "-6",
        "neigh",
        "replace",
        peer,
        "lladdr",
        "52:54:00:12:34:57",
        "nud",
        "permanent",
        "dev",
        "eth0",
    )
    call(
        "ip",
        "-n",
        ns,
        "-6",
        "neigh",
        "replace",
        local,
        "lladdr",
        "52:54:00:12:34:56",
        "nud",
        "permanent",
        "dev",
        "eth1",
    )


def verify_direction(index):
    path = harness.FILE
    if not path.is_file() or path.is_symlink() or not 24 < path.stat().st_size <= 65536:
        raise ValueError("file")
    peer, local, expected = ENDPOINTS[index]
    source, target = (local, peer) if index == 0 else (peer, local)

    def packets(*expr):
        output = harness.run("tcpdump", "-nn", "-q", "-r", str(path), *expr)
        return len(output.splitlines())

    protocol = ("icmp", "icmp6")[index]
    return (
        packets() == expected
        and packets(protocol, "and", "src", source, "and", "dst", target) == expected
        and packets(protocol, "and", "src", target, "and", "dst", source) == 0
    )


if __name__ == "__main__":
    harness.PEERS = ENDPOINTS
    harness.command = selection
    harness.configure = setup_link
    harness.verify_file = verify_direction
    raise SystemExit(harness.main())
