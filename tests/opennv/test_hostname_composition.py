"""Keep unrelated configuration intact when composing and renaming a device."""

from copy import deepcopy

import pytest

from opennv_rosetta import PLATFORMS, ROOT, parse
from tools.fixture_variants import cases
from tools.hostname_composition import audit, trials


@pytest.fixture(scope="module")
def samples():
    return {
        (p, key): (p, g, key, text, model)
        for p, g, key, text, model in cases()
        if g == "typed" and key in ("hostname-edge-01", "acl4-transport-0", "macsec-binding")
    }


@pytest.mark.parametrize("profile", PLATFORMS)
def test_hostname_insertions_and_replacements_use_frozen_results(profile, samples):
    key = "macsec-binding" if profile == "sonic" else "acl4-transport-0"
    inputs = [samples[profile, key], samples[profile, "hostname-edge-01"]]
    before = deepcopy(inputs)
    report = audit(inputs)
    assert inputs == before
    assert not report["issues"]
    assert report["totals"] == dict(inputs=2, trials=4, passed=4, first=1, last=1, rename=2)
    for p, _, _, source, oracle in inputs:
        variants = list(trials(p, source, oracle))
        assert len({source, *(v[1] for v in variants)}) == 3


def test_existing_hostname_in_other_text_is_not_rewritten():
    source = "hostname LAB-EDGE\ninterface GigabitEthernet1\n description LAB-EDGE\n"
    original = parse("iosxe", source)
    for action, native, expected in trials("iosxe", source, original):
        assert action == "rename"
        assert " description LAB-EDGE\n" in native
        assert "hostname LAB-EDGE\n" not in native
        assert expected == parse("iosxe", native)


def test_audit_rejects_unexpected_model_without_leaking_config():
    source = "hostname lab1\ninterface GigabitEthernet1\n description PRIVATE-CANARY\n"
    wrong = parse("iosxe", source)
    del wrong[ROOT]["interfaces"]
    result = audit([("iosxe", "synthetic", "example1", source, wrong)])
    assert [entry[-1] for entry in result["issues"]] == ["unexpected-model"] * 2
    assert "CANARY" not in str(result)


def test_ambiguous_rename_and_empty_input_fail_closed():
    source = "hostname lab1\n"
    with pytest.raises(ValueError, match="one explicit hostname"):
        list(trials("ios", source * 2, parse("ios", source)))
    with pytest.raises(ValueError, match="Empty"):
        audit([])
