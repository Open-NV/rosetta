#!/usr/bin/env python3
"""Run a bounded, secret-silent VyOS-to-Linux MKA MACsec check in one guest."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

MARKER = "ROSETTA_MACSEC_PROBE"
PEER_NS = "rosetta-macsec-peer"
PEER_CTRL = Path("/run/rosetta-macsec-peer")
PEER_CONF = Path("/run/rosetta-macsec-peer.conf")
LOCAL_IF = "macsec0"
LOCAL_UNDERLAY = "eth0"
PEER_UNDERLAY = "eth1"
LOCAL_MAC = "52:54:00:12:34:56"
PEER_MAC = "52:54:00:12:34:57"
LOCAL_ADDR = "192.0.2.1/30"
PEER_ADDR = "192.0.2.2/30"
PING_COUNT = 3
FAILURE_REASONS = frozenset(
    {
        "preflight_template",
        "preflight_ram",
        "preflight_ip",
        "preflight_ping",
        "preflight_supplicant",
        "preflight_sudo",
        "preflight_eth0",
        "preflight_eth1",
        "preflight_routes",
        "preflight_default",
        "preflight_namespace",
        "preflight_macsec",
        "preflight_peer",
        "preflight",
        "namespace",
        "peer_driver",
        "peer_start",
        "config",
        "commit",
        "warm_no_tx",
        "warm_no_peer_rx",
        "warm_no_peer_tx",
        "warm_no_rx",
        "warm_no_reply",
        "ping_loss",
        "ping_summary",
        "ping_command",
        "mka_timeout",
        "counter_read",
        "ping",
        "counter_validation",
        "cleanup",
        "internal",
    }
)
MAX_CONFIG_SECONDS = 150.0
MKA_WAIT_SECONDS = 25.0
PEER_LINK_WAIT_SECONDS = 20.0
PING_TIMEOUT_SECONDS = 8


class ProbeFailure(Exception):
    def __init__(self, reason: str):
        if reason not in FAILURE_REASONS:
            reason = "internal"
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class Counters:
    tx_encrypted: int
    rx_decrypted: int


def _counter(output: str, label: str) -> int:
    """Parse one named counter from iproute2's two-row stats format.

    iproute2 prints unavailable sibling fields as ``-``. Only the requested
    field must be numeric; requiring every sibling to exist rejects valid
    partial kernel statistics.
    """
    lines = output.splitlines()
    for index, line in enumerate(lines):
        if not re.match(r"^\s*stats:\s*", line):
            continue
        names = line.split()[1:]
        if label not in names or index + 1 >= len(lines):
            continue
        values = lines[index + 1].split()
        if len(values) != len(names):
            continue
        value = values[names.index(label)]
        if value.isdecimal():
            return int(value)
    raise ValueError("counter-unavailable")


def parse_counters(output: str) -> Counters:
    return Counters(
        tx_encrypted=_counter(output, "OutPktsEncrypted"),
        rx_decrypted=_counter(output, "InOctetsDecrypted"),
    )


def has_active_mka(output: str) -> bool:
    """Require a TX secure channel and an active RX secure channel."""
    tx = re.search(r"(?m)^\s*TXSC:\s*[0-9a-fA-F]+.*\bon SA [0-3]\b", output)
    rx = re.search(r"(?m)^\s*RXSC:\s*[0-9a-fA-F]+.*\bstate on\b", output)
    return bool(tx and rx)


def peer_macsec_name(output: str) -> str:
    links = json.loads(output)
    if not isinstance(links, list):
        raise ValueError("invalid-link-list")
    names = []
    for link in links:
        info = link.get("linkinfo", {}) if isinstance(link, dict) else {}
        if info.get("info_kind") == "macsec":
            name = link.get("ifname", "")
            if re.fullmatch(r"macsec[0-9]+", name):
                names.append(name)
    if len(names) != 1:
        raise ValueError("peer-macsec-interface-count")
    return names[0]


def parse_ping(output: str) -> tuple[int, int]:
    match = re.search(r"(?m)^(\d+) packets transmitted, (\d+) received,", output)
    if not match:
        raise ValueError("ping-summary-unavailable")
    return int(match.group(1)), int(match.group(2))


def _safe_env() -> dict[str, str]:
    return {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"}


class GuestRuntime:
    """Small subprocess boundary kept injectable for offline tests."""

    def run(
        self,
        argv,
        *,
        input_data: bytes | None = None,
        timeout: float = 5.0,
        capture_stderr: bool = False,
    ):
        try:
            return subprocess.run(
                argv,
                input=input_data,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE if capture_stderr else subprocess.DEVNULL,
                timeout=timeout,
                check=False,
                env=_safe_env(),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ProbeFailure("internal") from exc

    def start(self, argv):
        try:
            return subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                env=_safe_env(),
            )
        except OSError as exc:
            raise ProbeFailure("peer_start") from exc


def _run(runtime, argv, reason: str, *, input_data: bytes | None = None, timeout=5.0) -> str:
    try:
        result = runtime.run(argv, input_data=input_data, timeout=timeout)
    except ProbeFailure as exc:
        raise ProbeFailure(reason) from exc
    if result.returncode != 0:
        raise ProbeFailure(reason)
    try:
        return result.stdout.decode("utf-8", errors="strict")
    except (AttributeError, UnicodeDecodeError) as exc:
        raise ProbeFailure(reason) from exc


def _link_mac(runtime, ifname: str) -> str:
    reason = "preflight_eth0" if ifname == LOCAL_UNDERLAY else "preflight_eth1"
    output = _run(runtime, ["ip", "-j", "link", "show", "dev", ifname], reason)
    try:
        rows = json.loads(output)
        if len(rows) != 1 or rows[0].get("ifname") != ifname:
            raise ValueError
        return rows[0].get("address", "").lower()
    except (ValueError, TypeError, AttributeError) as exc:
        raise ProbeFailure(reason) from exc


def _macsec_listing(runtime, namespace: str | None = None) -> list[dict]:
    base = ["ip"]
    if namespace:
        base += ["-n", namespace]
    # Read unfiltered links. A non-empty JSON array alone says nothing about
    # MACsec. Require detailed link identities and check the actual kind.
    output = _run(runtime, base + ["-j", "-d", "link", "show"], "counter_read")
    try:
        links = json.loads(output)
    except json.JSONDecodeError as exc:
        raise ProbeFailure("counter_read") from exc
    if not isinstance(links, list) or not links:
        raise ProbeFailure("counter_read")
    found = []
    for link in links:
        if (
            not isinstance(link, dict)
            or not isinstance(link.get("ifname"), str)
            or not link["ifname"]
        ):
            raise ProbeFailure("counter_read")
        info = link.get("linkinfo", {})
        if not isinstance(info, dict):
            raise ProbeFailure("counter_read")
        if info.get("info_kind") == "macsec" or link["ifname"] == LOCAL_IF:
            found.append(link)
    return found


def _macsec_stats(runtime, name: str, namespace: str | None = None) -> tuple[str, Counters]:
    base = ["ip"]
    if namespace:
        base += ["-n", namespace]
    output = _run(runtime, base + ["-s", "macsec", "show", name], "counter_read")
    try:
        return output, parse_counters(output)
    except ValueError as exc:
        raise ProbeFailure("counter_read") from exc


def _wpa_config(cak: str, ckn: str) -> bytes:
    # Key-bearing text exists only in guest memory and the guest /run tmpfs.
    text = (
        f"ctrl_interface={PEER_CTRL}\n"
        "eapol_version=3\n"
        "ap_scan=0\n"
        "network={\n"
        "    key_mgmt=NONE\n"
        "    eapol_flags=0\n"
        "    macsec_policy=1\n"
        "    macsec_integ_only=0\n"
        "    macsec_csindex=0\n"
        f"    mka_cak={cak}\n"
        f"    mka_ckn={ckn}\n"
        "    mka_priority=20\n"
        "    macsec_port=1\n"
        "}\n"
    )
    return text.encode("ascii")


def _vyos_script(cak: str, ckn: str) -> bytes:
    # stdin is a pipe, not a TTY: the secret-bearing command lines are not echoed.
    lines = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        f"set interfaces macsec {LOCAL_IF} source-interface {LOCAL_UNDERLAY} || exit 21",
        f"set interfaces macsec {LOCAL_IF} address {LOCAL_ADDR} || exit 21",
        f"set interfaces macsec {LOCAL_IF} security cipher gcm-aes-128 || exit 21",
        f"set interfaces macsec {LOCAL_IF} security encrypt || exit 21",
        f"set interfaces macsec {LOCAL_IF} security mka cak '{cak}' || exit 21",
        f"set interfaces macsec {LOCAL_IF} security mka ckn '{ckn}' || exit 21",
        f"set interfaces macsec {LOCAL_IF} security mka priority 10 || exit 21",
        "printf 'ROSETTA_INTERNAL_SETUP_OK\\n'",
        "commit || exit 22",
        "printf 'ROSETTA_INTERNAL_COMMIT_OK\\n'",
        "exit",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def _verify_preflight(runtime) -> None:
    if os.geteuid() != 0 or Path(__file__).resolve() != Path("/run/rosetta.py"):
        raise ProbeFailure("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise ProbeFailure("preflight_template")
    if not any(
        line.split()[1:3] == ["/run", "tmpfs"]
        for line in Path("/proc/mounts").read_text().splitlines()
    ):
        raise ProbeFailure("preflight_ram")
    for binary, reason in (
        ("ip", "preflight_ip"),
        ("ping", "preflight_ping"),
        ("wpa_supplicant", "preflight_supplicant"),
        ("sudo", "preflight_sudo"),
    ):
        if shutil.which(binary, path=_safe_env()["PATH"]) is None:
            raise ProbeFailure(reason)
    if _link_mac(runtime, LOCAL_UNDERLAY) != LOCAL_MAC:
        raise ProbeFailure("preflight_eth0")
    if _link_mac(runtime, PEER_UNDERLAY) != PEER_MAC:
        raise ProbeFailure("preflight_eth1")
    routes = _run(runtime, ["ip", "-j", "route", "show", "default"], "preflight_routes")
    try:
        entries = json.loads(routes)
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise ProbeFailure("preflight_routes")
        if any(
            entry.get("type") not in {"unreachable", "prohibit", "blackhole"}
            or {"dev", "gateway", "nexthops"} & entry.keys()
            for entry in entries
        ):
            raise ProbeFailure("preflight_default")
    except json.JSONDecodeError as exc:
        raise ProbeFailure("preflight_routes") from exc
    namespaces = _run(runtime, ["ip", "netns", "list"], "preflight_namespace")
    if any(line.split()[:1] == [PEER_NS] for line in namespaces.splitlines()):
        raise ProbeFailure("preflight_namespace")
    if _macsec_listing(runtime):
        raise ProbeFailure("preflight_macsec")
    if PEER_CONF.exists() or PEER_CTRL.exists():
        raise ProbeFailure("preflight_peer")
    help_result = runtime.run(["wpa_supplicant", "-h"], timeout=3.0, capture_stderr=True)
    help_text = ((help_result.stdout or b"") + (help_result.stderr or b"")).decode(
        "utf-8", errors="ignore"
    )
    if "macsec_linux" not in help_text:
        raise ProbeFailure("peer_driver")


def _config_vyos(runtime, cak: str, ckn: str) -> None:
    try:
        result = runtime.run(
            ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"],
            input_data=_vyos_script(cak, ckn),
            timeout=MAX_CONFIG_SECONDS,
        )
    except ProbeFailure as exc:
        raise ProbeFailure("config") from exc
    output = (result.stdout or b"").decode("utf-8", errors="ignore")
    if "ROSETTA_INTERNAL_SETUP_OK" not in output:
        raise ProbeFailure("config")
    if result.returncode != 0 or "ROSETTA_INTERNAL_COMMIT_OK" not in output:
        raise ProbeFailure("commit")


def _wait_for_mka(runtime, peer_name: str) -> None:
    deadline = time.monotonic() + MKA_WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            local_out, _ = _macsec_stats(runtime, LOCAL_IF)
            peer_out, _ = _macsec_stats(runtime, peer_name, PEER_NS)
            if has_active_mka(local_out) and has_active_mka(peer_out):
                return
        except ProbeFailure:
            pass
        time.sleep(0.4)
    raise ProbeFailure("mka_timeout")


def _setup_peer(runtime, cak: str, ckn: str, peer_processes: list) -> str:
    _run(runtime, ["ip", "link", "set", "dev", LOCAL_UNDERLAY, "up"], "namespace")
    _run(runtime, ["ip", "link", "set", "dev", PEER_UNDERLAY, "netns", PEER_NS], "namespace")
    _run(runtime, ["ip", "-n", PEER_NS, "link", "set", "lo", "up"], "namespace")
    _run(runtime, ["ip", "-n", PEER_NS, "link", "set", "dev", PEER_UNDERLAY, "up"], "namespace")
    PEER_CTRL.mkdir(mode=0o700)
    PEER_CONF.write_bytes(_wpa_config(cak, ckn))
    PEER_CONF.chmod(0o600)
    process = runtime.start(
        [
            "ip",
            "netns",
            "exec",
            PEER_NS,
            "wpa_supplicant",
            "-Dmacsec_linux",
            "-i",
            PEER_UNDERLAY,
            "-c",
            str(PEER_CONF),
        ]
    )
    peer_processes.append(process)
    time.sleep(0.25)
    if process.poll() is not None:
        raise ProbeFailure("peer_start")
    deadline = time.monotonic() + PEER_LINK_WAIT_SECONDS
    peer_name = ""
    while time.monotonic() < deadline:
        try:
            peer_name = peer_macsec_name(
                _run(
                    runtime,
                    ["ip", "-n", PEER_NS, "-j", "-d", "link", "show"],
                    "peer_start",
                )
            )
            break
        except (ProbeFailure, ValueError, json.JSONDecodeError):
            if process.poll() is not None:
                raise ProbeFailure("peer_start")
            time.sleep(0.2)
    if not peer_name:
        raise ProbeFailure("peer_start")
    _run(
        runtime,
        ["ip", "-n", PEER_NS, "addr", "add", PEER_ADDR, "dev", peer_name],
        "peer_start",
    )
    _run(runtime, ["ip", "-n", PEER_NS, "link", "set", "dev", peer_name, "up"], "peer_start")
    return peer_name


def _cleanup(runtime, peer_processes: list, namespace_created: bool) -> bool:
    ok = True
    for process in peer_processes:
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2.0)
        except (OSError, subprocess.TimeoutExpired):
            ok = False
    if not namespace_created:
        return ok
    try:
        result = runtime.run(["ip", "netns", "del", PEER_NS], timeout=3.0)
        ok = ok and result.returncode == 0
    except Exception:
        ok = False
    try:
        PEER_CONF.unlink(missing_ok=True)
    except OSError:
        ok = False
    try:
        if PEER_CTRL.exists():
            for child in PEER_CTRL.iterdir():
                if child.is_file() or child.is_symlink() or child.is_socket():
                    child.unlink()
                elif child.is_dir():
                    shutil.rmtree(child)
            PEER_CTRL.rmdir()
    except OSError:
        ok = False
    return ok


def _warm_path(runtime, peer_name: str) -> None:
    """Bound link and ARP readiness separately from the lossless sample."""
    local = _macsec_stats(runtime, LOCAL_IF)[1]
    peer = _macsec_stats(runtime, peer_name, PEER_NS)[1]
    for attempt in range(6):
        result = runtime.run(
            [
                "ping",
                "-n",
                "-I",
                LOCAL_IF,
                "-s",
                "56",
                "-c",
                "1",
                "-W",
                "1",
                "-w",
                "2",
                PEER_ADDR.split("/")[0],
            ],
            timeout=4.0,
        )
        if result.returncode == 0:
            return
        if attempt < 5:
            time.sleep(0.5)
    # These codes describe observed progress only, not a diagnosed cause.
    local_after = _macsec_stats(runtime, LOCAL_IF)[1]
    peer_after = _macsec_stats(runtime, peer_name, PEER_NS)[1]
    if local_after.tx_encrypted <= local.tx_encrypted:
        raise ProbeFailure("warm_no_tx")
    if peer_after.rx_decrypted <= peer.rx_decrypted:
        raise ProbeFailure("warm_no_peer_rx")
    if peer_after.tx_encrypted <= peer.tx_encrypted:
        raise ProbeFailure("warm_no_peer_tx")
    if local_after.rx_decrypted <= local.rx_decrypted:
        raise ProbeFailure("warm_no_rx")
    raise ProbeFailure("warm_no_reply")


def _measure_path(runtime) -> tuple[int, int]:
    """Use an integer iputils deadline and classify errors without output."""
    ping_result = runtime.run(
        [
            "ping",
            "-n",
            "-I",
            LOCAL_IF,
            "-s",
            "56",
            "-c",
            str(PING_COUNT),
            "-W",
            "1",
            "-w",
            str(PING_TIMEOUT_SECONDS - 1),
            PEER_ADDR.split("/")[0],
        ],
        timeout=PING_TIMEOUT_SECONDS,
    )
    if ping_result.returncode != 0:
        raise ProbeFailure("ping_loss" if ping_result.returncode == 1 else "ping_command")
    try:
        ping_tx, ping_rx = parse_ping(ping_result.stdout.decode("utf-8", errors="strict"))
    except (AttributeError, UnicodeDecodeError, ValueError) as exc:
        raise ProbeFailure("ping_summary") from exc
    return ping_tx, ping_rx


def probe(runtime=None) -> tuple[str, dict[str, int] | str]:
    runtime = runtime or GuestRuntime()
    peer_processes = []
    namespace_created = False
    reason = None
    metrics: dict[str, int] | None = None
    try:
        _verify_preflight(runtime)
        cak = secrets.token_bytes(16).hex()
        ckn = secrets.token_bytes(32).hex()
        _run(runtime, ["ip", "netns", "add", PEER_NS], "namespace")
        namespace_created = True
        peer_name = _setup_peer(runtime, cak, ckn, peer_processes)
        _config_vyos(runtime, cak, ckn)
        _wait_for_mka(runtime, peer_name)
        _warm_path(runtime, peer_name)
        local_before = _macsec_stats(runtime, LOCAL_IF)[1]
        peer_before = _macsec_stats(runtime, peer_name, PEER_NS)[1]
        ping_tx, ping_rx = _measure_path(runtime)
        local_after = _macsec_stats(runtime, LOCAL_IF)[1]
        peer_after = _macsec_stats(runtime, peer_name, PEER_NS)[1]
        metrics = {
            "ping_tx": ping_tx,
            "ping_rx": ping_rx,
            "tx_encrypted_delta": local_after.tx_encrypted - local_before.tx_encrypted,
            "rx_decrypted_delta": local_after.rx_decrypted - local_before.rx_decrypted,
            "peer_tx_encrypted_delta": peer_after.tx_encrypted - peer_before.tx_encrypted,
            "peer_rx_decrypted_delta": peer_after.rx_decrypted - peer_before.rx_decrypted,
        }
        if (
            ping_tx != PING_COUNT
            or ping_rx != PING_COUNT
            or any(
                metrics[key] < (3 if key.endswith("encrypted_delta") else 3 * 84)
                for key in (
                    "tx_encrypted_delta",
                    "rx_decrypted_delta",
                    "peer_tx_encrypted_delta",
                    "peer_rx_decrypted_delta",
                )
            )
        ):
            raise ProbeFailure("counter_validation")
    except ProbeFailure as exc:
        reason = exc.reason
    except Exception:
        reason = "internal"
    finally:
        if not _cleanup(runtime, peer_processes, namespace_created):
            reason = "cleanup"
    return ("FAIL", reason or "internal") if reason else ("PASS", metrics or {})


def marker(status: str, details: dict[str, int] | str) -> str:
    if status == "PASS" and isinstance(details, dict):
        fields = (
            "ping_tx",
            "ping_rx",
            "tx_encrypted_delta",
            "rx_decrypted_delta",
            "peer_tx_encrypted_delta",
            "peer_rx_decrypted_delta",
        )
        if set(details) != set(fields) or any(
            not isinstance(details[name], int) for name in fields
        ):
            status, details = "FAIL", "internal"
        else:
            return MARKER + " status=PASS " + " ".join(f"{name}={details[name]}" for name in fields)
    reason = details if isinstance(details, str) and details in FAILURE_REASONS else "internal"
    return f"{MARKER} status=FAIL reason={reason}"


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    try:
        status, details = probe()
    except Exception:
        status, details = "FAIL", "internal"
    print("\n" + marker(status, details), flush=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
