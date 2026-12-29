"""Fresh reference-backed multi-sequence Controller policy variations."""

from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, controller

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "fixtures/controller/scenarios"
AAR = (FOLDER / "aar-voice-data.cfg").read_text()
DATA = (FOLDER / "central-data-voice-sig.cfg").read_text()


@pytest.mark.parametrize("native", [AAR, DATA])
def test_reference_backed_variants_parse_render_and_audit(native):
    parsed = controller.parse(native)
    assert controller.parse(controller.render(parsed)) == parsed
    report = controller.audit(native)
    assert report["round_trip"] is True
    assert report["sequences"] == (2 if native == AAR else 3)
    assert report["attachments"] == 1
    assert report["unresolved"] == []


def test_voice_sla_policy_keeps_ordered_rules_and_site_scope():
    model = controller.parse(AAR)[controller.ROOT]
    assert model["apply-policy"] == [
        {
            "site-list": "BRANCH-SITES",
            "kind": "app-route-policy",
            "name": "BUSINESS-AAR",
            "direction": "implicit",
        }
    ]
    policy = model["policy"][0]
    assert policy["sequence"][0]["id"] == 10
    assert policy["sequence"][0]["action"] == {
        "count": "VOICE-FLOWS",
        "log": True,
        "sla-class": "VOICE",
        "strict": True,
    }
    assert policy["sequence"][1]["id"] == 30
    assert policy["default-sla-class"] == "STANDARD"


def test_central_data_actions_and_all_direction_attachment():
    model = controller.parse(DATA)[controller.ROOT]
    policy = model["policy"][0]
    assert [seq["id"] for seq in policy["sequence"]] == [10, 20, 40]
    assert policy["sequence"][1]["action"] == {
        "disposition": "accept",
        "count": "DNS-FLOWS",
        "sig": True,
    }
    assert policy["sequence"][2]["action"] == {"disposition": "drop"}
    assert policy["default-action"] == "accept"
    assert model["apply-policy"][0]["direction"] == "all"


@pytest.mark.parametrize(
    "start,old,new",
    [
        (AAR, "source-data-prefix-list VOICE-SOURCES", "application-group voice"),
        (AAR, "destination-port 16384-32767", "color-list GOLD"),
        (
            AAR,
            "action\n     count VOICE-FLOWS\n     log\n     sla-class VOICE strict",
            "action accept\n     sig",
        ),
        (
            AAR,
            "app-route-policy BUSINESS-AAR\n !",
            "app-route-policy BUSINESS-AAR from-service\n !",
        ),
        (DATA, "packet-length 40-1500", "application-group collaboration"),
        (DATA, "action accept\n     count DNS-FLOWS\n     sig", "action sla-class VOICE strict"),
        (DATA, "data-policy BUSINESS-TRAFFIC all", "data-policy BUSINESS-TRAFFIC out"),
        (DATA, "sequence 10", "sequence 40"),
    ],
)
def test_unsupported_selectors_and_cross_kind_actions_or_directions_fail(start, old, new):
    assert old in start
    with pytest.raises(ConfigError):
        controller.parse(start.replace(old, new, 1))


def test_invalid_data_default_cannot_use_voice_sla_action():
    invalid = DATA.replace("default-action accept", "default-action sla-class VOICE")
    with pytest.raises(ConfigError):
        controller.parse(invalid)


PATHS = (FOLDER / "aar-path-preference.cfg").read_text()
SIG = (FOLDER / "central-sig-fallback.cfg").read_text()
NAT = (FOLDER / "central-nat-transport.cfg").read_text()
DNS = (FOLDER / "aar-dns-direction.cfg").read_text()


