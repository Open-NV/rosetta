import json

import pytest

from opennv_rosetta import PLATFORMS, ConfigError, parse
from tools.scale import CASES, PROFILES, check, generate


@pytest.mark.parametrize("family", CASES)
def test_large_documents_keep_all_rows_and_order(family):
    assert check(family, 512)["entries"] == 512
    platform = PROFILES.get(family, "iosxe")
    native = generate(family, 512)
    if platform == "sonic":
        config = json.loads(native)
        config["STATIC_ROUTE"]["10.0.1.255/32"]["unknown"] = "unexpected"
        bad = json.dumps(config)
    else:
        bad = native + "unsupported-tail-command\n"
    with pytest.raises(ConfigError):
        parse(platform, bad)


def test_scale_plan_covers_every_profile():
    assert {PROFILES.get(k, "iosxe") for k in CASES} == set(PLATFORMS)


@pytest.mark.parametrize("count", [0, -1, 100001])
def test_generator_boundaries(count):
    with pytest.raises(ValueError):
        generate("acl", count)
