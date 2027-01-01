"""Connect two isolated lab veths over Docker pipes. Never use a host network interface."""

import ipaddress
import os
import select
import subprocess
import threading
import time
from collections import Counter
from contextlib import contextmanager

from lab.extranet.sonic import require, source
from lab.extranet.wire import classify


def offers(frame):
    """Inspect only known RIPv2 response entries, without recording packets."""
    size = int.from_bytes(frame[16:18], "big")
    if frame[42] != 2:
        return []
    result = []
    for i in range(46, 14 + size, 20):
        if frame[i : i + 2] != b"\x00\x02":
            continue
        addr = ipaddress.IPv4Address(frame[i + 4 : i + 8])
        mask = ipaddress.IPv4Address(frame[i + 8 : i + 12])
        prefix = str(ipaddress.IPv4Network(f"{addr}/{mask}"))
        metric = int.from_bytes(frame[i + 16 : i + 20], "big")
        require(1 <= metric <= 16)
        if metric < 16:
            result.append(prefix)
    return result


class Cable:
    def __init__(self, workers):
        self.workers = workers
        self.counts = {s: Counter() for s in workers}
        self.prefixes = {s: Counter() for s in workers}
        self.failure = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._relay, daemon=True)

    def _relay(self):
        inputs = {w.stdout: s for s, w in self.workers.items()}
        pending = {s: b"" for s in self.workers}
        try:
            while not self.stop.is_set():
                ready, _, _ = select.select(list(inputs), [], [], 0.1)
                for pipe in ready:
                    s = inputs[pipe]
                    target = "sonic" if s == "eos" else "eos"
                    data = os.read(pipe.fileno(), 4096)
                    require(data)
                    pending[s] += data
                    while b"\n" in pending[s]:
                        line, pending[s] = pending[s].split(b"\n", 1)
                        frame = bytes.fromhex(line.decode("ascii"))
                        kind = classify(frame, s)
                        require(kind and frame.hex().encode() == line)
                        self.counts[s][kind] += 1
                        require(sum(self.counts[s].values()) < 512)
                        if kind == "rip":
                            self.prefixes[s].update(offers(frame))
                        self.workers[target].stdin.write(line + b"\n")
                    require(len(pending[s]) <= 3028)
        except Exception as err:
            self.failure = err

    def check(self):
        if self.failure:
            raise RuntimeError("Private lab link stopped") from self.failure
        require(self.thread.is_alive() and all(p.poll() is None for p in self.workers.values()))

    def report(self):
        return {"frames": self.counts, "live_prefixes": self.prefixes}


def ready(p):
    deadline = time.monotonic() + 12
    message = b""
    while len(message) < 6:
        require(select.select([p.stdout], [], [], max(0, deadline - time.monotonic()))[0])
        data = os.read(p.stdout.fileno(), 6 - len(message))
        require(data)
        message += data
    require(message == b"ready\n")


@contextmanager
def connect(eos_worker, sonic_id):
    commands = {
        "eos": [*eos_worker, "eos"],
        "sonic": [
            "docker",
            "exec",
            "-i",
            sonic_id,
            "python3",
            "-I",
            "-c",
            source("wire.py"),
            "sonic",
        ],
    }
    workers = {}
    cable = None
    try:
        for side, cmd in commands.items():
            workers[side] = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0
            )
            ready(workers[side])
        cable = Cable(workers)
        cable.thread.start()
        yield cable
        cable.check()
    finally:
        if cable:
            cable.stop.set()
            cable.thread.join(3)
        for proc in workers.values():
            proc.stdin.close()
        for proc in workers.values():
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
            proc.stdout.close()
    require(not cable.failure and not cable.thread.is_alive())
    require(all(p.returncode == 0 for p in workers.values()))