@pytest.mark.parametrize("file", sorted(FOLDER.glob("*.cfg")), ids=lambda p: p.stem)
def test_all_managed_variants_have_valid_references_and_never_enter_the_edge_parser(
    file, monkeypatch, capsys
):
    import json
    import sys

    from opennv_rosetta import parse
    from opennv_rosetta.cli import main

    original = file.read_text()
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", original)
    for text in (original, original.replace("\n", "\r\n"), original.replace("  ", "    ")):
        result = controller.audit(text)
        assert result["attachments"] == result["policies"] == 1
        assert result["round_trip"] and not result["unresolved"]
        assert "controller-release-site-scope-and-activation" in result["reviews"]
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-controller", str(file)])
    main()
    out, err = capsys.readouterr()
    assert not err and json.loads(out) == controller.audit(original)
    for private in (
        "EAST-BRANCHES",
        "OFFICE",
        "ms-office",
        "203.0.113.",
        "VOICE-SOURCES",
        "192.0.2.",
    ):
        assert private not in out


def test_sla_tunnel_actions_and_application_list_kinds_remain_distinct():
    data = controller.parse(PATHS)[controller.ROOT]
    assert data["app-list"] == [
        {"name": "MEETINGS", "kind": "app-family", "member": "audio-video"},
        {"name": "COLLAB", "kind": "app", "member": "ms-office-web-apps"},
        {"name": "COLLAB", "kind": "app", "member": "ms-office-365"},
    ]
    a, b = data["policy"][0]["sequence"]
    assert a["match"]["app-list"] == "MEETINGS"
    assert a["action"] == {
        "count": "MEDIA",
        "sla-class": "REALTIME",
        "strict": True,
        "preferred-color": ["mpls", "metro-ethernet"],
    }
    assert b["action"] == {
        "log": True,
        "sla-class": "OFFICE",
        "preferred-color": ["biz-internet", "public-internet"],
        "backup-sla-preferred-color": ["lte"],
    }
    assert "tunnel-color-availability-and-sla-failover" in controller.audit(PATHS)["reviews"]
    for name in ("app-list COLLAB", "app-list MEETINGS"):
        assert controller.audit(PATHS.replace(name, name + "-MISSING", 1))["unresolved"] == [
            "app-list"
        ]


def test_dns_and_central_data_policy_dependencies_and_audit():
    dns = controller.parse(DNS)[controller.ROOT]["policy"][0]["sequence"]
    assert [seq["match"] for seq in dns] == [
        {"dns": label, "dns-app-list": "WEB"} for label in ("request", "response")
    ]
    assert "dns-path-and-split-dns-resolution" in controller.audit(DNS)["reviews"]
    assert controller.audit(DNS.replace("app-list WEB app ", "app-list OTHER app "))[
        "unresolved"
    ] == ["app-list"]
    sig = controller.parse(SIG)[controller.ROOT]["policy"][0]["sequence"]
    assert sig[0]["action"] == {
        "disposition": "accept",
        "sig": True,
        "sig-fallback-to-routing": True,
    }
    assert sig[1]["action"]["set-dscp"] == 26
    assert sig[2]["action"] == {"disposition": "drop", "count": "BLOCKED", "log": True}
    assert {"sig-fallback-may-bypass-inspection", "dscp-remarking-and-queue-treatment"} <= set(
        controller.audit(SIG)["reviews"]
    )
    without = SIG.replace("     sig-action fallback-to-routing\n", "")
    assert "sig-fallback-may-bypass-inspection" not in controller.audit(without)["reviews"]
    assert (
        controller.parse(NAT)[controller.ROOT]["policy"][0]["sequence"][0]["action"]["nat-use-vpn"]
        == 0
    )
    assert "transport-vpn-nat-and-return-path" in controller.audit(NAT)["reviews"]


