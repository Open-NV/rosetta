"""Decode the ten fixed TCP and UDP checks only for the pinned guest archive."""

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.vyos.nat44 import report
from lab.vyos.nat44_ports import bundle, probe

if __name__ == "__main__":
    report.main(probe, bundle.archive())
