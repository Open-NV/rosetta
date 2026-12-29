"""Tie PREF64 native fixtures to independent inputs, the ledger and the resulting model."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
EOS = BASE / "fixtures/captures/eos/pref64"
VYOS = BASE / "lab/vyos/pref64"
LENGTHS = {32, 40, 48, 56, 64, 96}
REVIEW = "pref64-release-router-advertisement-and-translation-review-required"
SCALE = "pref64-eight-second-lifetime-encoding-review-required"
RA = "set service router-advert interface eth0 "
PREF = RA + "nat64prefix 64:ff9b::/96"


def _inputs(dataset, platform):
    return {
        x["id"]: x["native"]
        for x in json.loads((BASE / f"fixtures/{dataset}/{platform}.json").read_text())
    }


def test_all_eos_trials_and_catalyst_variations():
    from lab.eos.campaign.validate_report import validate_report

    path = EOS / "trial-1.json"
    report = json.loads(path.read_text())
    metadata = json.loads((EOS / "provenance.json").read_text())
    assert metadata["runner_revision"] == "11aa9ddfbcecb4725fee82cc180fd3a76308084e"
    assert metadata["artifact_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert metadata["release"] == "4.35.8M" and metadata["configuration_only"]
    assert metadata["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert set(metadata["runner_sha256"]) == {
        "lab/eos/run.sh",
        "lab/eos/cli_session.py",
        "lab/eos/campaign/run.py",
        "lab/eos/campaign/pref64-v1.json",
        "lab/eos/campaign/validate_report.py",
    }
    # The same-interface campaign added a separate entry point after this run.
    original = {
        "lab/eos/run.sh": "31bc6349616d840b8d12bc17b83ac7d79c9b7b972fc0f1a6877d6bbe1099d6d8",
        "lab/eos/campaign/run.py": "d873b54270b3fc0676e90acd6d49e955724be40f4640ab3dfaab67b361619018",
    }
    for name, digest in metadata["runner_sha256"].items():
        expected = (
            original[name]
            if name in original
            else hashlib.sha256((BASE / name).read_bytes()).hexdigest()
        )
        assert digest == expected
    assert report["case_set_id"] == "eos-pref64-v1"
    assert (
        datetime.fromisoformat(metadata["started_utc"])
        < datetime.fromisoformat(report["captured_utc"]).replace(microsecond=0)
        <= datetime.fromisoformat(metadata["finished_utc"])
    )
    assert report["network_mode"] == "none" and report["raw_cli_output_retained"] is False
    assert len(validate_report(path)) == len(report["cases"]) == 8
    eos = _inputs("research", "eos")
    xe = _inputs("hardware", "iosxe")
    lengths = set()
    for row in report["cases"][:-1]:
        assert row["readback"] == row["expected_readback"] and row["status"] == "passed"
        assert all(command["status"] == "accepted" for command in row["commands"])
        prefix = row["readback"][-1].split()[-1]
        lengths.add(int(prefix.split("/")[-1]))
        assert eos["eos-" + row["id"]] == "\n".join(row["readback"]) + "\n"
        for profile, source in (
            ("eos", eos["eos-" + row["id"]]),
            ("iosxe", xe["iosxe-c9600-" + row["id"]]),
        ):
            tree = parse(profile, source)
            assert tree[ROOT]["interfaces"]["interface"][0]["config"]["neighbor-discovery"] == {
                "pref64": prefix
            }
            assert parse(profile, translate(profile, tree)) == tree
            issues = check_device(profile, source).candidate.issues
            assert REVIEW in issues
            assert ("pref64-catalyst-sku-review-required" in issues) == (profile == "iosxe")
    assert lengths == LENGTHS
    negative = report["cases"][-1]
    assert negative["status"] == "cli_rejected"
    assert negative["commands"][negative["failed_command_index"]]["cli_reason"] == "invalid_input"
    assert negative["missing"] == ["   ipv6 nd ra pref64 2001:db8:72::/72"]
    with pytest.raises(ConfigError):
        parse("eos", "\n".join(negative["expected_readback"]))


def _ra(model, index=0):
    return model[ROOT]["vyos-management"]["ipv6-port"][index]["router-advert"]


def test_vyos_candidate_uses_six_distinct_lengths_without_inventing_lifetimes():
    candidate = (VYOS / "candidate.set").read_text()
    assert _inputs("research", "vyos")["vyos-pref64-six-lengths"] == candidate
    require_valid(candidate)
    tree = parse("vyos", candidate)
    rows = _ra(tree)["pref64-prefix"]
    assert len(rows) == 6
    assert {int(row["prefix"].split("/")[-1]) for row in rows} == LENGTHS
    assert {r["prefix"]: r["valid-lifetime"] for r in rows if "valid-lifetime" in r} == {
        "64:ff9b::/96": 3600,
        "2001:db8:4000::/40": 1200,
        "2001:db8:5600::/56": 1800,
    }
    rendered = translate("vyos", tree)
    require_valid(rendered)
    assert parse("vyos", rendered) == tree
    assert REVIEW in check_device("vyos", candidate).candidate.issues


@pytest.mark.parametrize("value", [4, 600, 601, 65527, 65528])
def test_vyos_explicit_seconds_are_never_rounded(value):
    command = RA + "interval max 4\n" + PREF + f" valid-lifetime {value}"
    tree = parse("vyos", command)
    assert _ra(tree)["pref64-prefix"] == [{"prefix": "64:ff9b::/96", "valid-lifetime": value}]
    assert command + "\n" == translate("vyos", tree)
    assert (SCALE in check_device("vyos", command).candidate.issues) == bool(value % 8)


def test_vyos_scope_by_interface_and_option_with_whole_service_merge_guard():
    one = parse("vyos", RA + "prefix 64:ff9b::/96\n" + PREF + "\n" + PREF.replace("eth0", "eth1"))
    two = parse("vyos", PREF + " valid-lifetime 800\n" + RA + "nat64prefix 2001:db8::/32")
    # The service includes forwarding and access policy. Keep its atomic merge guard.
    with pytest.raises(ConfigError, match="vyos-management as a unit"):
        merge(one, two)
    joined = parse("vyos", translate("vyos", one) + translate("vyos", two))
    assert _ra(joined)["pref64-prefix"] == [
        {"prefix": "2001:db8::/32"},
        {"prefix": "64:ff9b::/96", "valid-lifetime": 800},
    ]
    assert (
        _ra(joined)["advertised-prefix"]
        == _ra(joined, 1)["pref64-prefix"]
        == [{"prefix": "64:ff9b::/96"}]
    )
    assert parse("vyos", translate("vyos", joined)) == joined
    assert _ra(one)["pref64-prefix"] == [{"prefix": "64:ff9b::/96"}]


@pytest.mark.parametrize(
    "command",
    [
        PREF + " valid-lifetime 599",
        PREF + " valid-lifetime 65529",
        PREF + " valid-lifetime infinity",
        PREF + " valid-lifetime 0",
        PREF + " preferred-lifetime 1200",
        RA + "interval max 1200\n" + PREF + " valid-lifetime 1199",
        PREF + "\n" + PREF.replace("ff9b", "FF9B"),
        PREF + " valid-lifetime 700\n" + PREF + " valid-lifetime 800",
        RA + "nat64prefix 2001:db8::/72",
        RA + "nat64prefix 2001:db8::1234/96",
        RA + "nat64prefix 192.0.2.0/24",
        RA + "nat64prefix 2001:db8::%eth0/64",
    ],
)
def test_vyos_invalid_prefix_or_lifetime(command):
    with pytest.raises(ConfigError):
        parse("vyos", command)


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [None],
        [dict(prefix="64:FF9B::/96")],
        [dict(prefix="2001:db8::/72")],
        [{"prefix": "64:ff9b::/96", "valid-lifetime": True}],
        [{"prefix": "64:ff9b::/96", "preferred-lifetime": 600}],
        [dict(prefix="64:ff9b::/96")] * 2,
    ],
)
def test_external_tree_cannot_bypass_cli_checks(entries):
    tree = parse("vyos", PREF)
    _ra(tree)["pref64-prefix"] = entries
    with pytest.raises(ConfigError):
        validate(tree)


def _vyos_trial(folder, revision, files, *, archive=None):
    from lab.vyos.pref64.report import ISO_NAME, ISO_SHA256

    root = BASE / "fixtures/captures/vyos/pref64" / folder
    path = root / "provenance.json"
    record = json.loads(path.read_text())
    report = json.loads((root / "trial.json").read_text())
    assert record["runner_revision"] == revision
    if archive:
        # Pins the complete manifest, including the original runner files that
        # changed after this trial. A source archive need not have Git metadata.
        assert hashlib.sha256(path.read_bytes()).hexdigest() == archive
    else:
        original = {
            "lab/vyos/macsec/run.exp": "d4a0687aa65d095dd3295af6f0e84d824e6a0745e3057876720677246460dcf4",
            "lab/vyos/run.sh": "9620e9b3016f4b58ac6366f156d1802d89c95344155b96b85e838decdb754b40",
            "lab/vyos/run-container.sh": "a11ccd8d9d5488e8bf5c8ddddbda76250c10a69945227202f29d1b719c3bb0c1",
            "lab/vyos/run-container.py": "4a91a276a2bf050b66f95adc8b23bd475d1c9afa74c910cfd856a8df89be2b56",
        }
        for name, digest in record["runner_sha256"].items():
            assert name.startswith("lab/vyos/") and ".." not in Path(name).parts
            assert digest == original.get(
                name, hashlib.sha256((BASE / name).read_bytes()).hexdigest()
            )
    assert {p.name for p in root.iterdir()} == files | {"provenance.json"}
    assert record["artifact_sha256"] == {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in files
    }
    assert report["candidate_sha256"] == record["artifact_sha256"]["candidate.set"]
    assert (root / "candidate.set").read_bytes() == (VYOS / "candidate.set").read_bytes()
    assert report["iso"] == {"name": ISO_NAME, "sha256": ISO_SHA256, "signature_verified": True}
    assert report["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert report["guest"]["vcpus"] == 1
    assert (
        datetime.fromisoformat(record["started_utc"])
        < datetime.fromisoformat(report["observed_utc"]).replace(microsecond=0)
        <= datetime.fromisoformat(record["finished_utc"])
    )
    return root, record, report


def test_first_vyos_readback_failure_is_retained():
    _, record, report = _vyos_trial(
        "trial-1",
        "a60eaf7bc88ce2a2ad35850f5c1a23f99539e048",
        {"candidate.set", "trial.json"},
        archive="9753aa9e3995b4aaabdd3c21ff6e4841c72a6b515ab4a75ca854ed144b3aec42",
    )
    assert record["exit_code"] == 1 and len(record["runner_sha256"]) == 9
    assert record["runner_sha256"]["lab/vyos/pref64/probe.py"] == report["probe_sha256"]
    assert report["status"] == "fail" and report["reason"] == "readback"
    assert report["readback"] is None and report["prefix_lengths"] == []
    assert report["pref64_commands_committed_and_read_back"] is False
    assert report["ra_packet_observed"] is False


def test_vyos_six_prefixes_reached_the_second_ethernet_port_in_one_ra():
    from lab.vyos.pref64_wire import bundle
    from lab.vyos.pref64_wire.probe import EXPECTED

    root, record, report = _vyos_trial(
        "trial-2",
        "c559f9af474ffa1d1caf605d7b1ab4e3fdfcc06d",
        {"candidate.set", "running-readback.set", "trial.json"},
    )
    assert record["exit_code"] == 0 and len(record["runner_sha256"]) == 13
    assert report["status"] == "pass" and report["last_step"] == "complete"
    assert report["reason"] is None
    assert report["probe_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert report["ra_packet_observed"] and report["pref64_commands_committed_and_read_back"]
    assert dict(
        zip((32, 40, 48, 56, 64, 96), (65528, 1200, 65528, 1800, 65528, 3600), strict=True)
    ) == {int(k.split("/")[-1]): v for k, v in report["lifetimes_seconds"].items()}
    assert report["lifetimes_seconds"] == EXPECTED
    previous = json.loads((root.parent / "trial-1/provenance.json").read_text())
    eos = json.loads((EOS / "provenance.json").read_text())
    assert (
        eos["finished_utc"]
        < previous["started_utc"]
        < previous["finished_utc"]
        < record["started_utc"]
    )
    source = (root / "candidate.set").read_text()
    received = (root / "running-readback.set").read_text()
    assert received != source and received.replace("'", "") == source
    require_valid(received)
    compared = check_device("vyos", source, readback=received)
    assert compared.comparison == "equivalent-model" and not compared.passed_offline_checks
    assert REVIEW in compared.candidate.issues
    assert SCALE not in compared.candidate.issues
    assert {
        item["prefix"]: item.get("valid-lifetime", 65528)
        for item in _ra(parse("vyos", received))["pref64-prefix"]
    } == report["lifetimes_seconds"]


def test_eos_replaces_the_first_prefix_in_both_input_orders():
    from lab.eos.campaign.validate_report import validate_report

    root = EOS.parent / "pref64-multi"
    path = root / "trial-1.json"
    report = json.loads(path.read_text())
    record = json.loads((root / "provenance.json").read_text())
    assert record["runner_revision"] == "15b6245885830b9402158557c4426431b46cb6a1"
    assert record["artifact_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert record["release"] == "4.35.8M" and record["configuration_only"]
    assert record["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert set(record["runner_sha256"]) == {
        "lab/eos/run.sh",
        "lab/eos/cli_session.py",
        "lab/eos/campaign/run.py",
        "lab/eos/campaign/pref64-multi-v1.json",
        "lab/eos/campaign/validate_report.py",
    }
    original = {
        "lab/eos/run.sh": "643c021b8883ae8df6079a0e5431eed44ddd53f291559e76fcb41d9133dd2c93",
        "lab/eos/campaign/run.py": "647066a4678d81fb0149e8d6b609bcaa06e8f86543985072f1a4d2c44cbd86d6",
    }
    for name, digest in record["runner_sha256"].items():
        assert digest == original.get(name, hashlib.sha256((BASE / name).read_bytes()).hexdigest())
    vyos = json.loads((BASE / "fixtures/captures/vyos/pref64/trial-2/provenance.json").read_text())
    assert vyos["finished_utc"] < record["started_utc"]
    assert (
        datetime.fromisoformat(record["started_utc"])
        < datetime.fromisoformat(report["captured_utc"]).replace(microsecond=0)
        <= datetime.fromisoformat(record["finished_utc"])
    )
    assert report["case_set_id"] == "eos-pref64-multi-v1"
    assert report["network_mode"] == "none" and report["raw_cli_output_retained"] is False
    assert len(report["cases"]) == len(validate_report(path)) == 2
    for row, number in zip(report["cases"], (880, 881), strict=True):
        assert row["status"] == "readback_mismatch"
        assert all(c["status"] == "accepted" for c in row["commands"])
        interface, first, last = row["expected_readback"]
        assert interface == f"interface Vlan{number}"
        assert (first.endswith("64:ff9b::/96"), last.endswith("64:ff9b::/96")) == (
            number == 880,
            number == 881,
        )
        assert [c["command"] for c in row["commands"][1:4]] == [
            interface,
            first.strip(),
            last.strip(),
        ]
        assert row["missing"] == [first] and row["readback"] == [interface, last]
        with pytest.raises(ConfigError):
            parse("eos", "\n".join(row["expected_readback"]))
        model = parse("eos", "\n".join(row["readback"]))
        assert model[ROOT]["interfaces"]["interface"][0]["config"]["neighbor-discovery"] == {
            "pref64": last.split()[-1]
        }
