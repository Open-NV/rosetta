"""Use the same fixed packets on two cEOS Ethernet links as on the IOS XE guest."""

import json
import select
import socket
import struct
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

ORDERING = ("early", "late", "restored")
GUEST = "/tmp/rosetta-acl-peer"
PORTS = (("192.0.2.53", "192.0.2.1"), ("198.51.100.10", "198.51.100.1"))


def measure(cid, phase):
    """Host entry point. Copy only the peer programs into the owned, disposable guest."""
    from lab.c8000v import acl6_peer, acl_portable_peer
    from lab.eos.campaign.run import verify_owned_container
    from lab.eos.static_paths import traffic
    from lab.eos.static_paths.probe import PEER_NS

    if phase not in acl_portable_peer.PHASES + ORDERING:
        raise ValueError("unknown ACL phase")
    verify_owned_container(cid)
    if phase == "unbound":
        subprocess.run(["docker", "exec", cid, "mkdir", "-m700", GUEST], check=True, timeout=10)
        for path in (__file__, traffic.__file__, acl6_peer.__file__, acl_portable_peer.__file__):
            # EOS mounts /tmp during boot. Write through the running container
            # so the files go into the same filesystem as the packet process.
            subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    cid,
                    "sh",
                    "-ec",
                    'umask 077 && cat > "$1"',
                    "rosetta",
                    f"{GUEST}/{Path(path).name}",
                ],
                input=Path(path).read_bytes(),
                check=True,
                timeout=12,
            )
    result = subprocess.run(
        ["docker", "exec", cid, *PEER_NS, "python3", "-I", f"{GUEST}/acl_frames.py", phase],
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=60,
    )
    return validate(json.loads(result.stdout))


def validate(report):
    if not isinstance(report, dict) or report.keys() != {"ready", "duplicates", "counts", "drops"}:
        raise ValueError("unexpected traffic fields")
    if not all(type(report[k]) is bool for k in ("ready", "duplicates")):
        raise ValueError("bad traffic flags")
    if type(report["drops"]) is not int or report["drops"] < 0:
        raise ValueError("bad socket statistics")
    counts = report["counts"]
    if (
        not isinstance(counts, list)
        or len(counts) != 20
        or any(type(n) is not int or n not in range(4) for n in counts)
    ):
        raise ValueError("bad delivery counts")
    return report


def resolve(link, mac, addresses):
    """Learn the gateway MAC by asking only for the directly attached router."""
    host, gateway = map(socket.inet_aton, addresses)
    arp = bytes.fromhex("0806000108000604")
    query = b"\xff" * 6 + mac + arp + b"\0\1" + mac + host + bytes(6) + gateway
    for _ in range(10):
        link.send(query.ljust(60, b"\0"))
        deadline = time.monotonic() + 0.3
        while (left := deadline - time.monotonic()) > 0 and select.select([link], [], [], left)[0]:
            frame = link.recv(65536)
            source = frame[6:12]
            if len(source) == 6 and source != bytes(6) and not source[0] & 1:
                reply = mac + source + arp + b"\0\2" + source + gateway + mac + host
                if frame[:42] == reply:
                    return source
    raise ValueError("missing gateway on isolated Ethernet link")


def guest(phase):
    # Each invocation runs once in the test endpoints' own network namespace.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import acl_portable_peer as peer
    import traffic

    if phase not in peer.PHASES + ORDERING:
        raise ValueError("unknown phase")
    with ExitStack() as stack:
        links, macs = traffic.open_links(stack)
        pair = [links[1], links[2]]
        peer.MAC = macs[1], macs[2]
        peer.ROUTER_MAC = tuple(resolve(pair[i], peer.MAC[i], PORTS[i]) for i in range(2))
        endpoints = peer.Endpoints(stack, pair)
        ready = endpoints.run(phase)
        drops = sum(struct.unpack("II", link.getsockopt(263, 6, 8))[1] for link in pair)
        return dict(
            ready=ready, counts=endpoints.counts, duplicates=endpoints.duplicates, drops=drops
        )


if __name__ == "__main__":
    print(json.dumps(guest(sys.argv[1])))
