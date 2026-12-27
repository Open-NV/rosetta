from dataclasses import FrozenInstanceError, asdict

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.audit import audit


@pytest.mark.parametrize(
    ("platform", "text", "stanza_count", "unit", "bounds"),
    [
        (
            "ios",
            "hostname lab-edge\ninterface Ethernet1\n description uplink\n no shutdown\n",
            2,
            "line",
            [(1, 1), (2, 4)],
        ),
        (
            "sonic",
            '{"PORT":{"Ethernet0":{"admin_status":"up"}},"VLAN":{"Vlan120":{"vlanid":"120"}}}',
            2,
            "row",
            [(1, 1), (2, 2)],
        ),
        (
            "vyos",
            "set system host-name lab-vyos\n"
            "set interfaces ethernet eth0 description uplink\n"
            "set interfaces ethernet eth0 address 192.0.2.1/24\n",
            2,
            "line",
            [(1, 1), (2, 3)],
        ),
    ],
)
def test_audit_accepts_whole_input_and_independent_units(
    platform, text, stanza_count, unit, bounds
):
    result = audit(platform, text)
    safe = asdict(result)

    assert result.accepted
    assert result.input_round_tripped
    assert result.input_status == "accepted"
    assert result.stanza_count == stanza_count
    assert result.accepted_stanzas == stanza_count
    assert result.unsupported_stanzas == 0
    assert all(stanza["status"] == "accepted" for stanza in safe["stanzas"])
    assert [stanza.unit for stanza in result.stanzas] == [unit] * stanza_count
    assert [(stanza.start, stanza.end) for stanza in result.stanzas] == bounds
    assert text not in repr(safe)


def test_unknown_cli_stanza_is_reported_and_not_silently_accepted():
    text = "hostname safe-lab\nunsupported-command secret-value\n"
    result = audit("ios", text)

    assert not result.accepted
    assert result.input_status == "unsupported"
    assert result.input_round_tripped is False
    assert result.accepted_stanzas == 1
    assert result.unsupported_stanzas == 1
    assert [(stanza.start, stanza.end, stanza.status) for stanza in result.stanzas] == [
        (1, 1, "accepted"),
        (2, 2, "unsupported"),
    ]
    assert "secret-value" not in repr(asdict(result))


def test_multiline_banner_body_stays_inside_its_source_unit():
    text = "banner motd ^C\ninterface Ethernet99\nsecret-value\n^C\nhostname lab-edge\n"
    result = audit("ios", text)

    assert not result.accepted
    assert result.stanza_count == 2
    assert result.unsupported_stanzas == 1
    assert result.accepted_stanzas == 1
    assert result.stanzas[0].start == 1
    assert result.stanzas[0].end == 4
    assert result.stanzas[0].status == "unsupported"
    assert result.stanzas[1].start == 5
    assert result.stanzas[1].end == 5
    assert "secret-value" not in repr(asdict(result))


def test_invalid_native_text_has_a_safe_status_only_result():
    result = audit("sonic", '{"PORT":')

    assert not result.accepted
    assert result.input_status == "invalid"
    assert not result.input_round_tripped
    assert result.stanza_count == 0
    assert result.stanzas == ()


def test_vyos_path_groups_break_on_a_physical_gap():
    text = "set system host-name lab-vyos\n# operator note\nset system host-name lab-vyos\n"
    result = audit("vyos", text)

    assert result.accepted
    assert [(stanza.start, stanza.end) for stanza in result.stanzas] == [(1, 1), (3, 3)]


def test_context_dependent_stanzas_are_individually_flagged(monkeypatch):
    import opennv_rosetta.audit as audit_module

    whole = "hostname lab-edge\ninterface Ethernet1\n description uplink\n"

    def parse_with_standalone_dependency(platform, text):
        if text == whole:
            return {"whole": True}
        raise ConfigError("context dependent")

    monkeypatch.setattr(audit_module, "parse", parse_with_standalone_dependency)
    monkeypatch.setattr(audit_module, "translate", lambda platform, candidate: "")
    result = audit("ios", whole)

    assert result.input_round_tripped
    assert not result.accepted
    assert result.input_status == "context-dependent"
    assert result.context_dependent_stanzas == 2
    assert result.accepted_stanzas == 0


def test_asdict_result_has_no_source_or_configuration_value_fields():
    audited = audit("ios", "hostname confidential-name\n")
    result = asdict(audited)

    assert set(result) == {
        "platform",
        "input_status",
        "input_round_tripped",
        "accepted",
        "statement_count",
        "stanza_count",
        "accepted_stanzas",
        "context_dependent_stanzas",
        "unsupported_stanzas",
        "invalid_stanzas",
        "stanzas",
        "issues",
    }
    assert "confidential-name" not in repr(result)
    with pytest.raises(FrozenInstanceError):
        audited.accepted = False


@pytest.mark.parametrize("platform,text", [("ios", "!\n"), ("vyos", ""), ("sonic", "{}")])
def test_empty_audit_does_not_pass_by_vacuous_truth(platform, text):
    report = audit(platform, text)
    assert not report.accepted
    assert report.input_status == "empty"
    assert report.issues == ("empty-configuration",)