@pytest.mark.parametrize(
    "start,old,new",
    [
        (PATHS, "app ms-office-365", "app-family audio-video"),
        (PATHS, "app ms-office-365", "app ms-office-web-apps"),
        (PATHS, "app ms-office-365", "app not allowed"),
        (PATHS, "app-list COLLAB", "app-list " + "a" * 33),
        (
            PATHS,
            "app-list MEETINGS\n     dscp",
            "app-list MEETINGS\n     dns-app-list COLLAB\n     dscp",
        ),
        (PATHS, "mpls metro-ethernet", "mpls mpls"),
        (PATHS, "mpls metro-ethernet", "blue moon"),
        (PATHS, "preferred-color mpls metro-ethernet", "preferred-color"),
        (PATHS, "strict preferred-color mpls metro-ethernet", "preferred-color mpls strict"),
        (PATHS, "sla-class OFFICE preferred-color", "sla-class OFFICE strict preferred-color"),
        (PATHS, "backup-sla-preferred-color lte", "backup-sla-preferred-color lte lte"),
        (
            PATHS,
            "backup-sla-preferred-color lte",
            "backup-sla-preferred-color lte\n     backup-sla-preferred-color red",
        ),
        (DNS, "dns response", "dns query"),
        (SIG, "sig\n     sig-action", "sig-action"),
        (SIG, "sig-action fallback-to-routing", "sig-action always"),
        (SIG, "set dscp 26", "set dscp 64"),
        (SIG, "set dscp 26", "set dscp -1"),
        (SIG, "set dscp 26", "set dscp 0\n     set dscp 5"),
        (SIG, "action drop\n     count", "action drop\n     set dscp 0\n     count"),
        (SIG, "sig-action fallback-to-routing", "nat use-vpn 0"),
        (NAT, "nat use-vpn 0", "nat use-vpn 10"),
        (NAT, "action accept", "action drop"),
    ],
)
def test_reject_unrepresentable_selector_and_action_combinations(start, old, new):
    assert old in start
    with pytest.raises(ConfigError):
        controller.parse(start.replace(old, new, 1))


@pytest.mark.parametrize("value", [0, 1, 46, 63])
def test_remarking_preserves_zero_and_does_not_change_selector(value):
    tree = controller.parse(SIG.replace("set dscp 26", f"set dscp {value}"))
    rule = tree[controller.ROOT]["policy"][0]["sequence"][1]
    assert rule["action"]["set-dscp"] == value
    assert "dscp" not in rule["match"]
    assert controller.parse(controller.render(tree)) == tree


@pytest.mark.parametrize(
    "native, section, overrides",
    [
        (PATHS, "action", {"backup-sla-preferred-color": ["lte"]}),
        (PATHS, "action", {"preferred-color": []}),
        (PATHS, "action", {"preferred-color": ["mpls", "mpls"]}),
        (PATHS, "action", {"preferred-color": ["unknown"]}),
        (PATHS, "action", {"strict": False}),
        (PATHS, "match", {"dns-app-list": "COLLAB"}),
        (SIG, "action", {"sig": False}),
        (SIG, "action", {"sig-fallback-to-routing": False}),
        (SIG, "action", {"nat-use-vpn": 0}),
        (SIG, "action", {"set-dscp": 64}),
        (NAT, "action", {"nat-use-vpn": 1}),
        (NAT, "action", {"sig-fallback-to-routing": True}),
        (NAT, "action", {"disposition": "drop"}),
    ],
)
def test_raw_policy_cannot_bypass_cli_constraints(native, section, overrides):
    document = controller.parse(native)
    document[controller.ROOT]["policy"][0]["sequence"][0][section].update(overrides)
    with pytest.raises(ConfigError):
        controller.render(document)


@pytest.mark.parametrize("mutation", ["empty", "mixed", "duplicate", "unkeyed", "split"])
def test_raw_list_members_are_keyed_homogeneous_and_grouped(mutation):
    document = controller.parse(PATHS)
    members = document[controller.ROOT]["app-list"]
    if mutation == "empty":
        members.clear()
    elif mutation == "mixed":
        members[1]["kind"] = "app-family"
    elif mutation == "duplicate":
        members.append(dict(members[-1]))
    elif mutation == "unkeyed":
        members[0].pop("member")
    else:
        members.append({**members[0], "member": "microsoft-office"})
    with pytest.raises(ConfigError):
        controller.render(document)
