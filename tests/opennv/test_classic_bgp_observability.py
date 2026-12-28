"""Classic IOS 15S command evidence does not establish IOSv runtime behavior."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

HEADER = "router bgp 65000\n"
CACHE = " bgp rpki server tcp 192.0.2.10 port 323 refresh "
SERVER = " bmp server 1\n  activate\n  address 192.0.2.20 port-number 5000\n exit-bmp-server-mode\n"
PEER = " neighbor 192.0.2.2 remote-as 65001\n neighbor 192.0.2.2 bmp-activate server 1\n"


@pytest.mark.parametrize("refresh", [1, 600, 65535])
def test_classic_bgp_owns_both_collector_and_cache(refresh):
    source = HEADER + CACHE + str(refresh) + "\n" + SERVER + PEER
    model = parse("ios", source)
    assert model[ROOT]["rpki"]["profile"] == "ios"
    assert model[ROOT]["rpki"]["cache"][0]["refresh"] == refresh
    assert model[ROOT]["routing"]["bmp"]["monitored-peer"] == [
        {"address": "192.0.2.2", "target": "1"}
    ]
    rendered = translate("ios", model)
    assert rendered.count("router bgp ") == 1
    assert parse("ios", rendered) == model
    assert set(check_device("ios", source).candidate.issues) >= {
        "ios-bmp-collector-session-and-export-review-required",
        "rpki-cache-reachability-and-origin-policy-review-required",
    }
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "fragment",
    [
        CACHE + "65536",
        CACHE + "0",
        CACHE + "86400",
        CACHE + "1\n" + CACHE + "2",
        SERVER + SERVER,
        SERVER + PEER.replace("server 1", "server 2"),
        SERVER + PEER.split("\n")[1],
        SERVER + PEER.replace("server 1", "server 1 server 2"),
        SERVER + PEER.replace("server 1", "all"),
        SERVER.replace("server 1", "server 3"),
        SERVER.replace("5000", "65536"),
        SERVER.replace("activate", "activate\n  activate"),
    ],
)
def test_invalid_or_unmodeled_classic_bgp_subsets(fragment):
    with pytest.raises(ConfigError):
        parse("ios", HEADER + fragment)


def test_different_refresh_bounds_are_checked_in_json_and_cli():
    model = parse("iosxe", HEADER + CACHE + "86400")
    model[ROOT]["rpki"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", HEADER + CACHE + "600")
