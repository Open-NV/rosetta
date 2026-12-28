"""Unconditional IOS XR route-policy drop boundaries."""

from copy import deepcopy

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    merge,
    parse,
    parse_xr_session,
    render_xr_session,
    translate,
    validate,
)

DROP = "route-policy LAB-DROP\n drop\nend-policy\n"
PASS = "route-policy LAB-DROP\n pass\nend-policy\n"


def test_unconditional_drop_round_trips_explicitly():
    data = parse("iosxr", DROP)
    assert data[ROOT]["routing-policy"]["route-policy"] == [{"name": "LAB-DROP", "drop-all": True}]
    rendered = translate("iosxr", data)
    assert rendered == DROP
    assert parse("iosxr", rendered) == data


def test_unconditional_drop_preserves_explicit_session_boundary():
    session = parse_xr_session(DROP + "commit\n")
    assert session.boundary == "commit\n"
    assert session.candidate[ROOT]["routing-policy"]["route-policy"] == [
        {"name": "LAB-DROP", "drop-all": True}
    ]
    rendered = render_xr_session(session)
    assert rendered == DROP + "commit\n"
    assert parse_xr_session(rendered) == session


@pytest.mark.parametrize(
    "mutation",
    [
        lambda row: row.update({"drop-all": False}),
        lambda row: row.update({"prefix-set-ref": "LAB"}),
        lambda row: row.update({"local-preference": 100}),
        lambda row: row.update({"add-community": "64512:1"}),
        lambda row: row.update({"unknown": True}),
    ],
)
def test_directly_tampered_unconditional_drop_rejects(mutation):
    data = parse("iosxr", DROP)
    changed = deepcopy(data)
    mutation(changed[ROOT]["routing-policy"]["route-policy"][0])
    with pytest.raises(ConfigError):
        validate(changed)


def test_merge_refuses_unconditional_drop_to_pass_disposition_change():
    with pytest.raises(ConfigError, match="unconditional route-policy disposition"):
        merge(parse("iosxr", PASS), parse("iosxr", DROP))


@pytest.mark.parametrize(
    "native",
    [
        "route-policy LAB-DROP\n pass\n drop\nend-policy\n",
        "route-policy LAB-DROP\n drop\n pass\nend-policy\n",
        "route-policy LAB-DROP\n drop\n set local-preference 100\nend-policy\n",
        "route-policy LAB-DROP\n drop\n if destination in LAB then\n  pass\n endif\nend-policy\n",
        "route-policy LAB-DROP\n drop\n else\n  drop\n endif\nend-policy\n",
    ],
)
def test_drop_mixed_with_actions_or_unreachable_statements_rejects(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_unconditional_drop_cannot_translate_to_another_profile():
    data = parse("iosxr", DROP)
    with pytest.raises(ConfigError):
        translate("iosxe", data)
