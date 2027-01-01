"""Export just the allowlisted NTP observations from a private, framed trial."""

import argparse
import json
from pathlib import Path

from lab.vyos.ntp_recovery import preflight as recovery
from lab.vyos.ntp_review import preflight as settings

CLIENTS = (
    "127.0.0.0/8",
    "169.254.0.0/16",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "::1/128",
    "fe80::/10",
    "fc00::/7",
)
DEFAULTS = [f"set service ntp allow-client address '{c}'" for c in CLIENTS] + [
    f"set service ntp server time{n}.vyos.net" for n in range(1, 4)
]
DIRECTIVES = {
    "allow 192.0.2.0/24",
    "allow 2001:db8:10::/64",
    "bindacqaddress 127.0.0.1",
    "bindaddress 127.0.0.1",
    "hwtimestamp eth0",
    "hwtimestamp eth0 rxfilter none",
    "hwtimestamp *",
    "local stratum 8",
    "ptpport 10319",
    "pool pool.example.org iburst noselect minpoll 6 maxpoll 10",
    "server 192.0.2.123 iburst prefer xleave port 10319 minpoll 4 maxpoll 8 presend 5 extfield F323",
    "server 2001:db8::123 iburst minpoll 6 maxpoll 10",
    "server time.example.org iburst nts minpoll 6 maxpoll 10",
}
PLANS = {"settings": settings, "recovery": recovery}
_ERROR = "Unexpected VyOS NTP observation"


def _choice(value, choices):
    if value not in choices:
        raise ValueError(_ERROR)
    return value


def _bit(value):
    return _choice(value, {"0", "1"}) == "1"


def export(plan, text):
    module = PLANS[plan]
    allowed = set(DEFAULTS)
    for cmd in module.inputs():
        if cmd.startswith("set "):
            left, _, last = cmd.rpartition(" ")
            allowed.update((cmd, f"{left} '{last}'"))
    rows = iter(text.splitlines())
    snapshots = []

    def take(*prefix, size=0):
        fields = next(rows, "").split("\t")
        if fields[: len(prefix)] != list(prefix) or len(fields) != len(prefix) + size:
            raise ValueError(_ERROR)
        return fields[len(prefix) :]

    def read(tag):
        take("begin", tag)
        config, chrony = [], []
        while True:
            kind, value = take(size=2)
            if kind == "active":
                break
            if kind == "row" and not chrony:
                config.append(_choice(value, allowed))
            elif kind == "chrony":
                chrony.append(_choice(value, DIRECTIVES))
            else:
                raise ValueError(_ERROR)
        if not set(DEFAULTS) <= set(config) or any(len(v) != len(set(v)) for v in (config, chrony)):
            raise ValueError(_ERROR)
        item = {"native": "\n".join(config), "chrony": chrony, "active": _bit(value)}
        if module is recovery:
            state, result, reply, unreachable, hardware = take("health", size=5)
            item["health"] = {
                "state": _choice(
                    state, {"active", "activating", "inactive", "failed", "deactivating", "unknown"}
                ),
                "result": _choice(
                    result,
                    {"success", "exit-code", "signal", "timeout", "start-limit-hit", "unknown"},
                ),
                "tracking_reply": _bit(reply),
                "daemon_unreachable": _bit(unreachable),
                "hardware_timestamp_error": _bit(hardware),
            }
        take("end", tag)
        if item not in snapshots:
            snapshots.append(item)
        return snapshots.index(item)

    baseline = read("baseline")
    stages = []
    for name, (first, last) in module.STAGES.items():
        for index in range(first, last + 1):
            take("set", name, str(index), "prompt")
        reason = _choice(take("reason", name, size=1)[0], {"transport", "hardware", "unspecified"})
        commit = _choice(take("commit", name, size=1)[0], {"diagnostic", "prompt"})
        stages.append(
            {
                "name": name,
                "commit": commit,
                "reason": reason,
                "first": read(name + "-1"),
                "repeat": read(name + "-2"),
            }
        )
    if next(rows, None) is not None:
        raise ValueError(_ERROR)
    return {
        "plan": plan,
        "input_sha256": module.DIGEST,
        "baseline": baseline,
        "stages": stages,
        "snapshots": snapshots,
    }


def counts(observed, expected):
    """Count whole stage matches, including expected rejections and service outages."""
    if any(observed[key] != expected[key] for key in ("plan", "input_sha256")):
        raise ValueError("Unexpected VyOS NTP capture identity")

    def snapshot(evidence, index):
        item = evidence["snapshots"][index]
        health = item.get("health", {})
        # A restarting service may change lifecycle state between the two polls.
        return (
            item["native"],
            item["chrony"],
            item["active"],
            health.get("tracking_reply"),
            health.get("daemon_unreachable"),
        )

    def stages(evidence):
        yield snapshot(evidence, evidence["baseline"])
        for row in evidence["stages"]:
            yield (
                row["name"],
                row["commit"],
                row["reason"],
                snapshot(evidence, row["first"]),
                snapshot(evidence, row["repeat"]),
            )

    comparisons = [a == b for a, b in zip(stages(observed), stages(expected), strict=True)]
    return {"passed": sum(comparisons), "failed": comparisons.count(False)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(args.plan, args.observations.read_text(encoding="ascii")), indent=2))
