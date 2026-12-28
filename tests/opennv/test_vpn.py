"""VRF scope, target direction and release-specific rendering are all significant."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).parents[2] / "fixtures"
PROFILES = ("ios", "iosxe", "nxos", "eos", "iosxr")


def fixture(platform, suffix):
    p = FIXTURES / "research" / f"{platform}.json"
    return next(
        r["native"] for r in json.loads(p.read_text()) if r["id"] == platform + "-" + suffix
    )


@pytest.mark.parametrize(
    "platform,family",
    [(p, f) for p in PROFILES for f in ("ipv4", "ipv6") if p != "ios" or f == "ipv4"],
)
@pytest.mark.parametrize("mode", ["symmetric", "asymmetric", "receive"])
def test_route_targets_are_scoped_to_profile_direction_and_family(platform, family, mode):
    source = fixture(platform, f"vpn-targets-{family}-{mode}")
    data = parse(platform, source)
    result = check_device(platform, source, readback=translate(platform, data))
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert "vpn-route-leak-and-reachability-review-required" in result.candidate.issues
    assert not result.candidate.unresolved
    config = data[ROOT]["network-instances"]["network-instance"][0]["config"]
    if platform == "eos":
        config = data[ROOT]["routing"]["bgp"]["vpn-instance"][0]
    targets = config["vpn-targets"]
    assert targets["profile"] == platform
    assert {row["family"] for row in targets["target-set"]} == {
        "vrf" if platform == "ios" else family
    }
    assert {row["direction"]: row["value"] for row in targets["target-set"]} == (
        {"both": ["64512:120"]}
        if platform == "nxos" and mode == "symmetric"
        else {"import": ["64512:120"]}
        if mode == "receive"
        else {
            "import": ["64512:121" if mode == "asymmetric" else "64512:120"],
            "export": ["64512:120"],
        }
    )
    assert merge(data, data) == data
    for target in PROFILES:
        if target != platform:
            with pytest.raises(ConfigError):
                translate(target, data)


@pytest.mark.parametrize(
    "value",
    [
        "auto",
        "-1:0",
        "1:4294967296",
        "4294967296:1",
        "65536:65536",
        "192.0.2.3:65536",
        "1:2:3",
        "1:0002",
        "invalid",
        "1:1 evpn",
    ],
)
def test_unrepresentable_literal_targets_rejected(value):
    with pytest.raises(ConfigError):
        parse("ios", fixture("ios", "vpn-targets-ipv4-symmetric").replace("64512:120", value))


@pytest.mark.parametrize(
    "value", ["1:0", "65535:4294967295", "4294967295:65535", "192.0.2.1:65535"]
)
def test_distinguishers_and_targets_respect_encoding_width(value):
    data = parse("ios", fixture("ios", "vpn-targets-ipv4-symmetric").replace("64512:120", value))
    assert parse("ios", translate("ios", data)) == data


def test_duplicate_ambiguous_empty_and_cross_scope_targets():
    for profile, source in [
        (
            "nxos",
            fixture("nxos", "vpn-targets-ipv4-symmetric") + "\n  route-target import 64512:120",
        ),
        ("ios", fixture("ios", "vpn-targets-ipv4-symmetric") + "\n route-target import 64512:120"),
        ("iosxr", fixture("iosxr", "l3vpn-vrf-rd-route-targets")),
        ("iosxr", "vrf CLIENT\n address-family ipv4 unicast\n  import route-target"),
        ("iosxr", "vrf CLIENT\n address-family ipv4 unicast\n  route-target import 1:1"),
        ("iosxe_sdwan", fixture("iosxe", "vpn-targets-ipv4-symmetric")),
        ("iosxe", "vrf definition X\n route-target both 64512:120"),
        (
            "eos",
            "router bgp 64512\n vrf X\n  rd 1:1\n  route-target import vpn-ipv4 route-map IMPORT",
        ),
    ]:
        with pytest.raises(ConfigError):
            parse(profile, source)


def test_independent_multi_value_vpn_scopes_survive_roundtrip_and_refuse_partial_merge():
    source = """vrf PARTNER
 address-family ipv4 unicast
  import route-target
   64512:20
   64512:21
  export route-target
   64512:120
 address-family ipv6 unicast
  export route-target
   64512:220
"""
    data = parse("iosxr", source)
    rendered = translate("iosxr", data)
    assert rendered.strip().rstrip("!").strip() == source.strip()
    assert normalized(parse("iosxr", rendered)) == normalized(data)
    with pytest.raises(ConfigError):
        merge(parse("iosxr", source.replace("64512:21", "64512:19")), data)


def test_route_target_cli_reports_unintended_reverse_direction_without_values(
    tmp_path, monkeypatch, capsys
):
    a, b = tmp_path / "left", tmp_path / "right"
    a.write_text(fixture("ios", "vpn-targets-ipv4-symmetric"))
    b.write_text(fixture("eos", "vpn-targets-ipv4-symmetric"))
    args = [
        "rosetta",
        "check-vpn-pair",
        "ios",
        str(a),
        "eos",
        str(b),
        "--left-vrf",
        "PARTNER",
        "--right-vrf",
        "PARTNER",
        "--expected",
    ]
    monkeypatch.setattr(sys, "argv", args + ["bidirectional"])
    main()
    assert json.loads(capsys.readouterr().out)["passed_pair_checks"]
    monkeypatch.setattr(sys, "argv", args + ["left-to-right"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    report = capsys.readouterr().out
    assert "unexpected-direction-present" in report
    assert "64512" not in report and "PARTNER" not in report


@pytest.mark.parametrize(
    "peer,vrf,direction",
    [
        ("hub-iosxr", "CLIENT", "bidirectional"),
        ("partner-eos", "SERVICE", "left-to-right"),
        ("isolated-nxos", "SEPARATE", "isolated"),
    ],
)
def test_explicit_direction_contracts_in_committed_examples(peer, vrf, direction):
    from opennv_rosetta.vpn_pair import EXPECTATIONS, check_vpn_pair

    base = FIXTURES / "devices/vpn"
    left = (base / "branch-iosxe.cfg").read_text()
    right = (base / (peer + ".cfg")).read_text()
    for expected in EXPECTATIONS:
        report = check_vpn_pair(
            "iosxe", left, "PARTNER", peer.split("-")[1], right, vrf, expected=expected
        )
        assert report.passed_pair_checks == (expected == direction)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_vyos_requires_both_explicit_action_and_target_before_comparing(family):
    from opennv_rosetta.vpn_pair import check_vpn_pair

    native = fixture("vyos", "bgp-l3vpn-route-target").replace("ipv4-unicast", family + "-unicast")
    peer = fixture("nxos", "vpn-targets-" + family + "-symmetric").replace("64512:120", "64512:420")

    def compare(text):
        return check_vpn_pair("vyos", text, "BLUE_LAB", "nxos", peer, "PARTNER", family=family)

    assert compare(native).passed_pair_checks
    for omission in ("table", "import vpn", "export vpn", "route-target vpn import"):
        altered = "\n".join(line for line in native.splitlines() if omission not in line)
        assert not compare(altered).passed_pair_checks


def test_vpn_pair_never_echoes_unknown_expectations():
    from opennv_rosetta.vpn_pair import check_vpn_pair

    result = check_vpn_pair("ios", "", "", "ios", "", "", expected="PrivateTag")
    assert not result.passed_pair_checks and "PrivateTag" not in repr(result)
