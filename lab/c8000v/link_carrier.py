"""Change only the first isolated QEMU link on this lab router."""

import json
import socket


def carrier(direction):
    """Only the isolated router's first backend can change, through a private Unix socket."""
    if direction not in ("up", "down"):
        raise ValueError("invalid carrier state")
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(4)
        sock.connect("/tmp/rosetta-link.sock")
        with sock.makefile("rb") as handle:
            if "QMP" not in json.loads(handle.readline()):
                raise RuntimeError("missing QEMU greeting")
            for request in (
                {"execute": "qmp_capabilities"},
                {
                    "execute": "set_link",
                    "arguments": {"name": "isolated0", "up": direction == "up"},
                },
            ):
                sock.sendall(json.dumps(request).encode() + b"\r\n")
                while True:
                    reply = json.loads(handle.readline())
                    if "event" not in reply:
                        break
                if reply.get("return") != {}:
                    raise RuntimeError("carrier control failed")
