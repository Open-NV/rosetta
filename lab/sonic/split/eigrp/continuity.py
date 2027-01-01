"""Measure loopback reachability across a guest route change."""

import re
import signal
import subprocess
import time
from contextlib import contextmanager

_SUMMARY = re.compile(r"(\d+) packets transmitted,\s*(\d+) received")


@contextmanager
def monitor(lab, report):
    """Run one quiet loopback ping per side until the caller's change completes."""
    addresses = {"red": ("192.0.2.1", "192.0.2.2"), "blue": ("192.0.2.2", "192.0.2.1")}
    processes = {}
    started = {}
    try:
        for side, (source, target) in addresses.items():
            started[side] = time.monotonic()
            processes[side] = subprocess.Popen(
                [
                    *lab.ns[side],
                    "ping",
                    "-n",
                    "-q",
                    "-i",
                    "0.2",
                    "-I",
                    source,
                    target,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        yield
    finally:
        results = {}
        for side, proc in processes.items():
            running = proc.poll() is None
            if running:
                proc.send_signal(signal.SIGINT)
            try:
                stdout, _ = proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    stdout, _ = proc.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    stdout, _ = proc.communicate()
            match = _SUMMARY.search(stdout)
            results[side] = {
                "running_at_stop": running,
                "sent": int(match.group(1)) if match else 0,
                "received": int(match.group(2)) if match else 0,
                "elapsed_ms": round((time.monotonic() - started[side]) * 1000),
            }
        report["continuity"] = results
