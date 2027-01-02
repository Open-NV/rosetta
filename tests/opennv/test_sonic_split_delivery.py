"""Offline checks for the isolated SONiC split-startup delivery probe."""

from lab.sonic.split.startup import delivery


def test_probe_addresses_and_result_shape_are_fixed():
    assert delivery.SOURCES == {4: "203.0.113.2", 6: "2001:db8:34::2"}
    assert delivery.DESTS == {
        4: {
            "control": "192.0.2.1",
            "allowed": "198.51.100.7",
            "denied": "198.51.100.135",
        },
        6: {
            "control": "2001:db8:12::1",
            "allowed": "2001:db8:56::7",
            "denied": "2001:db8:57::7",
        },
    }
    assert delivery.result_template() == {
        "4": {"control": [], "allowed": [], "denied": []},
        "6": {"control": [], "allowed": [], "denied": []},
    }


def test_four_marked_sequences_are_distinguishable():
    marked = [delivery.payload("withdrawn", 6, "allowed", seq, "nonce") for seq in range(4)]
    assert [delivery.parse_payload(item) for item in marked] == [
        ("withdrawn", 6, "allowed", "nonce", seq) for seq in range(4)
    ]
    assert delivery.parse_payload(b"unrelated") is None


def test_stage_argument_is_accepted_without_an_outcome_assertion():
    for stage in ("before", "advertised", "withdrawn", "restored"):
        assert stage in delivery.STAGES
    assert delivery.COUNT == 4
