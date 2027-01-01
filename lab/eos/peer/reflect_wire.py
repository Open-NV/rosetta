"""Fixed two-client iBGP route-reflector check for the isolated cEOS lab.

The lab runner concatenates this file after ``peer_worker.py`` and calls
``reflect_main``.  Importing it locally uses the same wire primitives from
``peer_worker`` so its parsers can be unit tested without a guest.
"""

import ipaddress
import json
import select
import socket
import struct
import time

if __name__ == "__main__" and "parse_open" in globals():
    _parse_open = globals()["parse_open"]
else:
    from lab.eos.peer.peer_worker import BgpError, encode_message, make_open, recv_message
    from lab.eos.peer.peer_worker import parse_open as _parse_open

REFLECTOR_IP = "192.0.2.101"
CLIENT_A = "192.0.2.102"
CLIENT_B = "192.0.2.99"
REFLECTOR_AS = 64512
ROUTES = ((CLIENT_A, CLIENT_B, "203.0.113.0/24"), (CLIENT_B, CLIENT_A, "198.51.100.0/24"))


def _fail(message: str) -> None:
    raise BgpError(message)


def _parse_attributes(data: bytes) -> dict[int, tuple[int, bytes]]:
    result: dict[int, tuple[int, bytes]] = {}
    offset = 0
    while offset < len(data):
        if len(data) - offset < 3:
            _fail("truncated reflected path attribute")
        flags, kind = data[offset], data[offset + 1]
        offset += 2
        if flags & 0x10:
            if len(data) - offset < 2:
                _fail("truncated extended attribute length")
            length = struct.unpack("!H", data[offset : offset + 2])[0]
            offset += 2
        else:
            length = data[offset]
            offset += 1
        if len(data) - offset < length or kind in result:
            _fail("invalid or duplicate reflected path attribute")
        result[kind] = (flags, data[offset : offset + length])
        offset += length
    return result


def parse_reflected_update(
    payload: bytes, *, prefix: str, originator: str, next_hop: str
) -> dict[str, object]:
    """Validate exactly one fixed route announcement or its withdrawal.

    Returns normalized observed attributes for an announcement, or a withdrawal
    event. Other UPDATE contents, extra NLRI, or unexpected attributes fail.
    """
    if len(payload) < 4:
        _fail("truncated reflector UPDATE")
    withdrawn_len = struct.unpack("!H", payload[:2])[0]
    if len(payload) < 2 + withdrawn_len + 2:
        _fail("invalid reflector withdrawal length")
    withdrawn_data = payload[2 : 2 + withdrawn_len]
    attr_pos = 2 + withdrawn_len
    attr_len = struct.unpack("!H", payload[attr_pos : attr_pos + 2])[0]
    nlri_pos = attr_pos + 2 + attr_len
    if len(payload) < nlri_pos:
        _fail("invalid reflector attribute length")
    withdrawn = _decode_single_nlri(withdrawn_data)
    announced = _decode_single_nlri(payload[nlri_pos:])
    expected = str(ipaddress.IPv4Network(prefix, strict=True))
    if withdrawn and withdrawn != [expected]:
        _fail("unexpected reflected withdrawal")
    if announced:
        if withdrawn or announced != [expected]:
            _fail("unexpected reflected announcement")
        attrs = _parse_attributes(payload[attr_pos + 2 : nlri_pos])
        required = {1, 2, 3, 5, 9, 10}
        if set(attrs) != required:
            _fail("reflected route attributes were incomplete or unexpected")
        expected_flags = {1: 0x40, 2: 0x40, 3: 0x40, 5: 0x40, 9: 0x80, 10: 0x80}
        if any(attrs[kind][0] & ~0x10 != flags for kind, flags in expected_flags.items()):
            _fail("reflected route has invalid path-attribute flags")
        values = {kind: value for kind, (_flags, value) in attrs.items()}
        if values[1] != b"\x00" or values[2] != b"":
            _fail("reflected route changed ORIGIN or AS_PATH")
        if values[3] != ipaddress.IPv4Address(next_hop).packed:
            _fail("reflected route changed NEXT_HOP")
        if values[5] != struct.pack("!I", 100):
            _fail("reflected route changed LOCAL_PREF")
        if values[9] != ipaddress.IPv4Address(originator).packed:
            _fail("reflected route has an unexpected ORIGINATOR_ID")
        cluster_data = values[10]
        if len(cluster_data) != 4 or cluster_data != ipaddress.IPv4Address(REFLECTOR_IP).packed:
            _fail("reflected route has an unexpected CLUSTER_LIST")
        return {
            "event": "announcement",
            "originator_id": str(ipaddress.IPv4Address(values[9])),
            "cluster_list": [
                str(ipaddress.IPv4Address(cluster_data[index : index + 4]))
                for index in range(0, len(cluster_data), 4)
            ],
            "next_hop": str(ipaddress.IPv4Address(values[3])),
            "local_pref": struct.unpack("!I", values[5])[0],
        }
    if withdrawn:
        if attr_len or nlri_pos != len(payload):
            _fail("withdrawal carried unexpected path attributes or NLRI")
        return {"event": "withdrawal"}
    _fail("empty reflector UPDATE")


