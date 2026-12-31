"""Summarize a local SONiC route probe without printing files, addresses or raw packets."""

import json
import sys
from pathlib import Path

from lab.sonic.rip.startup.run import CONTROL, CONTROL_SHA, HASHES, IMAGE, METADATA, METADATA_SHA
from lab.sonic.rip.startup.traffic import COUNT, DEST, STAGES

GATEWAYS = {"plain": "first", "tagged": "second", "withdrawn": None}


def expected(kind, stage):
    target = {"route": GATEWAYS[stage], "outside": None, "return": "client"}.get(kind, kind)
    return {
        "sent": COUNT,
        "ingress": COUNT,
        "egress": COUNT if target else 0,
        **{key: COUNT if key == target else 0 for key in ("first", "second", "client")},
    }


def assess(report):
    """Require ingress, both directly connected gateways, return traffic and off-prefix controls."""
    if (
        report["image_config_id"] != IMAGE
        or report["network"] != "none"
        or report["input_sha256"] != {**HASHES, METADATA: METADATA_SHA, CONTROL: CONTROL_SHA}
        or report["complete"] is not True
        or report["removed"] is not True
        or report["traffic"]["ip_forward"] is not True
        or set(report["traffic"]["phases"]) != set(STAGES)
    ):
        raise ValueError("Incomplete or unrelated observations")
    result = {}
    for stage, hop in GATEWAYS.items():
        sample = report["traffic"]["phases"][stage]
        targets = [hop] if hop else []
        states = [sample[key] for key in ("before", "ready", "after")]
        control = report["phases"][stage]["later"]["control"]
        installed = [
            {
                "static": True,
                "selected": True,
                "installed": True,
                "paths": [{"hop": gateway, "active": True, "fib": True}],
            }
            for gateway in targets
        ]
        counts = sample["counts"]
        errors = sample["errors"]
        clean = all(type(v) is int for v in errors.values()) and errors == {
            "unexpected": 0,
            "duplicates": 0,
            "wrong_mac": 0,
            "wrong_link": 0,
        }
        if set(counts) != set(DEST):
            raise ValueError("Missing probe")

        def matches(kind):
            observed = counts[kind]
            return all(type(v) is int for v in observed.values()) and observed == expected(
                kind, stage
            )

        routes = (
            control["zebra"] == installed
            and all(
                route[key] is True
                for route in control["zebra"]
                for key in ("static", "selected", "installed")
            )
            and all(
                path["active"] is True and path["fib"] is True
                for route in control["zebra"]
                for path in route["paths"]
            )
            and all(control[k] == targets for k in ("saved", "config_db", "running", "linux"))
            and all(x["config_db"] == x["linux"] == targets for x in states)
        )
        controls = all(matches(kind) for kind in ("first", "second", "return", "outside"))
        result[stage] = {
            "route_state": routes,
            "controls": controls,
            "clean_capture": clean,
            "software_delivery": routes and controls and clean and matches("route"),
            "fpm_connection": all(
                s["fpm_configured"] is True and s["fpm_session"] is True for s in states
            ),
            "application_route": all(x["app_db"] == targets for x in states[1:]),
            "simulated_switch_route": all(x["asic"] == targets for x in states[1:]),
        }
    return result


def main(path):
    try:
        result = assess(json.loads(Path(path).read_bytes()))
    except (IndexError, ValueError, KeyError, TypeError, AttributeError, OSError):
        return 2
    print(json.dumps(result, indent=2))
    return 0 if all(all(stage.values()) for stage in result.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else 2)
