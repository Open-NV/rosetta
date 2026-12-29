"""EOS editor text is opaque to command parsing and stays bound to its stage."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from lab.eos.banners import probe
from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    inspect,
    parse,
    translate,
    validate,
)
from opennv_rosetta.audit import audit

ROOT_DIR = Path(__file__).resolve().parents[2]
SAVED = ROOT_DIR / "fixtures/captures/eos/banners/observations.json"
STAGES = {
    "initial": ("login-a", "motd-a"),
    "replace-login": ("login-b", "motd-a"),
    "replace-motd": ("login-b", "motd-b"),
    "restore": ("login-a", "motd-a"),
    "clear-login": ("absent", "motd-a"),
    "clear-motd": ("absent", "absent"),
}


def editor(stage, body):
    return f"banner {stage}\n{body}\nEOF\n"


def test_exact_scoped_banner_readbacks_and_restoration():
    result = json.loads(SAVED.read_text())
    assert result["plan_sha256"] == probe.signature()
    assert result["preflight"] is result["complete"] is True
    assert list(result["phases"]) == list(STAGES) == list(probe.PHASES)
    examples = json.loads((ROOT_DIR / "fixtures/research/eos.json").read_text())
    for key, pair in STAGES.items():
        phase = result["phases"][key]
        expected = dict(zip(("login", "motd"), pair, strict=True))
        assert phase == {
            "entered": list(probe.PHASES[key]),
            "immediate": expected,
            "repeat": expected,
        }
        config = "".join("\n".join(probe.commands(k)) + "\n" for k in pair if k != "absent")
        assert probe.project(config) == expected
        if config:
            name = "initial" if key == "restore" else key
            assert config == next(
                r["native"] for r in examples if r["id"] == "eos-banner-editor-" + name
            )
            assert probe.project(translate("eos", parse("eos", config))) == expected
    assert probe.commands("login-off") == ("no banner login",)
    assert probe.commands("motd-off") == ("no banner motd",)


@pytest.mark.parametrize("bad", ["login", "login-c", "login; end", "motd-a\nend"])
def test_only_fixed_edits_are_executable(bad):
    with pytest.raises(ValueError):
        probe.commands(bad)


@pytest.mark.parametrize("stage", ["login", "motd"])
@pytest.mark.parametrize(
    "body",
    [
        "first\n\nlast",
        "padded  \n  indented",
        "\nrepeated\nrepeated\n",
        "!\nend\ninterface Ethernet1\n  shutdown\nhostname OTHER",
        "banner motd\nip routing\nusername APP\nexit",
        "文字\nAutorisé",
        "header\nAn inline EOF is text.",
        "  preserve spaces  ",
        "A" * 2046 + "\nB",
        "First\nip access-list standard EXAMPLE\n   10 deny any",
    ],
)
def test_banner_boundaries_survive_round_trip_audit_and_crlf(stage, body):
    text = editor(stage, body) + "hostname REAL\n"
    snap = inspect("eos", text)
    assert [s.command for s in snap.statements] == ["banner " + stage, "hostname REAL"]
    doc = parse("eos", text)
    assert doc == {ROOT: {"system": {"config": {"hostname": "REAL", f"eos-{stage}-text": body}}}}
    assert parse("eos", text.replace("\n", "\r\n")) == doc
    assert parse("eos", translate("eos", doc)) == doc
    assert editor(stage, body) in translate("eos", doc)
    report = audit("eos", text)
    assert report.accepted and report.stanza_count == 2
    assert report.stanzas[0].end == body.count("\n") + 3
    assert body not in repr(asdict(report))


@pytest.mark.parametrize("other", [p for p in PLATFORMS if p != "eos"])
def test_editor_data_never_crosses_profiles(other):
    doc = parse("eos", editor("motd", "lab\nhostname OTHER"))
    with pytest.raises(ConfigError):
        translate(other, doc)


@pytest.mark.parametrize(
    "body",
    [
        " ",
        "only one plain line",
        "EOF\nhostname BAD",
        "first\neof\nsecond",
        "A\n EOF \nB",
        "x\ny\x00z",
        "x\n\x1b[2J",
        "a\r\nb",
        "a\rb",
        "a\u2028b",
        "a\nb\tc",
        "a\n" + "b" * 2047,
    ],
)
def test_noncanonical_or_unsafe_editor_values_rejected(body):
    with pytest.raises(ConfigError):
        validate({ROOT: {"system": {"config": {"eos-login-text": body}}}})


@pytest.mark.parametrize("sep", ["\v", "\f", "\x1d", "\r", "\x85", "\u2028", "\u2029"])
def test_control_characters_cannot_create_line_terminators(sep):
    with pytest.raises(ConfigError):
        parse("eos", "banner login\nhello" + sep + "EOF\nhostname BAD\n")


def test_reject_ambiguous_stages_and_nonprinting_text():
    doc = parse("eos", editor("login", "hello\nworld"))
    doc[ROOT]["system"]["config"]["login-banner"] = "other"
    with pytest.raises(ConfigError):
        validate(doc)
    for text in [
        editor("login", "one") * 2,
        editor("motd", "hi") + editor("motd", "hi\nworld"),
        editor("motd", "\n"),
        editor("login", "one\n EOF \ntwo"),
    ]:
        with pytest.raises(ConfigError):
            parse("eos", text)


def test_readback_cannot_disclose_text_or_silently_ignore_a_change():
    text = editor("login", "first\nconfidential")
    assert probe.project(text) == {"login": "different", "motd": "absent"}
    assert (
        check_device("eos", text, readback=text.replace("first", "first ")).comparison
        == "different"
    )
    for bad in ["banner login\nconfidential\n", text * 2, "banner unknown\nconfidential\nEOF\n"]:
        with pytest.raises(ValueError) as exc:
            probe.project(bad)
        assert "confidential" not in str(exc.value)
