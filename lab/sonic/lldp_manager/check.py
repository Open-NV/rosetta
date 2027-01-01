"""Score each SONiC LLDP sample against the exact synthetic request."""

import json

from lab.sonic.cdp import run as cdp

PRESENCE = {
    "supp_mgmt_address_tlv": "management",
    "supp_system_capabilities_tlv": "capabilities",
}
IDENTITY = ("system_name", "system_description")


def assess(report):
    """Separate contradictions from cases where the baseline already matched."""
    expected = json.loads(cdp.arguments()[-1])
    cdp.require(
        report.get("phase") == "complete"
        and report.get("final_control") is True
        and set(report["cases"]) == set(expected)
        and report["sources"]["/usr/bin/lldpmgrd"]
        == "02c5e516a6a417c67c2c9026e419e1aa5cdb339cac8d5f28ca756d6186494b49"
    )
    results = {}
    for key, native in expected.items():
        fields = native["LLDP"]["GLOBAL"]
        row = report["cases"][key]
        required = {
            "control_name_seen",
            "database_match",
            "advertised",
            "baseline_management",
            "baseline_capabilities",
        }
        if row["advertised"]:
            required |= {
                "control_name_retained",
                "description_unchanged",
                "management",
                "capabilities",
            }
            required |= {name + "_matches" for name in IDENTITY if name in fields}
        cdp.require(
            set(row) == required
            and all(type(value) is bool for value in row.values())
            and row["database_match"]
            and row["control_name_seen"]
        )
        if fields.get("enabled") == "false":
            results[key] = "mismatch" if row["advertised"] else "silent"
            continue
        if not row["advertised"]:
            results[key] = "missing-frame"
            continue
        changed = False
        mismatch = False
        for name in IDENTITY:
            if name in fields:
                mismatch |= not row[name + "_matches"]
                changed |= not row[
                    "control_name_retained" if name == "system_name" else "description_unchanged"
                ]
        for name, tlv in PRESENCE.items():
            if name in fields:
                mismatch |= row[tlv] != (fields[name] == "false")
                changed |= row[tlv] != row["baseline_" + tlv]
        results[key] = "mismatch" if mismatch else "changed" if changed else "already-matched"
    return results
