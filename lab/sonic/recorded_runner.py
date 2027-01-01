"""Resolve the exact source used for a historical image trial, including in source archives."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Archived from Open-NV/rosetta at a3008510f0725c4147305bc083fe48645ad773ba.
# Later versions of the same probe also support the FPM-only dry run.
_ARCHIVES = {
    # Before isolating the common SonicYang worker for NETCONF startup checks.
    (
        "lab/sonic/feature_schema.py",
        "bc26d3a8e3e838d3c3b43ec9bb47a8049293301ba2f1e49e7dca7bd764d7492c",
    ): "lab/sonic/archive/feature_schema-v1.py.txt",
    (
        "lab/sonic/rip/probe.py",
        "bf4cf83b6d06492b7ae1f6e59301332eba643f8acf4cc97c0208bfde9469592e",
    ): "lab/sonic/rip/archive/probe-v1.py.txt",
}


def runner_path(path, expected):
    return ROOT / _ARCHIVES.get((path, expected), path)
