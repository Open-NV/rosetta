import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.managed_policy import validate as validate_local_policy
from opennv_rosetta.references import check_references

PROFILE = "iosxe_sdwan"


@pytest.mark.parametrize(
    ("family", "acl_header", "source_name", "destination_name"),
    [
        ("ipv4", "access-list", "SRC-TAG", "DST-TAG"),
        ("ipv6", "ipv6 access-list", "SRC6-TAG", "DST6-TAG"),
    ],
)
def test_local_acl_tag_matches_round_trip_for_ipv4_and_ipv6(
    family, acl_header, source_name, destination_name
):
    native = (
        f"policy\n {acl_header} LOCAL\n  sequence 10\n   match\n"
        f"    source-tag-instance {source_name}\n"
        f"    destination-tag-instance {destination_name}\n"
        "   action accept"
    )
    model = parse(PROFILE, native)
    key = "access-list" if family == "ipv4" else "ipv6-access-list"
    match = model[ROOT]["sd-wan"]["managed-policy"][key][0]["policy-sequence"][0]["match"]
    assert match == {
        "source-tag-instance": source_name,
        "destination-tag-instance": destination_name,
    }
    rendered = translate(PROFILE, model)
    assert parse(PROFILE, rendered) == model
    assert rendered.index("source-tag-instance") < rendered.index("destination-tag-instance")
    assert {
        "iosxe-sdwan-local-policy-attachment-and-implicit-drop-review-required",
        "sdwan-local-tag-instance-controller-definition-review-required",
    } <= set(check_device(PROFILE, native).candidate.issues)


@pytest.mark.parametrize(
    ("family", "header", "tag"),
    [
        ("ipv4", "access-list", "source-tag-instance LOCAL-NAME"),
        ("ipv4", "access-list", "destination-tag-instance LOCAL-NAME"),
        ("ipv6", "ipv6 access-list", "source-tag-instance LOCAL-NAME"),
        ("ipv6", "ipv6 access-list", "destination-tag-instance LOCAL-NAME"),
    ],
)
def test_tag_matches_are_external_references_even_with_same_named_local_prefix_list(
    family, header, tag
):
    local_kind = "data-prefix-list" if family == "ipv4" else "data-ipv6-prefix-list"
    prefix_line = "ip-prefix 192.0.2.0/24" if family == "ipv4" else "ipv6-prefix 2001:db8::/32"
    side = tag.split("-", 1)[0]
    source = (
        f"policy lists {local_kind} LOCAL-NAME\n {prefix_line}\n"
        f"policy\n {header} ACL\n  sequence 1\n   match\n    {tag}\n   action drop"
    )
    codes = {issue.code for issue in check_references(parse(PROFILE, source))}
    assert codes == {f"sdwan-local-{family}-{side}-tag-instance"}


@pytest.mark.parametrize(
    "field",
    ["source-tag-instance", "destination-tag-instance"],
)
def test_tag_names_use_managed_policy_name_validation(field):
    native = f"policy\n access-list ACL\n  sequence 1\n   match\n    {field} BAD!\n   action drop"
    with pytest.raises(ConfigError):
        parse(PROFILE, native)


@pytest.mark.parametrize(
    "native",
    [
        "policy\n access-list ACL\n  sequence 1\n   match\n    tag-instance CENTRAL\n   action drop",
        "policy\n access-list ACL\n  sequence 1\n   source-tag-instance OUTSIDE-MATCH\n   action drop",
        "policy\n ipv6 access-list ACL\n  sequence 1\n   match\n    source-tag-instance invalid!\n   action drop",
    ],
)
def test_local_acl_rejects_controller_only_generic_tag_and_wrong_scope(native):
    with pytest.raises(ConfigError):
        parse(PROFILE, native)


def test_typed_local_acl_tag_values_are_names_and_fail_closed():
    native = (
        "policy\n access-list ACL\n  sequence 1\n   match\n"
        "    source-tag-instance SOURCE\n   action drop"
    )
    model = parse(PROFILE, native)[ROOT]["sd-wan"]["managed-policy"]
    model["access-list"][0]["policy-sequence"][0]["match"]["source-tag-instance"] = True
    with pytest.raises(ConfigError):
        validate_local_policy(model)
