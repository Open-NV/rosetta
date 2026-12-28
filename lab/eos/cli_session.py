#!/usr/bin/env python3
"""Run a prompt-checked cEOS synthetic CLI test through a local Docker PTY."""

from __future__ import annotations

import errno
import fcntl
import os
import pty
import re
import select
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

PROMPT_RE = re.compile(r"(?m)(?:^|\n)([A-Za-z0-9_.:-]+(?:\([^()\n]*\))?[>#]) ?\s*$")
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
CLI_ERROR_RE = re.compile(
    r"(?im)^\s*%(?:\s+)?(?:invalid input|incomplete command|ambiguous command|unavailable command|error)"
)
LICENSE_RE = re.compile(
    r"(?i)(?:accept.{0,80}(?:license|terms)|(?:license|terms).{0,80}(?:accept|agree|yes/no))"
)


def clean_text(raw: bytes) -> str:
    return ANSI_RE.sub("", raw.decode("utf-8", errors="replace")).replace("\r", "")


class CliPty:
    def __init__(self, container_id: str) -> None:
        self.last_transcript = ""
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 160, 0, 0))
        self.process = subprocess.Popen(
            ["docker", "exec", "-it", "-e", "TERM=dumb", container_id, "Cli", "-p", "15"],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            close_fds=True,
        )
        os.close(slave)

    def close(self) -> None:
        if self.process.poll() is None:
            try:
                os.write(self.master, b"exit\n")
            except OSError:
                pass
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        os.close(self.master)

    def wait_prompt(self, timeout: int = 60) -> tuple[str, str]:
        deadline = time.monotonic() + timeout
        collected = bytearray()
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("EOS CLI process exited before returning its prompt")
            remaining = max(0.0, deadline - time.monotonic())
            ready, _, _ = select.select([self.master], [], [], min(1.0, remaining))
            if not ready:
                continue
            try:
                collected.extend(os.read(self.master, 65536))
            except OSError as exc:
                if exc.errno == errno.EIO:
                    raise RuntimeError("EOS CLI PTY closed before returning its prompt") from None
                raise
            text = clean_text(bytes(collected))
            self.last_transcript = text
            if LICENSE_RE.search(text):
                raise RuntimeError("Stopped at a possible license or terms prompt")
            match = PROMPT_RE.search(text)
            if match:
                return match.group(1).strip(), text
        raise TimeoutError("Timed out waiting for an EOS CLI prompt")

    def command(self, command: str, expected_mode: str, expected_name: str = "ROSETTA-CEOS") -> str:
        os.write(self.master, command.encode() + b"\n")
        prompt, response = self.wait_prompt()
        if CLI_ERROR_RE.search(response):
            category = CLI_ERROR_RE.search(response).group(0).strip()
            raise RuntimeError(
                f"EOS rejected a synthetic command in {expected_mode} mode ({category})"
            )

        if expected_mode == "exec":
            mode_ok = prompt == f"{expected_name}#"
        elif expected_mode == "global":
            mode_ok = re.fullmatch(re.escape(expected_name) + r"\(config\)#", prompt) is not None
        elif expected_mode == "interface":
            mode_ok = (
                re.fullmatch(re.escape(expected_name) + r"\(config-if-[^)]*\)#", prompt) is not None
            )
        elif expected_mode == "ipv6-pfx":
            mode_ok = re.fullmatch(
                re.escape(expected_name) + r"\(config-ipv6-pfx(?:-[^)]*)?\)#", prompt
            ) is not None
        elif expected_mode == "route-map":
            mode_ok = re.fullmatch(
                re.escape(expected_name) + r"\(config-route-map-[A-Za-z0-9_.-]+\)#", prompt
            ) is not None
        elif expected_mode == "bgp":
            mode_ok = (
                re.fullmatch(re.escape(expected_name) + r"\(config-router-bgp\)#", prompt)
                is not None
            )
        elif expected_mode == "bgp-af":
            mode_ok = (
                re.fullmatch(re.escape(expected_name) + r"\(config-router-bgp-af\)#", prompt)
                is not None
            )
        else:
            raise ValueError("Unknown expected EOS mode")
        if not mode_ok:
            raise RuntimeError(
                f"EOS returned an unexpected prompt after a synthetic command in {expected_mode} mode"
            )

        lines = response.splitlines()
        if lines and lines[0].strip() == command.strip():
            lines = lines[1:]
        if lines and lines[-1].strip() == prompt:
            lines = lines[:-1]
        return "\n".join(lines)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: cli_session.py CONTAINER_ID CAPTURE_DIR", file=sys.stderr)
        return 2
    container_id = sys.argv[1]
    capture_dir = Path(sys.argv[2])
    capture_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(capture_dir, 0o700)
    session: CliPty | None = None
    stage = "opening the privileged CLI"
    try:
        session = CliPty(container_id)
        first_prompt, _ = session.wait_prompt(timeout=90)
        name_match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", first_prompt)
        if not name_match:
            raise RuntimeError("EOS CLI did not start at privileged EXEC level")
        initial_name = name_match.group(1)

        configuration_steps = [
            ("hostname ROSETTA-CEOS", "global"),
            ("interface Loopback101", "interface"),
            ("description LAB-ROSETTA-LOOPBACK", "interface"),
            ("ip address 192.0.2.101/32", "interface"),
            ("no shutdown", "interface"),
            ("exit", "global"),
            ("ntp server 192.0.2.123", "global"),
            ("end", "exec"),
        ]
        candidate_commands = [command for command, _ in configuration_steps]
        stage = "disabling CLI pagination"
        session.command("terminal length 0", "exec", initial_name)
        stage = "entering global configuration"
        session.command("configure", "global", initial_name)
        for command, mode in configuration_steps:
            stage = f"applying a synthetic {mode} command"
            session.command(command, mode)

        stage = "reading back running configuration"
        running = session.command("show running-config", "exec")

        required = {
            "hostname ROSETTA-CEOS",
            "interface Loopback101",
            "description LAB-ROSETTA-LOOPBACK",
            "ip address 192.0.2.101/32",
            "ntp server 192.0.2.123",
        }
        safe_patterns = [
            re.compile(r"^hostname ROSETTA-CEOS$"),
            re.compile(r"^interface Loopback101$"),
            re.compile(r"^description LAB-ROSETTA-LOOPBACK$"),
            re.compile(r"^ip address 192\.0\.2\.101/32$"),
            re.compile(r"^no shutdown$"),
            re.compile(r"^ntp server 192\.0\.2\.123$"),
        ]
        readback_lines = [
            line
            for line in running.splitlines()
            if any(pattern.fullmatch(line.strip()) for pattern in safe_patterns)
        ]
        actual_normalized = {line.strip() for line in readback_lines}
        if not required.issubset(actual_normalized):
            raise RuntimeError(
                "EOS running-config readback did not contain all required synthetic lines"
            )

        candidate_path = capture_dir / "eos-candidate.txt"
        readback_path = capture_dir / "eos-readback-verified.txt"
        normalization_path = capture_dir / "eos-normalization-notes.txt"
        candidate_path.write_text("\n".join(candidate_commands) + "\n")
        readback_path.write_text("\n".join(readback_lines) + "\n")
        if "no shutdown" in actual_normalized:
            normalization = "EOS retained the candidate no shutdown line in running-config.\n"
        else:
            normalization = "EOS omitted candidate no shutdown from running-config output.\n"
        normalization_path.write_text(normalization)
        os.chmod(candidate_path, 0o600)
        os.chmod(readback_path, 0o600)
        os.chmod(normalization_path, 0o600)
        print("cEOS prompt checks and synthetic running-config readback passed.")
        return 0
    except TimeoutError as exc:
        if session is not None:
            (capture_dir / "cli-prompt-private.txt").write_text(session.last_transcript)
            os.chmod(capture_dir / "cli-prompt-private.txt", 0o600)
        print(f"cEOS CLI check timed out during {stage}: {exc}", file=sys.stderr)
        return 124
    except Exception as exc:
        # Keep process output private because startup banners can contain identifiers.
        if session is not None:
            (capture_dir / "cli-prompt-private.txt").write_text(session.last_transcript)
            os.chmod(capture_dir / "cli-prompt-private.txt", 0o600)
        detail = str(exc) if isinstance(exc, (RuntimeError, ValueError)) else type(exc).__name__
        print(f"cEOS CLI check failed during {stage}: {detail}", file=sys.stderr)
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    raise SystemExit(main())
