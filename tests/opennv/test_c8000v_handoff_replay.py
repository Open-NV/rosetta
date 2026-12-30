"""Three distinct reads are required for every handoff result."""

import pytest

from lab.c8000v import replay_handoff as handoff


def sample():
    return "".join(f"{row[0]}|accepted|0|1|1\n" for row in handoff.rows()).encode("ascii")


def test_plan_digest_and_expected_values():
    rows = handoff.rows()
    assert len(rows) == len({key for key, *_ in rows}) == 54
    assert len({(p, e or c) for _, p, c, e in rows}) == len(rows)
    assert handoff.PLAN in handoff.PATH.with_name("run-container.sh").read_text()
    assert handoff.replay(sample()) == {
        "counts": {"matched": 54},
        "by_id": {r[0]: "matched" for r in rows},
    }


@pytest.mark.parametrize(
    "state, outcome",
    [
        ("accepted|0|0|0", "not-observed"),
        ("accepted|1|0|0", "disappeared"),
        ("accepted|1|1|1", "pre-existing"),
        ("accepted|1|1|0", "changed"),
        ("accepted|0|0|1", "changed"),
        ("rejected|0|0|0", "rejected"),
        ("error|0|0|0", "error"),
        ("rejected|1|1|1", "rejected"),
    ],
)
def test_only_credit_new_lines_in_both_reads(state, outcome):
    raw = sample().replace(b"accepted|0|1|1", state.encode(), 1)
    assert handoff.replay(raw)["counts"] == {"matched": 53, outcome: 1}


def test_reject_mutations():
    good = sample()
    for bad in (
        good + good,
        good[:-1],
        good.decode(),
        b"",
        good[:50],
        good.replace(b"accepted|0|1|1", b"accepted|0|1|2", 1),
        good.replace(b"accepted|0|1|1", b"accepted|0|1", 1),
        good.replace(b"accepted|0|1|1", b"unknown|0|1|1", 1),
        good.replace(b"accepted|0|1|1", b"parent-error|0|0|0", 1),
        good.replace(b"accepted|0|1|1", b"error|0|0|1", 1),
        good.replace(b"routing4", b"routing6", 1),
        good.replace(b"archive-path|accepted|0|1|1", b"archive-path|parent-rejected|0|0|0"),
        good + b"unfiltered line\n",
    ):
        with pytest.raises(ValueError):
            handoff.replay(bad)


def test_no_children_sent_on_header_failure():
    raw = sample()
    for key in (b"archive-path", b"archive-count"):
        raw = raw.replace(key + b"|accepted|0|1|1", key + b"|parent-error|0|0|0")
    assert handoff.replay(raw)["counts"] == {"matched": 52, "parent-error": 2}


def test_modified_candidate_fails_before_replay(tmp_path, monkeypatch):
    path = tmp_path / "plan"
    path.write_bytes(handoff.PATH.read_bytes() + b"\n")
    monkeypatch.setattr(handoff, "PATH", path)
    with pytest.raises(ValueError, match="plan"):
        handoff.replay(b"resolver|accepted|0|1|1\n")
