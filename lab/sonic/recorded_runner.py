"""Resolve the exact source used for a historical image trial, including in source archives."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Archived from Open-NV/rosetta at a3008510f0725c4147305bc083fe48645ad773ba.
# Later versions of the same probe also support the FPM-only dry run.
_ARCHIVES = {
    (
        "lab/sonic/rip/probe.py",
        "bf4cf83b6d06492b7ae1f6e59301332eba643f8acf4cc97c0208bfde9469592e",
    ): "lab/sonic/rip/archive/probe-v1.py.txt",
}


def runner_path(path, expected):
    return ROOT / _ARCHIVES.get((path, expected), path)
