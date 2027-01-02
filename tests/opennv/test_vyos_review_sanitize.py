"""Require complete framing before an isolated console result can be published."""

import pytest

from lab.vyos.commit_review.sanitize import PLANS, inputs, sanitize


def transcript(plan):
    rows = [
        "begin\tbaseline",
        "row\tset system config-management commit-revisions '100'",
        "end\tbaseline",
    ]
    if plan in {"filter_review", "acl_review", "icmp_review"}:
        rows.pop(1)  # These plans only read their matching policy rows.
    for stage, indices in PLANS[plan].items():
        for index in indices:
            rows.append(f"set\t{stage}\t{index}\tprompt")
        rows.append(f"commit\t{stage}\t" + ("discarded" if stage == "discard" else "prompt"))
        for n in (1, 2):
            rows.extend([f"begin\t{stage}-{n}", f"end\t{stage}-{n}"])
    rows.append("monitor\treturned")
    return "\n".join(rows) + "\n"


@pytest.mark.parametrize("name", list(PLANS))
def test_only_known_statements_are_kept(name):
    original = transcript(name)
    candidate = inputs(name)
    modified = original.replace(
        "end\tbaseline", "row\t" + candidate[-1] + "\nrow\tunexpected private value\nend\tbaseline"
    )
    if name in {"filter_review", "acl_review", "icmp_review"}:
        assert sanitize(name, original)["baseline"] == {"selected": [], "unknown": 0}
        with pytest.raises(ValueError):
            sanitize(name, modified)
        return
    baseline = sanitize(name, modified)["baseline"]
    assert baseline == {
        "selected": ["set system config-management commit-revisions '100'", candidate[-1]],
        "unknown": 1,
    }
    assert "private" not in str(baseline)


@pytest.mark.parametrize(
    "original,substitute",
    [
        ("end\tbaseline\n", ""),
        (
            "end\tbaseline\n",
            "row\tset system config-management commit-revisions 100\nend\tbaseline\n",
        ),
        ("set\tipv4\t1", "set\tipv4\t0"),
        ("set\tipv4\t1\tprompt", "set\tipv4\t1\tdiagnostic"),
        ("commit\tipv4\tprompt", "commit\tipv4\tdiscarded"),
        ("commit\tdiscard\tdiscarded", "commit\tdiscard\tprompt"),
        ("begin\tipv4-2", "begin\tipv4-1"),
        ("monitor\treturned\n", ""),
        ("monitor\treturned\n", "monitor\tlistening\nsecret\n"),
        ("monitor\treturned", "monitor\tunchecked"),
    ],
)
def test_partial_duplicate_out_of_order_and_unknown_records_fail(original, substitute):
    data = transcript("commit_review")
    assert original in data
    with pytest.raises(ValueError):
        sanitize("commit_review", data.replace(original, substitute))


def test_set_rejection_skips_remaining_statements_and_discards():
    data = transcript("access_review")
    start = data.index("set\topenvpn\t2")
    end = data.index("begin\topenvpn-1")
    result = sanitize(
        "access_review",
        data[:start] + "set\topenvpn\t2\tdiagnostic\ncommit\topenvpn\tdiscarded\n" + data[end:],
    )
    assert result["phases"]["openvpn"]["set"] == ["diagnostic"]
    assert result["phases"]["openvpn"]["commit"] == "discarded"


def test_failed_trial_can_only_preserve_a_complete_configuration_series():
    sample = transcript("commit_review")
    partial = sample[: sample.index("monitor\t")]
    assert sanitize("commit_review", partial, missing_monitor=True)["monitor"] == "incomplete"
    for malformed in (sample, partial[:-1], partial[: partial.index("end\tsnmp-2")]):
        with pytest.raises(ValueError):
            sanitize("commit_review", malformed, missing_monitor=True)


def test_filters_reject_unexpected_or_ambiguous_quoted_commands():
    plan = "filter_review"
    original = transcript(plan)
    last = inputs(plan)[-1]
    add = original.replace("end\tipv6-2", "row\t" + last + "\nend\tipv6-2")
    assert sanitize(plan, add)["phases"]["ipv6"]["repeat"]["selected"] == [last]
    for unexpected in (
        "set system config-management commit-revisions '100'",
        last.replace("FROM-PARTNER-V6", "MISSING"),
        last.replace("FROM-PARTNER-V6", "FROM-'PARTNER'-V6"),
        last.replace("FROM-PARTNER-V6", "FROM-\\PARTNER-V6"),
        last + "\nrow\t" + last.replace("'", ""),
    ):
        with pytest.raises(ValueError):
            sanitize(plan, add.replace(last, unexpected))
