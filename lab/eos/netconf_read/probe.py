#!/usr/bin/env python3
"""Single sanitized NETCONF get-config readback over guest loopback SSH."""

from __future__ import annotations

import json
import os
import re
import select
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, StepError, cli_error_reason, verify_owned_container
from lab.eos.cli_session import CLI_ERROR_RE

OC = "http://openconfig.net/yang/interfaces"
DELIM = b"]]>]]>"
HELLO = b"""<?xml version="1.0" encoding="UTF-8"?>\n<hello xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"><capabilities><capability>urn:ietf:params:netconf:base:1.0</capability></capabilities></hello>]]>]]>"""
RPC = b"""<?xml version="1.0" encoding="UTF-8"?>\n<rpc xmlns="urn:ietf:params:xml:ns:netconf:base:1.0" message-id="101"><get-config><source><running/></source><filter type="subtree"><interfaces xmlns="http://openconfig.net/yang/interfaces"><interface><name>Ethernet1</name><config><description/></config></interface></interfaces></filter></get-config></rpc>]]>]]>"""
GUEST_SCRIPT = r"""set -eu
exec 3>&2 2>/dev/null
umask 077
keydir=$(mktemp -d /tmp/rosetta-netconf.XXXXXX)
keypub="$keydir/id_ed25519.pub"
auth=/home/admin/.ssh/authorized_keys
sshdir=/home/admin/.ssh
created_sshdir=0
if [ ! -d "$sshdir" ]; then
  install -d -o admin -g admin -m 700 "$sshdir"
  created_sshdir=1
else
  chown admin:admin "$sshdir"
  chmod 700 "$sshdir"
fi
created_auth=0
if [ ! -e "$auth" ]; then
  install -o admin -g admin -m 600 /dev/null "$auth"
  created_auth=1
else
  chown admin:admin "$auth"
  chmod 600 "$auth"
fi
ssh-keygen -q -t ed25519 -N '' -f "$keydir/id_ed25519"
cat "$keypub" >> "$auth"
cleanup() {
  if [ -n "${watcher:-}" ]; then kill "$watcher" 2>/dev/null || :; fi
  if [ "$created_auth" = 1 ]; then
    rm -f "$auth"
  elif [ -f "$auth" ] && [ -f "$keypub" ]; then
    grep -Fvx "$(cat "$keypub")" "$auth" > "$keydir/authorized_keys.remaining" || :
    cat "$keydir/authorized_keys.remaining" > "$auth"
  fi
  if [ "$created_sshdir" = 1 ]; then rmdir "$sshdir" 2>/dev/null || :; fi
  rm -rf "$keydir"
}
trap cleanup EXIT HUP INT TERM
ready=0
attempt=0
while [ "$attempt" -lt 12 ]; do
  attempt=$((attempt + 1))
  if ssh-keyscan -T 2 -p 830 127.0.0.1 > "$keydir/known_hosts" 2>/dev/null && [ -s "$keydir/known_hosts" ]; then
    ready=1
    break
  fi
  sleep 2
done
if [ "$ready" != 1 ]; then
  printf 'KEYSCAN_UNAVAILABLE\n' >&3
  exit 42
fi
printf 'KEYSCAN_READY\n' >&3
# Keep SSH output inside the guest. Only these fixed observations may leave it.
(
  sent=0
  for attempt in $(seq 1 22); do
    sleep 1
    if [ "$sent" = 0 ] && grep -q 'Authenticated to ' "$keydir/ssh.stderr"; then
      printf 'SSH_AUTHENTICATED\n' >&3
      sent=1
    fi
    if grep -q 'subsystem request accepted' "$keydir/ssh.stderr"; then
      printf 'SUBSYSTEM_ACCEPTED\n' >&3
      break
    fi
  done
) &
watcher=$!
if ssh -vv -T -s -i "$keydir/id_ed25519" \
  -o BatchMode=yes -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no -o NumberOfPasswordPrompts=0 \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$keydir/known_hosts" \
  -o ConnectTimeout=5 -p 830 admin@127.0.0.1 netconf 2>"$keydir/ssh.stderr"; then
  printf 'SSH_SUBSYSTEM_EXITED\n' >&3
else
  printf 'SSH_SUBSYSTEM_FAILED\n' >&3
  exit 43
fi
"""


