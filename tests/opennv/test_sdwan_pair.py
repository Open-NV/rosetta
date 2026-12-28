"""Paired cEdge L2VPN intent checks never claim controller or forwarding results."""

from pathlib import Path

import pytest

from opennv_rosetta.sdwan_pair import check_sdwan_pair

EXAMPLES = Path("docs/examples/sdwan-pair")
LEFT = (EXAMPLES / "left.cfg").read_text()
RIGHT = (EXAMPLES / "right.cfg").read_text()


def test_reciprocal_p2p_pair_ignores_local_names_and_bridge_domain_ids():
    result = check_sdwan_pair(LEFT, RIGHT, 501, 602)
    assert result.passed_pair_checks
    assert not result.issues
    assert result.reviews == ("controller-deployment-not-tested", "forwarding-not-tested")


def test_each_remote_site_must_reference_the_other_site():
    result = check_sdwan_pair(LEFT.replace("remote-site 602", "remote-site 603"), RIGHT, 501, 602)
    assert not result.passed_pair_checks
    assert result.issues == ("remote-site-not-reciprocal",)


def test_instance_vc_and_service_instance_are_matched():
    for changed in (
        RIGHT.replace("instance 217", "instance 218"),
        RIGHT.replace("vc-id 119", "vc-id 120"),
        RIGHT.replace("service instance 31", "service instance 32").replace(
            "service-instance 31", "service-instance 32"
        ),
    ):
        result = check_sdwan_pair(LEFT, changed, 501, 602)
        assert not result.passed_pair_checks
        assert result.issues == ("service-set-mismatch",)


def test_symmetric_tagged_services_require_same_vlan_without_rewrite():
    result = check_sdwan_pair(LEFT, RIGHT.replace("dot1q 217", "dot1q 218"), 501, 602)
    assert not result.passed_pair_checks
    assert result.issues == ("tagged-vlan-mismatch",)


@pytest.mark.parametrize("mode", ["multipoint", "dual-homing"])
def test_unsupported_modes_fail_closed(mode):
    changed = (
        RIGHT.replace("point-to-point", mode)
        if mode == "multipoint"
        else RIGHT.replace("single-homing", mode)
    )
    result = check_sdwan_pair(LEFT, changed, 501, 602)
    assert not result.passed_pair_checks
    assert result.issues == ("right-configuration-invalid-or-incomplete",)


@pytest.mark.parametrize(
    ("left", "right"),
    [
        (LEFT.replace(" member GigabitEthernet5 service-instance 31\n", ""), RIGHT),
        (
            LEFT.replace(
                "service instance 31 ethernet",
                "service instance 31 ethernet\n  encapsulation dot1q 217",
            ),
            RIGHT,
        ),
        (LEFT, RIGHT.replace("remote-site 501", "remote-site 602")),
        (LEFT, RIGHT + "l2vpn sdwan instance 218 multipoint\n"),
    ],
)
def test_incomplete_or_extra_services_do_not_pass(left, right):
    result = check_sdwan_pair(left, right, 501, 602)
    assert not result.passed_pair_checks


def test_site_ids_are_bounded_and_distinct():
    for left_site, right_site in ((501, 501), (-1, 602), (501, 4294967296), (True, 602)):
        result = check_sdwan_pair(LEFT, RIGHT, left_site, right_site)
        assert not result.passed_pair_checks
        assert result.issues == ("site-identifiers-invalid-or-not-distinct",)


def test_result_never_returns_configuration_values_or_identifiers():
    marker = "private-site-or-service-marker"
    result = check_sdwan_pair(LEFT.replace("GigabitEthernet5", marker), RIGHT, 501, 602)
    assert not result.passed_pair_checks
    assert marker not in repr(result)
    for private in (
        "GigabitEthernet5",
        "GigabitEthernet6",
        "bridge-domain",
        "vc-id",
        "remote-site",
    ):
        assert private not in repr(check_sdwan_pair(LEFT, RIGHT, 501, 602))


def test_service_agreement_requires_matching_site_and_enabled_port():
    desired = "system\n site-id 501\n!\n" + LEFT
    assert check_sdwan_pair(desired, RIGHT, 501, 602).passed_pair_checks
    assert not check_sdwan_pair(
        desired.replace("site-id 501", "site-id 502"), RIGHT, 501, 602
    ).passed_pair_checks
    assert not check_sdwan_pair(
        LEFT.replace(" service instance", " shutdown\n service instance"), RIGHT, 501, 602
    ).passed_pair_checks
    peer = LEFT.replace("point-to-point", "point-to-point\n l2protocol peer dtp vtp")
    assert check_sdwan_pair(peer, RIGHT, 501, 602).issues == ("control-protocol-asymmetry",)
    remote = RIGHT.replace("point-to-point", "point-to-point\n l2protocol peer vtp dtp")
    assert check_sdwan_pair(peer, remote, 501, 602).passed_pair_checks


def test_cli_verifies_and_redacts_pair(monkeypatch, capsys, tmp_path):
    import json
    import sys

    from opennv_rosetta.cli import main

    left = tmp_path / "left.cfg"
    left.write_text(LEFT)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-sdwan-pair",
            str(left),
            str(EXAMPLES / "right.cfg"),
            "--left-site",
            "501",
            "--right-site",
            "602",
        ],
    )
    main()
    assert json.loads(capsys.readouterr().out)["passed_pair_checks"]
    left.write_text(LEFT.replace("remote-site 602", "remote-site 77001"))
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    output = capsys.readouterr()
    assert "77001" not in output.out + output.err
    assert json.loads(output.out)["issues"] == ["remote-site-not-reciprocal"]
    left.unlink()
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert str(tmp_path) not in capsys.readouterr().err
