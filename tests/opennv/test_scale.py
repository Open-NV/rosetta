import pytest

from opennv_rosetta import ConfigError, parse
from tools.scale import CASES, NESTED, check, generate


@pytest.mark.parametrize("family", CASES)
def test_large_documents_keep_all_rows_and_order(family):
    assert check(family, 512)["entries"] == 512
    with pytest.raises(ConfigError):
        parse(NESTED.get(family, "iosxe"), generate(family, 512) + "unsupported-tail-command\n")


@pytest.mark.parametrize("count", [0, -1, 100001])
def test_generator_boundaries(count):
    with pytest.raises(ValueError):
        generate("acl", count)
