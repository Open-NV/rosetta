"""Run and replay the isolated direct-FRR IGMP qualification trial."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.igmp import guest
from lab.sonic.rip.probe import IMAGE, PIN, require

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.igmp"
GUEST_SHA256 = "4af1dc4caffa47b3f7986021f90e574b9f2666ef8a2ef7eca6c4e9b7c9c0deb5"


def expected(quiet, joined, seconds):
    lines = [
        "ip igmp",
        "ip igmp last-member-query-count 3",
        "ip igmp last-member-query-interval 25",
        "ip igmp query-max-response-time 80",
    ]
    if seconds == 150:
        lines.append("ip igmp query-interval 150")
    if joined:
        lines.append("ip igmp join-group 232.64.0.1 192.0.2.100")
    return {
        "config": sorted(lines),
        "response": "quiet" if quiet else "no-changes-note",
        "joined": joined,
        "interface": {
            "version": 3,
            "local_querier": True,
            "query_interval": seconds,
            "query_response_msec": 8000,
            "last_member_count": 3,
            "last_member_timeout_msec": 7500,
        },
    }


EXPECTED_OBSERVATIONS = {
    "interface": "private-veth-ready",
    "daemons": ["zebra", "mgmtd", "pimd"],
    "initial": expected(True, False, 125),
    "join_command_exit": 0,
    "join": expected(False, True, 125),
    "changed": expected(False, True, 150),
    "restored": expected(False, True, 125),
    "final": expected(False, False, 125),
}


def inputs():
    require(
        IMAGE == frr_lab.IMAGE
        and PIN["build_label"] == "master.1318746-cbd805516"
        and PIN["artifact_sha256"]
        == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    program = (BASE / "guest.py").read_bytes().decode("ascii")
    require(hashlib.sha256(program.encode("ascii")).hexdigest() == GUEST_SHA256)
    return ["-I", "-c", program]


def check(result):
    require(type(result) is dict and "phase" in result)
    if result["phase"] != "complete":
        require(
            set(result) == {"phase", "execution", "config_db_applied", "completed_observations"}
            and result["phase"] in guest.STEPS
            and result["execution"] == "direct-packaged-frr"
            and result["config_db_applied"] is False
            and type(result["completed_observations"]) is list
            and set(result["completed_observations"]) <= set(EXPECTED_OBSERVATIONS)
        )
        return {
            "matched": False,
            "phase": result["phase"],
            "completed_observations": sorted(result["completed_observations"]),
            "execution": result["execution"],
            "config_db_applied": False,
        }
    require(
        set(result)
        == {
            "phase",
            "execution",
            "config_db_applied",
            "normal_startup",
            "hardware_tested",
            "observations",
        }
        and result["execution"] == "direct-packaged-frr"
        and result["config_db_applied"] is False
        and result["normal_startup"] is False
        and result["hardware_tested"] is False
        and json.dumps(result["observations"], sort_keys=True)
        == json.dumps(EXPECTED_OBSERVATIONS, sort_keys=True)
    )
    return {
        "matched": True,
        "execution": "direct-packaged-frr",
        "frr": "10.7.1",
        "daemons": ["zebra", "mgmtd", "pimd"],
        "config_db_applied": False,
        "normal_startup": False,
        "hardware_tested": False,
        "observations": result["observations"],
        "guest_sha256": GUEST_SHA256,
        "build_label": PIN["build_label"],
        "image_config_id": IMAGE,
    }


def run():
    return check(frr_lab.execute(inputs(), LABEL, timeout=90))


if __name__ == "__main__":
    try:
        result = run()
        print(json.dumps(result, sort_keys=True, indent=2))
        if not result["matched"]:
            sys.exit(1)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError):
        sys.exit("Isolated direct-FRR IGMP check failed")
