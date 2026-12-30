"""Compare fixed nonsecret fragments from the VyOS guest to independent model fixtures."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.vyos.vpn_policy import probe, report
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).resolve().parents[2]
BASE = REPO / "fixtures/captures/vyos/vpn-policy"
CASES = {row["id"]: row for row in json.loads((REPO / "fixtures/typed/vyos.json").read_bytes())}
CASES_BY_STAGE = {
    "wg": "wireguard-disabled",
    "peer": "wireguard-disabled-dual-peer",
    "open": "openvpn-server-certificate",
    "push": "openvpn-server-push",
    "prefix4": "x509vpn-pool-ipv4",
    "prefix6": "x509vpn-pool-ipv6",
    "range4": "x509vpn-range-ipv4",
    "range6": "x509vpn-range-ipv6",
}


def replay(number, revision, **options):
    dest = BASE / f"trial-{number}"
    info = json.loads((dest / "provenance.json").read_bytes())
    assert info["runner_revision"] == revision
    assert info["owned_container_removed"]
    assert not any(info[key] for key in ("peer_tested", "forwarding_tested", "persistence_tested"))
    progress = (dest / "progress.txt").read_text("ascii")
    parsed, files = report.decode(progress, info["exit_code"], **options)
    assert parsed.items() <= info.items()
    assert parsed["probe_sha256"] == info["runner_sha256"][info["candidate"]]
    assert set(files) | {"progress.txt"} == set(info["artifact_sha256"])
    assert {p.name for p in dest.iterdir()} == set(files) | {"progress.txt", "provenance.json"}
    for name, digest in info["artifact_sha256"].items():
        body = (dest / name).read_text("ascii")
        assert digest == sha256(body.encode("ascii")).hexdigest()
        if name.endswith(".set"):
            assert files[name] == body
            assert all(
                "private-key" not in row
                and "public-key" not in row
                and not row.startswith("set pki ")
                for row in body.splitlines()
            )
    return info, files


def test_earlier_role_selection_remains_incomplete():
    info, files = replay(1, "d8d1288e8e1f4e00686470945a818a9eaf6e2472", archived=True)
    assert info["status"] == "partial" and info["host_exit_code"] == 1
    assert info["stages"]["role"] == "missing"
    assert set(files) == {name + ".set" for name in CASES_BY_STAGE}
    assert "role.set" not in files
    # The previous attempt without any private material used the same seven
    # server statements and explicit role. Check the exact public spelling.
    import shlex

    original = (REPO / "lab/vyos/access_review/candidate.set").read_text().splitlines()
    assert sorted(
        shlex.split(row) for row in original if row.startswith("set interfaces openvpn ")
    ) == sorted(line.split() for line in probe.public("role"))
    assert sorted(shlex.split(row) for row in original if row.startswith(probe.WG)) == sorted(
        line.split() for line in probe.public("wg")
    )


@pytest.mark.parametrize("stage", CASES_BY_STAGE)
def test_live_settings_preserve_the_intended_model(stage):
    expected = CASES[CASES_BY_STAGE[stage]]
    selected = (BASE / "trial-1" / f"{stage}.set").read_text()
    if stage in {"wg", "peer"}:
        assert " disable\n" in selected
        # The capture intentionally lacks any key. Attach the fixture's inert
        # slots for the typed comparison only, never as evidence of a key.
        with pytest.raises(ConfigError):
            parse("vyos", selected)
        slots = [line for line in expected["native"].splitlines() if "-key " in line]
        assert len(slots) == (2 if stage == "peer" else 1)
        selected += "".join(line + "\n" for line in slots)
    doc = parse("vyos", selected)
    assert doc == expected["expected"]
    assert require_valid(selected).valid
    assert parse("vyos", translate("vyos", doc)) == doc
    review = check_device("vyos", expected["native"], readback=selected)
    assert review.comparison == "equivalent-model"
    assert not review.passed_offline_checks


def test_server_role_depends_on_auth_key_and_original_settings_return():
    info, files = replay(2, "36240e6fd36faf33b8d89c34f400e199c3abaf3f", role_only=True)
    assert info["host_exit_code"] == 0
    assert info["stages"] == {
        "open": "matched",
        "role": "denied",
        "withauth": "matched",
        "restored": "matched",
    }
    before = files["open.set"]
    assert before == files["role.set"] == files["restored.set"]
    assert before == (BASE / "trial-1/open.set").read_text()
    assert parse("vyos", before) == CASES["openvpn-server-certificate"]["expected"]
    attempted = before + "set interfaces openvpn vtun20 tls role passive\n"
    rejected = check_device("vyos", attempted, readback=files["role.set"])
    warning = "vyos-openvpn-tls-role-without-auth-key-in-client-server-mode"
    assert warning in rejected.candidate.issues
    assert not rejected.passed_offline_checks
    assert parse("vyos", attempted) != parse("vyos", before)
    accepted = files["withauth.set"]
    case = CASES["openvpn-server-role-auth"]
    assert parse("vyos", accepted) == case["expected"]
    assert require_valid(accepted).valid
    assert parse("vyos", translate("vyos", case["expected"])) == case["expected"]
    resolved = check_device("vyos", case["native"], readback=accepted)
    assert warning not in resolved.candidate.issues
    assert resolved.comparison == "equivalent-model"
    assert not resolved.passed_offline_checks


def test_role_only_run_cannot_be_mistaken_for_complete_vpn_matrix():
    raw = (BASE / "trial-2/progress.txt").read_text()
    with pytest.raises(ValueError):
        report.decode(raw, 0)
    for changed in (
        raw.replace("role denied", "role match"),
        raw.replace("open match", "open denied"),
        raw.replace("withauth match", "restored match"),
        raw.replace("exit 0", "exit 1"),
    ):
        with pytest.raises(ValueError):
            report.decode(changed, 0, role_only=True)
