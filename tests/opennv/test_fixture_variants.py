"""Mutate stored examples without inventing new expected configurations."""

import json

import pytest

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.render import normalized
from tools.fixture_variants import ROOT, cases, variants


def inputs():
    for profile, source, key, text, expected in cases():
        for style, alternate in variants(profile, text):
            yield pytest.param(
                profile, text, style, alternate, expected, id=f"{profile}-{source}-{key}-{style}"
            )


@pytest.mark.parametrize("profile,original,style,alternate,expected", list(inputs()))
def test_equivalent_presentations_match_frozen_models(
    profile, original, style, alternate, expected
):
    assert original != alternate
    actual = parse(profile, alternate)
    if style == "reordered-json":
        # A SONiC object can enumerate CLI-derived or shared list entries in
        # several orders. Never sort a JSON array or an ordered CLI stanza.
        reference = json.loads(translate(profile, expected))
        assert json.loads(translate(profile, actual)) == reference
        report = check_device(profile, original, readback=alternate)
        assert report.comparison == ("identical" if original == alternate else "equivalent-model")
        assert report.candidate.issues == report.readback.issues
    else:
        assert normalized(actual) == normalized(expected)


def sonic_fixture(name):
    return next(
        item["native"]
        for item in json.loads((ROOT / "research/sonic.json").read_text())
        if item["id"] == name
    )


def test_tacacs_priority_value_changes_are_detected_after_reordering():
    text = sonic_fixture("sonic-tacacs-order")
    db = json.loads(dict(variants("sonic", text))["reordered-json"])
    db["TACPLUS_SERVER"]["192.0.2.79"]["priority"] = "3"
    assert check_device("sonic", text, readback=json.dumps(db)).comparison == "different"


def test_changed_sequential_values_are_not_object_reordering():
    text = sonic_fixture("sonic-aaa-auth-order")
    alternate = text.replace("radius,local", "local,radius")
    assert check_device("sonic", text, readback=alternate).comparison == "different"
    payload = {"TABLE": {"row": {"ports": ["Ethernet4", "Ethernet0"]}}}
    changed = dict(variants("sonic", json.dumps(payload)))["reordered-json"]
    assert json.loads(changed) == payload


def test_malformed_dhcp_range_cannot_be_equal_by_object_sorting():
    original = sonic_fixture("sonic-dhcp4-yang-port-ranges")
    modified = json.loads(original)
    modified["DHCP_SERVER_IPV4_RANGE"]["GUEST"]["range"].reverse()
    wrong = json.dumps(modified)
    assert parse("sonic", original)
    assert check_device("sonic", original, readback=wrong).comparison == "unavailable"


def test_exact_reproducible_variant_and_opaque_banner():
    text = "banner motd\n  hello\nEOF\n"
    outputs = dict(variants("eos", text))
    assert outputs["banner-framing"] == "\nbanner motd\n  hello\nEOF"
    assert outputs["crlf"] == "banner motd\r\n  hello\r\nEOF\r\n"
    assert len({text, *outputs.values()}) == 3


def test_variant_selection_lists_and_writes_only_the_requested_example(monkeypatch, capsysbinary):
    from tools import fixture_variants as generator

    args = ["fixture_variants", "sonic", "research", "sonic-tacacs-order"]
    monkeypatch.setattr(generator.sys, "argv", args)
    generator.main()
    assert capsysbinary.readouterr().out == b"compact-json\nreordered-json\n"
    args.append("reordered-json")
    generator.main()
    assert (
        capsysbinary.readouterr().out
        == dict(variants("sonic", sonic_fixture("sonic-tacacs-order")))["reordered-json"].encode()
    )
    args[-1] = "bad"
    with pytest.raises(SystemExit) as result:
        generator.main()
    assert result.value.code == 2
    assert not capsysbinary.readouterr().out
