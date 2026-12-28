"""Exercise whole-device projection, dependency checks and review gates."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.model import ROOT, ConfigError

RESEARCH = Path(__file__).resolve().parents[2] / "fixtures/research"


def cases():
    for file in sorted(RESEARCH.glob("*.json")):
        for row in json.loads(file.read_text()):
            key = {"tls-and-trust": "trust-profiles", "span-and-erspan": "mirroring"}.get(
                row["feature"]
            )
            if key is None or file.stem in {"sonic", "iosxe_sdwan"}:
                continue
            if file.stem == "iosxr" and key == "mirroring":
                key = "xr-mirroring"
            yield pytest.param(file.stem, row["native"], key, id=row["id"])


@pytest.mark.parametrize("profile,source,key", list(cases()))
def test_native_fragments_keep_all_supported_statements_and_require_review(profile, source, key):
    model = parse(profile, source)
    assert model[ROOT][key]["profile"] == profile
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    with pytest.raises(ConfigError):
        translate("vyos" if profile != "vyos" else "ios", model)
    result = check_device(profile, source, readback=rendered)
    assert result.comparison in {"identical", "equivalent-model"}
    assert not result.passed_offline_checks
    if key == "trust-profiles":
        assert "tls-trust-anchor-and-peer-validation-review-required" in result.candidate.issues
        if "revocation-check none" in source:
            assert "certificate-revocation-disabled" in result.candidate.issues
        if "certificate sudi" in source:
            assert "nxapi-sudi-certificate-replacement-review-required" in result.candidate.issues
        if profile == "vyos":
            assert "syslog-external-ca-certificate" in {r.code for r in result.candidate.unresolved}
    else:
        assert (
            "mirror-session-capability-and-data-exposure-review-required" in result.candidate.issues
        )


@pytest.mark.parametrize("syntax", ["ssl protocols", "ssl-protocols"])
def test_sudi_unsupported_on_tls13_even_with_fallback(syntax):
    for versions in ("TLSv1.3", "TLSv1.2 TLSv1.3"):
        source = f"feature nxapi\nnxapi certificate sudi\nnxapi {syntax} {versions}\n"
        with pytest.raises(ConfigError):
            parse("nxos", source)


def test_no_loss_of_partial_trust_commands_on_otherwise_valid_device():
    for profile, source in (
        ("eos", "hostname TEST\nmanagement api http-commands\n"),
        ("vyos", "set system host-name TEST\nset system syslog remote 192.0.2.45 protocol tcp\n"),
        ("vyos", "set system host-name TEST\nset system syslog remote 192.0.2.45 tls\n"),
        ("ios", "hostname TEST\ncrypto pki trustpoint EXAMPLE\n"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, source)


def test_vyos_set_order_does_not_move_ca_references_between_servers():
    src = next(
        row["native"]
        for row in json.loads((RESEARCH / "vyos.json").read_text())
        if row["id"] == "vyos-tls-syslog-name-validation"
    )
    forward = src.strip().splitlines()
    assert parse("vyos", src) == parse("vyos", "\n".join(reversed(forward)) + "\n")
    with pytest.raises(ConfigError):
        parse("vyos", src + "\nset system syslog remote 192.0.2.46 protocol tcp\n")


@pytest.mark.parametrize(
    "profile,source",
    [
        (
            "eos",
            "monitor session TEST source ethernet 1 rx\nmonitor session TEST destination cpu\n",
        ),
        (
            "nxos",
            "monitor session 3\n source interface ethernet 1/1 rx\n destination interface sup-eth0\n",
        ),
    ],
)
def test_mirror_cpu_is_not_a_front_panel_reference(profile, source):
    assert {x.code for x in check_device(profile, source).candidate.unresolved} == {
        "mirror-source-interface"
    }
    model = parse(profile, source)
    assert model == parse(profile, translate(profile, model))


def test_references_resolve_on_same_device_and_remote_mirrors_keep_review_gate():
    source = "monitor session 20 source vlan 120 rx\nmonitor session 20 destination interface GigabitEthernet1/0/24\n"

    def unresolved(text):
        return {r.code for r in check_device("ios", text).candidate.unresolved}

    assert unresolved(source) == {"mirror-destination-interface", "mirror-source-vlan"}
    attached = (
        "vlan 120\n name LAB\n!\ninterface GigabitEthernet1/0/24\n description Analyzer\n!\n"
        + source
    )
    assert not unresolved(attached)
    assert not check_device("ios", attached).passed_offline_checks
    gre = "monitor session GRE source ethernet 4 tx\nmonitor session GRE destination tunnel mode gre source 192.0.2.10 destination 192.0.2.20\n"
    assert "mirror-remote-destination-review-required" in check_device("eos", gre).candidate.issues


def xr_source():
    return next(
        r["native"]
        for r in json.loads((RESEARCH / "iosxr.json").read_text())
        if r["id"] == "iosxr-erspan-gre-tunnel"
    )


@pytest.mark.parametrize(
    "old,new",
    [
        ("direction rx-only", "direction both"),
        (
            "monitor-session LAB-ERSPAN ethernet direction",
            "monitor-session UNKNOWN ethernet direction",
        ),
        ("tunnel mode gre ipv4", "tunnel mode gre ipv6"),
        ("tunnel destination 192.0.2.2", "tunnel destination 2001:db8::2"),
        (
            "direction rx-only",
            "direction rx-only\n monitor-session LAB-ERSPAN ethernet direction rx-only",
        ),
        (
            "destination interface tunnel-ip101",
            "destination interface tunnel-ip101\n destination interface tunnel-ip102",
        ),
        ("interface HundredGigE0/0/0/14", "interface Loopback4"),
        ("direction rx-only", "direction rx-only acl"),
    ],
)
def test_reject_invalid_xr_sources_and_tunnel_families(old, new):
    raw = xr_source()
    assert old in raw
    with pytest.raises(ConfigError):
        parse("iosxr", raw.replace(old, new))


def test_mirror_destination_requires_correct_tunnel_even_if_number_is_right():
    raw = xr_source()
    assert not check_device("iosxr", raw).candidate.unresolved
    for broken in (
        raw.replace("tunnel mode gre ipv4", "tunnel mode gre ipv4 encap"),
        raw.replace("destination interface tunnel-ip101", "destination interface tunnel-ip103"),
    ):
        assert {r.code for r in check_device("iosxr", broken).candidate.unresolved} == {
            "mirror-destination-gre-tunnel"
        }
    assert "tunnel mode gre ipv4 encap" in translate(
        "iosxr", parse("iosxr", raw.replace("tunnel mode gre ipv4", "tunnel mode gre ipv4 encap"))
    )


def test_vyos_ethernet_mirror_references_need_both_ports():
    fragment = "set interfaces ethernet eth1 mirror ingress eth3\nset interfaces ethernet eth1 mirror egress eth2\n"
    assert {r.code for r in check_device("vyos", fragment).candidate.unresolved} == {
        "mirror-source-interface",
        "mirror-destination-interface",
    }
    complete = fragment + "".join(
        f"set interfaces ethernet eth{i} description 'LAB'\n" for i in (1, 2, 3)
    )
    assert not check_device("vyos", complete).candidate.unresolved
    assert not check_device("vyos", complete).passed_offline_checks


def test_eos_interleaved_cpu_and_local_destinations_keep_existing_model():
    from opennv_rosetta.model import merge

    text = (
        "monitor session LAB_CPU source ethernet 1 rx\n"
        "monitor session LOCAL source ethernet 2 tx\n"
        "monitor session LAB_CPU destination cpu\n"
        "monitor session LOCAL destination ethernet 3\n"
    )
    model = parse("eos", text)
    (session,) = model[ROOT]["eos-chassis"]["cpu-mirror-session"]
    assert session == {"name": "LAB_CPU", "source": [{"direction": "rx", "interface": "Ethernet1"}]}
    (local,) = model[ROOT]["mirroring"]["mirror-session"]
    assert local["id"] == "LOCAL"
    assert model == parse("eos", translate("eos", model)) == merge(model, model)
    with pytest.raises(ConfigError):
        parse("eos", text.replace("LOCAL", "LAB_CPU"))
    with pytest.raises(ConfigError):
        merge(parse("eos", text.replace("ethernet 3", "ethernet 4")), model)


def test_nxapi_feature_and_protocols_have_distinct_owners():
    feature = "feature nxapi\n"
    version = "nxapi ssl protocols TLSv1.2\n"
    native = feature + version
    model = parse("nxos", native)
    standalone = parse("nxos", feature)[ROOT]
    assert standalone == {"system": {"config": {"nxos-feature": ["nxapi"]}}}
    assert model[ROOT]["system"] == standalone["system"]
    assert model[ROOT]["trust-profiles"]["nxapi"] == {"protocols": ["TLSv1.2"]}
    assert translate("nxos", model).count(feature) == 1
    assert not check_device("nxos", native).candidate.unresolved
    assert "nxapi-feature" in {r.code for r in check_device("nxos", version).candidate.unresolved}
