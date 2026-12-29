"""Route-map continuation parsing, validation, review, and round-trip contracts."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

CLI_PROFILES = ("ios", "iosxe", "nxos", "eos")


def native(profile, body):
    if profile == "vyos":
        return body
    return body


@pytest.mark.parametrize("profile", CLI_PROFILES)
@pytest.mark.parametrize(
    "suffix,target",
    [("continue 30", {"goto": 30})],
)
def test_cisco_continuation_round_trips(profile, suffix, target):
    text = native(
        profile,
        f"route-map FLOW permit 10\n {suffix}\nroute-map FLOW deny 20\nroute-map FLOW permit 30\n",
    )
    model = parse(profile, text)
    statements = model[ROOT]["routing-policy"]["route-map"][0]["statement"]
    assert statements[0]["on-match"] == {"profile": profile, **target}
    assert parse(profile, translate(profile, model)) == model


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos"])
def test_implicit_successor_round_trips(profile):
    model = parse(profile, "route-map FLOW permit 10\n continue\nroute-map FLOW permit 20\n")
    assert model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["on-match"] == {
        "profile": profile,
        "next": True,
    }
    assert parse(profile, translate(profile, model)) == model


@pytest.mark.parametrize(
    "text",
    [
        "set policy route-map FLOW rule 10 action permit\n"
        "set policy route-map FLOW rule 10 on-match next\n"
        "set policy route-map FLOW rule 20 action deny\n",
        "set policy route-map FLOW rule 10 action permit\n"
        "set policy route-map FLOW rule 10 on-match goto 30\n"
        "set policy route-map FLOW rule 20 action deny\n"
        "set policy route-map FLOW rule 30 action permit\n",
    ],
)
def test_vyos_continuation_round_trips(text):
    model = parse("vyos", text)
    assert parse("vyos", translate("vyos", model)) == model
    assert (
        model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["on-match"]["profile"]
        == "vyos"
    )


@pytest.mark.parametrize(
    "profile,sequence,valid",
    [
        ("ios", 65535, True),
        ("ios", 65536, False),
        ("nxos", 65535, True),
        ("eos", 16777215, True),
        ("eos", 16777216, False),
    ],
)
def test_native_sequence_profile_bounds(profile, sequence, valid):
    text = f"route-map FLOW permit {sequence}\n"
    if valid:
        model = parse(profile, text)
        assert model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["sequence"] == sequence
    else:
        with pytest.raises(ConfigError):
            parse(profile, text)


@pytest.mark.parametrize(
    "profile,text",
    [
        ("ios", "route-map FLOW permit 0\n"),
        ("ios", "route-map FLOW permit 10\n continue 10\nroute-map FLOW permit 20\n"),
        ("ios", "route-map FLOW permit 10\n continue 30\nroute-map FLOW permit 20\n"),
        ("ios", "route-map FLOW permit 10\n continue 20\nroute-map OTHER permit 20\n"),
        ("nxos", "route-map FLOW permit 10\n continue\nroute-map FLOW permit 20\n"),
        ("ios", "route-map FLOW permit 10\n continue nope\nroute-map FLOW permit 20\n"),
    ],
)
def test_invalid_native_continuation_fails_closed(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text)


def test_goto_can_skip_but_must_name_a_later_sequence_in_the_same_map():
    model = parse(
        "ios",
        "route-map FLOW permit 10\n continue 30\n"
        "route-map FLOW permit 20\nroute-map FLOW deny 30\n",
    )
    assert [
        row["sequence"] for row in model[ROOT]["routing-policy"]["route-map"][0]["statement"]
    ] == [10, 20, 30]
    assert parse("ios", translate("ios", model)) == model


@pytest.mark.parametrize(
    "mutation",
    [
        lambda row: row["on-match"].update(goto=11),
        lambda row: row["on-match"].update(goto=True),
        lambda row: row["on-match"].update(next=False),
        lambda row: row["on-match"].update(extra=True),
        lambda row: row.update(action="deny"),
    ],
)
def test_model_mutations_are_rejected(mutation):
    model = parse(
        "ios",
        "route-map FLOW permit 10\n continue 30\nroute-map FLOW permit 20\nroute-map FLOW permit 30\n",
    )
    mutation(model[ROOT]["routing-policy"]["route-map"][0]["statement"][0])
    with pytest.raises(ConfigError):
        validate(model)


def test_flow_profile_mutation_cannot_mix_native_dialects():
    model = parse(
        "ios",
        "route-map FLOW permit 10\n continue 30\n"
        "route-map FLOW permit 20\n continue\n"
        "route-map FLOW permit 30\n",
    )
    rows = model[ROOT]["routing-policy"]["route-map"][0]["statement"]
    rows[1]["on-match"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "eos", "vyos"])
def test_flow_platform_is_bound_and_continuation_carries_review_issue(profile):
    if profile == "vyos":
        text = (
            "set policy route-map FLOW rule 10 action permit\n"
            "set policy route-map FLOW rule 10 on-match next\n"
            "set policy route-map FLOW rule 20 action deny\n"
        )
    else:
        suffix = "continue 30" if profile == "nxos" else "continue"
        successor = (
            "route-map FLOW permit 30\n" if profile == "nxos" else "route-map FLOW deny 20\n"
        )
        text = f"route-map FLOW permit 10\n {suffix}\n" + successor
    model = parse(profile, text)
    with pytest.raises(ConfigError):
        translate("eos" if profile != "eos" else "ios", model)
    report = check_device(profile, text)
    assert "route-map-continuation-and-set-order-review-required" in report.candidate.issues


def test_partial_merge_cannot_rewrite_a_flow_map_or_create_dangling_jump():
    original = parse(
        "ios",
        "route-map FLOW permit 10\n continue 30\nroute-map FLOW permit 20\nroute-map FLOW permit 30\n",
    )
    changed = parse(
        "ios",
        "route-map FLOW permit 10\n continue 20\nroute-map FLOW permit 20\nroute-map FLOW permit 30\n",
    )
    with pytest.raises(ConfigError, match="control flow"):
        merge(changed, original)


def test_partial_merge_cannot_append_into_a_continuation_map():
    running = parse("ios", "route-map FLOW permit 10\n continue\nroute-map FLOW permit 20\n")
    patch = parse("ios", "route-map FLOW permit 30\n")
    with pytest.raises(ConfigError, match="control flow"):
        merge(patch, running)


def test_goto_native_and_model_bad_targets_are_rejected():
    for text in (
        "route-map FLOW permit 10\n continue 20\nroute-map FLOW permit 30\n",
        "route-map FLOW permit 20\n continue 10\nroute-map FLOW permit 30\n",
    ):
        with pytest.raises(ConfigError):
            parse("ios", text)
    model = parse("ios", "route-map FLOW permit 10\n continue 20\nroute-map FLOW permit 20\n")
    model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["on-match"]["goto"] = 30
    with pytest.raises(ConfigError):
        validate(model)
