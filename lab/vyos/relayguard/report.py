"""Validate and export bounded DHCP relay guard trial evidence."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import bundle
except ImportError:  # Executed directly by the guest launcher.
    import bundle

LAB = Path(__file__).resolve().parent
PHASES = {
    "forward": (2, 3),
    "discard": (2, 0),
    "restore": (2, 3),
}
FAILURES = frozenset(
    {
        "preflight",
        "configure",
        "commit",
        "readback",
        "topology",
        "server",
        "client",
        "observation",
        "cleanup",
        "internal",
        "sudo",
        "copy",
        "digest",
        "sudo_timeout",
        "copy_timeout",
        "digest_timeout",
    }
)
CANDIDATE_SHA256 = {
    "forward": "1e7bad043d3de45da680c5408e4be3acdcbf14f97c69fe528fa1d539bd28a5ca",
    "discard": "ce2021782e73188fc5ea62dafd19bf2d632b61121a5da5da05af6fc8772e8a70",
}
ISO = {
    "name": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
    "sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
    "signature_verified": True,
}
CONTAINER = {"network": "none", "cpus": 1, "memory_gib": 3}
GUEST = {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"}
READBACK_RE = re.compile(r"(?:0|[1-9][0-9]{0,2})(?:,(?:0|[1-9][0-9]{0,2})){5}\Z")
OBSERVED_RE = re.compile(r"observed (forward|discard|restore) ([0-2]) ([0-3])\Z")


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def candidate_bytes(phase: str) -> bytes:
    if phase == "restore":
        phase = "forward"
    if phase not in CANDIDATE_SHA256:
        raise ValueError("Unknown candidate phase")
    path = LAB / f"{phase}.set"
    value = path.read_bytes()
    if digest_bytes(value) != CANDIDATE_SHA256[phase]:
        raise ValueError("Unexpected relay guard candidate")
    rows = value.decode("ascii").splitlines()
    if len(rows) != 6 or any(not row.startswith("set ") for row in rows):
        raise ValueError("Invalid relay guard candidate")
    expected = tuple(tuple(shlex.split(row)) for row in rows)
    if any(len(words) < 2 for words in expected):
        raise ValueError("Invalid relay guard command")
    return value


def decode_readback(phase: str, value: str) -> str:
    commands = candidate_bytes(phase).decode("ascii").splitlines()
    masks = value.split(",")
    if len(masks) != len(commands) or not READBACK_RE.fullmatch(value):
        raise ValueError("Invalid readback mask")
    output = []
    for line, mask_text in zip(commands, masks, strict=True):
        words = line.split()
        mask = int(mask_text)
        if mask >= 1 << len(words):
            raise ValueError("Invalid readback position")
        output.append(
            " ".join(f"'{word}'" if mask & (1 << i) else word for i, word in enumerate(words))
        )
    return "\n".join(output) + "\n"


def _expected_observation(index: int) -> tuple[int, int]:
    return tuple(PHASES.values())[index]


def decode_progress(text: str, sha: str, code: int) -> dict:
    if (
        not re.fullmatch(r"[0-9a-f]{64}", sha)
        or type(code) is not int
        or code < 0
        or not text.isascii()
        or len(text) > 2048
    ):
        raise ValueError("Invalid relay guard evidence")
    lines = text.splitlines()
    preamble = ["start " + sha, "login", "shell", "verified", "started"]
    if lines[:1] != preamble[:1]:
        raise ValueError("Wrong probe")

    position = 1
    last_step = "start"
    for step in preamble[1:]:
        if position >= len(lines) or lines[position] != step:
            break
        position += 1
        last_step = step

    readbacks: dict[str, str] = {}
    steps = []
    phase_names = tuple(PHASES)
    for index, phase in enumerate(phase_names) if last_step == "started" else ():
        if position >= len(lines):
            break
        prefix = f"readback {phase} "
        if not lines[position].startswith(prefix):
            break
        mask = lines[position][len(prefix) :]
        readback = decode_readback(phase, mask)
        readbacks[phase] = readback
        position += 1
        last_step = f"readback_{phase}"
        if position >= len(lines):
            break
        match = OBSERVED_RE.fullmatch(lines[position])
        if not match or match.group(1) != phase:
            break
        control, relayed = int(match.group(2)), int(match.group(3))
        position += 1
        last_step = f"observed_{phase}"
        steps.append(
            {
                "phase": phase,
                "untagged_requests": control,
                "option_82_requests": relayed,
                "readback_sha256": digest_bytes(readback.encode("ascii")),
            }
        )

    tail = lines[position:]
    failure = None
    if tail and tail[-1].startswith("fail "):
        if code == 0 or len(tail) != 1 or tail[0][5:] not in FAILURES:
            raise ValueError("Invalid failure marker")
        failure = tail[0][5:]
        last_step = "fail"
    elif tail:
        if tail == ["cleanup", "exit 0"] and code == 0:
            last_step = "complete"
        else:
            raise ValueError("Unexpected relay guard progress")

    full = (
        last_step == "complete"
        and len(steps) == len(PHASES)
        and tuple((step["untagged_requests"], step["option_82_requests"]) for step in steps)
        == tuple(PHASES.values())
    )
    if code == 0 and not full:
        raise ValueError("Missing complete relay guard trial")
    if code != 0 and failure is None:
        failure = "incomplete"

    # Completed observations before a failure must match the phase contract. The
    # final observation may report bounded partial counts to preserve failure evidence.
    if code != 0 and steps:
        for index, step in enumerate(steps if len(readbacks) > len(steps) else steps[:-1]):
            if (step["untagged_requests"], step["option_82_requests"]) != _expected_observation(
                index
            ):
                raise ValueError("Invalid earlier observation")

    metrics = {}
    for step in steps:
        phase = step["phase"]
        metrics[f"{phase}_untagged_requests"] = step["untagged_requests"]
        metrics[f"{phase}_option_82_requests"] = step["option_82_requests"]
    status = "pass" if full else "fail"
    return {
        "status": status,
        "reason": None if full else failure,
        "last_step": last_step,
        "metrics": metrics,
        "steps": steps,
        "readbacks": readbacks,
    }


def build_report(scratch: Path, code: int) -> dict:
    source = bundle.guest_source()
    if not isinstance(source, bytes) or digest(scratch / "probe.py") != digest_bytes(source):
        raise ValueError("Probe changed")
    sha = digest_bytes(source)
    progress = scratch / "progress"
    if not 0 < progress.stat().st_size <= 2048:
        raise ValueError("Progress length outside bound")
    decoded = decode_progress(progress.read_text(encoding="ascii"), sha, code)
    readbacks = decoded.pop("readbacks")
    steps = decoded["steps"]
    candidates = {phase: digest_bytes(candidate_bytes(phase)) for phase in ("forward", "discard")}
    return {
        "schema": "opennv-vyos-dhcp-relay-guard/v1",
        **decoded,
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "probe_sha256": sha,
        "candidate_sha256": candidates,
        "iso": ISO,
        "container": CONTAINER,
        "guest": GUEST,
        "steps": steps,
        "readbacks": readbacks,
        "configuration_restored": any(step["phase"] == "restore" for step in steps),
        "host_network_or_uplink_used": False,
        "physical_forwarding_asserted": False,
    }


def main() -> int:
    if len(sys.argv) != 4:
        return 2
    try:
        scratch, out = map(Path, sys.argv[1:3])
        result = build_report(scratch, int(sys.argv[3]))
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        out.chmod(0o700)
        readbacks = result.pop("readbacks")
        for phase, readback in readbacks.items():
            phase_dir = out / phase
            phase_dir.mkdir(mode=0o700)
            phase_dir.chmod(0o700)
            with (phase_dir / "candidate.set").open("x", encoding="ascii") as file:
                file.write(candidate_bytes(phase).decode("ascii"))
            with (phase_dir / "running-readback.set").open("x", encoding="ascii") as file:
                file.write(readback)
        with (out / "trial.json").open("x", encoding="ascii") as file:
            json.dump(result, file, sort_keys=True, indent=2)
            file.write("\n")
        print("Relay guard trial", result["status"])
        return 0 if result["status"] == "pass" else 1
    except (OSError, ValueError, TypeError):
        print("Relay guard evidence invalid or incomplete", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
