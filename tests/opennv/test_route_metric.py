"""Route-map metric syntax, profile isolation, attachment and drift controls."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

BASE = Path(__file__).resolve().parents[2]
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos")
VECTORS = ("ios", "iosxe", "nxos")
MAX = 4294967295


def policy(profile, *operands, action="permit"):
    if profile == "vyos":
        path = "set policy route-map LAB-METRIC rule 10 "
        return (
            path
            + "action "
            + action
            + "\n"
            + "".join(path + "set metric " + operand + "\n" for operand in operands)
        )
    return (
        "route-map LAB-METRIC "
        + action
        + " 10\n"
        + "".join(f" set metric {operand}\n" for operand in operands)
    )


def first(model):
    return model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]


def assert_action(profile, operand, expected):
    native = policy(profile, operand)
    model = parse(profile, native)
    assert first(model) == {
        "sequence": 10,
        "action": "permit",
        "set-metric": {"profile": profile, **expected},
    }
    output = translate(profile, model)
    assert output.rstrip("!\n") == native.rstrip("\n")
    assert parse(profile, output) == model
    report = check_device(profile, native, readback=output)
    assert report.comparison == ("identical" if profile == "vyos" else "equivalent-model")
    assert "route-map-metric-and-attachment-review-required" in report.candidate.issues
    if profile == "iosxe_sdwan":
        assert "sdwan-route-map-manager-delivery-review-required" in report.candidate.issues


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("edge", ("minimum", "maximum", "sample"))
def test_absolute_metric(profile, edge):
    minimum = 1 if profile == "eos" else 0
    maximum = 294967295 if profile == "ios" else MAX
    value = {"minimum": minimum, "maximum": maximum, "sample": 75}[edge]
    assert_action(profile, str(value), {"operation": "replace", "value": value})


@pytest.mark.parametrize("profile", ("ios", "iosxe", "nxos", "eos", "vyos"))
@pytest.mark.parametrize(("sign", "op"), (("+", "increase"), ("-", "decrease")))
def test_signed_operand_and_comparison(profile, sign, op):
    text = sign + (" " if profile == "eos" else "") + "75"
    assert_action(profile, text, {"operation": op, "value": 75})
    assert (
        check_device(profile, policy(profile, text), readback=policy(profile, "75")).comparison
        == "different"
    )


@pytest.mark.parametrize(
    ("text", "op"), (("rtt", "replace"), ("+rtt", "increase"), ("-rtt", "decrease"))
)
def test_vyos_round_trip_time_is_not_a_constant(text, op):
    assert_action("vyos", text, {"operation": op, "rtt": True})


@pytest.mark.parametrize("profile", VECTORS)
@pytest.mark.parametrize("edge", ("minimum", "maximum", "sample"))
def test_eigrp_components_are_ordered_and_named(profile, edge):
    values = {
        "minimum": (0, 0, 0, 0, 0) if profile == "ios" else (0, 0, 0, 1, 1),
        "maximum": (MAX, MAX, 255, 255, 16777215 if profile == "nxos" else MAX),
        "sample": (10000, 12, 255, 1, 1500),
    }[edge]
    assert_action(
        profile,
        " ".join(str(x) for x in values),
        {
            "eigrp": {
                "bandwidth-kbps": values[0],
                "delay-tens-us": values[1],
                "reliability": values[2],
                "loading": values[3],
                "mtu": values[4],
            }
        },
    )


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    "bad",
    ("075", "4294967296", "metric", "100 50", "1e3", "++1", "10 20 30 40", "10 20 30 40 50 60"),
)
def test_incomplete_overflow_and_malformed_operands(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, policy(profile, bad))


@pytest.mark.parametrize(
    ("profile", "bad"),
    [
        ("ios", "294967296"),
        ("ios", "-294967296"),
        ("ios", "rtt"),
        ("iosxe", "+ 12"),
        ("iosxe", "-rtt"),
        ("iosxe", "1 2 3 0 1500"),
        ("iosxe", "1 2 3 1 0"),
        ("iosxe", "1 -2 3 1 1500"),
        ("iosxe_sdwan", "10000 10 255 1 1500"),
        ("iosxe_sdwan", "+10"),
        ("iosxe_sdwan", "-10"),
        ("nxos", "+ 5"),
        ("nxos", "1 1 1 1 16777216"),
        ("nxos", "1 1 0 0 1"),
        ("nxos", "1 1 0 1 0"),
        ("eos", "0"),
        ("eos", "+ 0"),
        ("eos", "+10"),
        ("eos", "1 2 3 4 5"),
        ("vyos", "'+ 10'"),
        ("vyos", "'1 2 3 4 5'"),
        ("vyos", "rtt1"),
    ],
)
def test_native_form_is_specific_to_profile(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, policy(profile, bad))


@pytest.mark.parametrize("profile", VECTORS)
@pytest.mark.parametrize(
    "bad",
    (
        "0 1 256 1 1",
        "10 10 0 256 1500",
        "4294967296 1 1 1 1",
        "1 4294967296 1 1 1",
        "1 1 1 1 4294967296",
    ),
)
def test_vector_does_not_truncate_fields(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, policy(profile, bad))


@pytest.mark.parametrize("profile", PROFILES)
def test_duplicate_and_deny_rejected(profile):
    for bad in (
        policy(profile, "1", "1"),
        policy(profile, "1", "2"),
        policy(profile, "1", action="deny"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, bad)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("target", (*PROFILES, "sonic", "iosxr"))
def test_metrics_cannot_be_reinterpreted_across_profiles(profile, target):
    model = parse(profile, policy(profile, "75"))
    if profile == target:
        assert parse(target, translate(target, model)) == model
    else:
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize(
    "bad",
    [
        {"value": True},
        {"value": "5"},
        {"value": -1},
        {"value": MAX + 1},
        {"rtt": True},
        {"operation": "increment"},
        {"operation": []},
        {"profile": []},
        {"eigrp": {}},
        {"profile": "sonic"},
        {"profile": "iosxr"},
        {"profile": "unknown"},
    ],
)
def test_bad_scalar_payload_cannot_render(bad):
    model = parse("iosxe", policy("iosxe", "10"))
    first(model)["set-metric"].update(bad)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "field", ("bandwidth-kbps", "delay-tens-us", "loading", "reliability", "mtu")
)
def test_eigrp_all_five_components_are_required(field):
    model = parse("nxos", policy("nxos", "33 44 100 200 1500"))
    del first(model)["set-metric"]["eigrp"][field]
    with pytest.raises(ConfigError):
        validate(model)


def test_metric_profile_agrees_with_continuation_and_all_other_sequences():
    native = (
        policy("iosxe", "10") + " continue 20\nroute-map LAB-METRIC permit 20\n set metric 20\n"
    )
    data = parse("iosxe", native)
    first(data)["set-metric"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(data)
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace("set metric 20", "set metric 20 1 255 1 1500"))
    model = parse("iosxe", native.replace(" continue 20\n", ""))
    first(model)["set-metric"]["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(model)


def test_changed_map_must_be_reviewed_as_a_unit():
    model = parse("iosxe", policy("iosxe", "75"))
    assert merge(model, model) == model
    for patch in (
        "route-map LAB-METRIC deny 20\n",
        policy("iosxe", "-75"),
        policy("iosxe", "75 1 255 1 1500"),
    ):
        with pytest.raises(ConfigError, match="metric policies"):
            merge(parse("iosxe", patch), model)


def test_protocol_specific_attachment_rejects_ambiguous_changes():
    eigrp = "router eigrp LAB\n address-family ipv4 unicast\n  redistribute static route-map LAB-METRIC\n"
    vector = policy("nxos", "10000 10 255 1 1500")
    assert parse("nxos", translate("nxos", parse("nxos", vector + eigrp))) == parse(
        "nxos", vector + eigrp
    )
    for operand in ("-10", "+10", "10"):
        with pytest.raises(ConfigError, match="attachment"):
            parse("nxos", policy("nxos", operand) + eigrp)
    bgp = "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n address-family ipv4 unicast\n  neighbor 192.0.2.1 route-map LAB-METRIC in\n exit-address-family\n"
    with pytest.raises(ConfigError, match="attachment"):
        parse("iosxe", vector + bgp)
    parse("iosxe", policy("iosxe", "75") + bgp)


def test_qualified_managed_extension_is_replayable_but_needs_a_prefix_list():
    cases = json.loads((BASE / "fixtures/research/iosxe_sdwan.json").read_text())
    native = next(row["native"] for row in cases if row["id"] == "cedge-set-metric-extension")
    data = parse("iosxe_sdwan", native)
    assert first(data)["set-metric"] == {
        "profile": "iosxe_sdwan",
        "operation": "replace",
        "value": 70,
    }
    assert (
        "sdwan-route-map-manager-delivery-review-required"
        in check_device("iosxe_sdwan", native).candidate.issues
    )
