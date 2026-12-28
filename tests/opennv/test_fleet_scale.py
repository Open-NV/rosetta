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
