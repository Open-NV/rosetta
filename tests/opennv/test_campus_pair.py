import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta.campus_pair import check_campus_pair
from opennv_rosetta.cli import main

FIXTURES = Path(__file__).parents[2] / "fixtures" / "devices" / "ios-campus"
BORDER = (FIXTURES / "border.cfg").read_text()
CONTROL = (FIXTURES / "control.cfg").read_text()


def test_documented_pair_passes_with_offline_reviews():
    result = check_campus_pair(BORDER, CONTROL)
    assert result.passed_pair_checks
    assert result.issues == ()
    assert "offline-configuration-only" in result.reviews
    assert "fabric-forwarding-and-peer-state-unverified" in result.reviews


def test_pair_accepts_a_single_shared_family_and_arbitrary_loopback_and_instance():
    border = BORDER.replace("Loopback10", "Loopback42").replace("BLUE", "GREEN")
    border = border.replace("instance-id 51", "instance-id 777")
    control = CONTROL.replace("Loopback10", "Loopback42").replace(
        "instance-id 51", "instance-id 777"
    )
    border = border.replace(" address-family ipv6\n exit-address-family\n", "")
    border = "\n".join(
        line for line in border.splitlines() if "ipv6 " not in line and "2001:db8:" not in line
    )
    control = "\n".join(
        line for line in control.splitlines() if "ipv6 " not in line and "2001:db8:" not in line
    )
    result = check_campus_pair(border, control)
    assert result.passed_pair_checks


def test_pair_reports_uncovered_pool_and_wrong_resolver_without_echoing_values():
    control = CONTROL.replace(
        "203.0.113.0/25 accept-more-specifics", "203.0.113.0/26 accept-more-specifics"
    )
    border = BORDER.replace("itr map-resolver 192.0.2.20", "itr map-resolver 192.0.2.21")
    result = check_campus_pair(border, control)
    assert not result.passed_pair_checks
    assert "ios-campus-pool-coverage" in result.issues
    assert "ios-campus-resolver" in result.issues
    assert "192.0.2.21" not in repr(result)


def test_more_specific_pool_requires_control_plane_acceptance():
    border = BORDER.replace("map-cache 203.0.113.0/25", "map-cache 203.0.113.0/26")
    assert check_campus_pair(border, CONTROL).passed_pair_checks
    control = CONTROL.replace("203.0.113.0/25 accept-more-specifics", "203.0.113.0/24")
    result = check_campus_pair(border, control)
    assert "ios-campus-pool-coverage" in result.issues


def test_pair_reports_instance_id_mismatch():
    result = check_campus_pair(BORDER, CONTROL.replace("instance-id 51", "instance-id 777"))
    assert "ios-campus-instance-id" in result.issues


@pytest.mark.parametrize(
    "before,after,issue",
    [
        ("vrf BLUE instance-id", "vrf GREEN instance-id", "ios-campus-vrf"),
        ("source-locator Loopback10", "source-locator Loopback88", "ios-campus-source-locator"),
        ("ip address 198.51.100.10 255.255.255.128", "shutdown", "ios-campus-source-locator"),
        ("ipv6 proxy-etr", "ipv6 map-server", "ios-campus-border-role"),
        ("address-family ipv6\n exit-address-family", "", "ios-campus-vrf-address-family"),
        ("192.0.2.10 priority", "192.0.2.55 priority", "ios-campus-local-locator"),
    ],
)
def test_mismatched_border(before, after, issue):
    result = check_campus_pair(BORDER.replace(before, after), CONTROL)
    assert not result.passed_pair_checks
    assert issue in result.issues


def test_mismatched_control_and_reversed_roles():
    assert (
        "ios-campus-control-role"
        in check_campus_pair(BORDER, CONTROL.replace(" ipv4 map-resolver", "")).issues
    )
    assert not check_campus_pair(CONTROL, BORDER).passed_pair_checks


def test_missing_family_on_both_nodes_leaves_a_pool_without_a_resolver():
    border, control = (
        "\n".join(line for line in raw.splitlines() if not line.startswith(" ipv6 "))
        for raw in (BORDER, CONTROL)
    )
    result = check_campus_pair(border, control)
    assert "ios-campus-address-family" in result.issues


def test_cli_suppresses_unmodeled_site_authentication(tmp_path, monkeypatch, capsys):
    control = tmp_path / "site.cfg"
    control.write_text(CONTROL.replace(" site site1", " site site1\n  authentication-key OMIT-ME"))
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-campus-pair", str(FIXTURES / "border.cfg"), str(control)]
    )
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 2
    output = capsys.readouterr()
    assert not output.out and "OMIT-ME" not in output.err


def test_cli_checks_two_saved_files(tmp_path, monkeypatch, capsys):
    border = tmp_path / "border.cfg"
    control = tmp_path / "control.cfg"
    border.write_text(BORDER)
    control.write_text(CONTROL)
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-campus-pair", str(border), str(control)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["passed_pair_checks"] is True
    assert "fabric-forwarding-and-peer-state-unverified" in report["reviews"]
