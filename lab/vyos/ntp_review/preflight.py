"""Admit only the fixed NTP trial, including the intentional dependency error."""

import hashlib
from pathlib import Path

from opennv_rosetta.vyos_paths import require_valid

DIGEST = "c6934b77a0f24182ffd568f7f0e8dbcc47473db5da55bb53d244f81ac2e25bc1"
STAGES = {
    "missing-transport": (0, 0),
    "transport": (1, 8),
    "servers": (9, 12),
    "clock": (13, 16),
    "bind": (17, 18),
    "timestamp": (19, 19),
    "rx-none": (20, 20),
    "rx-ptp": (21, 21),
    "rx-ntp": (22, 22),
    "rx-all": (23, 23),
}


def inputs():
    raw = Path(__file__).with_name("candidate.set").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected NTP lab input")
    lines = raw.decode("ascii").splitlines()
    if len(lines) != 24 or any(not row.startswith("set service ntp ") for row in lines):
        raise ValueError("Unexpected NTP command")
    for row in lines:
        if len(require_valid(row).commands) != 1:
            raise ValueError("Unexpected NTP path")
    return lines


if __name__ == "__main__":
    inputs()
