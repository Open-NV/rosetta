"""Verify the policy comparison using ordered device observations, offline."""

import hashlib
import re

from lab.vyos.bgp_limits import policy_bundle, policy_probe, report

FIELDS = (
    "established",
    "updates_received",
    "accepted_prefixes",
    "missing_inbound_policy",
    "missing_outbound_policy",
    "import_map",
    "export_map",
)


def _check(condition, detail):
    if not condition:
        raise ValueError("Invalid eBGP policy evidence, " + detail)


def _readback(lines, phase, planned):
    records = []
    for _ in range(0, len(planned), 8):
        line = next(lines, "")
        prefix = f"read {phase} "
        _check(line.startswith(prefix), "wrong readback stage")
        records.append("read initial " + line[len(prefix) :])
    return report.decode_readback(iter(records), planned)


def _observe(lines, stage, prior):
    result = {}
    for version in (4, 6):
        prefix = f"counts {stage} {version} "
        line = next(lines, "")
        _check(line.startswith(prefix), "wrong counter stage")
        raw = line[len(prefix) :].split(" ")
        _check(
            len(raw) == len(FIELDS) and all(re.fullmatch("0|[1-9][0-9]{0,4}", v) for v in raw),
            "counter format",
        )
        fields = dict(zip(FIELDS, map(int, raw), strict=True))
        _check(fields["established"] == 1, "peer unavailable")
        _check(all(fields[k] in (0, 1) for k in FIELDS if k != "updates_received"), "counter range")
        family = f"ipv{version}"
        if prior:
            _check(fields["updates_received"] > prior[family]["updates_received"], "no new update")
        else:
            _check(fields["accepted_prefixes"] == 0, "pre-existing route")
        result[family] = fields
    state = next(lines, "").split(" ")
    _check(len(state) == 12 and state[:2] == ["state", stage], "route sample")
    for offset, family in ((2, "ipv4"), (7, "ipv6")):
        row = result[family]
        bits, hop, *others = state[offset : offset + 5]
        _check(others == ["absent"] * 3, "unrelated route")
        _check(
            (bits, hop) == (("1000", "peer") if row["accepted_prefixes"] else ("0000", "absent")),
            "BGP and kernel route disagreement",
        )
        row["bgp"] = bits
        row["kernel"] = hop
    return result


def _verify_phase(phase, stages):
    """Require matching policy indicators, actual updates and both route tables."""
    required = phase != "default"
    # FRR can omit its default from the running configuration. Require the
    # neighbor's per-direction flags even when no process line is printed.
    valid_modes = {"required", "implicit"} if required else {"disabled"}
    _check(stages["backend"] in valid_modes, "effective policy mode")
    for version in (4, 6):
        family = f"ipv{version}"
        attached = phase == "import46" or (phase == "import4" and version == 4)
        blocked = required and not attached
        for stage in ("before", "at-limit", "repeat"):
            record = stages[stage][family]
            _check(record["import_map"] == int(attached) and not record["export_map"], "filters")
            _check(record["missing_inbound_policy"] == int(blocked), "import requirement")
            _check(record["missing_outbound_policy"] == int(required), "export requirement")
            expected = int(stage != "before" and not blocked)
            _check(record["accepted_prefixes"] == expected, "expected prefixes")
        returned = "returned" in stages["replies"][family]
        _check(returned == (not required), "returned advertisement")


# The first comparison runner stopped after announcing the fourth phase.
# Pin that exact archive separately from new full and dual-only runs.
INTERRUPTED_SHA = "ba20da546ed81749c246e71f7832a1f301d088e3777c5231ee3569b7061d563e"


def replay(progress, *, attempt="full"):
    """Decode completed phases only. A timeout can never pass as a complete trial."""
    lines = iter(progress.splitlines())

    def expect(value):
        _check(next(lines, None) == value, value)

    _check(attempt in {"full", "timeout", "dual"}, "attempt")
    digest = (
        INTERRUPTED_SHA
        if attempt == "timeout"
        else hashlib.sha256(policy_bundle.archive(dual_only=attempt == "dual")).hexdigest()
    )
    expect("start " + digest)
    for event in ("login", "shell", "verified", "started", "step baseline"):
        expect(event)
    observations = {}
    saved = {}
    for phase, commands in policy_probe.phases().items():
        if attempt == "dual" and phase != "import46":
            continue
        expect("step phase " + phase)
        if attempt == "timeout" and phase == "import46":
            _check(next(lines, None) is None, "timeout boundary")
            return observations, saved
        saved[phase] = _readback(lines, phase, commands)
        backend = next(lines, "").split(" ")
        _check(
            backend[:3] == ["step", "backend", phase]
            and len(backend) == 7
            and backend[-2:] == ["1", "1"],
            "backend prefix limits",
        )
        modes = {("0", "0"): "implicit", ("1", "0"): "required", ("0", "1"): "disabled"}
        mode = modes.get(tuple(backend[3:5]))
        _check(mode is not None, "backend requirement")
        stages = {"backend": mode}
        previous = None
        for stage in ("before", "at-limit", "repeat"):
            expect("step peer-" + stage)
            stages[stage] = _observe(lines, stage, previous)
            previous = stages[stage]
        replies = {}
        for version in (4, 6):
            prefix = f"step replies-{version}-"
            line = next(lines, "")
            _check(line.startswith(prefix), "reply stage")
            values = line[len(prefix) :].split(",")
            if values == ["none"]:
                values = []
            _check(len(values) <= 12 and set(values) <= {"empty", "returned"}, "unexpected reply")
            replies[f"ipv{version}"] = values
        stages["replies"] = replies
        expect("step peer-finish")
        expect("step disconnected " + phase)
        _verify_phase(phase, stages)
        observations[phase] = stages
    expect("step cleanup")
    expect("pass")
    _check(next(lines, None) is None, "trailing event")
    return observations, saved
