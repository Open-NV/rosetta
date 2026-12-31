import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.rip import probe
from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_frr_rip import ROOT, parse, render, validate
from opennv_rosetta.sonic_rip_check import check_sonic_frr_rip

RIP = "router rip\n version 2\n network Ethernet0\n"


@pytest.mark.parametrize(
    ("directive", "expected"),
    [
        (
            "fpm address 127.0.0.1",
            {"enabled": True, "address": "127.0.0.1"},
        ),
        (
            "fpm address 127.0.0.1 port 2620",
            {"enabled": True, "address": "127.0.0.1", "port": 2620},
        ),
        (
            "fpm address ::1 port 1",
            {"enabled": True, "address": "::1", "port": 1},
        ),
        ("no fpm address", {"enabled": False}),
    ],
)
def test_fpm_address_parses_validates_and_renders_before_rip(directive, expected):
    model = parse(directive + "\n" + RIP)
    assert model[ROOT]["fpm"] == expected
    assert validate(model) == model
    rendered = render(model)
    assert rendered.index(directive) < rendered.index("router rip")
    assert parse(rendered) == model


@pytest.mark.parametrize(
    ("directive", "expected"),
    [
        ("fpm address 127.0.0.1", {"enabled": True, "address": "127.0.0.1"}),
        ("no fpm use-next-hop-groups", {"use-next-hop-groups": False}),
        ("fpm use-next-hop-groups", {"use-next-hop-groups": True}),
        ("no fpm use-route-replace", {"use-route-replace": False}),
        ("fpm use-route-replace", {"use-route-replace": True}),
        (
            "no fpm use-next-hop-groups\nfpm use-route-replace",
            {"use-next-hop-groups": False, "use-route-replace": True},
        ),
    ],
)
def test_fpm_boolean_options_are_independently_optional(directive, expected):
    model = parse(directive + "\n" + RIP)
    assert model[ROOT]["fpm"] == expected
    assert parse(render(model)) == model


@pytest.mark.parametrize(
    "fpm",
    [
        {"enabled": True},
        {"enabled": False, "address": "127.0.0.1"},
        {"enabled": False, "port": 2620},
        {"enabled": True, "address": "127.0.0.1", "port": 0},
        {"enabled": True, "address": "127.0.0.1", "port": 65536},
        {"enabled": True, "address": "127.0.0.1", "port": True},
        {"enabled": True, "address": "not-an-ip"},
        {"enabled": True, "address": "224.0.0.1"},
        {"enabled": True, "address": "ff02::1"},
        {"enabled": True, "address": "127.0.0.1", "use-route-replace": 1},
        {"enabled": True, "address": "127.0.0.1", "unknown": "secret-token"},
    ],
)
def test_invalid_or_inconsistent_typed_fpm_data_fails_without_echoing_values(fpm):
    candidate = parse(RIP)
    candidate[ROOT]["fpm"] = fpm
    with pytest.raises(ConfigError) as error:
        validate(candidate)
    assert "secret-token" not in str(error.value)
    assert "127.0.0.1" not in str(error.value)


@pytest.mark.parametrize(
    "fpm_lines",
    [
        "fpm address 127.0.0.1\nfpm address 127.0.0.2",
        "fpm address 127.0.0.1 port 2620\nfpm address ::1",
        "no fpm address\nfpm address 127.0.0.1",
        "fpm address 127.0.0.1 port 0",
        "fpm address 127.0.0.1 port 65536",
        "fpm address 224.0.0.1",
        "fpm address ff02::1",
        "fpm use-next-hop-groups\nno fpm use-next-hop-groups",
        "no fpm use-route-replace\nfpm use-route-replace",
        "fpm address 127.0.0.1 secret-token",
    ],
)
def test_invalid_or_duplicate_fpm_directives_fail_without_echoing_secrets(fpm_lines):
    with pytest.raises(ConfigError) as error:
        parse(fpm_lines + "\n" + RIP)
    assert "secret-token" not in str(error.value)
    assert "127.0.0.1" not in str(error.value)


def test_rip_remains_required_when_fpm_is_present():
    with pytest.raises(ConfigError):
        parse("fpm address 127.0.0.1\n")


def test_running_comparison_reports_missing_or_different_fpm():
    expected = "fpm address 127.0.0.1 port 2620\n" + RIP
    for running in (RIP, "fpm address ::1 port 2620\n" + RIP):
        result = check_sonic_frr_rip(
            expected,
            startup=expected,
            running=running,
            daemons="zebra mgmtd ripd\n",
        )
        assert result["running"] == "different"
        assert "running-fpm-different" in result["issues"]


def test_pinned_fpm_syntax_and_model_agree():
    root = Path(__file__).resolve().parents[2]
    cases = json.loads(probe.FPM_CASES.read_bytes())
    report = json.loads((root / "fixtures/captures/sonic/rip/fpm-syntax.json").read_bytes())
    assert report["image_config_id"] == probe.IMAGE
    assert report["archive_sha256"] == probe.PIN["artifact_sha256"]
    assert (
        report["cases_sha256"]
        == probe.FPM_SHA
        == hashlib.sha256(probe.FPM_CASES.read_bytes()).hexdigest()
    )
    assert report["matched"] and report["command"] == "vtysh -C -f"
    assert report["network"] == "none" and report["read_only_root"]
    assert not any(
        report[key] for key in ("config_db_applied", "daemons_started", "traffic_generated")
    )
    assert len(cases) == len(report["results"]) == 12
    assert sum(row["expect_syntax"] for row in cases) == 9
    for row in cases:
        assert probe.accepted(row, report["results"][row["id"]])
        native = row["native"]
        if row["expect_syntax"]:
            assert render(parse(native)) == native
        else:
            with pytest.raises(ConfigError):
                parse(native)
    sample = (root / "docs/examples/extranet-sonic/frr-with-fpm.conf").read_text()
    assert [row["native"] for row in cases if row["id"] == "fpm-with-extranet"] == [sample]
