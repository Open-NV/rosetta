#!/usr/bin/env python3
"""Bounded software MACsec peer-link down/up recovery check."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

if __package__:
    from lab.vyos.macsec import probe as base_probe
else:
    import base_probe  # Bundled in the guest ZIP.

MARKER = "ROSETTA_MACSEC_RECOVERY"
ENTRY_PATH = Path("/run/rosetta.py")
BASE_PATH = ENTRY_PATH / "base_probe.py"
PING_TIMEOUT_SECONDS = 8
FAILURE_REASONS = frozenset(
    {
        "preflight",
        "namespace",
        "peer_setup",
        "config",
        "commit",
        "mka_timeout",
        "baseline_ping",
        "baseline_counters",
        "peer_down",
        "down_state",
        "down_ping",
        "peer_restart",
        "peer_restore",
        "restore_state",
        "restore_ping",
        "restore_counters",
        "counter_validation",
        "cleanup",
        "internal",
    }
)
COUNTER_FIELDS = (
    "baseline_local_tx",
    "baseline_local_rx",
    "baseline_peer_tx",
    "baseline_peer_rx",
    "restore_local_tx",
    "restore_local_rx",
    "restore_peer_tx",
    "restore_peer_rx",
)


class RecoveryFailure(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURE_REASONS else "internal"
        super().__init__(self.reason)


def _verify_entry(entry: str | Path | None = None) -> None:
    """Accept only the expected zipapp entry and sibling base module."""
    entry = Path(entry if entry is not None else sys.argv[0])
    if entry.resolve() != ENTRY_PATH or getattr(__loader__, "archive", None) != str(ENTRY_PATH):
        raise RecoveryFailure("preflight")
    if Path(getattr(base_probe, "__file__", "")).resolve() != BASE_PATH:
        raise RecoveryFailure("preflight")


def _verify_preflight(runtime) -> None:
    _verify_entry()
    original = base_probe.__file__
    try:
        # The original probe's own guard must still run. Its archive member is
        # explicitly authenticated above, then temporarily satisfies its
        # historical zipapp-entry check without weakening any other preflight.
        base_probe.__file__ = str(ENTRY_PATH)
        base_probe._verify_preflight(runtime)
    except base_probe.ProbeFailure as exc:
        raise RecoveryFailure("preflight") from exc
    finally:
        base_probe.__file__ = original


def _run(runtime, argv, reason: str, *, timeout: float = 5.0) -> str:
    try:
        return base_probe._run(runtime, argv, reason, timeout=timeout)
    except base_probe.ProbeFailure as exc:
        raise RecoveryFailure(reason) from exc


def _ping(runtime, expected: tuple[int, int], reason: str) -> tuple[int, int]:
    # With iputils -w, count limits answers instead of transmissions.
    # Bound the process externally so a down link still gets exactly 3 probes.
    try:
        result = runtime.run(
            [
                "ping",
                "-n",
                "-I",
                base_probe.LOCAL_IF,
                "-s",
                "56",
                "-c",
                "3",
                "-W",
                "1",
                base_probe.PEER_ADDR.split("/")[0],
            ],
            timeout=PING_TIMEOUT_SECONDS,
        )
    except base_probe.ProbeFailure as exc:
        raise RecoveryFailure(reason) from exc
    try:
        counts = base_probe.parse_ping(result.stdout.decode("utf-8", errors="strict"))
    except (AttributeError, UnicodeDecodeError, ValueError) as exc:
        raise RecoveryFailure(reason) from exc
    if counts != expected:
        raise RecoveryFailure(reason)
    expected_rc = 0 if expected[1] else 1
    if result.returncode != expected_rc:
        raise RecoveryFailure(reason)
    return counts


def _parent_is_up(runtime) -> bool:
    output = _run(
        runtime,
        ["ip", "-n", base_probe.PEER_NS, "-j", "link", "show", "dev", base_probe.PEER_UNDERLAY],
        "down_state",
    )
    try:
        rows = json.loads(output)
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise ValueError("invalid-link-state")
        flags = rows[0].get("flags")
        if not isinstance(flags, list) or not all(isinstance(flag, str) for flag in flags):
            raise ValueError("invalid-link-flags")
        if rows[0].get("ifname") != base_probe.PEER_UNDERLAY:
            raise ValueError("unexpected-link")
        return "UP" in flags
    except (json.JSONDecodeError, ValueError, AttributeError, TypeError):
        raise RecoveryFailure("down_state") from None


def _set_parent(runtime, state: str, failure: str) -> None:
    if state not in {"up", "down"} or failure not in FAILURE_REASONS:
        raise RecoveryFailure("internal")
    _run(
        runtime,
        [
            "ip",
            "-n",
            base_probe.PEER_NS,
            "link",
            "set",
            "dev",
            base_probe.PEER_UNDERLAY,
            state,
        ],
        failure,
    )
    try:
        is_up = _parent_is_up(runtime)
    except RecoveryFailure as exc:
        raise RecoveryFailure(failure) from exc
    if is_up != (state == "up"):
        raise RecoveryFailure(failure)


def _peer_command() -> list[str]:
    return [
        "ip",
        "netns",
        "exec",
        base_probe.PEER_NS,
        "wpa_supplicant",
        "-Dmacsec_linux",
        "-i",
        base_probe.PEER_UNDERLAY,
        "-c",
        str(base_probe.PEER_CONF),
    ]


def _restart_peer_if_exited(runtime, peer_processes: list, old_peer_name: str) -> str:
    process = peer_processes[-1]
    if process.poll() is None:
        return old_peer_name

    # A driver may leave its owned MACsec link behind after supplicant exit.
    # Remove only the exact, discovered MACsec interface in the private peer
    # namespace before restarting with the unchanged ephemeral config file.
    try:
        listing = _run(
            runtime,
            ["ip", "-n", base_probe.PEER_NS, "-j", "-d", "link", "show"],
            "peer_restart",
        )
        links = json.loads(listing)
        matching = [
            row
            for row in links
            if isinstance(row, dict)
            and row.get("ifname") == old_peer_name
            and row.get("linkinfo", {}).get("info_kind") == "macsec"
        ]
        if matching:
            _run(
                runtime,
                ["ip", "-n", base_probe.PEER_NS, "link", "del", "dev", old_peer_name],
                "peer_restart",
            )
        process = runtime.start(_peer_command())
        peer_processes.append(process)
        deadline = time.monotonic() + base_probe.PEER_LINK_WAIT_SECONDS
        new_peer_name = ""
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RecoveryFailure("peer_restart")
            try:
                new_peer_name = base_probe.peer_macsec_name(
                    _run(
                        runtime,
                        ["ip", "-n", base_probe.PEER_NS, "-j", "-d", "link", "show"],
                        "peer_restart",
                    )
                )
                break
            except (base_probe.ProbeFailure, ValueError, json.JSONDecodeError):
                time.sleep(0.2)
        if not new_peer_name:
            raise RecoveryFailure("peer_restart")
        addr = _run(
            runtime,
            ["ip", "-n", base_probe.PEER_NS, "-j", "addr", "show", "dev", new_peer_name],
            "peer_restart",
        )
        rows = json.loads(addr)
        if not isinstance(rows, list):
            raise RecoveryFailure("peer_restart")
        present = any(
            isinstance(item, dict) and item.get("local") == base_probe.PEER_ADDR.split("/")[0]
            for row in rows
            if isinstance(row, dict)
            for item in row.get("addr_info", [])
        )
        if not present:
            _run(
                runtime,
                [
                    "ip",
                    "-n",
                    base_probe.PEER_NS,
                    "addr",
                    "add",
                    base_probe.PEER_ADDR,
                    "dev",
                    new_peer_name,
                ],
                "peer_restart",
            )
        _run(
            runtime,
            ["ip", "-n", base_probe.PEER_NS, "link", "set", "dev", new_peer_name, "up"],
            "peer_restart",
        )
        return new_peer_name
    except RecoveryFailure as exc:
        raise RecoveryFailure("peer_restart") from exc
    except Exception as exc:
        raise RecoveryFailure("peer_restart") from exc


def _deltas(before_local, after_local, before_peer, after_peer) -> tuple[int, ...]:
    return (
        after_local.tx_encrypted - before_local.tx_encrypted,
        after_local.rx_decrypted - before_local.rx_decrypted,
        after_peer.tx_encrypted - before_peer.tx_encrypted,
        after_peer.rx_decrypted - before_peer.rx_decrypted,
    )


def probe(runtime=None) -> tuple[str, tuple[int, ...] | str]:
    runtime = runtime or base_probe.GuestRuntime()
    peer_processes = []
    namespace_created = False
    reason = None
    result = None
    try:
        _verify_preflight(runtime)
        cak = base_probe.secrets.token_bytes(16).hex()
        ckn = base_probe.secrets.token_bytes(32).hex()
        _run(runtime, ["ip", "netns", "add", base_probe.PEER_NS], "namespace")
        namespace_created = True
        try:
            peer_name = base_probe._setup_peer(runtime, cak, ckn, peer_processes)
        except base_probe.ProbeFailure as exc:
            raise RecoveryFailure("peer_setup") from exc
        base_probe._config_vyos(runtime, cak, ckn)
        try:
            base_probe._wait_for_mka(runtime, peer_name)
            base_probe._warm_path(runtime, peer_name)
        except base_probe.ProbeFailure as exc:
            raise RecoveryFailure("mka_timeout") from exc

        local_before = base_probe._macsec_stats(runtime, base_probe.LOCAL_IF)[1]
        peer_before = base_probe._macsec_stats(runtime, peer_name, base_probe.PEER_NS)[1]
        _ping(runtime, (3, 3), "baseline_ping")
        local_after = base_probe._macsec_stats(runtime, base_probe.LOCAL_IF)[1]
        peer_after = base_probe._macsec_stats(runtime, peer_name, base_probe.PEER_NS)[1]
        baseline = _deltas(local_before, local_after, peer_before, peer_after)
        if not _valid_deltas(baseline):
            raise RecoveryFailure("baseline_counters")

        _set_parent(runtime, "down", "peer_down")
        _ping(runtime, (3, 0), "down_ping")

        _set_parent(runtime, "up", "peer_restore")
        peer_name = _restart_peer_if_exited(runtime, peer_processes, peer_name)
        try:
            base_probe._wait_for_mka(runtime, peer_name)
            base_probe._warm_path(runtime, peer_name)
        except base_probe.ProbeFailure as exc:
            raise RecoveryFailure("peer_restore") from exc
        if not _parent_is_up(runtime):
            raise RecoveryFailure("restore_state")

        restore_before_local = base_probe._macsec_stats(runtime, base_probe.LOCAL_IF)[1]
        restore_before_peer = base_probe._macsec_stats(runtime, peer_name, base_probe.PEER_NS)[1]
        _ping(runtime, (3, 3), "restore_ping")
        restore_after_local = base_probe._macsec_stats(runtime, base_probe.LOCAL_IF)[1]
        restore_after_peer = base_probe._macsec_stats(runtime, peer_name, base_probe.PEER_NS)[1]
        restored = _deltas(
            restore_before_local,
            restore_after_local,
            restore_before_peer,
            restore_after_peer,
        )
        if not _valid_deltas(restored):
            raise RecoveryFailure("restore_counters")
        result = baseline + restored
    except RecoveryFailure as exc:
        reason = exc.reason
    except base_probe.ProbeFailure as exc:
        reason = "internal" if exc.reason not in FAILURE_REASONS else exc.reason
    except Exception:
        reason = "internal"
    finally:
        # If the disruption was applied, attempt to restore the disposable
        # peer parent before the inherited cleanup terminates exact processes
        # and removes the namespace. Cleanup remains authoritative on failure.
        if namespace_created:
            try:
                if not _parent_is_up(runtime):
                    _set_parent(runtime, "up", "peer_restore")
            except RecoveryFailure:
                if reason is None:
                    reason = "peer_restore"
        if not base_probe._cleanup(runtime, peer_processes, namespace_created):
            reason = "cleanup"
    return ("FAIL", reason or "internal") if reason else ("PASS", result or ())


def _valid_deltas(values: tuple[int, ...]) -> bool:
    if len(values) != 4:
        return False
    return (
        all(type(value) is int and 0 < value <= 10**9 for value in values)
        and values[0] >= 3
        and values[2] >= 3
        and values[1] >= 3 * 84
        and values[3] >= 3 * 84
    )


def marker(status: str, details: tuple[int, ...] | str) -> str:
    if status == "PASS" and isinstance(details, tuple) and len(details) == 8:
        if _valid_deltas(details[:4]) and _valid_deltas(details[4:]):
            return f"{MARKER} PASS 3 3 3 0 3 3 " + " ".join(map(str, details))
    reason = details if isinstance(details, str) and details in FAILURE_REASONS else "internal"
    return f"{MARKER} FAIL {reason}"


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    try:
        status, details = probe()
    except Exception:
        status, details = "FAIL", "internal"
    print("\n" + marker(status, details), flush=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
