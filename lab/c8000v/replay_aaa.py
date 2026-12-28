"""Verify a fixed, credential-free AAA endpoint projection from C8000V."""

import hashlib
from pathlib import Path

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).resolve().parent
PLAN = "82c565d14d64b8b9e2e7c0a7820dab566ffbd31dee5ce8f607283168ff7e5676"
INPUT = "C8000V AAA endpoint projection v1"
EXPECTED = [
    "tacacs server LAB-TAC1",
    " address ipv4 192.0.2.41",
    " port 149",
    " timeout 7",
    " single-connection",
    "tacacs server LAB-TAC2",
    " address ipv4 192.0.2.42",
    " port 149",
    " timeout 9",
    " single-connection",
    "radius server LAB-RAD1",
    " address ipv4 192.0.2.51 auth-port 1812 acct-port 1813",
    "radius server LAB-RAD2",
    " address ipv4 192.0.2.52 auth-port 1814 acct-port 1815",
    "aaa group server tacacs+ LAB-TAC",
    " server name LAB-TAC2",
    " server name LAB-TAC1",
    "aaa group server radius LAB-RAD",
    " server name LAB-RAD2",
    " server name LAB-RAD1",
]
COMMANDS = (ROOT / "aaa.cfg").read_text("ascii").splitlines()
STATUSES = {
    "accepted",
    "rejected-invalid-input",
    "rejected-incomplete-command",
    "rejected-ambiguous-command",
    "rejected-command-error",
    "skipped-parent-rejected",
}


MODEL_PLAN = "add800e1cc76ccc85fc6a154e780fcd6a7c6f6324fb16c55d5b06607e1d6dd04"


def verify(raw: bytes, *, model: bool = False) -> str:
    if (
        len(raw) > 4096
        or not raw.endswith(b"\n")
        or any(b != 10 and not 32 <= b <= 126 for b in raw)
    ):
        raise ConfigError("Invalid AAA artifact encoding")
    if hashlib.sha256((ROOT / "aaa.cfg").read_bytes()).hexdigest() != PLAN:
        raise ConfigError("Unexpected fixed AAA plan")
    lines = raw.decode("ascii").splitlines()
    if model:
        if hashlib.sha256((ROOT / "aaa-new-model.cfg").read_bytes()).hexdigest() != MODEL_PLAN:
            raise ConfigError("Unexpected fixed AAA model precondition")
        if lines[:2] != ["C8000V AAA endpoint projection v2", f"model-enabled {MODEL_PLAN}"]:
            raise ConfigError("Missing explicit AAA model confirmation")
        lines[:2] = [INPUT]
    expected_count = 4 + len(COMMANDS) + len(EXPECTED)
    if len(lines) != expected_count or lines[:3] != [INPUT, f"plan {PLAN}", "baseline clear"]:
        raise ConfigError("Unexpected AAA evidence shape")
    try:
        unmodeled = int(lines[3].split(" ", 1)[1])
    except (ValueError, IndexError):
        raise ConfigError("Invalid AAA unmodeled count") from None
    if lines[3] != f"unmodeled {unmodeled}" or not 0 <= unmodeled <= 1000:
        raise ConfigError("Invalid AAA unmodeled count")

    outcomes = []
    parent_ok = True
    for index, (command, line) in enumerate(
        zip(COMMANDS, lines[4 : 4 + len(COMMANDS)], strict=True), 1
    ):
        status = line.removeprefix(f"command-{index:02d} ")
        if status not in STATUSES or line != f"command-{index:02d} {status}":
            raise ConfigError("Unknown AAA command outcome")
        top = not command[:1].isspace()
        if command.strip() == "exit":
            if status == "skipped-parent-rejected":
                if parent_ok:
                    raise ConfigError("Unexpected skipped AAA mode exit")
            elif status != "accepted" or not parent_ok:
                raise ConfigError("Inconsistent AAA mode exit outcome")
            parent_ok = True
        elif top:
            if status == "skipped-parent-rejected":
                raise ConfigError("AAA declaration cannot be skipped")
            parent_ok = status == "accepted"
        elif parent_ok and status == "skipped-parent-rejected":
            raise ConfigError("Accepted AAA parent cannot skip its child")
        elif not parent_ok and status != "skipped-parent-rejected":
            raise ConfigError("Rejected AAA parent must skip its children")
        outcomes.append(status)

    match_rows = lines[4 + len(COMMANDS) :]
    bits = []
    for index, line in enumerate(match_rows, 1):
        if line not in {f"match-{index:02d} 0", f"match-{index:02d} 1"}:
            raise ConfigError("Unexpected AAA readback outcome")
        bits.append(line.endswith(" 1"))
    # Every matched readback line must have a successful corresponding CLI command.
    plan_indices = [i for i, command in enumerate(COMMANDS) if command.strip() != "exit"]
    if [COMMANDS[i] for i in plan_indices] != EXPECTED:
        raise ConfigError("AAA plan/readback count mismatch")
    if any(bits[i] and outcomes[plan_indices[i]] != "accepted" for i in range(len(bits))):
        raise ConfigError("Rejected AAA command cannot have a matched readback line")

    for i, row in enumerate(EXPECTED):
        if not row.startswith(" "):
            header = bits[i]
        elif bits[i] and not header:
            raise ConfigError("AAA child cannot match without its parent")
    if bits[15] != bits[16] or bits[18] != bits[19]:
        raise ConfigError("AAA group order requires a matched pair")

    endpoint_complete = all(bits[:14])
    groups_complete = all(bits[14:])
    rejected = sum(status.startswith("rejected-") for status in outcomes)
    if not endpoint_complete or unmodeled:
        return f"endpoint-readback-partial matched-{sum(bits[:14])}-of-14 rejected-{rejected} unmodeled-{unmodeled}"
    if groups_complete:
        try:
            typed = parse("iosxe", "\n".join(COMMANDS) + "\n")
            if parse("iosxe", translate("iosxe", typed)) != typed:
                raise ConfigError("AAA typed replay mismatch")
        except (ConfigError, ValueError, TypeError):
            raise ConfigError("Fixed AAA plan failed offline typed replay") from None
    return f"endpoint-readback-complete groups-{'complete' if groups_complete else 'partial-or-rejected'} matched-{sum(bits)}-of-20 rejected-{rejected} unmodeled-{unmodeled}"


def verify_status(raw: bytes) -> str:
    allowed = {
        b"complete\n",
        b"groups-rejected\n",
        b"preexisting-target\n",
        b"endpoint-readback-partial\n",
        b"runner-failed\n",
    }
    if raw not in allowed:
        raise ConfigError("Unknown AAA result category")
    return raw.decode("ascii").strip()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--model", action="store_true")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        raw = args.path.read_bytes()
        print(verify_status(raw) if args.status else verify(raw, model=args.model))
    except (OSError, ConfigError, ValueError, TypeError):
        raise SystemExit(1)
