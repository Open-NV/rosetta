import pytest

from tools.scale_fleet import run


def test_every_platform_has_both_deliberate_drift_and_an_equivalent_pair():
    result = run(2)
    assert result["profiles"] == 8 and result["pairs"] == 16
    assert result["equivalent"] == result["deliberate_changes"] == result["detected_changes"] == 8
    assert result["unexpected_results"] == 0


@pytest.mark.parametrize("n", [True, 0, 1, 4097])
def test_size_is_bounded(n):
    with pytest.raises(ValueError):
        run(n)


def test_mixed_mode_exercises_five_meaningful_deltas_and_one_clean_control_per_profile():
    result = run(6, mixed=True)
    assert result["profiles"] == result["equivalent"] == 8
    assert result["pairs"] == 48
    assert result["deliberate_changes"] == result["detected_changes"] == 40
    assert result["changes_by_field"] == {
        "ntp-server": 8,
        "interface-ipv6": 8,
        "bgp-peer-as": 8,
        "export-filter": 7,
        "static-next-hop": 1,
        "hostname": 8,
    }
    assert result["unexpected_results"] == 0


def test_mixed_mode_requires_a_complete_cycle():
    with pytest.raises(ValueError, match="six copies"):
        run(5, mixed=True)


@pytest.mark.parametrize(
    "before, after", [("unchanged", "unchanged"), ("none", "new"), ("twice", "new")]
)
def test_mutation_cannot_silently_become_a_noop_or_change_multiple_fields(before, after):
    from tools.scale_fleet import _mutate

    with pytest.raises(ValueError):
        _mutate("unchanged twice twice", before, after)
