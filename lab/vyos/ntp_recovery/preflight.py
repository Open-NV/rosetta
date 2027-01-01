"""Limit the recovery experiment to one timestamp subtree on a disposable guest."""

import hashlib
from pathlib import Path

from opennv_rosetta.vyos_paths import require_valid

DIGEST = "c49cf2200c3f98596d9ef2b9bd67be3fea0ab9946669f1efeb0884399f895ab5"
STAGES = {
    "eth0": (0, 0),
    "remove-eth0": (1, 1),
    "none": (2, 2),
    "remove-none": (3, 3),
    "wildcard": (4, 4),
    "remove-wildcard": (5, 5),
}


def inputs():
    raw = Path(__file__).with_name("candidate.set").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected timestamp recovery commands")
    lines = raw.decode("ascii").splitlines()
    if lines[1::2] != ["delete service ntp timestamp"] * 3:
        raise ValueError("Unexpected timestamp removal")
    for row in lines[::2]:
        require_valid(row)
    return lines


if __name__ == "__main__":
    inputs()