def _decode_single_nlri(data: bytes) -> list[str]:
    if not data:
        return []
    if len(data) < 1:
        _fail("truncated reflector NLRI")
    plen = data[0]
    octets = (plen + 7) // 8
    if plen > 32 or len(data) != 1 + octets:
        _fail("unexpected reflector NLRI shape")
    packed = data[1:] + bytes(4 - octets)
    return [str(ipaddress.IPv4Network((ipaddress.IPv4Address(packed), plen), strict=False))]


def _announce(prefix: str, next_hop: str) -> bytes:
    attrs = b"".join(
        (
            b"\x40\x01\x01\x00",  # ORIGIN IGP
            b"\x40\x02\x00",  # empty iBGP AS_PATH
            b"\x40\x03\x04" + ipaddress.IPv4Address(next_hop).packed,
            b"\x40\x05\x04\x00\x00\x00\x64",  # LOCAL_PREF 100
        )
    )
    payload = b"\x00\x00" + struct.pack("!H", len(attrs)) + attrs
    return encode_message(2, payload + _nlri(prefix))


def _withdraw(prefix: str) -> bytes:
    withdrawn = _nlri(prefix)
    return encode_message(2, struct.pack("!H", len(withdrawn)) + withdrawn + b"\x00\x00")


def _nlri(prefix: str) -> bytes:
    network = ipaddress.IPv4Network(prefix, strict=True)
    count = (network.prefixlen + 7) // 8
    return bytes((network.prefixlen,)) + network.network_address.packed[:count]


def establish_reflector_client(sock: socket.socket, source_ip: str) -> None:
    """Finish a pinned iBGP session to the fixed reflector."""
    sock.sendall(make_open(REFLECTOR_AS, source_ip))
    kind, payload = recv_message(sock)
    if kind != 1:
        _fail("reflector did not start with OPEN")
    remote_as, _hold, remote_id = _parse_open(payload)
    if remote_as != REFLECTOR_AS or remote_id != REFLECTOR_IP:
        _fail("reflector OPEN did not match pinned identity")
    sock.sendall(encode_message(4))
    while True:
        kind, _ = recv_message(sock)
        if kind == 4:
            return
        if kind == 3:
            _fail("reflector rejected OPEN")
        _fail("unexpected message while establishing reflector session")


def _connect(source: str, deadline: float) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(max(0.1, deadline - time.monotonic()))
    try:
        sock.bind((source, 0))
        sock.connect((REFLECTOR_IP, 179))
        return sock
    except OSError as exc:
        sock.close()
        raise BgpError("could not connect pinned reflector client") from exc


def _receive_route(
    receiver: socket.socket,
    sender: socket.socket,
    deadline: float,
    prefix: str,
    origin: str,
    hop: str,
    withdraw: bool,
) -> dict[str, object]:
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            _fail("reflector route observation timed out")
        readable, _, _ = select.select([receiver, sender], [], [], remaining)
        if not readable:
            _fail("reflector route observation timed out")
        current = receiver if receiver in readable else sender
        current.settimeout(max(0.1, deadline - time.monotonic()))
        kind, payload = recv_message(current)
        if kind == 4:
            continue
        if kind == 2 and payload == b"\x00\x00\x00\x00":
            continue
        if current is sender or kind != 2:
            _fail("unexpected reflector message or route back to sender")
        observed = parse_reflected_update(payload, prefix=prefix, originator=origin, next_hop=hop)
        if observed["event"] != ("withdrawal" if withdraw else "announcement"):
            _fail("unexpected order of reflector updates")
        return observed


def reflect_main() -> int:
    """Run the finite, fixed two-client reflection and withdrawal scenario."""
    deadline = time.monotonic() + 90
    stage = "connect"
    try:
        with _connect(CLIENT_A, deadline) as client_a, _connect(CLIENT_B, deadline) as client_b:
            stage = "establish"
            establish_reflector_client(client_a, CLIENT_A)
            establish_reflector_client(client_b, CLIENT_B)
            clients = {CLIENT_A: client_a, CLIENT_B: client_b}
            results = []
            for sender, receiver, prefix in ROUTES:
                stage = "announce"
                clients[sender].sendall(_announce(prefix, sender))
                observed = _receive_route(
                    clients[receiver], clients[sender], deadline, prefix, sender, sender, False
                )
                stage = "withdraw"
                clients[sender].sendall(_withdraw(prefix))
                _receive_route(
                    clients[receiver], clients[sender], deadline, prefix, sender, sender, True
                )
                results.append(
                    {
                        "from": sender,
                        "to": receiver,
                        "prefix": prefix,
                        "originator_id": observed["originator_id"],
                        "cluster_list": observed["cluster_list"],
                        "next_hop": observed["next_hop"],
                        "local_pref": observed["local_pref"],
                        "withdrawal": True,
                    }
                )
            print(
                json.dumps(
                    {"status": "ok", "sessions": [CLIENT_A, CLIENT_B], "reflections": results},
                    separators=(",", ":"),
                ),
                flush=True,
            )
            return 0
    except Exception as error:
        import sys
        import traceback

        # Only fixed stage, exception class and worker line. No peer content.
        frames = traceback.extract_tb(error.__traceback__)
        where = frames[-2] if len(frames) > 1 and frames[-1].name == "_fail" else frames[-1]
        print(
            f"ERROR reflector_{stage}_failed {type(error).__name__} {where.lineno}",
            file=sys.stderr,
            flush=True,
        )
        return 1
