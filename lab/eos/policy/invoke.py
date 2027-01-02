#!/usr/bin/env python3
"""Run the narrowly allowlisted route-policy exchange in the isolated guest."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PEER_DIR = Path(__file__).resolve().parents[1] / "peer"
sys.path.insert(0, str(PEER_DIR))
import invoke as peer_invoke  # noqa: E402

ALLOWED_IN = "203.0.113.0/25"
DENIED_IN = "203.0.113.128/25"
ALLOWED_OUT = "198.51.100.0/25"
DENIED_OUT = "198.51.100.128/25"
peer_invoke.WORKER_EVENTS = set(peer_invoke.WORKER_EVENTS) | {
    "peer_prefixes_sent",
    "export_policy_verified",
    "export_med_75_verified",
    "export_standard_present",
    "export_standard_absent",
}


class PolicyError(RuntimeError):
    pass


def query(cid: str, prefix: str) -> str:
    return peer_invoke.eos_query(cid, prefix)


def accepted_and_denied(output: str) -> tuple[str | None, bool]:
    rows = peer_invoke.best_route_rows(output, ALLOWED_IN)
    accepted = rows[0] if rows else None
    denied_present = any(DENIED_IN in line.split() for line in output.splitlines())
    if accepted is not None:
        fields = accepted.split()
        idx = fields.index(ALLOWED_IN)
        if idx + 1 >= len(fields) or fields[idx + 1] != peer_invoke.PEER_IP:
            accepted = None
    return accepted, denied_present


def inbound_preference(output: str) -> dict:
    """Match the labeled column on the unique selected test path, including optional AIGP."""
    row, denied = accepted_and_denied(output)
    if not row or denied or len(peer_invoke.best_route_rows(output, ALLOWED_IN)) != 1:
        raise PolicyError("Missing unique inbound path")
    fields = row.split()
    path = fields[fields.index(ALLOWED_IN) + 1 :]
    headers = [
        line.split()
        for line in output.splitlines()
        if "Next Hop" in " ".join(line.split()) and "Weight" in line
    ]
    layouts = (
        "Network Next Hop Metric LocPref Weight Path".split(),
        "Network Next Hop Metric AIGP LocPref Weight Path".split(),
    )
    if len(headers) != 1 or headers[0] not in layouts:
        # Only expose recognized labels and counts, never arbitrary CLI output.
        labels = set(layouts[1] + ["AS", "LocPrf", "Prefix", "LocalPref", "MED"])
        shape = [[field if field in labels else "?" for field in line] for line in headers]
        raise PolicyError(f"Unexpected preference columns {shape}, path length {len(path)}")
    aigp = "AIGP" in headers[0]
    if (
        len(path) != 6 + int(aigp)
        or path[-4] != "150"
        or path[-2:] != ["64513", "i"]
        or any(part not in ("0", "-") for part in [*path[1:-4], path[-3]])
    ):
        raise PolicyError(
            f"Unexpected inbound preference or AS path, AIGP={aigp}, path length {len(path)}"
        )
    return {
        "header": " ".join(headers[0]),
        "selected": " ".join([ALLOWED_IN, *path]),
        "local_preference": int(path[-4]),
    }


def local_exports_selected(output: str) -> bool:
    return (
        peer_invoke.valid_eos_response(output, ALLOWED_OUT)
        and peer_invoke.selected_route_readback(output, ALLOWED_OUT) is not None
        and peer_invoke.selected_route_readback(output, DENIED_OUT) is not None
    )


def post_withdrawal_ok(output: str) -> bool:
    if not peer_invoke.valid_eos_response(output, ALLOWED_OUT):
        return False
    return local_exports_selected(output) and not any(
        prefix in line.split() for line in output.splitlines() for prefix in (ALLOWED_IN, DENIED_IN)
    )


def save_evidence(fields: dict[str, object]) -> Path:
    root = Path(
        os.environ.get(
            "ROSETTA_CACHE_DIR",
            str(Path.home() / "Library" / "Caches" / "opennv-rosetta" / "eos"),
        )
    )
    mode = "policy-continue" if fields.get("inbound_rechecked_after_export") else "policy"
    if "inbound_path_samples" in fields:
        mode = "policy-preference"
    if "community_selector" in fields:
        selector = fields["community_selector"]
        if selector not in ("standard", "extended"):
            raise PolicyError("Unknown community experiment")
        root = root / ("policy-" + selector)
    else:
        root = root / ("policy-med" if "exported_med" in fields else mode)
    root.mkdir(parents=True, exist_ok=True)
    root.chmod(0o700)
    now = dt.datetime.now(dt.timezone.utc)
    report = {
        "captured_utc": now.isoformat(),
        "container_network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "synthetic_policy": {
            "accepted_inbound": ALLOWED_IN,
            "denied_inbound": DENIED_IN,
            "accepted_outbound": ALLOWED_OUT,
            "denied_outbound": DENIED_OUT,
        },
        "checks": fields,
        "raw_cli_output_retained": False,
    }
    path = root / ("policy-" + now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    temp = path.with_suffix(".json.part")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    temp.replace(path)
    path.chmod(0o600)
    return path


def worker_source(med: bool = False, selector: str | None = None) -> str:
    codec = (PEER_DIR / "peer_worker.py").read_text(encoding="utf-8")
    codec = codec.split('\nif __name__ == "__main__":', 1)[0]
    policy = Path(__file__).with_name("peer_worker.py").read_text(encoding="utf-8")
    if med:
        codec += "\n" + Path(__file__).with_name("med_wire.py").read_text(encoding="utf-8")
        codec += "\nCHECK_EXPORT_MED = True\n"
    if selector is not None:
        if not med or selector not in ("standard", "extended"):
            raise PolicyError("Community selector needs the pinned MED policy")
        codec += "\n" + Path(__file__).with_name("community_wire.py").read_text(encoding="utf-8")
        codec += "\nEXPECT_STANDARD = " + str(selector == "standard") + "\n"
    return codec + "\n" + policy


def run(
    cid: str,
    continuation: bool = False,
    med: bool = False,
    selector: str | None = None,
    preference: bool = False,
) -> int:
    peer_invoke.verify_container(cid)
    proc: subprocess.Popen[bytes] | None = None
    try:
        proc = subprocess.Popen(
            peer_invoke.peer_command(cid, worker_source(med, selector)),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        events = peer_invoke.EventReader(proc)
        peer_invoke.next_event(events, "peer_listener_ready", 10)
        peer_invoke.next_event(events, "bgp_established", 55)
        peer_invoke.next_event(events, "peer_prefixes_sent", 5)

        accepted_row = None
        denied_present = True
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            output = query(cid, ALLOWED_IN)
            accepted_row, denied_present = accepted_and_denied(output)
            if accepted_row is not None and not denied_present and local_exports_selected(output):
                break
            time.sleep(1)
        else:
            raise PolicyError("inbound policy or local export candidates did not match")
        preferences = [inbound_preference(output)] if preference else []
        peer_invoke.control(proc, "CHECK_INBOUND")
        peer_invoke.next_event(events, "export_policy_verified", 15)

        if continuation or med or preference:
            stable = query(cid, ALLOWED_IN)
            selected, denied = accepted_and_denied(stable)
            if not selected or denied or not local_exports_selected(stable):
                raise PolicyError("policy changed before the peer withdrawal")
            if preference:
                preferences.append(inbound_preference(stable))

        peer_invoke.control(proc, "WITHDRAW")
        peer_invoke.next_event(events, "withdraw_sent", 5)
        withdrawn = False
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if post_withdrawal_ok(query(cid, ALLOWED_OUT)):
                withdrawn = True
                break
            time.sleep(1)
        if not withdrawn:
            raise PolicyError("inbound accepted prefix remained after withdrawal")

        peer_invoke.control(proc, "FINISH")
        if med:
            peer_invoke.next_event(events, "export_med_75_verified", 5)
        if selector is not None:
            peer_invoke.next_event(
                events,
                "export_standard_present" if selector == "standard" else "export_standard_absent",
                5,
            )
        peer_invoke.next_event(events, "completed", 5)
        if proc.wait(timeout=5) != 0:
            raise PolicyError("peer worker did not exit cleanly")
        saved = save_evidence(
            {
                **(
                    {"inbound_rechecked_after_export": True}
                    if continuation or med or preference
                    else {}
                ),
                **({"inbound_path_samples": preferences} if preference else {}),
                **({"exported_med": 75} if med else {}),
                **(
                    {
                        "community_selector": selector,
                        "exported_standard_communities": ["64512:120"]
                        if selector == "standard"
                        else [],
                        "other_community_attributes": False,
                    }
                    if selector
                    else {}
                ),
                "inbound_allowed_selected_via_peer": True,
                "inbound_denied_absent": True,
                "both_export_candidates_selected_locally": True,
                "outbound_exact_set": [ALLOWED_OUT],
                "outbound_denied_absent": True,
                "accepted_inbound_absent_after_withdrawal": True,
                "local_allowed_export_still_present": True,
                "local_denied_export_still_present": True,
            }
        )
        print("inbound_allow_verified")
        print("inbound_deny_verified")
        print("outbound_exact_allowlist_verified")
        print("accepted_inbound_withdrawal_verified")
        print(f"sanitized_policy_readback_saved {saved}")
        return 0
    finally:
        if proc is not None and proc.stdin is not None:
            try:
                peer_invoke.control(proc, "ABORT")
            except Exception:
                pass
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


def main() -> int:
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in (
        [],
        ["policy"],
        ["policy-preference"],
        ["policy-continue"],
        ["policy-med"],
        ["policy-standard"],
        ["policy-extended"],
    ):
        print(
            "Usage: invoke.py OWNED_CONTAINER_ID [policy|policy-preference|policy-continue|policy-med|policy-standard|policy-extended]",
            file=sys.stderr,
        )
        return 2
    try:
        selector = (
            {"policy-standard": "standard", "policy-extended": "extended"}.get(sys.argv[2])
            if len(sys.argv) == 3
            else None
        )
        return run(
            sys.argv[1],
            sys.argv[2:] == ["policy-continue"],
            sys.argv[2:] == ["policy-med"] or selector is not None,
            selector,
            preference=sys.argv[2:] == ["policy-preference"],
        )
    except (PolicyError, peer_invoke.CheckError, OSError, subprocess.SubprocessError) as exc:
        detail = (
            str(exc)
            if isinstance(exc, (PolicyError, peer_invoke.CheckError))
            else type(exc).__name__
        )
        print(f"EOS BGP policy check failed: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
