#!/usr/bin/env python3
"""Move only the labdata0 veth endpoint into the isolated BGP peer namespace."""

from __future__ import annotations

import subprocess
import sys

CONTAINER_NAME = "opennv-rosetta-lab"
OWNER_LABEL = "lab-eos"
NAMESPACE = "rosetta-peer"
PEER_ADDRESS = "192.0.2.102/30"


class SetupError(RuntimeError):
    pass


def _run(command: list[str], timeout: int = 12) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, check=False, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise SetupError("peer namespace command failed") from exc


def prepare(container_id: str) -> None:
    identity = _run(
        [
            "docker",
            "inspect",
            "--format",
            '{{.Name}}|{{.HostConfig.NetworkMode}}|{{ index .Config.Labels "opennv.rosetta.owner" }}',
            container_id,
        ]
    )
    expected = f"/{CONTAINER_NAME}|none|{OWNER_LABEL}"
    if identity.returncode or identity.stdout.strip() != expected:
        raise SetupError("container identity, owner, or network boundary did not match")

    namespace = _run(["docker", "exec", container_id, "ip", "netns", "list"])
    if namespace.returncode:
        raise SetupError("could not inspect guest network namespaces")
    if any(line.split() and line.split()[0] == NAMESPACE for line in namespace.stdout.splitlines()):
        raise SetupError("peer namespace already exists")

    link = _run(["docker", "exec", container_id, "ip", "-o", "link", "show", "dev", "labdata0"])
    if link.returncode:
        raise SetupError("the labdata0 veth endpoint is unavailable in the original namespace")
    address = _run(
        ["docker", "exec", container_id, "ip", "-4", "-o", "addr", "show", "dev", "labdata0"]
    )
    if address.returncode or PEER_ADDRESS not in address.stdout:
        raise SetupError("the original labdata0 endpoint lacks its expected synthetic address")

    commands = [
        ["ip", "addr", "del", PEER_ADDRESS, "dev", "labdata0"],
        ["ip", "netns", "add", NAMESPACE],
        ["ip", "link", "set", "dev", "labdata0", "netns", NAMESPACE],
        ["ip", "-n", NAMESPACE, "link", "set", "dev", "lo", "up"],
        ["ip", "-n", NAMESPACE, "addr", "add", PEER_ADDRESS, "dev", "labdata0"],
        ["ip", "-n", NAMESPACE, "link", "set", "dev", "labdata0", "up"],
    ]
    for command in commands:
        result = _run(["docker", "exec", container_id, *command])
        if result.returncode:
            raise SetupError("isolated peer endpoint setup failed closed")

    state = _run(
        [
            "docker",
            "exec",
            container_id,
            "ip",
            "-n",
            NAMESPACE,
            "-o",
            "addr",
            "show",
            "dev",
            "labdata0",
        ]
    )
    link_state = _run(
        [
            "docker",
            "exec",
            container_id,
            "ip",
            "-n",
            NAMESPACE,
            "-o",
            "link",
            "show",
            "dev",
            "labdata0",
        ]
    )
    if (
        state.returncode
        or PEER_ADDRESS not in state.stdout
        or link_state.returncode
        or "UP" not in link_state.stdout
    ):
        raise SetupError("isolated peer endpoint did not pass address and link-state checks")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: prepare.py OWNED_CONTAINER_ID", file=sys.stderr)
        return 2
    try:
        prepare(sys.argv[1])
    except SetupError as exc:
        print(f"Peer namespace setup refused: {exc}", file=sys.stderr)
        return 1
    print("Dedicated peer namespace and veth endpoint are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
