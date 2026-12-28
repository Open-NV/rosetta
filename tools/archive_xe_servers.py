"""Prepare a new C8000V DHCP/RPKI trial from the runner's verified projections."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from lab.c8000v import replay_servers as replay
from opennv_rosetta import ConfigError

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "fixtures/captures/iosxe"
INPUTS = ("lab/c8000v/servers/dhcp.cfg", "lab/c8000v/servers/rpki.cfg")
METADATA = ("platform", "release", "image", "image_sha512", "source", "emulator")


def _read(folder, name, *, optional=False):
    path = folder / f"c8000v-servers-{name}.txt"
    if path.is_symlink():
        raise ConfigError("Unexpected link in trial directory")
    if optional and not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 4096:
        raise ConfigError("Required projection missing or oversized")
    return path.read_bytes()


def collect(folder: Path, revision: str) -> dict[str, bytes]:
    """Reject inconsistent or partial records before creating any public file."""
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ConfigError("Expected a full Git revision")
    status_bytes = _read(folder, "status")
    status = replay.verify_status(status_bytes)
    split = _read(folder, "rpki-status", optional=True)
    checkpoint = replay.verify_checkpoint_status(split) if split is not None else None
    final_attempt = status == "complete" or status.startswith("final-")
    if final_attempt and checkpoint not in {"complete", "readback-mismatch"}:
        raise ConfigError("Missing independent checkpoint before combined readback")
    if (checkpoint == "readback-timeout") != (status == "rpki-checkpoint-readback-timeout"):
        raise ConfigError("Inconsistent timeout records")
    if (
        checkpoint
        and not final_attempt
        and status
        not in {
            "rpki-checkpoint-readback-timeout",
            "runner-qemu-exit",
            "runner-overall-timeout",
            "runner-terms-prompt",
            "command-timeout",
            "command-error",
        }
    ):
        raise ConfigError("Inconsistent checkpoint order")

    files = {"status.txt": status_bytes}
    if split is not None:
        files["rpki-status.txt"] = split
    counts = {}
    for label, kind, verify in (
        ("baseline", "dhcp-baseline", replay.verify_dhcp),
        ("rpki", "rpki-checkpoint", replay.verify_rpki_checkpoint),
        ("final", "final", replay.verify_final),
    ):
        raw = _read(folder, kind, optional=True)
        counts[label] = 0
        if raw is None:
            continue
        config = verify(raw)
        files[label + ".txt"] = raw
        files[label + "-readback.cfg"] = config.encode("ascii")
        counts[label] = len(config.splitlines())
    if bool(counts["rpki"]) != (checkpoint == "complete") or bool(counts["final"]) != (
        status == "complete"
    ):
        raise ConfigError("Status and verified projections disagree")
    if not counts["baseline"] or status.startswith("base-"):
        raise ConfigError("A verified initial DHCP checkpoint is required")
    # Pin the published hardware and software identity, never paths or guest
    # metadata read from an untrusted transcript.
    prior = json.loads((ARCHIVE / "c8000v-trial-13/result.json").read_text())
    metadata = {key: prior[key] for key in METADATA}
    stamp = (folder / "c8000v-servers-status.txt").stat().st_mtime
    metadata.update(
        runner_commit=revision,
        date_utc=datetime.fromtimestamp(stamp, UTC).date().isoformat(),
        status=status,
        rpki_checkpoint=checkpoint,
        planned_inputs=list(INPUTS),
        evidence="readback" if counts["final"] else "partial-readback",
        verified_lines=counts,
        limitations="Selected configuration lines only. No lease, cache connectivity, origin validation, packet flow or persistence was verified.",
    )
    for path in INPUTS:
        files[Path(path).name] = (ROOT / path).read_bytes()
    files["result.json"] = (json.dumps(metadata, indent=2) + "\n").encode("ascii")
    return files


def archive(folder: Path, number: int, revision: str):
    files = collect(folder, revision)
    if number < 14:
        raise ConfigError("These checkpoint records start with trial 14")
    subprocess.run(["git", "diff", "--quiet", revision, "--", "lab/c8000v"], check=True, cwd=ROOT)
    dest = ARCHIVE / f"c8000v-trial-{number}"
    dest.mkdir(exist_ok=False)
    for name, data in files.items():
        with (dest / name).open("xb") as stream:
            stream.write(data)
    return dest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="Private captures directory")
    cli.add_argument("number", type=int)
    cli.add_argument("--runner-commit", required=True)
    args = cli.parse_args()
    try:
        dest = archive(args.folder, args.number, args.runner_commit)
    except (OSError, ConfigError, subprocess.CalledProcessError):
        cli.error("Archive refused. Check the runner revision, evidence, and unused trial number.")
    print(f"Prepared {dest.relative_to(ROOT)} for local review.")


if __name__ == "__main__":
    main()
