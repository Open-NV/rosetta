import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_forwarding import (
    SonicHostForwardingSysctls,
    SysctlSetting,
    parse_forwarding_sysctls,
    render_forwarding_sysctls,
    validate_forwarding_sysctls,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "host" / "sonic"


def test_forwarding_host_fragment_fixtures_round_trip():
    expected = {
        "forwarding.json": SysctlSetting("net.ipv4.ip_forward", True),
        "forwarding-v6.json": SysctlSetting("net.ipv6.conf.all.forwarding", True),
        "redirects.json": SysctlSetting("net.ipv4.conf.all.send_redirects", False),
    }
    for name, setting in expected.items():
        fixture = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        assert fixture["format"] == "sonic-host-forwarding-sysctl-fragment"
        parsed = parse_forwarding_sysctls(fixture["contents"])
        assert parsed.settings == (setting,)
        assert render_forwarding_sysctls(parsed) == fixture["contents"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("net.ipv4.ip_forward=0\n", SysctlSetting("net.ipv4.ip_forward", False)),
        (
            "net.ipv4.conf.all.forwarding=1\n",
            SysctlSetting("net.ipv4.conf.all.forwarding", True),
        ),
        (
            "net.ipv6.conf.all.forwarding=0\n",
            SysctlSetting("net.ipv6.conf.all.forwarding", False),
        ),
        (
            "net.ipv4.conf.all.send_redirects=1\n",
            SysctlSetting("net.ipv4.conf.all.send_redirects", True),
        ),
    ],
)
def test_each_exact_setting_flavor_parses(text, expected):
    assert parse_forwarding_sysctls(text).settings == (expected,)


def test_order_is_preserved_and_ipv4_aliases_cannot_be_mixed():
    text = "net.ipv4.conf.all.send_redirects=0\nnet.ipv4.conf.all.forwarding=1\n"
    assert render_forwarding_sysctls(parse_forwarding_sysctls(text)) == text
    with pytest.raises(ConfigError, match="aliases"):
        parse_forwarding_sysctls("net.ipv4.ip_forward=1\nnet.ipv4.conf.all.forwarding=1\n")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "# net.ipv4.ip_forward=1\n",
        " net.ipv4.ip_forward=1\n",
        "net.ipv4.ip_forward = 1\n",
        "net.ipv4.ip_forward=yes\n",
        "net.ipv4.ip_forward=2\n",
        "net.ipv4.ip_forward=1 # enable\n",
        "net.ipv6.conf.default.forwarding=1\n",
        "net.ipv4.conf.eth0.forwarding=1\n",
        "net.ipv4.conf.all.send_redirects=0\nnet.ipv4.conf.all.send_redirects=1\n",
    ],
)
def test_unsupported_duplicate_and_comment_lines_fail_closed(text):
    with pytest.raises(ConfigError):
        parse_forwarding_sysctls(text)


@pytest.mark.parametrize(
    "settings",
    [
        (),
        (SysctlSetting("net.ipv4.ip_forward", 1),),
        (SysctlSetting("net.ipv4.ip_forward", False), SysctlSetting("net.ipv4.ip_forward", True)),
        (
            SysctlSetting("net.ipv4.conf.all.forwarding", True),
            SysctlSetting("net.ipv4.ip_forward", False),
        ),
        (SysctlSetting("net.ipv6.conf.default.forwarding", True),),
    ],
)
def test_typed_model_rejects_invalid_values_duplicates_and_aliases(settings):
    with pytest.raises(ConfigError):
        validate_forwarding_sysctls(SonicHostForwardingSysctls(settings))


def test_wrong_model_type_fails_closed():
    with pytest.raises(ConfigError):
        validate_forwarding_sysctls(None)


@pytest.mark.parametrize("separator", ["\r", "\r\n", "\v", "\x1c", "\u2028", "\u0085"])
def test_unknown_line_boundaries_cannot_split_host_assignments(separator):
    with pytest.raises(ConfigError):
        parse_forwarding_sysctls(
            "net.ipv4.ip_forward=1" + separator + "net.ipv6.conf.all.forwarding=1"
        )
