"""Replay published results without starting a network OS."""

import hashlib
import json
import re
from pathlib import Path

import pytest

from lab.eos.peer.openconfig_session import CampaignError, candidate, select
from lab.vyos.bgp_review.preflight import verify
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
EOS = BASE / "fixtures/captures/eos/openconfig-bgp"


def evidence(directory):
    metadata = json.loads((directory / "provenance.json").read_text())
    assert metadata["resources"]["network"] == "none"
    assert metadata["resources"]["cpus"] == 1
    assert metadata["artifacts"] == {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in directory.iterdir()
        if path.name != "provenance.json"
    }
    return metadata


def test_rendered_peer_and_readback_only_differ_by_lab_advertisement():
    meta = evidence(EOS)
    assert meta["release"] == "cEOSarm-lab 4.35.8M"
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["resources"]["mounts"] == 0
    data, rendered = candidate()
    assert data == json.loads((EOS / "openconfig.json").read_text())
    assert rendered == (EOS / "translated.cfg").read_text()
    raw = (EOS / "observed.cfg").read_text()
    assert select(raw) == raw
    read = parse("eos", raw)
    family = read[ROOT]["routing"]["bgp"]["afi-safi"][0]
    assert family.pop("network") == ["198.51.100.0/24"]
    assert to_openconfig(read, platform="eos") == data
    for altered in (raw.replace("20 60", "30 90"), raw.replace("activate", "shutdown")):
        with pytest.raises(CampaignError):
            select(altered)
    capture = json.loads((EOS / "exchange.json").read_text())
    assert meta["started_utc"][:19] <= capture["captured_utc"][:19] <= meta["finished_utc"][:19]
    table = capture["sanitized_eos_readback"]
    assert table["peer_learned_prefix"].split()[2:4] == ["203.0.113.0/24", "192.0.2.102"]
    assert table["eos_advertised_prefix"].split()[2] == "198.51.100.0/24"
    assert table["peer_prefix_after_withdrawal"] == "no best BGP route for 203.0.113.0/24"


def test_bgp_guide_matches_the_actual_neighbor_and_both_renderings():
    doc = (BASE / "docs/openconfig-bgp.md").read_text()
    data, rendered = candidate()
    (snippet,) = re.findall(r"```json\n(.*?)\n```", doc, re.DOTALL)
    (instance,) = data[INSTANCES]["network-instance"]
    (protocol,) = instance["protocols"]["protocol"]
    assert [json.loads(snippet)] == protocol["bgp"]["neighbors"]["neighbor"]
    assert (BASE / "examples/iosxe-bgp-peer.cfg").read_text() in doc
    assert to_openconfig(parse("eos", rendered), platform="eos") == data
    verify()
    vyos = translate("vyos", from_openconfig(data, platform="vyos"))
    assert to_openconfig(parse("vyos", vyos), platform="vyos") == data


def test_vyos_activation_requires_a_unique_family_and_session():
    native = (BASE / "lab/vyos/bgp_review/candidate.set").read_text()
    lines = native.splitlines(keepends=True)
    for invalid in (
        native + lines[3],
        native.replace(lines[2], ""),
        native.replace("ipv4-unicast", "ipv4-multicast"),
        native.replace("ipv6-unicast", "ipv6-unicast deactivate"),
    ):
        with pytest.raises(ConfigError):
            parse("vyos", invalid)


def test_vyos_commits_preserve_the_peer_across_both_reads_and_the_ipv6_addition():
    directory = BASE / "fixtures/captures/vyos/openconfig-bgp"
    meta = evidence(directory)
    assert meta["iso_sha256"] in (BASE / "lab/vyos/commit_review/boot.sh").read_text()
    approved = (BASE / meta["candidate"]).read_bytes()
    reads = json.loads((directory / "observations.json").read_text())
    assert reads["candidate_sha256"] == hashlib.sha256(approved).hexdigest()
    assert reads["baseline"] == {"selected": [], "unknown": 0}
    original = json.loads((EOS / "openconfig.json").read_text())
    for stage, length, additions in (("ipv4", 7, 7), ("ipv6", 9, 2)):
        phase = reads["phases"][stage]
        assert phase["set"] == ["prompt"] * additions
        assert phase["commit"] == "prompt"
        expected = parse("vyos", "\n".join(approved.decode().splitlines()[:length]) + "\n")
        for check in ("immediate", "repeat"):
            rows = phase[check]["selected"]
            assert len(rows) == length and phase[check]["unknown"] == 0
            actual = parse("vyos", "\n".join(rows) + "\n")
            assert actual == expected
            data = to_openconfig(actual, platform="vyos")
            if stage == "ipv4":
                assert data == original
            else:
                (instance,) = data[INSTANCES]["network-instance"]
                (protocol,) = instance["protocols"]["protocol"]
                v4, v6 = protocol["bgp"]["neighbors"]["neighbor"]
                assert v4["neighbor-address"] == "192.0.2.102"
                assert v6["neighbor-address"] == "2001:db8::2"
                assert v6["afi-safis"]["afi-safi"][0]["config"] == {
                    "afi-safi-name": "openconfig-bgp-types:IPV6_UNICAST",
                    "enabled": True,
                }
