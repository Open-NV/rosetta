"""Classic IOS 15S FlowSpec is bounded to explicit iBGP RR clients."""

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.flowspec import validate
from opennv_rosetta.model import ConfigError


def config(family="ipv4", neighbor="192.0.2.2", remote_as=64512, extra=""):
    return (
        "router bgp 64512\n"
        f" neighbor {neighbor} remote-as {remote_as}\n"
        f" address-family {family} flowspec\n"
        f"  neighbor {neighbor} activate\n"
        f"  neighbor {neighbor} route-reflector-client\n"
        f"{extra}"
    )


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_classic_ios_ibgp_flowspec_reflector_round_trip(family):
    model = parse("ios", config(family))
    assert model[ROOT]["flowspec"] == {
        "profile": "ios",
        "address-family": [
            {"family": family, "neighbor": "global"},
            {
                "family": family,
                "neighbor": "192.0.2.2",
                "route-reflector-client": True,
            },
        ],
    }
    rendered = translate("ios", model)
    assert f"address-family {family} flowspec" in rendered
    assert "neighbor 192.0.2.2 activate" in rendered
    assert "neighbor 192.0.2.2 route-reflector-client" in rendered
    assert "flowspec action" not in rendered and "route-map" not in rendered
    assert parse("ios", rendered) == model


def test_independent_typed_rows_require_explicit_ibgp_client_role():
    validate(
        {
            "profile": "ios",
            "address-family": [
                {"family": "ipv4", "neighbor": "global"},
                {
                    "family": "ipv4",
                    "neighbor": "192.0.2.2",
                    "route-reflector-client": True,
                },
            ],
        }
    )
    for bad in (
        {
            "profile": "ios",
            "address-family": [
                {"family": "ipv4", "neighbor": "global"},
                {"family": "ipv4", "neighbor": "192.0.2.2"},
            ],
        },
        {
            "profile": "iosxe",
            "address-family": [
                {"family": "ipv4", "neighbor": "global"},
                {
                    "family": "ipv4",
                    "neighbor": "192.0.2.2",
                    "route-reflector-client": True,
                },
            ],
        },
    ):
        with pytest.raises(ConfigError):
            validate(bad)


@pytest.mark.parametrize(
    "native",
    [
        config(remote_as=64513),  # eBGP is not the qualified IOS 15S use
        config().replace("  neighbor 192.0.2.2 route-reflector-client\n", ""),
        config().replace("  neighbor 192.0.2.2 activate\n", ""),
        config().replace("route-reflector-client", "route-reflector-client extra"),
        "router bgp 64512\n address-family ipv4 flowspec\n  neighbor 192.0.2.2 route-reflector-client\n",
        "router bgp 64512\n address-family ipv4 unicast\n  neighbor 192.0.2.2 route-reflector-client\n",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64512\n address-family ipv4 flowspec\n  neighbor 224.0.0.1 activate\n  neighbor 224.0.0.1 route-reflector-client\n",
    ],
)
def test_unsupported_or_incomplete_ios_rr_shapes_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_ios_flow_rows_cross_check_existing_bgp_peer_as_and_profile():
    model = parse("ios", config())
    model[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["remote-as"] = 64513
    with pytest.raises(ConfigError):
        translate("ios", model)
    with pytest.raises(ConfigError):
        parse("iosxe", config())


def test_two_clients_in_two_distinct_families_have_balanced_exits():
    from tools.ios_reflector_vectors import vectors

    def build(identifier, native, **data):
        return identifier, native, {ROOT: data}

    identifier, text, expected = list(vectors("ios", build))[-1]
    assert identifier == "iosrr-dual-stack-two-clients"
    assert parse("ios", text) == expected
    rendered = translate("ios", expected)
    assert rendered.count(" exit-address-family") == 2
    assert rendered.count("route-reflector-client") == 4
    assert parse("ios", rendered) == expected
    for bad in [
        text.replace(" exit-address-family", " exit-address-family\n exit-address-family", 1),
        text.replace("  neighbor 192.0.2.3 route-reflector-client\n", "", 1),
        text.replace("neighbor 192.0.2.3 remote-as 64512", "neighbor 192.0.2.3 remote-as 64513"),
    ]:
        with pytest.raises(ConfigError):
            parse("ios", bad)