def read_marker(stream, process, deadline: float) -> str:
    data = bytearray()
    fd = stream.fileno()
    allowed = {b"KEYSCAN_READY\n", b"KEYSCAN_UNAVAILABLE\n"}
    while time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], max(0.0, deadline - time.monotonic()))
        if not ready:
            break
        # This short line shares the descriptor with later SSH status events.
        # Stop at the first newline even if the guest wrote all markers at once.
        chunk = os.read(fd, 1)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > 32:
            raise RuntimeError("Oversized guest readiness marker")
        if data.endswith(b"\n"):
            marker = bytes(data)
            if marker not in allowed:
                raise RuntimeError("Guest readiness marker did not match")
            return marker.decode("ascii").strip()
    if process.poll() is not None:
        raise RuntimeError("Guest exited before the keyscan readiness marker")
    raise TimeoutError("Timed out waiting for keyscan readiness marker")


def read_frame(stream, process, deadline: float, result) -> bytes:
    data = bytearray()
    fd = stream.fileno()
    error_fd = process.stderr.fileno() if process.stderr is not None else None
    error_marker = bytearray()
    while time.monotonic() < deadline:
        watched = [fd] if error_fd is None else [fd, error_fd]
        ready, _, _ = select.select(watched, [], [], max(0.0, deadline - time.monotonic()))
        if not ready:
            break
        if error_fd is not None and error_fd in ready:
            chunk = os.read(error_fd, 128)
            if not chunk:
                error_fd = None
            else:
                error_marker.extend(chunk)
                if len(error_marker) > 192:
                    raise RuntimeError("Guest subsystem status marker did not match")
                while b"\n" in error_marker:
                    line, _, error_marker = error_marker.partition(b"\n")
                    if line == b"SSH_SUBSYSTEM_FAILED":
                        raise RuntimeError("SSH NETCONF subsystem failed")
                    if line == b"SSH_AUTHENTICATED":
                        result["ssh_authenticated"] = True
                    elif line == b"SUBSYSTEM_ACCEPTED":
                        result["subsystem_accepted"] = True
                    elif line != b"SSH_SUBSYSTEM_EXITED":
                        raise RuntimeError("Unknown guest control marker")
        if fd not in ready:
            continue
        chunk = os.read(fd, 65536)
        if not chunk:
            raise RuntimeError("SSH session ended before the expected NETCONF message")
        data.extend(chunk)
        if not result["hello"]["received"]:
            result["hello"]["received_bytes"] = True
        if len(data) > 1_000_000:
            raise RuntimeError("NETCONF message exceeded the bounded read size")
        if DELIM in data:
            frame, _, trailing = data.partition(DELIM)
            if trailing.strip():
                raise RuntimeError("Unexpected additional NETCONF frame")
            return bytes(frame)
        if process.poll() is not None:
            raise RuntimeError("SSH session ended before the expected NETCONF message")
    raise TimeoutError("Timed out waiting for a NETCONF message")


def qname(element: ET.Element, local: str, namespace: str) -> bool:
    return element.tag == f"{{{namespace}}}{local}"


