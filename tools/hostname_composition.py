"""Check each frozen configuration twice with an independent hostname change."""

from __future__ import annotations

import json
import re
import runpy
from collections import Counter
from copy import deepcopy
from pathlib import Path

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.render import normalized


def _commands(profile, text, old, new, first):
    if profile == "sonic":
        raw = json.loads(text)
        data = raw.pop("DEVICE_METADATA", {})
        row = data.setdefault("localhost", {})
        if row.get("hostname") != old:
            raise ValueError("Inconsistent SONiC hostname in reference")
        row["hostname"] = new
        extra = {"DEVICE_METADATA": data}
        return json.dumps(extra | raw if first else raw | extra)

    prefix = {
        "iosxe_sdwan": " host-name ",
        "vyos": "set system host-name ",
    }.get(profile, "hostname ")
    if old is not None:
        # Replace only a complete command. Never substitute in a description,
        # policy, or banner containing the same word.
        pattern = rf"^{prefix}({re.escape(old)}|'{re.escape(old)}')$"
        changed, count = re.subn(pattern, prefix + new, text, flags=re.MULTILINE)
        if count != 1:
            raise ValueError("Expected exactly one explicit hostname")
        return changed
    addition = prefix + new + "\n"
    if profile == "iosxe_sdwan":
        addition = "system\n" + addition
    if profile != "vyos":
        addition += "!\n"
    if first:
        return addition + text
    return text + ("" if text.endswith("\n") else "\n") + addition


def trials(profile, text, model):
    """Produce a native input and independent target model for each change."""
    old = model[ROOT].get("system", {}).get("config", {}).get("hostname")
    names = (name for name in ("LAB-EDGE", "LAB-EDGE-2", "LAB-EDGE-3") if name != old)
    for first in (True, False):
        name = next(names)
        edited = _commands(profile, text, old, name, first)
        expected = deepcopy(model)
        expected[ROOT].setdefault("system", {}).setdefault("config", {})["hostname"] = name
        action = ("first" if first else "last") if old is None else "rename"
        yield action, edited, expected


def audit(cases):
    profiles = {}
    failures = []
    for profile, group, case_id, text, expected in cases:
        counts = profiles.setdefault(profile, Counter())
        counts["inputs"] += 1
        for index, (action, source, oracle) in enumerate(trials(profile, text, expected), 1):
            counts[action] += 1
            counts["trials"] += 1
            try:
                model = parse(profile, source)
                if normalized(model) != normalized(oracle):
                    reason = "unexpected-model"
                elif normalized(parse(profile, translate(profile, model))) != normalized(oracle):
                    reason = "round-trip-drift"
                else:
                    counts["passed"] += 1
                    continue
            except ConfigError:
                reason = "rejected"
            failures.append([profile, group, case_id, action, index, reason])
    totals = sum(profiles.values(), Counter())
    if not totals["inputs"] or totals["trials"] != totals["inputs"] * 2:
        raise ValueError("Empty or incomplete composition audit")
    return {"totals": totals, "profiles": profiles, "issues": failures}


if __name__ == "__main__":
    # The installed-wheel check uses isolated Python with no checkout on sys.path.
    cases = runpy.run_path(str(Path(__file__).with_name("fixture_variants.py")))["cases"]
    report = audit(cases())
    print(json.dumps(report, indent=2))
    if report["issues"]:
        raise SystemExit(1)
