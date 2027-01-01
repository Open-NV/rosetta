import csv
import json
from pathlib import Path

from tools.explorer import payload, render
from tools.inventory import PLATFORMS, read_features


def test_offline_explorer_keeps_all_examples_and_evidence_separate():
    data = payload()
    keys = {(r["p"], r["feature"]) for r in data["rows"]}
    assert len(keys) == len(data["rows"]) == len(PLATFORMS) * len(read_features())
    for r in data["rows"]:
        assert r["primary_case"] in {"missing", "native example", "typed fragment"}
        assert r["lab_objective"]
        assert isinstance(r["open_checks"], list)
        assert all(
            isinstance(r[key], list)
            for key in (
                "operations",
                "host_files",
                "setup_cli",
                "manager_files",
                "controller_files",
                "distribution_cases",
                "frr_files",
            )
        )
        for i in r["refs"]:
            ref = data["sources"][i]
            assert ref["platform"] == r["p"] and r["feature"] in ref["feature"].split(",")
        for ex in r["examples"]:
            assert ex["native"]
            if ex["status"] == "Typed vector":
                assert ex["expected"]
            else:
                assert ex["source"] and ex["assumption"]
    html = render(data)
    encoded = html.partition('type="application/json">')[2].partition("</script>")[0]
    assert json.loads(encoded)["rows"] == data["rows"]


def test_planned_example_grades_exclude_platform_limits_and_out_of_scope_rows():
    data = payload()
    root = Path(__file__).resolve().parents[2]
    with (root / "inventory/gaps.csv").open() as stream:
        expected = {(row["platform"], row["feature"]): row for row in csv.DictReader(stream)}
    for row in data["rows"]:
        source = expected[row["p"], row["feature"]]
        assert row["lab_objective"] == source["lab_objective"]
        if source["lab_plan"] in {"N", "-"}:
            assert not row["coverage"]
            continue
        assert (
            row["coverage"]
            == {"missing": "missing", "typed fragment": "typed", "native example": "native-only"}[
                source["primary_case"]
            ]
        )
        typed = any(
            case["status"].startswith("Typed") or case["id"] in row["typed_hardware"]
            for case in row["examples"]
        )
        assert typed == (row["coverage"] == "typed")
    for grade in ("typed", "missing", "native-only"):
        assert any(row["coverage"] == grade for row in data["rows"])
    html = render(data)
    assert 'value="native-only"' in html
    assert "function safeRelative(path)" in html
    assert "function references(parent,title,items)" in html


def test_offline_explorer_treats_native_data_as_inert_text():
    test = {"label": "</script><script>bad()</script>"}
    html = render(test)
    assert test["label"] not in html
    assert "innerHTML" not in html


def test_example_reviews_do_not_promote_siblings():
    data = payload()
    mixed = []
    for row in data["rows"]:
        examples = row["examples"]
        if len({case["round_trip"] for case in examples}) == 2:
            mixed.append((row["p"], row["feature"]))
        for case in examples:
            assert case["offline_pass"] is (
                case["round_trip"] and not case["issues"] and not case["missing"]
            )
            assert case["round_trip"] == (
                case["status"].startswith("Typed") or case["id"] in row["typed_hardware"]
            )
            if case["handling"]:
                assert not case["round_trip"]
    assert ("nxos", "MACsec policy") in mixed
    html = render(data)
    for choice in ("mixed", "special", "references", "review", "all-pass", "no-readback"):
        assert f'value="{choice}"' in html


