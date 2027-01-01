"""Cross-system named ACL and physical interface attachment matrix."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
CLI = ("ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos")
PLATFORMS = (*CLI, "sonic")
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet1",
    "iosxr": "GigabitEthernet0/0/0/1",
    "nxos": "Ethernet1/1",
    "eos": "Ethernet1",
    "sonic": "Ethernet0",
}
ACL = "openconfig-acl:acl"


def native(platform):
    ext = "json" if platform == "sonic" else "cfg"
    return (BASE / f"fixtures/devices/acl/{platform}.{ext}").read_text(encoding="utf-8")


def remap(value, mapping):
    if isinstance(value, dict):
        return {key: remap(item, mapping) for key, item in value.items()}
    if isinstance(value, list):
        return [remap(item, mapping) for item in value]
    return mapping.get(value, value) if isinstance(value, str) else value


def acl_sets(data):
    return data[ACL]["acl-sets"]["acl-set"]


def entries_for(data, name):
    (acl_set,) = (row for row in acl_sets(data) if row["name"] == name)
    return acl_set["acl-entries"]["acl-entry"]


def interface_row(data, port):
    (row,) = (row for row in data[ACL]["interfaces"]["interface"] if row["id"] == port)
    return row


def action_names(rows):
    return [row["actions"]["config"]["forwarding-action"].rsplit(":", 1)[-1] for row in rows]


def protocol_numbers(row):
    return {
        int(value["config"]["protocol"])
        for family in ("ipv4", "ipv6")
        if (value := row.get(family)) and "protocol" in value.get("config", {})
    }


def test_acl_source_profile_has_required_examples_and_bindings():
    for platform in PLATFORMS:
        data = to_openconfig(parse(platform, native(platform)), platform=platform)
        assert {row["name"] for row in acl_sets(data)} == {"WEB4", "WEB6"}
        for name in ("WEB4", "WEB6"):
            rows = entries_for(data, name)
            assert [row["sequence-id"] for row in rows] == [10, 20, 90]
            assert {6, 17} <= set.union(*(protocol_numbers(row) for row in rows))
            assert "DROP" in action_names(rows), (platform, name)
            transport_ports = {
                row["transport"]["config"]["destination-port"] for row in rows if "transport" in row
            }
            assert transport_ports == {443, "5300..5310"}, (platform, name)
        port = interface_row(data, PORTS[platform])
        assert {
            row["config"]["set-name"] for row in port["ingress-acl-sets"]["ingress-acl-set"]
        } == {"WEB4"}
        assert {row["config"]["set-name"] for row in port["egress-acl-sets"]["egress-acl-set"]} == {
            "WEB6"
        }


@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_named_acl_openconfig_cross_system_matrix(source, target):
    source_native = native(source)
    source_model = parse(source, source_native)
    source_oc = to_openconfig(source_model, platform=source)
    mapping = {} if source == target else {PORTS[source]: PORTS[target]}

    target_model = from_openconfig(source_oc, platform=target, interface_map=mapping)
    target_cli = translate(target, target_model)
    target_reparsed = parse(target, target_cli)
    assert target_reparsed == parse(target, native(target)), (source, target)
    target_oc = to_openconfig(target_reparsed, platform=target)

    assert {row["name"] for row in acl_sets(target_oc)} == {"WEB4", "WEB6"}
    for name in ("WEB4", "WEB6"):
        expected = entries_for(source_oc, name)
        actual = entries_for(target_oc, name)
        assert actual == expected, (source, target, name)
        assert action_names(actual).count("DROP") == 1, (source, target, name)
        assert {6, 17} <= set.union(*(protocol_numbers(row) for row in actual))
    expected_oc = remap(source_oc, {PORTS[source]: PORTS[target]})
    assert target_oc == expected_oc, (source, target)
    assert from_openconfig(target_oc, platform=target) == target_reparsed


@pytest.mark.parametrize("platform", CLI)
@pytest.mark.parametrize("tamper", ("unknown-acl", "wrong-direction"))
def test_acl_openconfig_rejects_tampered_bindings_and_directions(platform, tamper):
    data = to_openconfig(parse(platform, native(platform)), platform=platform)
    changed = deepcopy(data)
    port = interface_row(changed, PORTS[platform])
    if tamper == "unknown-acl":
        port["ingress-acl-sets"]["ingress-acl-set"][0]["config"]["set-name"] = "MISSING"
        with pytest.raises(ConfigError):
            from_openconfig(changed, platform=platform)
        return

    ingress = port["ingress-acl-sets"]["ingress-acl-set"].pop()
    del port["ingress-acl-sets"]
    port["egress-acl-sets"]["egress-acl-set"].append(ingress)
    original_model = parse(platform, native(platform))
    changed_model = from_openconfig(changed, platform=platform)
    assert changed_model != original_model


@pytest.mark.parametrize("source", (*CLI, "vyos"))
@pytest.mark.parametrize("target", (*CLI, "vyos"))
def test_unattached_rulesets_remain_unattached(source, target):
    def definitions(profile):
        return parse(profile, native(profile).partition("interface ")[0])

    original = definitions(source)
    data = to_openconfig(original, platform=source)
    assert set(data) == {ACL} and set(data[ACL]) == {"acl-sets"}
    translated = from_openconfig(data, platform=target)
    reparsed = parse(target, translate(target, translated))
    assert reparsed == definitions(target)
    assert to_openconfig(reparsed, platform=target) == data


@pytest.mark.parametrize("platform", PLATFORMS)
def test_never_invent_or_drop_port_bindings(platform):
    data = to_openconfig(parse(platform, native(platform)), platform=platform)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="vyos", interface_map={PORTS[platform]: "eth0"})
    with pytest.raises(ConfigError):
        from_openconfig({ACL: {"acl-sets": data[ACL]["acl-sets"]}}, platform="sonic")


def test_requires_a_specific_platform_and_matching_source():
    value = parse("ios", native("ios"))
    for profile in (None, "nxos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            to_openconfig(value, platform=profile)
    with pytest.raises(ConfigError):
        from_openconfig(to_openconfig(value, platform="ios"))


@pytest.mark.parametrize(
    "replacement",
    [
        "10 permit tcp 192.0.2.0 0.0.1.254 any eq 443",
        "10 permit tcp 192.0.2.55 0.0.0.255 any eq 443",
        "10 permit tcp any any eq 443 established",
        "10 permit tcp any any eq 443 log",
        "10 permit tcp any any gt 22",
        "10 permit tcp any any neq 22",
        "10 permit tcp any any lt 22",
        "10 remark preserve-me",
        "10 permit ip any any",
        "10 permit icmp any any",
        "10 deny ip any any",
    ],
)
def test_no_broader_acl_when_an_entry_is_unrepresentable(replacement):
    text = native("ios").replace(
        "10 permit tcp 192.0.2.0 0.0.0.255 host 198.51.100.10 eq 443", replacement
    )
    with pytest.raises(ConfigError):
        to_openconfig(parse("ios", text), platform="ios")


@pytest.mark.parametrize(
    "problem",
    [
        "order",
        "terminal",
        "wrong-family",
        "wrong-port",
        "REJECT",
        "log",
        "range",
        "description",
        "missing-refs",
        "spare-ref",
        "duplicate",
        "protocol",
        "missing-sequence",
    ],
)
def test_inconsistent_or_unrepresentable_openconfig_is_refused(problem):
    data = to_openconfig(parse("ios", native("ios")), platform="ios")
    original = deepcopy(data)
    rows = entries_for(data, "WEB4")
    interface = interface_row(data, PORTS["ios"])
    if problem == "order":
        rows.reverse()
    if problem == "terminal":
        rows.pop()
    if problem == "wrong-family":
        rows[0]["ipv6"] = rows[0].pop("ipv4")
    if problem == "wrong-port":
        interface["interface-ref"]["config"]["interface"] = "GigabitEthernet10"
    if problem == "REJECT":
        rows[0]["actions"]["config"]["forwarding-action"] = "openconfig-acl:REJECT"
    if problem == "log":
        rows[0]["actions"]["config"]["log-action"] = "openconfig-acl:LOG_SYSLOG"
    if problem == "range":
        rows[1]["transport"]["config"]["destination-port"] = "5310..5300"
    if problem == "description":
        rows[0]["config"]["description"] = "review"
    if problem == "missing-refs":
        del data["openconfig-interfaces:interfaces"]
    if problem == "spare-ref":
        del interface["interface-ref"]
    if problem == "duplicate":
        bindings = interface["ingress-acl-sets"]["ingress-acl-set"]
        bindings.append(deepcopy(bindings[0]))
    if problem == "protocol":
        rows[0]["ipv4"]["config"]["protocol"] = 1
    if problem == "missing-sequence":
        del rows[0]["config"]["sequence-id"]
    assert data != original
    before = deepcopy(data)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos", interface_map={PORTS["ios"]: "Ethernet1"})
    assert data == before


@pytest.mark.parametrize(
    "low,high", [(1, 9999), (49152, 65535), (60006, 65099), (63000, 64999), (65499, 65535)]
)
def test_dynamic_port_ranges_cross_all_the_decimal_boundaries(low, high):
    text = f"ip access-list extended EDGE\n 10 permit tcp any range {low} {high} any eq 443\n 90 deny ip any any\n"
    parsed = parse("ios", text)
    data = to_openconfig(parsed, platform="ios")
    assert entries_for(data, "EDGE")[0]["transport"]["config"] == {
        "source-port": f"{low}..{high}",
        "destination-port": 443,
    }
    result = translate("iosxr", from_openconfig(data, platform="iosxr"))
    assert f"range {low} {high}" in result
    assert to_openconfig(parse("iosxr", result), platform="iosxr") == data


@pytest.mark.parametrize("bad", ["60006..65536", "65536..65537", "..123", "65535..", "1000-1001"])
def test_bundled_acl_schema_itself_rejects_malformed_ranges(bad):
    from opennv_rosetta.openconfig import _check_schema

    data = to_openconfig(parse("ios", native("ios")), platform="ios")
    entries_for(data, "WEB4")[1]["transport"]["config"]["destination-port"] = bad
    with pytest.raises(ConfigError):
        _check_schema(data)


def test_identity_conditions_in_schema_still_exclude_the_other_family():
    from opennv_rosetta.openconfig import _check_schema

    data = to_openconfig(parse("ios", native("ios")), platform="ios")
    entries_for(data, "WEB4")[0]["ipv6"] = entries_for(data, "WEB6")[0]["ipv6"]
    with pytest.raises(ConfigError):
        _check_schema(data)


@pytest.mark.parametrize("target", (*PLATFORMS, "vyos"))
def test_specific_deny_before_explicit_final_allow(target):
    # Changing the packet action also exercises the SONiC /0 and VyOS "all"
    # wildcard encodings. No binding is silently removed by the translator.
    text = native("ios").replace("permit tcp", "deny tcp").replace("deny ip", "permit ip")
    if target == "vyos":
        text = text.partition("interface ")[0]
    expected = to_openconfig(parse("ios", text), platform="ios")
    mapping = {"GigabitEthernet0/1": PORTS[target]} if target in PORTS else {}
    model = from_openconfig(expected, platform=target, interface_map=mapping)
    observed = to_openconfig(parse(target, translate(target, model)), platform=target)
    assert observed == remap(expected, mapping)
    for name in ("WEB4", "WEB6"):
        assert action_names(entries_for(observed, name)) == ["DROP", "ACCEPT", "ACCEPT"]


def test_more_than_one_sonic_binding_keeps_one_stage_and_updates_exact_port_names():
    text = (
        native("ios")
        + "interface GigabitEthernet0/2\n description EDGE2\n ip access-group WEB4 in\n!\n"
    )
    data = to_openconfig(parse("ios", text), platform="ios")
    mapping = {"GigabitEthernet0/1": "Ethernet0", "GigabitEthernet0/2": "Ethernet4"}
    model = from_openconfig(data, platform="sonic", interface_map=mapping)
    rendered = translate("sonic", model)
    assert to_openconfig(parse("sonic", rendered), platform="sonic") == remap(data, mapping)
    wrong = text.replace("ip access-group WEB4 in\n!\n", "ip access-group WEB4 out\n!\n")
    mixed = to_openconfig(parse("ios", wrong), platform="ios")
    with pytest.raises(ConfigError):
        from_openconfig(mixed, platform="sonic", interface_map=mapping)
