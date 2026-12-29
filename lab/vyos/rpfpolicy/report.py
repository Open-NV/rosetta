"""Use the shared transit decoder with a family-specific policy matrix."""

from __future__ import annotations

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab.vyos.rpfpolicy import bundle, probe
from lab.vyos.urpf import report


def decode(progress, code):
    return report.decode(progress, code, plan=probe, pack=bundle)


if __name__ == "__main__":
    raise SystemExit(report.main(plan=probe, pack=bundle))
