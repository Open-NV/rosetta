"""Operate on the two fixed boot inputs of a fresh, private cEOS lab guest only."""

import os
import stat
import sys
from pathlib import Path

STATES = {
    "factory": (b"DISABLE=True\n", None),
    "false": (b"DISABLE=False\n", None),
    "absent": (None, None),
    "saved": (None, b"hostname ROSETTA-ZTP-SAVED\n!\n"),
}


def inputs(flash):
    if flash.is_symlink() or not flash.is_dir():
        raise ValueError("Unexpected flash directory")
    result = []
    for name in ("zerotouch-config", "startup-config"):
        file = flash / name
        try:
            info = file.lstat()
        except FileNotFoundError:
            result.append(None)
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 128:
            raise ValueError("Unexpected boot file")
        result.append(file.read_bytes())
    return tuple(result)


def stage(flash, current, following):
    if inputs(flash) != STATES[current]:
        raise ValueError("Boot inputs changed")
    if following == current:
        return
    if (current, following) not in {("factory", "false"), ("false", "absent"), ("absent", "saved")}:
        raise ValueError("Unexpected transition")
    os.umask(0o077)
    flag = flash / "zerotouch-config"
    if current in {"factory", "false"}:
        flag.unlink()
    for name, data in zip(("zerotouch-config", "startup-config"), STATES[following]):
        if data is not None:
            with (flash / name).open("xb") as stream:
                stream.write(data)
    if inputs(flash) != STATES[following]:
        raise ValueError("Staged boot inputs differ")


if __name__ == "__main__":
    if not Path("/.dockerenv").is_file() or os.getenv("ROSETTA_EOS_ZTP") != "1":
        raise SystemExit("Expected the isolated ZTP guest")
    stage(Path("/mnt/flash"), *sys.argv[1:])
