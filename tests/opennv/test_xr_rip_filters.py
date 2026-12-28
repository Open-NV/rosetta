"""IOS XR RIP policy attachments and exact route-policy export boundaries."""

from copy import deepcopy

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    parse_xr_session,
    render_xr_session,
    translate,
    validate,
)
from opennv_rosetta.references import check_references

PORT = "GigabitEthernet0/0/0/1"
INTERFACE = f"interface {PORT}\n ipv4 address 192.0.2.1 255.255.255.252\n no shutdown\n"
RIP_HEADER = f"router rip\n interface {PORT}\n  send version 2\n  receive version 2\n"
EXPORT_POLICY = """prefix-set LAB-RIP-V4-EXPORT
 198.51.100.0/24
end-set
route-policy LAB-RIP-V4-ONLY
 if destination in LAB-RIP-V4-EXPORT then
  pass
 else
  drop
 endif
end-policy
"""


def rip_process(data):
    return data[ROOT]["rip"]["rip-process"][0]


def test_exact_prefix_ripv2_egress_policy_round_trips_and_resolves():
    source = INTERFACE + EXPORT_POLICY + RIP_HEADER + "  route-policy LAB-RIP-V4-ONLY out\n"
    data = parse("iosxr", source)
    process = rip_process(data)
    assert process["rip-interface"] == [
        {
            "name": PORT,
            "enabled": True,
            "send-version": "2",
            "receive-version": "2",
            "route-policy-out": "LAB-RIP-V4-ONLY",
        }
    ]
    policy = data[ROOT]["routing-policy"]
    assert policy["prefix-set"][0]["prefix-entry"] == [{"position": 1, "prefix": "198.51.100.0/24"}]
    assert policy["route-policy"] == [
        {"name": "LAB-RIP-V4-ONLY", "prefix-set-ref": "LAB-RIP-V4-EXPORT"}
    ]
    assert check_references(data) == ()
    rendered = translate("iosxr", data)
    assert "  route-policy LAB-RIP-V4-ONLY out\n" in rendered
    assert " else\n  drop\n endif" in rendered
    assert parse("iosxr", rendered) == data


@pytest.mark.parametrize("scope", ["process", "interface"])
@pytest.mark.parametrize("direction", ["in", "out"])
def test_policy_binding_direction_and_scope_are_preserved(scope, direction):
    command = f"route-policy LAB-RIP-V4-ONLY {direction}"
    body = f" {command}\n" if scope == "process" else f"  {command}\n"
    source = (
        INTERFACE
        + EXPORT_POLICY
        + "router rip\n"
        + (f" interface {PORT}\n" if scope == "interface" else "")
        + body
    )
    data = parse("iosxr", source)
    process = rip_process(data)
    if scope == "process":
        assert process["route-policy-" + direction] == "LAB-RIP-V4-ONLY"
        assert "route-policy-" + direction not in process.get("rip-interface", [{}])[0]
    else:
        assert process["rip-interface"][0]["route-policy-" + direction] == "LAB-RIP-V4-ONLY"
        assert "route-policy-" + direction not in process
    assert parse("iosxr", translate("iosxr", data)) == data


def test_rip_policy_scope_survives_idempotent_merge_with_other_candidate():
    source = INTERFACE + EXPORT_POLICY + RIP_HEADER + "  route-policy LAB-RIP-V4-ONLY out\n"
    candidate = parse("iosxr", source)
    merged = merge(candidate, candidate)
    process = rip_process(merged)
    assert process["rip-interface"][0]["route-policy-out"] == "LAB-RIP-V4-ONLY"
    assert check_references(merged) == ()
    assert parse("iosxr", translate("iosxr", merged)) == merged
    combined = merge(candidate, parse("iosxr", "hostname LAB-XR\n"))
    assert combined[ROOT]["system"]["config"]["hostname"] == "LAB-XR"
    assert rip_process(combined)["rip-interface"][0]["route-policy-out"] == "LAB-RIP-V4-ONLY"


def test_unresolvable_rip_route_policy_reference_is_reported():
    data = parse(
        "iosxr",
        INTERFACE + f"router rip\n interface {PORT}\n  route-policy MISSING-EXPORT out\n",
    )
    assert [issue.code for issue in check_references(data)] == ["rip-route-policy-out"]
    assert (
        "xr-rip-import-and-export-policy-review-required"
        in check_device("iosxr", translate("iosxr", data)).candidate.issues
    )


def test_unresolvable_prefix_set_reference_is_reported_separately():
    source = f"""{INTERFACE}route-policy LAB-BROKEN
 if destination in MISSING-PREFIXES then
  pass
 else
  drop
 endif
end-policy
router rip
 interface {PORT}
  route-policy LAB-BROKEN out
"""
    data = parse("iosxr", source)
    assert [issue.code for issue in check_references(data)] == ["route-policy-prefix-set"]


def test_passive_interface_preserves_passive_receive_setting_and_review_flag():
    source = INTERFACE + f"router rip\n interface {PORT}\n  passive-interface\n"
    data = parse("iosxr", source)
    assert rip_process(data)["rip-interface"][0]["passive"] is True
    rendered = translate("iosxr", data)
    assert "  passive-interface\n" in rendered
    assert parse("iosxr", rendered) == data
    assert (
        "xr-rip-passive-receive-review-required" in check_device("iosxr", rendered).candidate.issues
    )


def test_xr_session_keeps_rip_filter_candidate_separate_from_commit():
    source = INTERFACE + EXPORT_POLICY + RIP_HEADER + "  route-policy LAB-RIP-V4-ONLY out\ncommit\n"
    session = parse_xr_session(source)
    assert session.boundary == "commit\n"
    assert session.candidate == parse("iosxr", source.removesuffix("commit\n"))
    rendered = render_xr_session(session)
    assert rendered.endswith("commit\n")
    assert parse_xr_session(rendered).candidate == session.candidate


@pytest.mark.parametrize(
    "source",
    [
        "router rip\n route-policy LAB bad\n",
        "router rip\n route-policy LAB out\n route-policy OTHER out\n",
        f"router rip\n interface {PORT}\n  route-policy LAB sideways\n",
        f"router rip\n interface {PORT}\n  route-policy LAB out\n  route-policy OTHER out\n",
    ],
)
def test_malformed_or_duplicate_xr_rip_policy_commands_reject(source):
    with pytest.raises(ConfigError):
        parse("iosxr", INTERFACE + source)


def test_rip_policy_bindings_reject_other_profiles_and_wrong_model_scope():
    with pytest.raises(ConfigError):
        parse("iosxe", "router rip\n route-policy LAB out\n")
    data = parse("iosxr", INTERFACE + "router rip\n route-policy LAB out\n")
    changed = deepcopy(data)
    changed[ROOT]["rip"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(changed)
