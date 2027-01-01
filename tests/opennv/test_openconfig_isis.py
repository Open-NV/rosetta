"""Preserve IS-IS level, LAN type, cost, passive state and port ownership."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.isis import portable
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, INTERFACES, from_openconfig, to_openconfig

PLATFORMS = ("ios", "iosxe", "nxos", "iosxr", "eos", "vyos")
EXAMPLES = portable.EXAMPLES
FIXTURES = Path(__file__).parents[2] / "fixtures/captures/eos/isis"


def original(platform):
    return parse(platform, (EXAMPLES / (platform + ".cfg")).read_text())


def process(model):
    return model[ROOT]["routing"]["isis-process"][0]


def protocol(oc):
    return next(
        p for p in oc[INSTANCES]["network-instance"][0]["protocols"]["protocol"] if "isis" in p
    )


def port(platform):
    return process(original(platform))["interface"][0]["name"]


def convert(oc, src, dst):
    tag = None
    if dst == "vyos" and src != "vyos":
        tag = "default"
    elif src == "vyos" and dst != "vyos":
        tag = "EOS-ISIS-LAB"
    return from_openconfig(
        oc, platform=dst, interface_map={port(src): port(dst)}, isis_instance=tag
    )


@pytest.mark.parametrize("src", PLATFORMS)
@pytest.mark.parametrize("dst", PLATFORMS)
def test_ethernet_link_converts_and_returns_to_source(src, dst):
    model = original(src)
    source = deepcopy(model)
    oc = to_openconfig(model, platform=src)
    assert source == model
    data = deepcopy(oc)
    target = convert(oc, src, dst)
    assert data == oc
    assert target == original(dst)
    actual = parse(dst, translate(dst, target))
    assert convert(to_openconfig(actual, platform=dst), dst, src) == model
    proto = protocol(data)
    assert proto["identifier"] == "openconfig-policy-types:ISIS"
    link = proto["isis"]["interfaces"]["interface"][0]
    assert link["interface-id"] == port(src)
    assert link["config"]["circuit-type"] == "POINT_TO_POINT"
    (level,) = link["levels"]["level"]
    assert level["level-number"] == 2
    assert level["afi-safi"]["af"][0]["config"]["metric"] == 45


@pytest.mark.parametrize("p", ["ios", "iosxe", "eos", "nxos"])
def test_port_settings_can_precede_activation_but_cannot_infer_it(p):
    native = (EXAMPLES / (p + ".cfg")).read_text()
    start = "isis enable " if p == "eos" else "ip router isis "
    activation = next(line for line in native.splitlines() if line.strip().startswith(start))
    detached = native.replace(activation + "\n", "")
    with pytest.raises(ConfigError):
        parse(p, detached)
    assert parse(p, detached + activation + "\n") == original(p)
    with pytest.raises(ConfigError):
        parse(p, detached + activation + "\n isis metric 45\n")
    with pytest.raises(ConfigError):
        parse(p, detached + "interface Ethernet99\n" + activation + "\n")


@pytest.mark.parametrize("p", PLATFORMS)
@pytest.mark.parametrize("mode", ["l1", "dual", "per-level", "passive", "wide", "circuit"])
def test_native_variations_stay_in_scope(p, mode):
    model = original(p)
    proc = process(model)
    link = proc["interface"][0]
    unsupported = False
    if mode == "l1":
        proc["level"] = "level-1"
    elif mode == "dual":
        proc["level"] = "level-1-2"
    elif mode == "per-level":
        proc["level"] = "level-1-2"
        del link["metric"]
        link.update({"metric-level-1": 15, "metric-level-2": 29})
        unsupported = p == "vyos"
    elif mode == "passive":
        if p in {"ios", "iosxe"}:
            proc["passive-interface"] = [link["name"]]
        elif p == "nxos":
            link["passive-level"] = "level-2-only"
        else:
            link["passive"] = True
            unsupported = p == "iosxr"
    elif mode == "wide":
        proc["metric-style"] = "wide"
        link["metric"] = 120
        unsupported = p in {"eos", "nxos"}
    elif mode == "circuit":
        proc["level"] = "level-1-2"
        link["circuit-type"] = "level-2-only"
        unsupported = p == "eos"
    if unsupported:
        with pytest.raises(ConfigError):
            to_openconfig(model, platform=p)
        return
    native = translate(p, model)
    oc = to_openconfig(parse(p, native), platform=p)
    assert from_openconfig(oc, platform=p) == model


def test_two_ports_passive_rename_and_coexisting_routes():
    native = (
        (EXAMPLES / "iosxe.cfg")
        .read_text()
        .replace(
            " is-type level-2-only", " is-type level-2-only\n passive-interface GigabitEthernet2"
        )
    )
    native += (
        "interface GigabitEthernet2\n ip address 198.51.100.1 255.255.255.252\n"
        " ip router isis EOS-ISIS-LAB\n isis metric 9\n"
        "ip route 203.0.113.0 255.255.255.0 192.0.2.102\n"
    )
    oc = to_openconfig(parse("iosxe", native), platform="iosxe")
    proto = protocol(oc)
    assert len(oc[INSTANCES]["network-instance"][0]["protocols"]["protocol"]) == 2
    proto["isis"]["interfaces"]["interface"].reverse()
    names = {"GigabitEthernet1": "Ethernet2", "GigabitEthernet2": "Ethernet1"}
    model = from_openconfig(oc, platform="eos", interface_map=names)
    output = translate("eos", model)
    ports = {i["name"]: i for i in process(parse("eos", output))["interface"]}
    assert ports["Ethernet1"]["passive"] and ports["Ethernet1"]["metric"] == 9
    assert "passive" not in ports["Ethernet2"] and ports["Ethernet2"]["metric"] == 45
    assert "ip route 203.0.113.0/24 192.0.2.102" in output


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("number", ["0", "41"])
def test_passive_loopback_rename_and_return(platform, number):
    native = (EXAMPLES / "iosxe-loopback.cfg").read_text()
    source = parse(platform, native)
    name = "Loopback" + number
    target = from_openconfig(
        to_openconfig(source, platform=platform),
        platform="eos",
        interface_map={"GigabitEthernet1": "Ethernet1", "Loopback0": name},
    )
    output = translate("eos", target)
    block = output.split("interface " + name + "\n")[1].split("!")[0]
    assert set(block.splitlines()) == {
        " ip address 198.51.100.1/32",
        " isis enable EOS-ISIS-LAB",
        " isis passive",
    }
    restored = from_openconfig(
        to_openconfig(parse("eos", output), platform="eos"),
        platform=platform,
        interface_map={"Ethernet1": "GigabitEthernet1", name: "Loopback0"},
    )
    assert restored == source


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (" passive-interface Loopback0\n", ""),
        ("255.255.255.255", "255.255.255.0"),
        ("interface Loopback0\n", "interface Loopback0\n isis network point-to-point\n"),
    ],
)
def test_loopback_isis_requires_passive_host_route(old, new):
    native = (EXAMPLES / "iosxe-loopback.cfg").read_text().replace(old, new)
    with pytest.raises(ConfigError):
        to_openconfig(parse("iosxe", native), platform="iosxe")


@pytest.mark.parametrize(
    "bad",
    [
        "missing",
        "wrong-link",
        "tag",
        "level",
        "inactive",
        "af",
        "metric",
        "extra",
        "passive-false",
        "missing-net",
        "wrong-protocol",
        "empty-af",
        "two-processes",
        "other-table",
    ],
)
def test_incomplete_conflicting_or_unsupported_input_is_rejected(bad):
    oc = to_openconfig(original("iosxe"), platform="iosxe")
    p = protocol(oc)
    link = p["isis"]["interfaces"]["interface"][0]
    level = link["levels"]["level"][0]
    if bad == "missing":
        del oc[INTERFACES]
    elif bad == "wrong-link":
        link["interface-id"] = link["config"]["interface-id"] = "GigabitEthernet99"
    elif bad == "tag":
        p["name"] = "OTHER"
    elif bad == "level":
        level["level-number"] = level["config"]["level-number"] = 1
    elif bad == "inactive":
        link["config"]["enabled"] = False
    elif bad == "af":
        af = level["afi-safi"]["af"][0]
        af["afi-name"] = af["config"]["afi-name"] = "openconfig-isis-types:IPV6"
    elif bad == "metric":
        level["afi-safi"]["af"][0]["config"]["metric"] = 0
    elif bad == "extra":
        p["isis"]["global"]["config"]["maximum-area-addresses"] = 5
    elif bad == "passive-false":
        link["config"]["passive"] = False
    elif bad == "missing-net":
        del p["isis"]["global"]["config"]["net"]
    elif bad == "wrong-protocol":
        p["identifier"] = p["config"]["identifier"] = "openconfig-policy-types:BGP"
    elif bad == "empty-af":
        level["afi-safi"]["af"] = []
    elif bad == "two-processes":
        other = deepcopy(p)
        other["name"] = other["config"]["name"] = "SECOND"
        oc[INSTANCES]["network-instance"][0]["protocols"]["protocol"].append(other)
    else:
        vrf = oc[INSTANCES]["network-instance"][0]
        vrf["name"] = vrf["config"]["name"] = "BLUE"
    with pytest.raises(ConfigError):
        from_openconfig(oc, platform="iosxe")


def test_explicit_profile_and_rename_requirements():
    oc = to_openconfig(original("iosxe"), platform="iosxe")
    for platform in [None, "sonic", "iosxe_sdwan"]:
        with pytest.raises(ConfigError):
            from_openconfig(oc, platform=platform)
    with pytest.raises(ConfigError, match="isis-instance"):
        from_openconfig(oc, platform="vyos", interface_map={"GigabitEthernet1": "eth0"})
    with pytest.raises(ConfigError):
        from_openconfig(
            oc,
            platform="eos",
            isis_instance="bad key",
            interface_map={"GigabitEthernet1": "Ethernet1"},
        )
    with pytest.raises(ConfigError):
        to_openconfig(original("iosxe"), platform="eos")
    with pytest.raises(ConfigError):
        to_openconfig(
            parse("eos", "ip routing\n" + (EXAMPLES / "eos.cfg").read_text()), platform="eos"
        )
    with pytest.raises(ConfigError):
        to_openconfig(
            parse("eos", (EXAMPLES / "eos.cfg").read_text().replace("   no switchport\n", "")),
            platform="eos",
        )


def test_new_live_conversion_and_peer_transition():
    data = FIXTURES / "portable"
    result = portable.replay(data / "config.json", data / "neighbor.json")
    assert result == json.loads((data / "translation.json").read_text())
    assert parse("iosxe", result["restored"]) == original("iosxe")


@pytest.mark.parametrize(
    "case", ["ipv4-l2-ptp", "dual-stack-bundle", "ipv6-level12", "two-ethernet-links"]
)
def test_xr_to_nexus_and_back_keeps_each_port_family_and_aggregate(case):
    rows = json.loads((EXAMPLES.parents[1] / "fixtures/research/iosxr.json").read_text())
    source = next(row["native"] for row in rows if row["id"] == "iosxr-pure-isis-" + case)
    model = parse("iosxr", source)
    names = {
        p["name"]: ("port-channel50" if p["name"] == "Bundle-Ether50" else f"Ethernet1/{i}")
        for i, p in enumerate(model[ROOT]["interfaces"]["interface"], 1)
    }
    data = to_openconfig(model, platform="iosxr")
    assert "level-capability" not in protocol(data)["isis"]["global"]["config"]
    nexus = from_openconfig(data, platform="nxos", interface_map=names)
    out = translate("nxos", nexus)
    if case == "dual-stack-bundle":
        assert "channel-group 50 mode active" in out
        assert "feature isis" in out and "feature lacp" in out
        assert "ip router isis LAB-DUAL" in out and "ipv6 router isis LAB-DUAL" in out
        assert out.count("no switchport") == 2
    if case == "ipv6-level12":
        assert "ipv6 router isis LAB-V6" in out and " ip router isis " not in out
        assert "isis metric 50 level-2" in out
    parsed = parse("nxos", out)
    if case == "dual-stack-bundle":
        # On Nexus the feature commands may be listed in either order.
        parsed[ROOT]["system"]["config"]["nxos-feature"].reverse()
    after = to_openconfig(parsed, platform="nxos")
    assert (
        from_openconfig(after, platform="iosxr", interface_map={v: k for k, v in names.items()})
        == model
    )
    if case in ("dual-stack-bundle", "ipv6-level12"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform="eos", interface_map=names)


def test_readback_changes_in_peer_suppression_survive_conversion_to_cisco():
    d = FIXTURES / "passive/trial-6"
    base = json.loads((d / "baseline.json").read_text())
    lines = base["cases"][0]["readback"]
    assert lines[0] == "ip routing"
    for case in json.loads((d / "observations.json").read_text())["cases"]:
        port_lines = case["interface_readback"]
        native = "\n".join([*lines[1:], port_lines[0], *(" " + line for line in port_lines[1:])])
        oc = to_openconfig(parse("eos", native), platform="eos")
        restored = convert(oc, "eos", "iosxe")
        assert ("passive-interface GigabitEthernet1" in translate("iosxe", restored)) == case[
            "passive"
        ]


def test_trial_hashes_match_calculated_command_and_readback_evidence():
    import hashlib

    d = FIXTURES / "portable"
    record = json.loads((d / "provenance.json").read_text())
    assert (
        record["removed"]
        and record["exit_status"] == 0
        and record["container"]["network"] == "none"
    )
    for name in ("config.json", "neighbor.json", "translation.json"):
        assert (
            hashlib.sha256((d / name).read_bytes()).hexdigest() == record["artifact_sha256"][name]
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_all_documented_cisco_point_to_point_variants(profile):
    rows = json.loads((EXAMPLES.parents[1] / f"fixtures/research/{profile}.json").read_text())
    samples = [r for r in rows if r["id"].startswith(profile + "-isis-p2p-")]
    assert len(samples) >= 8
    for sample in samples:
        model = parse(profile, sample["native"])
        data = to_openconfig(model, platform=profile)
        assert from_openconfig(data, platform=profile) == model
        assert parse(profile, translate(profile, model)) == model
