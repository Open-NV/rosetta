"""Two independently addressed peers for the private competing-path lab.

Append this file to peer_worker.py before its main guard.  The caller invokes
run_competing("primary") or run_competing("backup") in that guest process.
"""

if __package__:
    import ipaddress
    import select
    import struct
    import sys
    import time

    from lab.eos.peer.peer_worker import (
        BgpError,
        connect_peer,
        encode_message,
        encode_nlri,
        establish,
        event,
        parse_update,
        recv_message,
    )

COMPETING_PREFIXES = ("203.0.113.0/25", "203.0.113.128/25")
COMPETING_PEERS = {
    "primary": ("192.0.2.102", "192.0.2.101", 64513, 64512, (64513, 64513)),
    "backup": ("192.0.2.106", "192.0.2.105", 64514, 64512, (64514,)),
}


def competing_update(prefixes, path, next_hop):
    """Encode the pinned path and routes with the peer_worker codec."""
    path_bytes = b"".join(struct.pack("!H", asn) for asn in path)
    attrs = b"".join(
        (
            b"\x40\x01\x01\x00",
            b"\x40\x02" + bytes((2 + 2 * len(path), 2, len(path))) + path_bytes,
            b"\x40\x03\x04" + ipaddress.IPv4Address(next_hop).packed,
        )
    )
    nlri = b"".join(encode_nlri(prefix) for prefix in prefixes)
    payload = struct.pack("!H", 0) + struct.pack("!H", len(attrs)) + attrs + nlri
    return encode_message(2, payload)


def competing_withdrawal(prefixes):
    withdrawn = b"".join(encode_nlri(prefix) for prefix in prefixes)
    return encode_message(2, struct.pack("!H", len(withdrawn)) + withdrawn + b"\x00\x00")


def reject_competing_export(kind, payload):
    """Permit KEEPALIVE and empty EOR UPDATE only; reject every exported NLRI."""
    if kind == 4 and not payload:
        return
    if kind != 2:
        raise BgpError("unexpected BGP message during competing-path check")
    withdrawn, announced = parse_update(payload)
    if withdrawn or announced or payload != bytes(4):
        raise BgpError("EOS exported a route despite the deny-all outbound policy")


def run_competing(role):
    if role not in COMPETING_PEERS:
        raise BgpError("unknown competing peer role")
    peer_ip, eos_ip, local_as, _, path = COMPETING_PEERS[role]
    # Both links reach the same router ID, even though the TCP addresses differ.
    with connect_peer(peer_ip=peer_ip, eos_ip=eos_ip) as conn:
        establish(conn, local_as=local_as, peer_ip=peer_ip)
        event("ready")
        next_keepalive = time.monotonic() + 20
        while True:
            now = time.monotonic()
            if now >= next_keepalive:
                conn.sendall(encode_message(4))
                next_keepalive = now + 20
            ready, _, _ = select.select([conn, sys.stdin], [], [], 0.5)
            if conn in ready:
                kind, payload = recv_message(conn)
                reject_competing_export(kind, payload)
            if sys.stdin not in ready:
                continue
            command = sys.stdin.readline().strip()
            if command == "ABORT":
                raise BgpError("orchestrator aborted the competing-path check")
            if command == "ANNOUNCE":
                conn.sendall(competing_update(COMPETING_PREFIXES, path, peer_ip))
                event("announced")
            elif command == "WITHDRAW":
                conn.sendall(competing_withdrawal(COMPETING_PREFIXES))
                event("withdrawn")
            elif command == "CHECK":
                # Check any already queued UPDATEs before acknowledging.
                while select.select([conn], [], [], 0)[0]:
                    kind, payload = recv_message(conn)
                    reject_competing_export(kind, payload)
                event("checked")
            elif command == "FINISH":
                event("completed")
                return 0
            else:
                raise BgpError("unexpected competing-path control")
