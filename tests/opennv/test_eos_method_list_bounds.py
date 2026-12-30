"""EOS login-list boundaries from the User Security command syntax."""

import pytest

from opennv_rosetta import ConfigError, parse, translate


def test_eos_console_and_default_named_group_lists_round_trip():
    native = "\n".join(
        (
            "tacacs-server host 192.0.2.1",
            "radius-server host 192.0.2.2",
            "aaa group server tacacs+ LAB-TAC",
            " server 192.0.2.1",
            "aaa group server radius LAB-RAD",
            " server 192.0.2.2",
            "aaa authentication login console group LAB-TAC local",
            "aaa authentication login default group LAB-RAD group tacacs+ group radius local",
        )
    )
    candidate = parse("eos", native)
    methods = candidate["opennv-rosetta:device"]["aaa-servers"]["method-list"]
    assert [(row["name"], row["method"]) for row in methods] == [
        ("console", ["group LAB-TAC", "local"]),
        ("default", ["group LAB-RAD", "group tacacs+", "group radius", "local"]),
    ]
    rendered = translate("eos", candidate)
    assert "aaa authentication login console group LAB-TAC local" in rendered
    assert (
        "aaa authentication login default group LAB-RAD group tacacs+ group radius local"
        in rendered
    )
    assert parse("eos", rendered) == candidate


def test_eos_login_method_lists_can_exceed_four_documented_methods():
    native = "\n".join(
        (
            "tacacs-server host 192.0.2.1",
            "radius-server host 192.0.2.2",
            "aaa group server tacacs+ LAB-TAC",
            " server 192.0.2.1",
            "aaa group server radius LAB-RAD",
            " server 192.0.2.2",
            "aaa authentication login default group LAB-TAC group radius group LAB-RAD group tacacs+ local",
        )
    )
    candidate = parse("eos", native)
    methods = candidate["opennv-rosetta:device"]["aaa-servers"]["method-list"][0]["method"]
    assert methods == ["group LAB-TAC", "group radius", "group LAB-RAD", "group tacacs+", "local"]
    assert parse("eos", translate("eos", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "aaa authentication login LAB-LOGIN local",
        "aaa authentication login console group MISSING local",
        "aaa authentication login default group radius local local",
    ],
)
def test_eos_rejects_unsupported_connection_or_method_references(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_iosxe_keeps_arbitrary_named_login_lists():
    native = "aaa authentication login LAB-LOGIN local"
    candidate = parse("iosxe", native)
    assert "aaa authentication login LAB-LOGIN local" in translate("iosxe", candidate)
