"""Controller tag definitions, references and identity changes across two saved files."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, controller, parse
from opennv_rosetta.cli import main
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"
SCENARIOS = FIXTURES / "controller/scenarios"
CENTRAL = (SCENARIOS / "central-tags.cfg").read_text()
AAR = (SCENARIOS / "aar-tags.cfg").read_text()
BRANCH = (FIXTURES / "devices/managed/partner-tags.cfg").read_text()
BLOCK, POLICY = CENTRAL.split("\npolicy\n", 1)
BLOCK += "\n"
POLICY = "policy\n" + POLICY


@pytest.mark.parametrize(("source", "count"), [(CENTRAL, 3), (AAR, 2), (BLOCK, 3)])
def test_preserve_tag_identity_list_namespace_and_independent_controller_scope(source, count):
    parsed = controller.parse(source)
    tags = parsed[controller.ROOT]["tag-instances"]
    assert len(tags["tag-instance"]) == count
    assert tags["tag-instance"][0] == {
        "name": "PARTNERS",
        "id": 2101,
        "data-prefix-list": ["EAST", "WEST"],
        "data-ipv6-prefix-list": ["PARTNERS6"],
    }
    assert tags["lists"]["data-prefix-list"][0] == {"name": "EAST", "ip-prefix": "192.0.2.0/25"}
    assert tags["lists"]["data-ipv6-prefix-list"][1] == {
        "name": "PARTNERS6",
        "ipv6-prefix": "2001:db8:20::/48",
    }
    assert tags["lists"]["app-list"] == [{"name": "CATALOG", "kind": "app", "member": "amazon"}]
    assert controller.parse(controller.render(parsed)) == parsed
    assert controller.parse(source.replace("\n", "\r\n")) == parsed
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", source)
    report = controller.audit(source)
    assert report["tag_instances"] == count
    assert report["unresolved"] == []
    assert "controller-tag-id-ownership-and-edge-distribution" in report["reviews"]
    assert "application-signatures-and-list-membership" in report["reviews"]


def test_three_independent_matches_and_readback_against_branch():
    seq = controller.parse(CENTRAL)[controller.ROOT]["policy"][0]["sequence"]
    assert seq[0]["match"] == {
        "tag-instance": "SHOP",
        "source-tag-instance": "PARTNERS",
        "destination-tag-instance": "ORDERS",
    }
    assert seq[1]["action"] == {"disposition": "drop", "count": "OTHER-ORDERS"}
    assert len(check_references(parse("iosxe_sdwan", BRANCH))) == 4
    result = controller.audit(CENTRAL, data_edge=BRANCH)
    assert result["unresolved"] == []
    scope = result["edge_scope"]
    assert scope["site_attachments"] == scope["vpn_matched_attachments"] == 1
    assert scope["tagged_acl_sequences"] == 2
    assert controller.audit(BLOCK, data_edge=BRANCH)["unresolved"] == []
    assert controller.audit(BLOCK, data_edge="system\n site-id 140\n")["unresolved"] == [
        "edge-local-tag-reference"
    ]
    assert controller.audit(POLICY, data_edge=BRANCH)["unresolved"] == ["external-tag-instance"]


def test_local_and_tag_member_lists_with_identical_names_are_independent():
    same = CENTRAL.replace(
        "  vpn-list SALES\n   vpn 40",
        "  data-prefix-list EAST ip-prefix 203.0.113.0/24\n  vpn-list SALES\n   vpn 40",
    )
    assert controller.audit(same)["unresolved"] == []
    missing = same.replace("  data-prefix-list EAST\n", "  data-prefix-list NOT-EAST\n")
    assert controller.audit(missing)["unresolved"] == ["tag-data-prefix-list"]
    regular = POLICY.replace("     tag-instance SHOP", "     source-data-prefix-list EAST")
    assert controller.audit(BLOCK + regular)["unresolved"] == ["data-prefix-list"]


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("  id 2101\n", "", "tag-instance-id"),
        ("  app-list CATALOG\n   app", "  app-list OTHER\n   app", "tag-app-list"),
        (
            "  data-ipv6-prefix-list BACKEND6\n   ipv6-prefix",
            "  data-ipv6-prefix-list OTHER\n   ipv6-prefix",
            "tag-data-ipv6-prefix-list",
        ),
        ("source-tag-instance PARTNERS", "source-tag-instance UNKNOWN", "external-tag-instance"),
        ("source-tag-instance PARTNERS", "source-tag-instance SHOP", "tag-instance-member-kind"),
        ("tag-instance SHOP\n    !", "tag-instance ORDERS\n    !", "tag-instance-member-kind"),
    ],
)
def test_dangling_and_mistyped_policies(old, new, reason):
    assert CENTRAL.count(old) == 1
    assert controller.audit(CENTRAL.replace(old, new))["unresolved"] == [reason]


def test_address_family_on_both_sides_of_an_acl_and_unrelated_edge_errors():
    v4_only = CENTRAL.replace("  data-ipv6-prefix-list PARTNERS6\n !", " !")
    assert controller.audit(v4_only)["unresolved"] == []
    assert controller.audit(v4_only, data_edge=BRANCH)["unresolved"] == [
        "tag-instance-address-family"
    ]
    incompatible = v4_only.replace("  data-prefix-list BACKEND\n", "", 1)
    assert incompatible != v4_only
    # Both tag definitions exist, but a packet cannot be IPv4 and IPv6 at once.
    assert controller.audit(incompatible)["unresolved"] == ["tag-instance-address-family"]
    cases = [
        ("source-tag-instance PARTNERS", "source-tag-instance SHOP", "tag-instance-member-kind"),
        (
            "destination-tag-instance ORDERS",
            "destination-tag-instance UNKNOWN",
            "external-tag-instance",
        ),
        ("access-list PARTNER-IN in", "access-list UNKNOWN in", "edge-configuration-reference"),
        ("site-id 140", "site-id 150", "edge-data-policy-attachment"),
    ]
    for old, new, reason in cases:
        assert reason in controller.audit(CENTRAL, data_edge=BRANCH.replace(old, new))["unresolved"]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("id 2101", "id 0"),
        ("id 2101", "id 4294967296"),
        ("id 2101", "id -1"),
        ("id 2101", "id 2102"),
        ("id 2101", "id 2101\n  tag-id 2101"),
        ("tag-instance ORDERS\n  id", "tag-instance PARTNERS\n  id"),
        ("data-prefix-list EAST WEST", "data-prefix-list EAST EAST"),
        ("data-prefix-list EAST WEST", "data-prefix-list EAST\n  data-prefix-list WEST"),
        ("data-prefix-list EAST WEST", "data-prefix-list " + "a" * 33),
        ("data-prefix-list EAST WEST", "app-list CATALOG"),
        ("tag-instance SHOP\n  id 2103\n  app-list CATALOG", "tag-instance SHOP\n  id 2103"),
        ("2001:db8:10::/48", "192.0.2.0/24"),
        ("2001:db8:10::/48", "2001:db8:10::5/48"),
        ("192.0.2.0/25", "2001:db8::/64"),
        ("data-prefix-list EAST\n   ip-prefix", "vpn-list EAST\n   ip-prefix"),
        ("tag-instances\n", "tag-instances\n tag-instance X\n  id 23\ntag-instances\n"),
        ("  id 2101", "  password PRIVATE"),
        ("   app amazon", "   app amazon\n   app amazon"),
    ],
)
def test_invalid_or_ambiguous_configuration_fails_closed(old, new):
    assert old in CENTRAL
    with pytest.raises(ConfigError) as exc:
        controller.parse(CENTRAL.replace(old, new))
    assert "PRIVATE" not in str(exc.value)


@pytest.mark.parametrize("identifier", [1, 4294967295])
def test_id_and_tag_id_spelling_survive_round_trip(identifier):
    for key in ["id", "tag-id"]:
        text = BLOCK.replace("id 2101", f"{key} {identifier}")
        model = controller.parse(text)
        assert controller.render(model) == text
        assert ("verify-release-tag-id-keyword" in controller.audit(text)["reviews"]) == (
            key == "tag-id"
        )


def test_maximum_tags_and_total_members_across_address_families():
    def make_tags(count):
        return "tag-instances\n" + "".join(
            f" tag-instance T{i}\n  id {i}\n  data-prefix-list EAST\n" for i in range(1, count + 1)
        )

    assert (
        len(controller.parse(make_tags(255))[controller.ROOT]["tag-instances"]["tag-instance"])
        == 255
    )
    with pytest.raises(ConfigError):
        controller.parse(make_tags(256))
    prefix = "tag-instances\n tag-instance PARTNERS\n  id 1\n  data-prefix-list "
    members = prefix + " ".join(f"V{i}" for i in range(63)) + "\n  data-ipv6-prefix-list CLIENTS"
    controller.parse(members)
    with pytest.raises(ConfigError):
        controller.parse(members + " MORE")


def test_validate_structured_data_before_rendering():
    model = controller.parse(CENTRAL)
    for patch in [
        {"id": True},
        {"id": 2103},
        {"id": -1},
        {"app-list": ["CATALOG"]},
        {"data-prefix-list": []},
        {"data-prefix-list": ["X", "X"]},
        {"name": "PRIVATE\n!"},
    ]:
        changed = deepcopy(model)
        changed[controller.ROOT]["tag-instances"]["tag-instance"][0].update(patch)
        with pytest.raises(ConfigError):
            controller.render(changed)


def test_compare_effective_membership_and_stable_tag_ids():
    order = CENTRAL.replace("EAST WEST", "WEST EAST")
    assert controller.audit(order, previous_tags=BLOCK)["tag_changes"] == {
        "added": 0,
        "removed": 0,
        "membership_changed": 0,
    }
    changed = CENTRAL.replace("192.0.2.0/25", "192.0.2.0/26").replace("app amazon", "app facebook")
    report = controller.audit(changed, previous_tags=CENTRAL)
    assert report["tag_changes"]["membership_changed"] == 2
    assert "verify-affected-tagged-flows-and-counters" in report["reviews"]
    assert controller.audit(AAR, previous_tags=CENTRAL)["tag_changes"]["removed"] == 1
    assert controller.audit(CENTRAL, previous_tags=AAR)["tag_changes"]["added"] == 1
    assert controller.audit(CENTRAL.replace("SHOP", "SHOP2"), previous_tags=BLOCK)[
        "unresolved"
    ] == ["tag-id-reassigned-to-another-name"]
    assert controller.audit(CENTRAL, previous_tags=BLOCK.replace("  id 2101\n", ""))[
        "unresolved"
    ] == ["previous-tag-definitions-incomplete"]
    for current, old in [(POLICY, BLOCK), (BLOCK, POLICY)]:
        with pytest.raises(ConfigError):
            controller.audit(current, previous_tags=old)


def test_cli_fails_on_reassignment_and_reports_counts_only(monkeypatch, capsys, tmp_path):
    saved = tmp_path / "private-policy"
    saved.write_text(CENTRAL.replace("id 2101", "id 3000"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "audit-controller",
            str(SCENARIOS / "central-tags.cfg"),
            "--data-edge",
            str(FIXTURES / "devices/managed/partner-tags.cfg"),
            "--previous-tags",
            str(saved),
        ],
    )
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 1
    out, err = capsys.readouterr()
    assert not err
    assert json.loads(out)["unresolved"] == ["tag-id-changed-for-existing-name"]
    assert not any(
        token in out
        for token in (
            "PARTNERS",
            "private-policy",
            "2101",
            "192.0.",
            "2001:",
            "amazon",
            "GigabitEthernet",
        )
    )
