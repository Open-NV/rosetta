"""Exercise observed EOS EAPoL scope, key retirement and frame controls offline."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.l2_forwarding import probe
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.openconfig import to_openconfig

FIXTURES = Path(__file__).parents[2] / "fixtures"
CAPTURE = FIXTURES / "captures/eos/macsec-wan"
CASES = {
    row["id"].removeprefix("eos-macsec-wan-"): row["native"]
    for row in json.loads((FIXTURES / "research/eos.json").read_bytes())
    if row["id"].startswith("eos-macsec-wan-")
}
FINAL = json.loads((CAPTURE / "trial-4/observations.json").read_bytes())
STEPS = FINAL["wan"]
GLOBAL = "eos-macsec-switch-wide-settings-review-required"
REJECTED = "eos-eapol-ceos-4-35-8m-syntax-rejected"


def model(text):
    cfg = parse("eos", text)
    assert parse("eos", translate("eos", cfg)) == cfg
    return cfg[ROOT]["macsec"]


@pytest.mark.parametrize("trial", range(1, 5))
def test_each_trial_reports_exactly_what_the_guest_was_asked(trial):
    folder = CAPTURE / f"trial-{trial}"
    metadata = json.loads((folder / "provenance.json").read_bytes())
    raw = (folder / "observations.json").read_bytes()
    assert metadata["artifact_sha256"] == {"observations.json": sha256(raw).hexdigest()}
    report = json.loads(raw)
    assert metadata["removed"] and metadata["container"]["network"] == "none"
    assert metadata["version"] == "cEOSarm-lab 4.35.8M"
    assert report["complete"] == (trial in (1, 4)) == (metadata["exit_status"] == 0)
    assert metadata["plan_sha256"] == report["plan_sha256"] == probe.signature()
    assert report["stopped_at_parent"] and not report["before"]
    assert tuple(report["phases"]) == ("LABT",)
    parent = report["phases"]["LABT"]
    assert parent["commands"] == list(probe.PLAN["LABT"])
    assert parent["outcomes"] == ["unavailable_command"]
    assert parent["first"] == parent["repeat"] == {"config": "", "detail": {"status": "rejected"}}
    if trial == 2:
        assert "first" not in report["wan"]["compact"]
    if trial == 3:
        assert "outcomes" not in report["wan"]["profile-compact"]
    if trial == 4:
        assert report["parent_retry"] == ["unavailable_command"]
        assert report["detail_retry"] == {"status": "rejected"}
        assert tuple(STEPS) == tuple(probe.WAN)
        assert (
            report["wan_sha256"]
            == sha256(json.dumps(probe.WAN, separators=(",", ":")).encode()).hexdigest()
        )
    for name, phase in report.get("wan", {}).items():
        assert list(probe.WAN[name]) == phase["commands"]
        if "first" in phase:
            assert phase["first"] == phase["repeat"]
            text = phase["first"]
            assert probe.security(text + "end\n") == text
            if text:
                model(text)


@pytest.mark.parametrize("name", STEPS)
def test_readback_has_expected_effect_even_if_a_command_returns_a_prompt(name):
    item = STEPS[name]
    text = item["first"]
    anchor = STEPS["anchor"]["first"]
    assert anchor == "mac security\n   profile LAB\n      mka key-server priority 32\n"
    compact = CASES["observed-multicast"]
    expected = {
        "retire": CASES["retire"],
        "compact": compact,
        "compact-unicast": CASES["observed-unicast"],
        "colon": compact,
        "profile-compact": compact,
        "profile-tx": compact,
        "profile-rx": compact,
        "remove": "",
        "encrypt-control": CASES["encrypt-control"],
        "restrictions": CASES["protected-control"],
    }.get(name, anchor)
    assert text == expected
    outcomes = ["prompt"] * len(item["commands"])
    if name in {"transmit", "both", "receive", "profile-tx", "profile-rx"}:
        outcomes[-1] = "invalid_input"
    if name in {"profile-compact", "profile-restore"}:
        outcomes[-1] = "returned-to-parent"
    assert item["outcomes"] == outcomes


def test_address_is_global_even_when_entered_at_the_profile_prompt():
    raw = STEPS["profile-compact"]["repeat"]
    cfg = model(raw)
    assert cfg["eos-global"] == {"eapol": {"destination": "01:00:5e:7f:12:34"}}
    assert cfg["policy"][0]["config"] == {"name": "LAB", "key-server-priority": 32}
    assert "eos-global" not in model(STEPS["profile-restore"]["first"])
    assert (
        "eos-key-retirement-immediate"
        not in model(STEPS["restore-retirement"]["first"])["policy"][0]["config"]
    )
    assert model(STEPS["retire"]["first"])["policy"][0]["config"]["eos-key-retirement-immediate"]
    assert (
        "eos-l2-protocol-ceos-4-35-8m-unavailable"
        in check_device("eos", CASES["transit"]).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("eos", "mac security\n profile LAB\n  eapol mac destination 0100.5e7f.1234\n")


@pytest.mark.parametrize("key", sorted(CASES))
def test_macsec_wan_fixtures_keep_source_and_limits(key):
    native = CASES[key]
    data = parse("eos", native)
    result = check_device("eos", native, readback=translate("eos", data))
    assert result.candidate.round_trip and not result.passed_offline_checks
    assert (REJECTED in result.candidate.issues) == (key in {"transmit", "both", "receive"})
    if "eos-global" in data[ROOT].get("macsec", {}):
        assert GLOBAL in result.candidate.issues
    for target in ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, data)
    with pytest.raises(ConfigError):
        to_openconfig(data, platform="eos")


def test_structured_settings_compare_by_value_and_scope():
    a = model(CASES["both"])["eos-global"]["eapol"]
    assert a == {
        "destination": "01:00:5e:7f:12:34",
        "tx-keyword": True,
        "receive-physical-only": True,
    }
    assert model(CASES["compact"]) == model(CASES["colon"])
    assert model(CASES["transmit"]) != model(CASES["compact"])
    assert model(CASES["default"]) != model(CASES["clear-compact"])
    assert model(CASES["protected-control"])["eos-global"] == {
        "fips-restrictions": True,
        "ethernet-flow-control": "encrypt",
    }
    assert (
        "eos-macsec-fips-implementation-review-required"
        in check_device("eos", CASES["fips"]).candidate.issues
    )
    assert (
        "eos-macsec-flow-control-frame-protection-unverified"
        in check_device("eos", CASES["protected-control"]).candidate.issues
    )


def test_directional_eapol_destinations_are_not_assumed_to_be_shared_secrets():
    left, right = CASES["peer-a"], CASES["peer-b"]
    result = check_macsec_pair("eos", left, "eos", right)
    assert not result.issues
    assert "eapol-destination-differs-by-direction" in result.reviews
    assert {"left-" + GLOBAL, "right-" + GLOBAL} <= set(result.reviews)
    assert "left-eos-macsec-key-retirement-and-election-review-required" in result.reviews
    assert "0200" not in str(result) and "EDGE" not in str(result)
    same = right.replace("0200.0000.0001", "02:00:00:00:00:02")
    assert (
        "eapol-destination-differs-by-direction"
        not in check_macsec_pair("eos", left, "eos", same).reviews
    )


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"eapol": {}},
        {"eapol": {"destination": "00:00:00:00:00:00"}},
        {"eapol": {"destination": "ff:ff:ff:ff:ff:ff"}},
        {"eapol": {"destination": "0100.5e7f.1234"}},
        {"eapol": {"destination": "01:00:5e:7f:12:34", "reset": "no"}},
        {"eapol": {"destination": "01:00:5e:7f:12:34", "receive-physical-only": True}},
        {"eapol": {"tx-keyword": True}},
        {"eapol": {"receive-physical-only": False}},
        {"fips-restrictions": False},
        {"ethernet-flow-control": "unknown"},
    ],
)
def test_structured_data_cannot_bypass_validation(bad):
    data = parse("eos", CASES["compact"])
    data[ROOT]["macsec"]["eos-global"] = bad
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "command",
    [
        "eapol mac destination 0123.4567",
        "eapol mac destination rx physical",
        "eapol mac destination tx",
        "eapol mac destination 0100.5e7f.1234 rx physical only",
        "eapol mac destination 0100.5e7f.1234\n no eapol mac destination",
        "eapol mac destination tx 00:00:00:00:00:00",
        "key retirement immediate",
        "l2-protocol ethernet-flow-control",
        "license HIDDEN 12345678",
    ],
)
def test_malformed_or_sensitive_input_does_not_escape(command):
    with pytest.raises(ConfigError) as err:
        parse("eos", "mac security\n " + command + "\n")
    assert "HIDDEN" not in str(err.value)


def test_projection_excludes_unknown_values_and_incomplete_records():
    config = (
        "hostname PRIVATE\nmac security\n   profile LAB\n      mka key-server priority 32\nend\n"
    )
    assert "PRIVATE" not in probe.security(config)
    for text in (
        config.replace("profile LAB", "profile PRIVATE"),
        config.replace("end\n", ""),
        config.replace("profile LAB", "eapol mac destination 0200.0000.0101"),
    ):
        with pytest.raises(CampaignError) as exc:
            probe.security(text, record_unknown=True)
        assert "PRIVATE" not in str(exc.value)
    with pytest.raises(ValueError):
        probe.change(None, ("mac security", "profile PRIVATE"))