def project_hello(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    if not qname(root, "hello", "urn:ietf:params:xml:ns:netconf:base:1.0"):
        raise RuntimeError("NETCONF hello root did not match")
    caps = []
    for node in root.iter():
        if qname(node, "capability", "urn:ietf:params:xml:ns:netconf:base:1.0"):
            value = (node.text or "").strip()
            if value in {
                "urn:ietf:params:netconf:base:1.0",
                "urn:ietf:params:netconf:base:1.1",
            }:
                caps.append(value)
            elif value.startswith(
                "http://openconfig.net/yang/interfaces?module=openconfig-interfaces"
            ):
                caps.append("openconfig-interfaces")
    if "urn:ietf:params:netconf:base:1.0" not in caps:
        raise RuntimeError("NETCONF base:1.0 capability was not advertised")
    return sorted(set(caps))


def project_reply(xml_bytes: bytes) -> dict[str, str]:
    base = "urn:ietf:params:xml:ns:netconf:base:1.0"
    root = ET.fromstring(xml_bytes)
    if not qname(root, "rpc-reply", base):
        raise RuntimeError("NETCONF reply root did not match")
    if root.attrib.get("message-id") != "101":
        raise RuntimeError("NETCONF reply message-id did not match")
    if any(qname(node, "rpc-error", base) for node in root.iter()):
        raise RuntimeError("NETCONF server returned an RPC error")
    data = next((node for node in root if qname(node, "data", base)), None)
    if data is None:
        raise RuntimeError("NETCONF data element was missing")
    interfaces = [node for node in data if qname(node, "interfaces", OC)]
    matches = []
    for interfaces_node in interfaces:
        for interface in interfaces_node:
            if not qname(interface, "interface", OC):
                continue
            name = next((n.text for n in interface if qname(n, "name", OC)), None)
            config = next((n for n in interface if qname(n, "config", OC)), None)
            description = None
            if config is not None:
                description = next((n.text for n in config if qname(n, "description", OC)), None)
            if name == "Ethernet1":
                matches.append((name, description))
    if len(matches) != 1:
        raise RuntimeError("NETCONF reply did not select exactly one interface")
    name, description = matches[0]
    if description != "LAB-UPLINK":
        raise RuntimeError("Selected OpenConfig description did not match")
    return {"interface": name, "description": "LAB-UPLINK"}


def nested_config_command(cli: CampaignCli, command: str) -> None:
    # The shared CLI helper intentionally has no generic API prompt type. Accept
    # only a bounded EOS config prompt and discard all CLI response text.
    os.write(cli.pty.master, command.encode("ascii") + b"\n")
    prompt, response = cli.pty.wait_prompt(timeout=30)
    if CLI_ERROR_RE.search(response):
        raise StepError("cli_rejected", cli_error_reason(response))
    if not re.fullmatch(re.escape(cli.hostname) + r"\(config(?:-[^()\n]+)?\)#", prompt):
        raise StepError("unexpected_prompt")


def configure(cli: CampaignCli, set_stage) -> None:
    commands = (
        ("cli-enter-global-config", lambda: cli.command("configure", "global", retries=0)),
        (
            "cli-select-ethernet1",
            lambda: cli.command("interface Ethernet1", "interface", retries=0),
        ),
        (
            "cli-set-lab-description",
            lambda: cli.command("description LAB-UPLINK", "interface", retries=0),
        ),
        ("cli-return-global-config", lambda: cli.command("exit", "global", retries=0)),
        ("cli-select-netconf-api", lambda: nested_config_command(cli, "management api netconf")),
        (
            "cli-select-ssh-transport",
            lambda: nested_config_command(cli, "transport ssh LABNETCONF"),
        ),
        ("cli-enable-netconf-transport", lambda: nested_config_command(cli, "no shutdown")),
    )
    for stage, action in commands:
        set_stage(stage)
        action()


def main() -> int:
    if len(sys.argv) != 3:
        return 2
    cid, output_path = sys.argv[1:]
    output = Path(output_path)
    cli = None
    ssh = None
    stage = "ownership-check"
    stage_timeout: int | None = None
    result: dict[str, object] = {
        "experiment": "eos-netconf-read-v1",
        "transport": "ssh-subsystem",
        "endpoint": "guest-loopback",
        "daemon_state": "not-checked",
        "hello": {"received": False, "capabilities": []},
        "get_config": {
            "message_id": "101",
            "source": "running",
            "sent": False,
            "namespace": OC,
            "interface": "Ethernet1",
            "description": None,
            "matched": False,
        },
    }

    def set_stage(next_stage: str) -> None:
        nonlocal stage, stage_timeout
        stage = next_stage
        stage_timeout = None

    try:
        set_stage("ownership-check")
        verify_owned_container(cid)
        set_stage("cli-open")
        cli = CampaignCli(cid, time.monotonic() + 220)
        configure(cli, set_stage)
        set_stage("cli-configuration-complete")
        cli.close()
        cli = None
        set_stage("guest-key-and-hostkey-readiness")
        ssh = subprocess.Popen(
            ["docker", "exec", "-i", cid, "/bin/sh", "-c", GUEST_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert ssh.stdin is not None and ssh.stdout is not None
        assert ssh.stderr is not None
        set_stage("ssh-keyscan-readiness")
        stage_timeout = 55
        marker = read_marker(ssh.stderr, ssh, time.monotonic() + stage_timeout)
        if marker != "KEYSCAN_READY":
            raise RuntimeError("Loopback SSH host-key scan did not become ready")
        result["daemon_state"] = "ssh-keyscan-ready"
        # RFC 6242 says both peers send their first hello as soon as the
        # subsystem is initialized; they may send simultaneously. Sending the
        # client hello here avoids waiting for a server-first implementation.
        set_stage("netconf-client-hello")
        ssh.stdin.write(HELLO)
        ssh.stdin.flush()
        set_stage("netconf-hello")
        stage_timeout = 95
        server_hello = read_frame(ssh.stdout, ssh, time.monotonic() + stage_timeout, result)
        capabilities = project_hello(server_hello)
        result["hello"] = {"received": True, "capabilities": capabilities}
        result["daemon_state"] = "netconf-hello-received"
        set_stage("single-running-get-config")
        stage_timeout = 30
        ssh.stdin.write(RPC)
        ssh.stdin.flush()
        result["get_config"]["sent"] = True
        reply = read_frame(ssh.stdout, ssh, time.monotonic() + stage_timeout, result)
        selected = project_reply(reply)
        result["get_config"].update(selected)
        result["get_config"]["matched"] = True
        ssh.stdin.close()
        code = ssh.wait(timeout=8)
        ssh = None
        if code != 0:
            raise RuntimeError("SSH NETCONF subsystem exited unsuccessfully")
        if not result["get_config"]["matched"]:
            raise RuntimeError("Selected OpenConfig description did not match")
        result["daemon_state"] = "netconf-read-complete"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        os.chmod(output, 0o600)
        print("NETCONF hello and one running get-config readback matched.")
        return 0
    except Exception as exc:
        result["failure_stage"] = stage
        result["failure"] = type(exc).__name__
        if isinstance(exc, TimeoutError) and stage_timeout is not None:
            result["timeout_seconds"] = stage_timeout
        if isinstance(exc, StepError):
            safe_categories = {
                "deadline_expired",
                "prompt_timeout",
                "cli_rejected",
                "unexpected_prompt",
                "retry_limit",
            }
            result["failure_category"] = (
                exc.category if exc.category in safe_categories else "cli_error"
            )
            safe_reasons = {
                "unsupported_platform",
                "invalid_input",
                "incomplete_command",
                "ambiguous_command",
                "unavailable_command",
                "error",
            }
            if exc.reason in safe_reasons:
                result["cli_error_category"] = exc.reason
        if stage.startswith("cli-") or stage in {
            "ownership-check",
            "cli-open",
            "cli-configuration-complete",
        }:
            result["daemon_state"] = "not-checked"
        elif result["daemon_state"] == "not-checked":
            result["daemon_state"] = "unavailable-or-not-ready"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        os.chmod(output, 0o600)
        print("NETCONF readback did not complete; sanitized state was captured.", file=sys.stderr)
        return 1
    finally:
        if ssh is not None:
            try:
                if ssh.stdin and not ssh.stdin.closed:
                    ssh.stdin.close()
                ssh.terminate()
                ssh.wait(timeout=4)
            except Exception:
                ssh.kill()
                ssh.wait()
        if cli is not None:
            cli.close()


if __name__ == "__main__":
    raise SystemExit(main())
