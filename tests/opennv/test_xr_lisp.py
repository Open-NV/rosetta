import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

NATIVE = """\
router lisp
 address-family ipv6 unicast
  proxy-itr 192.0.2.1
  itr map-resolver 2001:db8::1
  proxy-etr
 locator-set SITE
  192.0.2.2
 map-server rloc members distribute
 eid-table vrf BLUE instance-id 7
  address-family ipv4 unicast
   etr
   itr map-resolver 192.0.2.1
   itr
   map-cache 198.51.100.0/24 map-request
   database-mapping 203.0.113.0/24 192.0.2.1 priority 1 weight 100
  decapsulation filter rloc source member locator-set SITE
"""

EXPECTED = {
    "profile": "iosxr",
    "lisp-address-family": [
        {
            "afi": "ipv6",
            "proxy-itr": "192.0.2.1",
            "map-resolver": ["2001:db8::1"],
            "proxy-etr": True,
        }
    ],
    "lisp-locator-set": [{"name": "SITE", "locator": ["192.0.2.2"]}],
    "lisp-eid-table": [
        {
            "table": "BLUE",
            "instance-id": 7,
            "lisp-address-family": [
                {
                    "afi": "ipv4",
                    "itr": True,
                    "etr": True,
                    "map-resolver": ["192.0.2.1"],
                    "map-request-prefix": ["198.51.100.0/24"],
                    "lisp-database-mapping": [
                        {
                            "prefix": "203.0.113.0/24",
                            "locator": "192.0.2.1",
                            "priority": 1,
                            "weight": 100,
                        }
                    ],
                }
            ],
            "source-locator-set": "SITE",
        }
    ],
    "distribute": True,
}


def data(model):
    return model[ROOT]["xr-lisp"]


def test_iosxr_lisp_public_api_round_trips_full_asr9000_configuration():
    model = parse("iosxr", NATIVE)
    assert data(model) == EXPECTED
    rendered = translate("iosxr", model)
    assert parse("iosxr", rendered) == model
    assert check_device("iosxr", NATIVE, readback=rendered).comparison == "equivalent-model"


def test_lisp_merge_requires_review_of_changed_tables_and_locator_sets():
    first = parse("iosxr", NATIVE)
    second_native = (
        NATIVE.replace("BLUE instance-id 7", "GREEN instance-id 8")
        .replace("locator-set SITE", "locator-set EDGE")
        .replace("192.0.2.2", "192.0.2.3")
    )
    second = parse("iosxr", second_native)
    with pytest.raises(ConfigError, match="Review changes to xr-lisp as a unit"):
        merge(first, second)
    assert first == parse("iosxr", NATIVE)
    assert second == parse("iosxr", second_native)
    assert merge(first, first) == first


@pytest.mark.parametrize(
    ("native", "code"),
    [
        (
            NATIVE.replace("member locator-set SITE", "member locator-set MISSING"),
            "xr-lisp-locator-set",
        ),
        (NATIVE.replace("eid-table vrf BLUE", "eid-table vrf MISSING"), "xr-lisp-vrf"),
    ],
)
def test_lisp_reference_checks_report_unresolved_vrf_and_locator_set(native, code):
    report = check_device("iosxr", native).candidate
    assert code in {item.code for item in report.unresolved}


@pytest.mark.parametrize(
    "native",
    [
        NATIVE + "router lisp\n",
        NATIVE.replace("instance-id 7", "instance-id 16777216"),
        NATIVE.replace("priority 1 weight 100", "priority 256 weight 100"),
        NATIVE.replace("203.0.113.0/24", "2001:db8::/64"),
        NATIVE.replace("192.0.2.1", "999.0.0.1"),
        NATIVE.replace("member locator-set SITE", "member locator-set SITE secret-value"),
        NATIVE.replace("proxy-itr 192.0.2.1", "proxy-itr 2001:db8::1"),
    ],
)
def test_duplicate_invalid_scoped_and_unmodeled_lisp_input_fails_closed(native):
    with pytest.raises(ConfigError) as error:
        parse("iosxr", native)
    assert "secret-value" not in str(error.value)
    assert "999.0.0.1" not in str(error.value)


def test_typed_lisp_data_and_platform_rebinding_fail_closed():
    model = parse("iosxr", NATIVE)
    model[ROOT]["xr-lisp"]["lisp-eid-table"][0]["instance-id"] = True
    with pytest.raises(ConfigError):
        translate("iosxr", model)
    with pytest.raises(ConfigError):
        translate("iosxe", parse("iosxr", NATIVE))


def test_membership_replacement_is_detected_and_still_needs_device_review():
    prefix = (
        "router lisp\n locator-set EDGE\n  2001:db8:1::9\n !\n"
        " eid-table vrf RED instance-id 202\n"
        "  map-server rloc members modify-discovered "
    )
    suffix = " locator-set EDGE\n !\n map-server rloc members distribute\n!\n"
    add = prefix + "add" + suffix
    replace = prefix + "override" + suffix
    for actual, result in [(replace, "different"), (add, "identical")]:
        report = check_device("iosxr", add, readback=actual, implicit_vrfs=("RED",))
        assert report.comparison == result
        assert not report.candidate.unresolved
        assert (
            "xr-lisp-release-line-card-and-mapping-service-review-required"
            in report.candidate.issues
        )
        assert not report.passed_offline_checks
    missing = check_device(
        "iosxr",
        add.replace("add locator-set EDGE", "add locator-set OTHER"),
        implicit_vrfs=("RED",),
    )
    assert [item.code for item in missing.candidate.unresolved] == ["xr-lisp-locator-set"]


