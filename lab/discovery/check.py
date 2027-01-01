"""Compare observed discovery behavior without device names or packet contents."""


def issues(report):
    steps = ("plain", "version2", "version1", "removed")
    if report.get("phase") != "complete" or set(report["observations"]) != set(steps):
        raise ValueError("Incomplete discovery observations")
    problems = []
    for name in steps:
        expected = name in ("version1", "version2")
        row = report["observations"][name]
        keys = {"before", "after", "learned"}
        if expected:
            keys |= {"age_seconds", "still_present"}
        if (
            set(row) != keys
            or type(row["learned"]) is not bool
            or (expected and type(row["still_present"]) is not bool)
        ):
            raise ValueError("Bad discovery sample")
        for boundary in ("before", "after"):
            sample = row[boundary]
            if (
                set(sample) != {"v1", "v2", "lldp", "hold"}
                or any(type(v) is not int or v < 0 for v in sample.values())
                or sample["hold"] > 255
            ):
                raise ValueError("Bad discovery counts")
            active = {key for key in ("v1", "v2") if sample[key]}
            if bool(sample["hold"]) != bool(active):
                raise ValueError("Inconsistent CDP hold time")
            if boundary == "before" and not sample["lldp"]:
                problems.append(name + "-missing-lldp-control")
            wanted = {"v" + name[-1]} if expected and boundary == "after" else set()
            if active != wanted:
                problems.append(f"{name}-{boundary}-unexpected-versions")
        if row["learned"] is not expected:
            problems.append(name + "-neighbor-mismatch")
        if expected:
            if type(row["age_seconds"]) is not int or row["age_seconds"] < 22:
                raise ValueError("Insufficient aging window")
            if row["still_present"] is not False:
                problems.append(name + "-did-not-expire")
    return problems


def vyos_counts(report):
    """Keep a changed command tree visible even if discovery stops on the link."""
    import hashlib

    from lab.vyos.cdp_wire import bundle

    problems = issues(report)
    rollback = report["rollback"]
    options = report["location_and_management"]
    expected = ["plain", "version2"]
    if rollback == "clean":
        expected.append("removed")
    if (
        report["archive_sha256"] != hashlib.sha256(bundle.archive()).hexdigest()
        or rollback not in {"clean", "empty-parent", "still-enabled", "other"}
        or report["readbacks"] != expected
        or options not in {"exact", "with-port-parent", "changed", "skipped"}
        or (options == "skipped") != (rollback in {"still-enabled", "other"})
    ):
        raise ValueError("Bad discovery readbacks")
    failed = len({item.partition("-")[0] for item in problems})
    failed += int(rollback != "clean") + int(options not in {"exact", "with-port-parent"})
    return {
        "passed": 6 - failed,
        "failed": failed,
        "rollback": rollback,
        "location_and_management": options,
        "protocol_issues": problems,
    }
