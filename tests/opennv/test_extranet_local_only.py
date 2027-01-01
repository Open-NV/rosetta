"""Keep the connected inventory separate from each partner's export allowlist."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.cli import main
from opennv_rosetta.extranet import check_extranet

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "docs/examples/extranet-eos-sonic"
AGREEMENT, EOS, DB, FRR = [
    (EXAMPLE / f).read_text() for f in ("agreement.json", "eos.cfg", "config_db.json", "frr.conf")
]


def check(a=AGREEMENT, e=EOS, s=DB, f=FRR):
    return check_extranet(a, e, s, right_frr=f)


def test_advertised_and_withheld_prefixes_match_both_ways():
    assert check().passed_agreement_checks
    a = json.loads(AGREEMENT)
    reverse = json.dumps({"left": a["right"], "right": a["left"]})
    assert check_extranet(reverse, DB, EOS, left_frr=FRR).passed_agreement_checks
    assert set(check(f=(ROOT / "lab/extranet/frr.cfg").read_text()).issues) == {
        "right-passive-port-filter-missing",
        "rip-peer-timer-mismatch",
    }


@pytest.mark.parametrize(
    ("side", "bad"),
    [
        ("left", []),
        ("right", None),
        ("left", "198.51.100.2/32"),
        ("left", ["198.51.100.1/32"]),
        ("left", ["198.51.100.0/24"]),
        ("left", ["192.0.2.102/32"]),
        ("left", ["203.0.113.129/32"]),
        ("right", ["203.0.113.128/25", "203.0.113.128/25"]),
        ("right", ["203.0.113.0/24"]),
        ("right", ["198.51.100.0/24"]),
        ("right", ["203.0.113.129/25"]),
        ("right", ["127.0.0.0/8"]),
        ("right", ["224.0.0.0/16"]),
        ("right", ["2001:db8::/32"]),
        ("right", ["203.0.113.128/25", "203.0.113.128/26"]),
    ],
)
def test_agreement_rejects_invalid_duplicate_and_overlapping_prefixes(side, bad):
    a = json.loads(AGREEMENT)
    a[side]["local_only"] = bad
    assert check(json.dumps(a)).issues == ("invalid-agreement",)


@pytest.mark.parametrize(
    ("action", "issue"),
    [
        (
            {"e": EOS.replace("permit 198.51.100.1/32", "permit 198.51.100.2/32")},
            "left-export-policy-mismatch",
        ),
        (
            {"e": EOS.replace("permit 203.0.113.0/25", "permit 203.0.113.128/25")},
            "left-import-policy-mismatch",
        ),
        (
            {"e": EOS.replace("   network 198.51.100.2/32\n", "")},
            "left-rip-network-selection-mismatch",
        ),
        (
            {"f": FRR.replace("permit 203.0.113.0/25", "permit 203.0.113.128/25")},
            "right-export-policy-mismatch",
        ),
        (
            {"f": FRR.replace("permit 198.51.100.1/32", "permit 198.51.100.2/32")},
            "right-import-policy-mismatch",
        ),
        (
            {"f": FRR.replace("permit 203.0.113.0/25", "permit 203.0.113.0/24 le 32")},
            "right-export-policy-mismatch",
        ),
        (
            {"f": FRR.replace(" passive-interface Ethernet4\n", "")},
            "right-rip-partner-interface-mismatch",
        ),
        (
            {"s": DB.replace("203.0.113.129/25", "203.0.113.129/26")},
            "right-connected-export-mismatch",
        ),
        ({"s": DB.replace("203.0.113.129/25", "203.0.113.128/25")}, "right-invalid-local-address"),
    ],
)
def test_filter_or_link_drift_is_visible(action, issue):
    result = check(**action)
    assert not result.passed_agreement_checks and issue in result.issues


def test_unlisted_networks_are_never_assumed_local():
    a = json.loads(AGREEMENT)
    del a["left"]["local_only"]
    assert "left-connected-export-mismatch" in check(json.dumps(a)).issues
    del a["right"]["local_only"]
    result = check(json.dumps(a))
    assert "right-outside-exchange-profile" in result.issues
    db = json.loads(DB)
    db["INTERFACE"]["Ethernet0|192.0.2.105/30"] = {}
    assert not check(s=json.dumps(db)).passed_agreement_checks


def test_command_line_example(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "rosetta",
            "check-extranet",
            str(EXAMPLE / "agreement.json"),
            str(EXAMPLE / "eos.cfg"),
            str(EXAMPLE / "config_db.json"),
            "--right-frr",
            str(EXAMPLE / "frr.conf"),
        ],
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["passed_agreement_checks"] and not result["issues"]