def test_distribution_cli_pane_keeps_vendor_examples_out_of_primary_evidence():
    data = payload()
    source = Path(__file__).resolve().parents[2] / "fixtures/distribution"
    fixtures = {
        case["id"]: (case["id"].split("-")[1], {"fixture": path.name, **case})
        for path in sorted(source.glob("sonic-*.json"))
        for case in json.loads(path.read_text(encoding="utf-8"))
    }
    assert {vendor for vendor, _ in fixtures.values()} >= {
        "asternos",
        "dell",
        "micas",
        "supermicro",
    }
    rip = [
        row
        for vendor, row in fixtures.values()
        if vendor == "asternos" and row["feature"] == "RIP and RIPng"
    ]
    assert rip and all(r["profile"] == "asternos-routing-gateway" for r in rip)
    seen = set()
    for row in data["rows"]:
        if row["p"] != "sonic":
            assert not row["distribution_examples"]
            continue
        examples = row["distribution_examples"]
        assert {case["id"] for case in examples} == set(row["distribution_cases"])
        assert all(case["id"] in fixtures for case in examples)
        for case in examples:
            assert case["id"] not in seen
            seen.add(case["id"])
            vendor, original = fixtures[case["id"]]
            assert case == {"vendor": vendor, **original}
            assert case["id"] not in {primary["id"] for primary in row["examples"]}
    assert seen == set(fixtures)

    html = render(data)
    encoded = html.partition('type="application/json">')[2].partition("</script>")[0]
    assert json.loads(encoded)["rows"] == data["rows"]
    assert "Vendor-specific CLI supplements" in html
    assert 'value="distribution"' in html and 'value="distribution-model"' in html
    dhcp = next(
        row for row in data["rows"] if row["p"] == "sonic" and row["feature"] == "DHCP snooping"
    )
    assert dhcp["coverage"] == "missing"
    assert {c["profile"] for c in dhcp["distribution_examples"] if c.get("expected")} == {
        "micas-4.4.0",
        "dell-enterprise",
    }
    assert (
        "do not count as upstream SONiC CONFIG_DB cases, device readbacks, or support qualification"
        in html
    )


def test_distribution_vendor_native_text_is_inert_and_script_safe():
    hostile = {
        "rows": [
            {
                "distribution_examples": [
                    {
                        "vendor": "<script>bad()</script>",
                        "id": "x",
                        "source": "https://example.invalid/",
                        "scope": "</script><script>bad()</script>",
                        "verification": "verify",
                        "assumption": "assume",
                        "native": "native",
                    }
                ]
            }
        ]
    }
    html = render(hostile)
    assert "<script>bad()</script>" not in html
    assert "innerHTML" not in html


def test_proposals_and_procedures_remain_discoverable_without_primary_or_live_credit():
    from tools.lab_plan import build
    from tools.qualification import SUPPLEMENT_FILES

    checkout = Path(__file__).resolve().parents[2]
    data = payload()
    linked = {(row["p"], row["feature"]): row for row in data["rows"] if row["supplements"]}
    assert set(linked) == set(SUPPLEMENT_FILES)
    plan = build({f for _, f in linked})
    plans = {(row["platform"], row["feature"]): row for row in plan["rows"]}
    for key, row in linked.items():
        files = plans[key]["supplemental"]["supplemental_files"]
        assert tuple(files) == SUPPLEMENT_FILES[key]
        assert row["supplements"] == [
            {"path": path, "text": (checkout / path).read_text(encoding="utf-8")} for path in files
        ]
        for path in files:
            assert (checkout / path).resolve().is_relative_to(checkout / "fixtures")
    upgrade = linked[("iosxe_sdwan", "Boot and upgrade")]
    assert upgrade["primary_case"] == "typed fragment"
    assert upgrade["examples"] and "no upgrade-confirm" in json.dumps(upgrade["examples"])
    for key in [
        ("iosxe_sdwan", "Storm control"),
        ("sonic", "QinQ and EVC"),
        ("vyos", "DHCP snooping"),
        ("vyos", "Port security"),
    ]:
        assert linked[key]["primary_case"] == "missing"
        assert not linked[key]["examples"]
    assert all(
        "status" in c and c["status"] == "proposed-only"
        for c in json.loads(linked[("sonic", "QinQ and EVC")]["supplements"][0]["text"])
    )
    html = render(data)
    assert "Supplementary offline examples" in html
    assert "r.supplements.flatMap(c=>[c.path,c.text])" in html
    assert (
        "iosxe-smx-interface-rx-replicate"
        in linked[("iosxe", "SPAN and ERSPAN")]["supplements"][0]["text"]
    )
