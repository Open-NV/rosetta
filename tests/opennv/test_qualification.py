import csv
import json
from pathlib import Path

from tools.qualification import (
    LAB_OBJECTIVES,
    PLANS,
    PLATFORM_CHECK,
    TARGETS,
    VENUES,
    build,
    classify,
    distribution_cases,
    lab_objective,
)

BASE = Path(__file__).resolve().parents[2]


def test_gap_report_has_unique_independently_verifiable_profile_feature_keys():
    with (BASE / "inventory/gaps.csv").open() as stream:
        report = list(csv.DictReader(stream))
    with (BASE / "inventory/matrix.csv").open() as stream:
        matrix = list(csv.DictReader(stream))
    assert len(report) == len(matrix) == len({(r["platform"], r["feature"]) for r in report})
    for row, source in zip(report, matrix, strict=True):
        for field in ("platform", "feature", "domain", "lab_plan"):
            assert row[field] == source[field]
        assert row["evidence_lines"] == source["virtual_evidence_lines"]
        assert row["lab_objective"] == lab_objective(
            row["platform"], row["feature"], row["lab_plan"]
        )
        if row["feature"] in {
            "MACsec policy",
            "MACsec forwarding",
            "RIP and RIPng",
            "Ethernet WAN",
        }:
            assert row["lab_objective"] != PLANS[row["lab_plan"]]
        if row["lab_plan"] not in {"-", "N"}:
            assert "deployment qualification" in row["open_checks"]
            assert ("readback" in row["open_checks"]) == (
                "local-readback" not in row["local_observations"]
            )


def test_observations_do_not_turn_a_native_example_into_typed_support():
    row = {
        "typed_vectors": "",
        "typed_research": "",
        "candidate_only_research": "xr-session",
        "inspect_only_research": "",
        "hardware_or_controller_cases": "test-case",
        "lab_plan": "?",
        "image_evidence": "Build A (vendor-pass) / Build B (local-rejection) / Build C (local-control-plane)",
    }
    status, strict, observations, gaps = classify(row, {"test-case": {"typed": None}})
    assert status == "native example" and not strict
    assert set(observations) == {"local-rejection", "local-control-plane"}
    assert set(gaps) == {
        "applicability",
        "typed coverage",
        "readback",
        "review negative evidence",
        "deployment qualification",
    }
    row["image_evidence"] += " / Build D (local-readback)"
    status, strict, _, gaps = classify(row, {"test-case": {"typed": {"example": True}}})
    assert status == "typed fragment" and strict == ["test-case"]
    assert set(gaps) == {"applicability", "review negative evidence", "deployment qualification"}


def test_host_examples_are_indexed_separately_from_device_cli_or_config_db():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    files = []
    for row in rows:
        for name in row["host_file_examples"].split():
            path = BASE / name
            assert path.parent == BASE / "fixtures" / "host" / row["platform"]
            files.append(path)
    assert sorted(files) == sorted((BASE / "fixtures/host").glob("*/*.json"))


def test_vyos_macsec_readback_and_traffic_have_distinct_evidence():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = {r["feature"]: r for r in csv.DictReader(stream) if r["platform"] == "vyos"}
    policy = rows["MACsec policy"]
    traffic = rows["MACsec forwarding"]
    assert {"local-commit", "local-readback"} <= set(policy["local_observations"].split())
    assert "local-software-forwarding" not in policy["local_observations"]
    assert "readback" not in policy["open_checks"]
    assert "local-software-forwarding" in traffic["local_observations"].split()
    assert "readback" in traffic["open_checks"]
    for record in (traffic, policy):
        assert "deployment qualification" in record["open_checks"]
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        matches = [
            row
            for row in csv.DictReader(stream, delimiter="|")
            if row["platform"] == "vyos"
            and row["evidence"] == "local-readback"
            and row["source"].endswith("/macsec-policy/trial-1/provenance.json")
        ]
    assert len(matches) == 1 and matches[0]["feature"] == "MACsec policy"


