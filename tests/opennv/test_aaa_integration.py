import json
from pathlib import Path

import pytest

from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("ios", "ios-tacacs-group-no-key"),
        ("iosxe", "iosxe-tacacs-named-server-group"),
        ("nxos", "nxos-radius-server-address"),
        ("eos", "eos-radius-server-group"),
        ("eos", "eos-tacacs-server-group"),
        ("iosxr", "iosxr-radius-server-group"),
        ("iosxr", "iosxr-tacacs-server-group"),
        ("vyos", "vyos-phase3-radius-server-transport"),
        ("vyos", "vyos-tacacs-disabled-server-endpoint"),
        ("sonic", "sonic-radius-timeout"),
        ("sonic", "sonic-tacacs-order"),
    ],
)
def test_parse_translate_preserves_nonsecret_aaa_research(platform, case_id):
    path = Path(__file__).parents[2] / "fixtures" / "research" / f"{platform}.json"
    case = next(row for row in json.loads(path.read_text()) if row["id"] == case_id)
    candidate = parse(platform, case["native"])
    rendered = translate(platform, candidate)
    assert parse(platform, rendered) == candidate


def test_mixed_eos_document_ignores_unrelated_secret_words():
    native = (
        "hostname lab\n"
        "interface Ethernet1\n"
        " description the key label is harmless\n"
        "!\n"
        "radius-server host 192.0.2.50\n"
    )
    candidate = parse("eos", native)
    assert parse("eos", translate("eos", candidate)) == candidate


def test_mixed_sonic_config_db_preserves_unrelated_table_rows():
    native = (
        '{"DEVICE_METADATA":{"localhost":{"hostname":"lab"}},'
        '"PORT":{"Ethernet0":{}},'
        '"RADIUS_SERVER":{"192.0.2.77":{"auth_port":"1812","timeout":"8"}}}'
    )
    candidate = parse("sonic", native)
    rendered = json.loads(translate("sonic", candidate))
    assert rendered["DEVICE_METADATA"]["localhost"]["hostname"] == "lab"
    assert rendered["RADIUS_SERVER"]["192.0.2.77"]["timeout"] == "8"


def test_explicit_scope_and_no_implicit_feature_activation():
    from opennv_rosetta import ConfigError, merge

    source = "tacacs-server host 192.0.2.51\n"
    candidate = parse("nxos", source)
    assert "feature tacacs+" not in translate("nxos", candidate)
    assert merge(candidate, candidate) == candidate
    with pytest.raises(ConfigError, match="AAA"):
        merge(parse("nxos", "tacacs-server host 192.0.2.53\n"), candidate)
    with pytest.raises(ConfigError):
        parse("nxos", "interface Ethernet1/1\n " + source)
    with pytest.raises(ConfigError):
        parse("nxos", source + "aaa group server tacacs+ LAB\n server 192.0.2.51\n  use-vrf BLUE\n")
