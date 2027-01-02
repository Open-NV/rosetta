"""Fail-closed, guest-local Ethernet relay for the two-router VRRP lab."""

from __future__ import annotations

import inspect
import ipaddress
import re
import select
import subprocess
import threading
import time

VRRP_GROUP = 42
VIP = "192.0.2.100"
PEERS = {"left": ("192.0.2.101", 120), "right": ("192.0.2.97", 110)}
MCAST_IP = "224.0.0.18"
MCAST_MAC = bytes.fromhex("01005e000012")


def checksum(data: bytes) -> int:
    """Return the Internet checksum of an even-padded byte string."""
    if len(data) & 1:
        data += b"\0"
    total = sum(int.from_bytes(data[index : index + 2], "big") for index in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def classify(frame: bytes, side: str) -> bool:
    """Accept only one valid VRRPv2 advertisement for this side's pinned peer."""
    if side not in PEERS or not isinstance(frame, bytes) or len(frame) not in (54, 60):
        return False
    if frame[:14] != MCAST_MAC + bytes.fromhex("00005e00012a0800"):
        return False
    ip = frame[14:]
    if ip[0] != 0x45:
        return False
    total = int.from_bytes(ip[2:4], "big")
    if total != 40 or len(ip) < total or checksum(ip[:20]) != 0:
        return False
    if int.from_bytes(ip[6:8], "big") & 0x3FFF or ip[8] != 255 or ip[9] != 112:
        return False
    src, priority = PEERS[side]
    if (
        ip[12:16] != ipaddress.IPv4Address(src).packed
        or ip[16:20] != ipaddress.IPv4Address(MCAST_IP).packed
    ):
        return False
    vrrp = ip[20:40]
    if (
        vrrp[:2] != bytes((0x21, VRRP_GROUP))
        or vrrp[2] not in (priority, 0)
        or vrrp[3] != 1
        or vrrp[4:6] != b"\0\1"
        or vrrp[12:20] != bytes(8)
    ):
        return False
    if vrrp[8:12] != ipaddress.IPv4Address(VIP).packed or checksum(vrrp) != 0:
        return False
    # Ignore Ethernet padding, but reject non-padding bytes after the IP packet.
    return not any(frame[14 + total :])


CLIENT_MAC = bytes.fromhex("020000000099")
GATEWAY_MAC = bytes.fromhex("00005e00012a")
CLIENT_IP = ipaddress.IPv4Address("192.0.2.99").packed
SINK_IP = ipaddress.IPv4Address("198.51.100.2").packed


def destinations(frame, side):
    """Only the election traffic can cross directly between routers."""
    if classify(frame, side):
        return ("right" if side == "left" else "left",)
    if side not in (*PEERS, "host") or len(frame) < 42:
        return ()
    host = side == "host"
    if host and frame[6:12] != CLIENT_MAC:
        return ()
    if not host and frame[:6] not in (CLIENT_MAC, b"\xff" * 6):
        return ()
    if frame[12:14] == b"\x08\x06":
        arp = frame[14:42]
        if (
            len(frame) not in (42, 60)
            or any(frame[42:])
            or arp[:7] != bytes.fromhex("00010800060400")
            or arp[7] not in (1, 2)
        ):
            return ()
        sender, target = arp[14:18], arp[24:28]
        if host:
            if sender != CLIENT_IP or arp[8:14] != CLIENT_MAC:
                return ()
            if arp[7] == 1 and target == ipaddress.IPv4Address(VIP).packed:
                return ("left", "right")
            if arp[7] == 2:
                return tuple(
                    k for k, (ip, _) in PEERS.items() if target == ipaddress.IPv4Address(ip).packed
                )
        elif target == CLIENT_IP:
            if arp[7] == 1 and sender == ipaddress.IPv4Address(PEERS[side][0]).packed:
                return ("host",)
            if (
                arp[7] == 2
                and sender == ipaddress.IPv4Address(VIP).packed
                and arp[8:14] == GATEWAY_MAC
                and arp[18:24] == CLIENT_MAC
            ):
                return ("host",)
    if frame[12:14] != b"\x08\x00" or len(frame) != 98:
        return ()
    ip = frame[14:]
    if (
        ip[0] != 0x45
        or ip[2:4] != b"\0\x54"
        or ip[9] != 1
        or int.from_bytes(ip[6:8], "big") & 0x3FFF
        or checksum(ip[:20])
        or checksum(ip[20:])
    ):
        return ()
    if host and frame[:6] == GATEWAY_MAC and ip[12:22] == CLIENT_IP + SINK_IP + b"\x08\x00":
        return ("left", "right")
    if not host and frame[:6] == CLIENT_MAC and ip[12:22] == SINK_IP + CLIENT_IP + b"\x00\x00":
        return ("host",)
    return ()


def _worker_source():
    """Build the isolated worker using this module's single packet validator."""
    return "\n".join(
        (
            "import ipaddress, os, select, socket, sys, time",
            f"PEERS={PEERS!r}",
            f"VIP={VIP!r}",
            f"MCAST_IP={MCAST_IP!r}",
            f"MCAST_MAC={MCAST_MAC!r}",
            f"VRRP_GROUP={VRRP_GROUP!r}",
            f"CLIENT_MAC={CLIENT_MAC!r}",
            f"GATEWAY_MAC={GATEWAY_MAC!r}",
            f"CLIENT_IP={CLIENT_IP!r}",
            f"SINK_IP={SINK_IP!r}",
            inspect.getsource(checksum),
            inspect.getsource(classify),
            inspect.getsource(destinations),
            """SIDE=sys.argv[1]
if not os.path.exists("/.dockerenv"): raise RuntimeError("guest required")
with socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3)) as s:
    s.bind(("switch0" if SIDE=="host" else "labdata0",0)); print("ready",flush=True); deadline=time.monotonic()+240; pending=b""
    while time.monotonic()<deadline:
        rr,_,_=select.select([0,s],[],[],1)
        if s in rr:
            f,addr=s.recvfrom(2048)
            if addr[2]!=socket.PACKET_OUTGOING and destinations(f,SIDE): print(f.hex(),flush=True)
        if 0 in rr:
            data=os.read(0,4096)
            if not data: break
            pending+=data
            while b"\\n" in pending:
                line,pending=pending.split(b"\\n",1)
                f=bytes.fromhex(line.decode("ascii"))
                if not any(SIDE in destinations(f,src) for src in (*PEERS,"host") if src!=SIDE) or s.send(f)!=len(f): raise ValueError("unexpected relay frame")
            if len(pending)>3028: raise ValueError("unterminated relay frame")
    else: raise TimeoutError("VRRP relay expired")
""",
        )
    )


class Wire:
    """Relay the election and isolate one test host from all other traffic."""

    def __init__(self, left_cid: str, right_cid: str):
        for cid in (left_cid, right_cid):
            if not isinstance(cid, str) or not re.fullmatch(r"[a-f0-9]{64}", cid):
                raise ValueError("invalid container id")
        if left_cid == right_cid:
            raise ValueError("wire endpoints must be distinct")
        self.cids = {"left": left_cid, "right": right_cid, "host": left_cid}
        self._returned = {"left": 0, "right": 0}
        self.processes = {}
        self._counts = {"left": 0, "right": 0}
        self._lock = threading.Lock()
        self._failure = None
        self._threads = []
        self._closed = False

    def __enter__(self):
        deadline = time.monotonic() + 15
        try:
            for side, cid in self.cids.items():
                proc = subprocess.Popen(
                    [
                        "docker",
                        "exec",
                        "-i",
                        cid,
                        "ip",
                        "netns",
                        "exec",
                        "rosetta-client",
                        "python3",
                        "-I",
                        "-u",
                        "-c",
                        _worker_source(),
                        side,
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                )
                self.processes[side] = proc
            for side, proc in self.processes.items():
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([proc.stdout], [], [], remaining)[0]:
                    raise TimeoutError("VRRP worker startup timed out")
                if proc.stdout.readline() != b"ready\n":
                    raise RuntimeError("VRRP worker failed startup")
            for side in self.cids:
                thread = threading.Thread(target=self._relay, args=(side,), daemon=True)
                thread.start()
                self._threads.append(thread)
            return self
        except BaseException:
            self.close()
            raise

    def _fail(self, exc):
        with self._lock:
            if self._failure is None:
                self._failure = exc

    def _relay(self, side):
        proc = self.processes[side]
        try:
            while True:
                line = proc.stdout.readline()
                if not line:
                    if self._closed:
                        return
                    raise RuntimeError(f"{side} VRRP worker exited")
                if len(line) > 3030 or not line.endswith(b"\n"):
                    raise ValueError("malformed worker output")
                try:
                    frame = bytes.fromhex(line[:-1].decode("ascii"))
                except (ValueError, UnicodeError) as exc:
                    raise ValueError("malformed worker frame") from exc
                targets = destinations(frame, side)
                if not targets:
                    raise ValueError("worker emitted a frame outside the lab allowlist")
                with self._lock:
                    for name in targets:
                        target = self.processes[name]
                        if target.stdin.write(line) != len(line):
                            raise RuntimeError("short frame write")
                    if classify(frame, side) and frame[36] != 0:
                        self._counts[side] += 1
                    elif targets == ("host",) and frame[12:14] == b"\x08\x00":
                        self._returned[side] += 1
        except BaseException as exc:
            self._fail(exc)

    def returned(self):
        with self._lock:
            return dict(self._returned)

    def counts(self):
        with self._lock:
            if self._failure is not None:
                raise RuntimeError("VRRP wire failed") from self._failure
            for proc in self.processes.values():
                if proc.poll() is not None:
                    raise RuntimeError("VRRP worker exited")
            return dict(self._counts)

    def close(self):
        if self._closed:
            return
        self._closed = True
        for proc in self.processes.values():
            if proc.stdin:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
        for proc in self.processes.values():
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
            for stream in (proc.stdout, proc.stderr):
                if stream:
                    stream.close()

        for thread in self._threads:
            thread.join(timeout=2)
            if thread.is_alive():
                raise RuntimeError("VRRP relay did not stop")

    def __exit__(self, exc_type, exc, tb):
        self.close()
        if exc is None:
            with self._lock:
                failure = self._failure
            if failure is not None:
                raise RuntimeError("VRRP wire failed") from failure
        return False