def test_supplemental_cases_are_discoverable_with_independent_evidence_boundaries():
    import json

    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    manager = set()
    frr = set()
    for row in rows:
        if row["manager_examples"]:
            assert row["platform"] == "iosxe_sdwan"
            manager.update(row["manager_examples"].split())
            if row["feature"] == "SPAN and ERSPAN":
                assert row["primary_case"] == "missing"
        if row["frr_file_examples"]:
            assert row["platform"] == "sonic"
            expected = "typed fragment" if row["feature"] == "Policy-based routing" else "missing"
            assert row["primary_case"] == expected
            if row["feature"] == "SR-MPLS":
                assert row["frr_file_examples"] == "lab/sonic/segment/cases.json"
                assert row["lab_plan"] in {"P", "?"}
            elif row["feature"] == "IGP fast reroute":
                assert row["lab_plan"] == "P"
                assert "native CONFIG_DB integration and persistence" in row["open_checks"]
                assert {"local-control-plane", "local-readback", "local-reachability"} <= set(
                    row["local_observations"].split()
                )
            elif row["feature"] == "EIGRP":
                assert row["lab_plan"] == "P"
                assert "native CONFIG_DB integration and persistence" in row["open_checks"]
                assert {
                    "local-readback",
                    "local-control-plane",
                    "local-reachability",
                    "local-rejection",
                } <= set(row["local_observations"].split())
                assert "local-software-forwarding" not in row["local_observations"]
            elif row["feature"] == "RIP and RIPng":
                assert row["lab_plan"] == "P"
                assert "native CONFIG_DB integration and persistence" in row["open_checks"]
            elif row["feature"] in {"FlowSpec", "Link state", "RPKI"}:
                observed = set(row["local_observations"].split())
                assert "local-software-forwarding" not in observed
                if row["feature"] == "RPKI":
                    assert row["lab_plan"] == "?"
                    assert observed == {"local-rejection"}
                    assert "disables RPKI" in row["lab_objective"]
                else:
                    assert row["lab_plan"] == "P"
                    assert {"local-readback", "local-control-plane"} <= observed
                    assert "native CONFIG_DB integration and persistence" in row["open_checks"]
            elif row["feature"] in ("OSPFv3", "IS-IS"):
                proto = "ospf6" if row["feature"] == "OSPFv3" else "isis"
                assert row["frr_file_examples"].split() == [
                    "lab/sonic/split/cases.json",
                    "lab/sonic/split/interior/cases.json",
                    f"lab/sonic/split/interior/{proto}-red.cfg",
                    f"lab/sonic/split/interior/{proto}-blue.cfg",
                ]
                assert row["lab_plan"] == "P"
                assert "native CONFIG_DB integration and persistence" in row["open_checks"]
                assert {
                    "local-readback",
                    "local-control-plane",
                    "local-reachability",
                    "local-incomplete",
                } <= set(row["local_observations"].split())
                assert "local-software-forwarding" not in row["local_observations"]
            else:
                assert row["feature"] == "Policy-based routing"
                assert row["frr_file_examples"].split() == [
                    "lab/sonic/split/cases.json",
                    "lab/sonic/split/pbr/policy.cfg",
                ]
                assert row["lab_plan"] == "P"
                assert "ACL programming, persistence and forwarding" in row["open_checks"]
                assert {"local-readback", "local-incomplete", "local-software-forwarding"} <= set(
                    row["local_observations"].split()
                )
            frr.update(row["frr_file_examples"].split())
    assert manager == {
        p.relative_to(BASE).as_posix() for p in (BASE / "fixtures").glob("manager*/*.json")
    }
    distribution = {
        (row["feature"], case_id)
        for row in rows
        if row["platform"] == "sonic"
        for case_id in row["distribution_case_ids"].split()
    }
    assert distribution == {(r["feature"], r["id"]) for r in distribution_cases()}
    assert frr == {
        "fixtures/supplements/sonic-frr-isis-lfa.json",
        "lab/sonic/split/lfa/red.cfg",
        "lab/sonic/split/lfa/blue.cfg",
        "lab/sonic/split/lfa/green.cfg",
        "fixtures/supplements/sonic-frr-eigrp.json",
        "lab/sonic/split/eigrp/red-frr.cfg",
        "lab/sonic/split/eigrp/blue-frr.cfg",
        "lab/sonic/rip/cases.json",
        "lab/sonic/rip/dual-stack-partner.cfg",
        "lab/sonic/rip/partner/partner-a.cfg",
        "lab/sonic/rip/partner/partner-b.cfg",
        "lab/sonic/rip/partner/partner-cross-a.cfg",
        "lab/sonic/rip/partner/partner-cross-b.cfg",
        "lab/sonic/rip/partner/partner-passive4.cfg",
        "lab/sonic/rip/partner/partner-passive6.cfg",
        "lab/sonic/rip/partner/partner-passive-both.cfg",
        "lab/sonic/rip/guard/ipv4.cfg",
        "lab/sonic/rip/guard/ipv6.cfg",
        "lab/sonic/rip/guard/both.cfg",
        "lab/sonic/rip/guard/range.cfg",
        "docs/examples/extranet-sonic/frr.conf",
        "docs/examples/extranet-sonic/frr-tagged.conf",
        "lab/sonic/split/cases.json",
        "lab/sonic/segment/cases.json",
        "lab/sonic/split/bgp/flowspec.cfg",
        "lab/sonic/split/bgp/link-state.cfg",
        "lab/sonic/split/bgp/fabric.cfg",
        "lab/sonic/split/bgp/rpki.cfg",
        "lab/sonic/split/pbr/policy.cfg",
        "lab/sonic/split/interior/cases.json",
        *(
            f"lab/sonic/split/interior/{proto}-{side}.cfg"
            for proto in ("ospf6", "isis")
            for side in ("red", "blue")
        ),
    }
    assert {
        r["feature"] for r in rows if "lab/sonic/split/cases.json" in r["frr_file_examples"].split()
    } == {c["feature"] for c in json.loads((BASE / "lab/sonic/split/cases.json").read_text())}
    assert all((BASE / p).is_file() for p in manager | frr)


