"""Decode only the three expected exchanges for the exemption candidate."""

import sys
from functools import partial
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.vyos.nat44 import report
from lab.vyos.nat44_exempt import probe

decode = partial(report.decode, spec=probe)
decode_readback = partial(report.decode_readback, spec=probe)

if __name__ == "__main__":
    report.main(probe)
