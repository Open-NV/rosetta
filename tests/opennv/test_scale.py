import json

import pytest

from opennv_rosetta import PLATFORMS, ConfigError, parse
from tools.scale import CASES, PROFILES, check, generate, unsupported_tail


@pytest.mark.parametrize("family", CASES)
def test_large_documents_keep_all_rows_and_order(family):
    result = check(family, 512)
    assert result["entries"] == 512
    assert result["unsupported_tail_rejected"] is True
    platform = PROFILES.get(family, "iosxe")
    native = generate(family, 512)
    if platform == "sonic":
        config = json.loads(native)
        if family == "sonic-fg-members":
            config["FG_NHG_MEMBER"]["10.0.1.255"]["unknown"] = "unexpected"
        elif family == "sonic-ospf":
            config["OSPFV2_ROUTER_AREA_NETWORK"]["default|0.0.0.0|10.0.1.255/32"]["unknown"] = (
                "unexpected"
            )
        else:
            config["STATIC_ROUTE"]["10.0.1.255/32"]["unknown"] = "unexpected"
        bad = json.dumps(config)
    else:
        bad = native + "unsupported-tail-command\n"
    assert bad == unsupported_tail(platform, native)
    with pytest.raises(ConfigError):
        parse(platform, bad)


def test_scale_plan_covers_every_profile():
    assert {PROFILES.get(k, "iosxe") for k in CASES} == set(PLATFORMS)


@pytest.mark.parametrize("count", [0, -1, 100001])
def test_generator_boundaries(count):
    with pytest.raises(ValueError):
        generate("acl", count)