def test_distribution_supplements_cover_all_vendor_files_without_changing_primary_grades():
    files = sorted((BASE / "fixtures/distribution").glob("sonic-*.json"))
    assert {path.stem for path in files} >= {"sonic-dell", "sonic-supermicro"}
    fixture_cases = distribution_cases()
    assert {case["vendor"] for case in fixture_cases} >= {"dell", "supermicro"}
    assert len({case["id"] for case in fixture_cases}) == len(fixture_cases)

    with (BASE / "inventory/matrix.csv").open(encoding="utf-8") as stream:
        matrix_rows = list(csv.DictReader(stream))
    csv_data, _ = build((BASE / "inventory/matrix.csv").read_text(encoding="utf-8"))
    rows = {(row["platform"], row["feature"]): row for row in csv.DictReader(csv_data.splitlines())}
    by_feature = {}
    for case in fixture_cases:
        by_feature.setdefault(case["feature"], set()).add(case["id"])

    hardware = {
        platform: json.loads((BASE / f"fixtures/hardware-baseline/{platform}.json").read_text())
        for platform in {row["platform"] for row in matrix_rows}
    }
    for row in matrix_rows:
        key = row["platform"], row["feature"]
        report = rows[key]
        assert (
            report["primary_case"]
            == classify(
                row,
                hardware[row["platform"]],
            )[0]
        )
        expected = by_feature.get(row["feature"], set()) if row["platform"] == "sonic" else set()
        assert set(report["distribution_case_ids"].split()) == expected