def test_a_resolver_in_another_address_family_cannot_hide_a_missing_resolver():
    native = (
        "router lisp\n address-family ipv4 unicast\n  itr map-resolver 2001:DB8::53\n !\n"
        " address-family ipv6 unicast\n  proxy-itr 192.0.2.8\n !\n!\n"
    )
    row, proxy = data(parse("iosxr", native))["lisp-address-family"]
    assert row == {"afi": "ipv4", "map-resolver": ["2001:db8::53"]}
    assert "map-resolver" not in proxy
    assert (
        "xr-lisp-map-resolver-missing-in-family" in check_device("iosxr", native).candidate.issues
    )


@pytest.mark.parametrize("iid", [0, 1, 16777215])
def test_eid_table_boundary_and_commit_are_preserved_separately(iid):
    from opennv_rosetta import parse_xr_session

    text = f"router lisp\n eid-table default instance-id {iid}\n !\n!\n"
    session = parse_xr_session(text + "commit\n")
    assert data(session.candidate)["lisp-eid-table"] == [{"table": "default", "instance-id": iid}]
    assert translate("iosxr", session.candidate) == text
    assert not check_device("iosxr", text).candidate.unresolved
    with pytest.raises(ConfigError):
        parse("iosxr", text + "commit\n")


@pytest.mark.parametrize(
    "fragment",
    [
        "",
        " ipv4 itr map-resolver 192.0.2.53",
        " proxy-etr",
        " address-family ipv4 unicast\n  itr",
        " address-family ipv4 unicast\n  etr map-server 192.0.2.3 key clear confidential",
        " address-family ipv4 unicast\n  proxy-etr\n  proxy-etr",
        " address-family ipv6 unicast\n  itr map-resolver fe80::1%test",
        " address-family ipv6 unicast\n  itr map-resolver ff02::1",
        " address-family ipv6 unicast\n  itr map-resolver 0.0.0.0",
        " address-family ipv6 unicast\n  itr map-resolver 2001:DB8::1\n  itr map-resolver 2001:db8::1",
        " address-family ipv6 unicast\n  proxy-etr\n address-family ipv6 unicast\n  etr",
        " eid-table vrf default instance-id 0",
        " eid-table default instance-id 0\n eid-table vrf RED instance-id 0",
        " eid-table vrf BLUE instance-id 2\n eid-table vrf BLUE instance-id 3",
        " eid-table vrf RED instance-id 2\n  address-family ipv4 unicast\n   proxy-etr",
        " eid-table default instance-id 0\n  address-family ipv4 unicast\n   map-cache 192.0.2.1/24 map-request",
        " eid-table default instance-id 0\n  map-server rloc members distribute",
        " map-server rloc members modify-discovered add locator-set TRUSTED",
        " locator-set SITE",
        " locator-set SITE\n  192.0.2.5\n  192.0.2.5",
        " locator-set SITE\n  192.0.2.5\n   proxy-etr",
        " map-server rloc members distribute\n  address-family ipv4 unicast",
        " clear lisp vrf RED session *",
        " show lisp session",
    ],
)
def test_reject_ambiguous_unmodeled_or_operational_input(fragment):
    with pytest.raises(ConfigError) as error:
        parse("iosxr", "router lisp\n" + fragment + "\n")
    assert "confidential" not in str(error.value)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("weight", 101),
        ("weight", True),
        ("weight", -1),
        ("priority", 256),
        ("prefix", "198.51.100.1/24"),
        ("locator", "192.0.2.1\n!"),
        ("unrecognized", True),
    ],
)
def test_database_mapping_needs_valid_fields_and_ranges(key, value):
    model = parse("iosxr", NATIVE)
    mapping = data(model)["lisp-eid-table"][0]["lisp-address-family"][0]["lisp-database-mapping"][0]
    mapping[key] = value
    with pytest.raises(ConfigError):
        translate("iosxr", model)


def test_documented_customers_keep_distinct_locators_for_the_same_prefix():
    import json
    from pathlib import Path

    from opennv_rosetta.openconfig import to_openconfig

    root = Path(__file__).parents[2]
    cfg = (root / "docs/xr-lisp.md").read_text().split("```text\n")[1].split("```")[0]
    cases = json.loads((root / "fixtures/research/iosxr.json").read_text())
    assert cfg == next(c["native"] for c in cases if c["id"] == "iosxr-lisp-overlapping-tenants")
    model = parse("iosxr", cfg)
    assert translate("iosxr", model) == cfg
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxr")
    for table, expected in zip(
        data(model)["lisp-eid-table"],
        [("BLUE", 201, "192.0.2.53", "192.0.2.8"), ("RED", 202, "192.0.2.54", "192.0.2.9")],
        strict=True,
    ):
        (family,) = table["lisp-address-family"]
        (entry,) = family["lisp-database-mapping"]
        assert entry["prefix"] == "203.0.113.0/24"
        assert (
            table["table"],
            table["instance-id"],
            family["map-resolver"][0],
            entry["locator"],
        ) == expected
    changed = cfg.replace("192.0.2.9 priority", "192.0.2.8 priority")
    report = check_device("iosxr", cfg, readback=changed, implicit_vrfs=("BLUE", "RED"))
    assert report.comparison == "different"
    assert not report.candidate.unresolved
    assert not report.passed_offline_checks
