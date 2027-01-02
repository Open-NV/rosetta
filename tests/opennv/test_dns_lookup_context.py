"""Preserve which DNS client owns each setting and where it can send a request."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

FIXTURES = Path(__file__).parents[2] / "fixtures"


def sample(profile, name):
    examples = json.loads((FIXTURES / "research" / (profile + ".json")).read_text())
    return next(row["native"] for row in examples if row["id"] == f"{profile}-dns-{name}")


def test_nexus_clients_do_not_inherit_each_others_servers_or_fallbacks():
    text = sample("nxos", "vrf-owned")
    model = parse("nxos", text)
    contexts = model[ROOT]["network-instances"]["network-instance"]
    assert "system" not in model[ROOT]
    clients = {row["name"]: row["config"]["nxos-dns"] for row in contexts}
    assert clients["RED"] == {"domain-name": "red.lab.invalid", "name-server": ["192.0.2.52"]}
    assert clients["BLUE"] == {
        "domain-name": "blue.lab.invalid",
        "nxos-domain-vrf": "management",
        "domain-search": ["z.lab.invalid", "a.lab.invalid"],
        "nxos-search-vrf": [{"suffix": "a.lab.invalid", "vrf": "management"}],
        "nxos-name-server": [{"vrf": "management", "address": ["192.0.2.52", "2001:db8::51"]}],
    }
    assert parse("nxos", translate("nxos", model)) == model
    assert not check_device("nxos", text).candidate.unresolved
    broken = text.replace("use-vrf management", "use-vrf MISSING")
    assert {ref.code for ref in check_device("nxos", broken).candidate.unresolved} == {
        "nxos-dns-fallback-vrf"
    }


@pytest.mark.parametrize(
    "profile,name",
    [
        ("nxos", "source-fallback"),
        ("nxos", "source-only"),
        ("nxos", "static-hosts"),
        ("nxos", "vrf-owned"),
        ("nxos", "lookup-disabled"),
        ("eos", "host-order"),
        ("eos", "vrf-source"),
        ("iosxe", "scoped-search"),
        ("ios", "scoped-search"),
    ],
)
def test_no_conversion_can_discard_dns_metadata(profile, name):
    model = parse(profile, sample(profile, name))
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)
    for target in ("vyos", "sonic", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(target, model)


def test_source_and_scope_are_bound_to_correct_server_positions():
    source = sample("nxos", "source-only")
    model = parse("nxos", source)
    assert translate("nxos", model) == source
    with pytest.raises(ConfigError):
        translate("eos", model)
    system = model[ROOT]["system"]["config"]
    assert system["name-server"] == ["192.0.2.50", "192.0.2.51", "192.0.2.52"]
    assert [s["address"] for s in system["nxos-dns-source"]] == ["192.0.2.50", "192.0.2.52"]
    system["nxos-dns-source"][0]["address"] = "192.0.2.99"
    with pytest.raises(ConfigError):
        translate("nxos", model)


def test_source_and_fallback_follow_their_declarations():
    text = sample("nxos", "source-fallback")
    raw = translate("nxos", parse("nxos", text))
    assert raw.index("vrf context BLUE") < raw.index("ip domain-name")
    assert raw.index("interface loopback51") < raw.index("ip name-server")
    assert "192.0.2.52 2001:db8::51 source-interface loopback51 use-vrf management" in raw
    assert not check_device("nxos", text).candidate.unresolved
    wrong = text.replace("source-interface loopback51", "source-interface loopback15")
    assert {r.code for r in check_device("nxos", wrong).candidate.unresolved} == {
        "nxos-dns-source-interface"
    }


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_vrf_search_does_not_leak_into_default_list(profile):
    text = sample(profile, "scoped-search")
    model = parse(profile, text)
    fields = model[ROOT]["system"]["config"]
    assert fields["ios-vrf-search"] == [
        {"vrf": "BLUE", "suffix": ["z.lab.invalid", "a.lab.invalid"]}
    ]
    assert fields["domain-search"] == ["shared.invalid"]
    assert translate(profile, model).index("BLUE") < translate(profile, model).index(
        "ip domain list vrf BLUE"
    )
    bad = text.replace("list vrf BLUE", "list vrf RED")
    assert {r.code for r in check_device(profile, bad).candidate.unresolved} == {
        "ios-dns-search-vrf"
    }


@pytest.mark.parametrize(
    "line",
    [
        "ip domain-list z.lab.invalid use-vrf all",
        "ip domain-name invalid_label.example use-vrf BLUE",
        "ip domain-list z.lab.invalid use-vrf OTHER extra",
        "ip name-server 192.0.2.1 source-interface all",
        "ip name-server 192.0.2.1 use-vrf management source-interface mgmt0",
        "ip domain-lookup\nno ip domain-lookup",
        "ip host h.lab.invalid 192.0.2.1 2001:db8::1",
        "ip host h.lab.invalid 192.0.2.1 192.0.2.1",
    ],
)
def test_fail_closed_on_bad_nexus_config(line):
    with pytest.raises(ConfigError):
        parse("nxos", line + "\n")


def test_six_server_limit_covers_global_vrf_and_structured_paths():
    full = sample("nxos", "six-servers")
    assert len(parse("nxos", full)[ROOT]["system"]["config"]["name-server"]) == 6
    seven = full + "ip name-server 192.0.2.57\n"
    for text in (seven, "vrf context BLUE\n" + "".join(" " + s for s in seven.splitlines(True))):
        with pytest.raises(ConfigError):
            parse("nxos", text)
    shared = parse("iosxe", seven)
    with pytest.raises(ConfigError):
        translate("nxos", shared)
    with pytest.raises(ConfigError):
        from_openconfig(to_openconfig(shared), platform="nxos")
    assert parse("iosxe", translate("iosxe", shared)) == shared


@pytest.mark.parametrize(
    "line",
    [
        "ip host bad.lab.invalid 2001:db8::5",
        "ipv6 host bad.lab.invalid 192.0.2.1",
        "ip domain lookup source-interface Tunnel0",
        "ip domain lookup vrf BLUE source-interface Vlan51\nip domain lookup vrf BLUE source-interface Loopback51",
        "ip host duplicate.invalid 192.0.2.2\nip host DUPLICATE.invalid 192.0.2.2",
    ],
)
def test_eos_rejects_conflicting_hosts_or_lookup_settings(line):
    with pytest.raises(ConfigError):
        parse("eos", line + "\n")


def test_eos_source_must_belong_to_the_selected_vrf():
    raw = sample("eos", "vrf-source")
    assert not check_device("eos", raw).candidate.unresolved
    changed = raw.replace(" vrf BLUE\n", "\n")
    report = check_device("eos", changed).candidate
    assert {r.code for r in report.unresolved} == {"eos-dns-source-vrf-membership"}


def test_vrf_fallback_cannot_be_left_without_its_suffix():
    model = parse("nxos", sample("nxos", "source-fallback"))
    model[ROOT]["system"]["config"]["domain-search"].remove("z.lab.invalid")
    with pytest.raises(ConfigError):
        translate("nxos", model)