def test_managed_feature_applicability_keeps_a_documented_scope():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = {r["feature"]: r for r in csv.DictReader(stream) if r["platform"] == "iosxe_sdwan"}
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        sources = dict(enumerate(csv.DictReader(stream, delimiter="|"), start=2))
    limits = {
        "RESTCONF": "P",
        "Chassis and stacking": "H",
        "MSDP and anycast RP": "C",
        "VPN multicast": "C",
        "MPLS forwarding": "C",
        "NAT64 and NPTv6": "C",
        "L3VPN": "C",
    }
    for title, plan in limits.items():
        row = rows[title]
        assert row["lab_plan"] == plan
        entries = [sources[int(n)] for n in row["evidence_lines"].split()]
        assert any(
            e["platform"] == "iosxe_sdwan"
            and title in e["feature"].split(",")
            and e["scope"]
            and e["evidence"] == "documented"
            and e["source"].startswith("https://www.cisco.com/")
            for e in entries
        )
        assert "deployment qualification" in row["open_checks"]


def test_software_measurements_and_failed_trials_remain_visible_together():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = {
            (r["platform"], r["feature"]): r["local_observations"] for r in csv.DictReader(stream)
        }
    for feature in ("Firewall", "Marking and trust"):
        assert "local-software-forwarding" in rows["vyos", feature]
        assert "local-readback" in rows["vyos", feature]
    for key in ("local-incomplete", "local-control-plane"):
        assert key in rows["eos", "Policy attachment"]
    for key in ("local-mismatch", "local-readback"):
        assert key in rows["eos", "DHCPv6"]


def test_missing_primary_examples_have_feature_specific_lab_objectives():
    with (BASE / "inventory/gaps.csv").open() as stream:
        matrix = list(csv.DictReader(stream))
    missing = {
        (row["platform"], row["feature"]): row["lab_plan"]
        for row in matrix
        if row["primary_case"] == "missing" and row["lab_plan"] not in {"?", "N", "-"}
    }
    assert set(missing) <= set(LAB_OBJECTIVES)
    for key, code in missing.items():
        objective = lab_objective(*key, code)
        assert objective != PLANS[code]
        assert len(objective) <= 180


def test_sonic_rip_objective_separates_standalone_frr_from_native_evidence():
    objective = lab_objective("sonic", "RIP and RIPng", "P")
    assert "standalone FRR" in objective
    assert "native SONiC CONFIG_DB or CLI integration" in objective
    assert "persistence" in objective
    assert lab_objective("eos", "Unmapped feature", "V") == PLANS["V"]


def test_unknown_path_candidates_match_schema_without_claiming_support():
    with (BASE / "inventory/schema/feature-paths.csv").open() as stream:
        paths = {(r["platform"], r["feature"]): r["path"] for r in csv.DictReader(stream)}
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {
        (r["platform"], r["feature"]): paths[(r["platform"], r["feature"])]
        for r in rows
        if r["lab_plan"] == "?" and (r["platform"], r["feature"]) in paths
    }
    document = (BASE / "inventory/qualification.md").read_text()
    section = document.split("## Schema matches with unresolved applicability")[1].split("## ")[0]
    guide = (BASE / "inventory/schema/search.md").read_text()
    found = {}
    for line in section.splitlines():
        if "](schema/search.md#match-" in line:
            _, platform, link, path, check, _ = line.split("|")
            feature, anchor = link.strip()[1:-1].split("](schema/search.md#")
            assert f'<a id="{anchor}"></a>{feature}' in guide
            assert check.strip()
            key = platform.strip(), feature
            assert key not in found
            found[key] = path.strip().strip("`")
    assert found == expected
    assert ("vyos", "BNG and service policies") not in found
    assert ("iosxe_sdwan", "IGP fast reroute") in found


