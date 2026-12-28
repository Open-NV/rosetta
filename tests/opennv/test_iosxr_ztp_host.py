import json
from pathlib import Path

import pytest

from opennv_rosetta.iosxr_ztp_host import (
    FetcherPriority,
    IosxrZtpIni,
    parse_ztp_ini,
    render_ztp_ini,
    validate_ztp_ini,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures" / "host" / "iosxr" / "ztp-ini.json"


def test_documented_host_ini_fixture_round_trips():
    record = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert record["file"] == "/disk0:/ztp/ztp.ini"
    assert record["format"] == "iosxr-ztp-initialization"
    parsed = parse_ztp_ini(record["contents"])
    assert parsed == IosxrZtpIni(
        start=True,
        retry_forever=False,
        fetcher_priorities=(
            FetcherPriority("USB", 10),
            FetcherPriority("Mgmt4", 0),
            FetcherPriority("Mgmt6", 2),
            FetcherPriority("DPort4", 3),
            FetcherPriority("DPort6", 4),
        ),
    )
    assert parse_ztp_ini(render_ztp_ini(parsed)) == parsed


def test_priority_values_are_preserved_not_interpreted_as_list_order():
    parsed = parse_ztp_ini(
        "[Startup]\nstart: False\nretry_forever: True\n"
        "[Fetcher Priority]\nMgmt4: 8\nUSB: 2\nMgmt6: 8\n"
    )
    assert [(item.fetcher, item.priority) for item in parsed.fetcher_priorities] == [
        ("Mgmt4", 8),
        ("USB", 2),
        ("Mgmt6", 8),
    ]
    assert parse_ztp_ini(render_ztp_ini(parsed)) == parsed


@pytest.mark.parametrize(
    "text",
    [
        "[Startup]\nstart: True\nretry_forever: False\n",
        "[Startup]\nstart: yes\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\n",
        "[Startup]\nstart: True\nretry_forever: False\nextra: 1\n[Fetcher Priority]\nUSB: 0\n",
        "[Startup]\nstart: True\nstart: False\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\nUSB: 1\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nunknown: 1\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: 11\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: -1\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: 01\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Options]\nprogress_bar: True\n[Fetcher Priority]\nUSB: 0\n",
        "start: True\n[Startup]\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Startup]\nstart: False\n[Fetcher Priority]\nUSB: 0\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\nunknown: https://example.invalid/\n",
        "[Startup]\nstart: True\nretry_forever: False\n[Fetcher Priority]\nUSB: 0\n\x00",
    ],
)
def test_unsupported_ini_shapes_fail_closed(text):
    with pytest.raises(ConfigError):
        parse_ztp_ini(text)


@pytest.mark.parametrize(
    "config",
    [
        IosxrZtpIni(1, False, (FetcherPriority("USB", 0),)),
        IosxrZtpIni(True, False, ()),
        IosxrZtpIni(True, False, (FetcherPriority("unknown", 0),)),
        IosxrZtpIni(True, False, (FetcherPriority("USB", 11),)),
        IosxrZtpIni(True, False, (FetcherPriority([], 0),)),
        IosxrZtpIni(True, False, (FetcherPriority("USB", True),)),
        IosxrZtpIni(True, False, (FetcherPriority("USB", 0), FetcherPriority("USB", 1))),
    ],
)
def test_typed_profile_rejects_invalid_values(config):
    with pytest.raises(ConfigError):
        validate_ztp_ini(config)


@pytest.mark.parametrize(
    "wrong", ["USB: 11", "Vlan4: 2", "usb: 10", "Mgmt4: 7", "USB: ３", "USB: +2"]
)
def test_fetcher_spelling_duplication_and_upper_limit(wrong):
    text = json.loads(FIXTURE.read_text())["contents"]
    with pytest.raises(ConfigError):
        parse_ztp_ini(text.replace("USB: 10", wrong))


@pytest.mark.parametrize("cmd", ["ztp enable", "ztp disable", "ztp initiate"])
def test_ztp_exec_is_not_router_configuration(cmd):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxr", cmd + "\n")