def test_vyos_release_limits_and_cnim_template_scope():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = {(r["platform"], r["feature"]): r for r in csv.DictReader(stream)}
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        evidence = dict(enumerate(csv.DictReader(stream, delimiter="|"), 2))
    for profile, feature, plan, kind, match in [
        ("vyos", "VPLS", "N", "platform-limit", "/1.5/configuration/protocols/mpls.html"),
        ("vyos", "PTP and SyncE", "?", "platform-limit", "/1.5/configuration/service/ntp.html"),
        ("iosxe_sdwan", "Storm control", "?", "caveat", "gigabit-ethernet-lan-wan-modules-ds.html"),
    ]:
        row = rows[profile, feature]
        assert row["lab_plan"] == plan
        records = [evidence[int(n)] for n in row["evidence_lines"].split()]
        assert any(r["evidence"] == kind and match in r["source"] for r in records)
        assert not row["local_observations"]
    cnim = rows["iosxe", "Storm control"]["typed_hardware_or_controller_cases"].split()
    assert {"iosxe-cnim-8t-storm-" + kind for kind in ("broadcast", "multicast", "unicast")} <= set(
        cnim
    )


def test_unresolved_cells_have_a_specific_qualification_path():
    with (BASE / "inventory/gaps.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["lab_plan"] == "?"]
    assert set(TARGETS) == {row["feature"] for row in rows}
    assert set(PLATFORM_CHECK) == {row["platform"] for row in rows}
    assert {v for v, _ in TARGETS.values()} == set(VENUES)
    for row in rows:
        name, platform = row["feature"], row["platform"]
        venue, check = TARGETS[name]
        text = row["lab_objective"]
        assert text.startswith(PLATFORM_CHECK[platform])
        assert VENUES[venue] + " if supported." in text
        assert text.endswith(LAB_OBJECTIVES.get((platform, name), check))
        assert len(check) >= 60
        assert PLANS["?"] not in text


def test_operational_and_manager_context_keep_their_own_evidence_scope():
    with (BASE / "inventory/gaps.csv").open() as stream:
        index = {(r["platform"], r["feature"]): r for r in csv.DictReader(stream)}
    monitor = index["vyos", "Packet capture"]
    assert monitor["primary_case"] == "missing"
    assert "local-syntax" in monitor["local_observations"].split()
    assert "local-readback" not in monitor["local_observations"].split()
    assert "local-operation" in monitor["local_observations"].split()
    assert "fixtures/supplements/vyos-monitor-traffic.json" in monitor["supplemental_files"].split()
    assert (
        "fixtures/supplements/vyos-monitor-ethernet.json" in monitor["supplemental_files"].split()
    )
    managed = index["iosxe_sdwan", "SPAN and ERSPAN"]
    assert managed["primary_case"] == "missing"
    assert "local-readback" not in managed["local_observations"].split()
    for name in ("dual-source", "context-ir8340", "context-ir1835", "context-ir1101"):
        assert f"fixtures/manager-cybervision/{name}.json" in managed["manager_examples"].split()
    assert {"local-readback", "local-mismatch"} <= set(
        index["eos", "AAA method lists"]["local_observations"].split()
    )
    assert "local-rejection" in index["eos", "File services"]["local_observations"].split()


def test_diagnostic_results_and_packet_exception_configuration_are_independent():
    with (BASE / "inventory/gaps.csv").open() as stream:
        by_key = {(r["platform"], r["feature"]): r for r in csv.DictReader(stream)}
    monitor = by_key["vyos", "Packet capture"]
    observations = monitor["local_observations"].split()
    assert "local-operation" in observations
    assert {"local-readback", "local-software-forwarding"}.isdisjoint(observations)
    assert monitor["primary_case"] == "missing"
    assert {"example", "readback"} <= set(monitor["open_checks"].split(" / "))

    path = by_key["sonic", "ICMP and path discovery"]
    assert path["primary_case"] == "typed fragment"
    observations = path["local_observations"].split()
    assert {"local-operation", "local-readback"} <= set(observations)
    assert "local-software-forwarding" not in observations
    assert "deployment qualification" in path["open_checks"]
    # Only actual exception settings qualify as configuration here.
    sources = (BASE / "inventory/virtual-evidence.psv").read_text().splitlines()
    readbacks = [
        sources[int(i) - 1]
        for i in path["evidence_lines"].split()
        if "|local-readback|" in sources[int(i) - 1]
    ]
    assert any("sonic-copp-traps-16/manifest.json" in row for row in readbacks)
