import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from opennv_rosetta import PLATFORMS, inspect, parse, parse_xr_session, translate
from tools.inventory import generate, read_features
from tools.syntax_baseline import fingerprint

FIXTURES = Path(__file__).parents[2] / "fixtures"
RESEARCH = {p: json.loads((FIXTURES / "research" / f"{p}.json").read_text()) for p in PLATFORMS}
BASELINE = {p: json.loads((FIXTURES / "baseline" / f"{p}.json").read_text()) for p in PLATFORMS}


@pytest.mark.parametrize(
    ("platform", "case"),
    [pytest.param(p, row, id=row["id"]) for p in PLATFORMS for row in RESEARCH[p]],
)
def test_research_regression(platform, case):
    assert set(case) == {"id", "feature", "source", "assumption", "native"}
    for key in ("id", "feature"):
        assert re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", case[key])
    source = urlsplit(case["source"])
    assert source.scheme == "https" and source.hostname in {
        "www.cisco.com",
        "www.arista.com",
        "aristanetworks.github.io",
        "docs.vyos.io",
        "github.com",
        "arista.com",
        "sonic-net.github.io",
        "netbergtw.com",
        "developer.cisco.com",
        "netascode.cisco.com",
        "anta.arista.com",
        "arista.my.site.com",
        "solidbe.nl",
        "community.cisco.com",
        "www.findbugzero.com",
    }
    assert not source.username and not source.password
    if source.hostname == "netascode.cisco.com":
        assert platform == "iosxr" and case["feature"] == "interfaces-loopback"
        assert (
            case["source"]
            == "https://netascode.cisco.com/docs/data_models/iosxr/interface/loopback/"
        )
    if source.hostname == "community.cisco.com" and case["id"] == "iosxe-stack-members-c9300-48t":
        assert platform == "iosxe" and case["feature"] == "stack-members"
        assert case["source"] == (
            "https://community.cisco.com/t5/switching/"
            "9300-48t-stack-conversion-questions/m-p/5366694"
        )
        # The posted example supports the model spelling only.
        assert "Only the model spelling" in case["assumption"]
        assert case["native"] == "switch 7 provision c9300-48t\n"
    elif source.hostname == "community.cisco.com":
        assert platform == "ios" and case["id"] == "ios-static-group-pair"
        assert "Community Catalyst 3550" in case["assumption"]
        assert case["source"] == (
            "https://community.cisco.com/t5/other-network-architecture-subjects/"
            "3550-switch-multicast/m-p/304394/highlight/true"
        )
    if source.hostname == "arista.my.site.com":
        assert platform == "eos" and case["feature"] == "bfd"
        assert case["id"] in {
            "eos-bfd-static-ethernet-request",
            "eos-bfd-static-ethernet-readback",
            "eos-bfd-static-no-interval",
            "eos-bfd-static-shared-link",
            "eos-bfd-static-independent-links",
        }
        assert (
            case["source"]
            == "https://arista.my.site.com/AristaCommunity/s/topic/0TO2I000000DaZjWAK/bfd"
        )
        assert "bfd static neighbor " in case["native"] and " track bfd" not in case["native"]
    if source.hostname == "solidbe.nl":
        # A secondary worked example supplies the syntax lead. The scoped
        # configuration and packet records are separate local evidence.
        assert platform == "eos" and case["id"] in {
            "eos-bfd-static-tracked-request",
            "eos-bfd-static-tracked-readback",
            "eos-bfd-static-partial-tracking",
            "eos-bfd-static-tracked-two-links",
            "eos-bfd-static-auto-request",
            "eos-bfd-static-auto-readback",
            "eos-bfd-static-distance-request",
            "eos-bfd-static-distance-readback",
            "eos-static-distance-ecmp-tracked",
        }
        assert case["source"] == (
            "https://solidbe.nl/blog/techtalk/"
            "dynamisch-routeren-zonder-dynamische-protocollen-ospf-of-bgp/"
        )
        assert " track bfd" in case["native"]
    if source.hostname == "anta.arista.com":
        assert platform == "eos" and case["id"] == "eos-management-vrf-http-api"
        assert case["source"] == "https://anta.arista.com/v1.11.0/getting-started/"
    if source.hostname == "www.findbugzero.com":
        # The mirrored defect describes a failure. It is no basis for a typed cEdge command.
        assert (
            platform == "iosxe_sdwan"
            and case["id"] == "iosxe-sdwan-urpf-cli-addon-defect-reproducer"
        )
        assert (
            case["source"]
            == "https://www.findbugzero.com/operational-defect-database/vendors/cisco/defects/CSCwj48608"
        )
        assert "CSCwj48608" in case["assumption"] and "native fragment" in case["assumption"]
        assert BASELINE[platform][case["id"]]["typed"] is None
    if source.hostname == "netbergtw.com":
        assert platform == "sonic" and case["id"].startswith("sonic-netberg-mac-acl-")
        assert source.path == "/top-support/netberg-sonic/access-control-lists-acls/"
        assert "sonic-broadcom-202311.n0" in case["assumption"]
    assert len(case["assumption"]) > 25
    text = case["native"]
    snap = inspect(platform, text)
    assert snap.statements and snap.native() == text
    expected = BASELINE[platform][case["id"]]
    assert fingerprint(platform, text) == expected
    if "xr_session" in expected:
        session = parse_xr_session(text)
        assert session.candidate == expected["xr_session"]["candidate"]
        rendered = translate(platform, session.candidate)
        assert "commit" not in rendered.split()
        assert parse(platform, rendered) == session.candidate
        assert parse_xr_session(rendered + session.boundary) == session
    if expected["typed"] is not None:
        assert parse(platform, translate(platform, expected["typed"])) == expected["typed"]


@pytest.mark.parametrize("platform", PLATFORMS)
def test_no_missing_fixtures(platform):
    rows = RESEARCH[platform]
    assert set(BASELINE[platform]) == {row["id"] for row in rows}
    assert len(rows) == len(BASELINE[platform])
    assert len(rows) == len({row["native"].strip() for row in rows})


def test_inventory_is_current():
    assert len(read_features()) >= 198
    for path, content in generate(jobs=None):
        assert path.read_text() == content


def test_sensitive_material_and_images_are_not_in_new_fixtures():
    for path in FIXTURES.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix == ".xml":
            assert path.parent == FIXTURES / "netconf"
            assert not re.search(
                r"(?i)<!DOCTYPE|<!ENTITY|password|private-key|secret|token", path.read_text()
            )
        elif path == FIXTURES / "captures/iosxe/c8000v-epc/trial-2/observations.psv":
            from lab.c8000v.replay_epc import summary

            assert all(point["traffic_counts_matched"] for point in summary(path).values())
        elif path == FIXTURES / "captures/iosxe/c8000v-levels/trial-2/levels.psv":
            from lab.c8000v.survey_report import levels

            assert levels(path)["matched_platform_and_release"]
        elif path in {
            FIXTURES / "captures/iosxe/c8000v-cdp-filter/trial-1/projection.psv",
            FIXTURES / "captures/iosxe/c8000v-cdp-filter/trial-2/projection.psv",
        }:
            from lab.c8000v.replay_cdp_filter import replay as filter_replay

            result = filter_replay(path.read_bytes().decode("ascii"))
            assert ("activation" in result) == (path.parent.name == "trial-2")
        elif path == FIXTURES / "captures/iosxe/c8000v-cdp-filter/trial-4/projection.psv":
            from lab.c8000v.replay_cdp_wire import counts
            from lab.c8000v.replay_cdp_wire import replay as peer_replay

            assert counts(peer_replay(path.read_bytes())) == (5, 5)
        elif path in {
            FIXTURES / "captures/iosxe/c8000v-bgp-direct-filters/trial-1/projection.psv",
            FIXTURES / "captures/iosxe/c8000v-bgp-direct-filters/trial-2/projection.psv",
        }:
            from lab.c8000v.replay_direct_filters import plan
            from lab.c8000v.replay_routing import replay_rows

            rows = replay_rows(path.read_bytes(), plan())
            assert len(rows) == 20
            assert all(r["observed"] for r in rows.values()) == (path.parent.name == "trial-2")
        elif path == FIXTURES / "captures/iosxe/c8000v-nat-subnets/trial-1/projection.psv":
            from lab.c8000v.replay_nat_subnets import EXPECTED, replay

            assert replay(path.read_bytes()) == EXPECTED
        elif path == FIXTURES / "captures/iosxe/c8000v-appnav/projection.psv":
            from lab.c8000v.replay_appnav import replay

            result = replay(path.read_text(encoding="ascii"))
            assert result["readback"] == {"first": ["interface"], "repeat": ["interface"]}
        else:
            assert path.suffix in {".json", ".md", ".cfg", ".txt", ".sha256", ".set"}
        assert path.stat().st_size < 2_000_000
        text = path.read_text()
        assert not re.search("-----BEGIN [A-Z ]*PRIVATE KEY-----", text)
        assert not re.search(
            r"(?i)\b(?:bearer|api[_-]?key|password|secret)\s+[A-Za-z0-9+/_=-]{12,}", text
        )
        assert "/Users/" not in text


def test_sdwan_has_no_vedge_vpn_blocks():
    for row in RESEARCH["iosxe_sdwan"]:
        assert not re.search(r"(?m)^vpn \d+", row["native"])


HARDWARE = {p: json.loads((FIXTURES / "hardware" / f"{p}.json").read_text()) for p in PLATFORMS}
LAB_BASELINE = {
    p: json.loads((FIXTURES / "hardware-baseline" / f"{p}.json").read_text()) for p in PLATFORMS
}


def _has_operational_command(platform, text):
    # "reload-delay" is an EOS MLAG configuration token. Only permit that
    # specific grammar inside the MLAG block, retaining the raw command guard.
    matches = re.finditer(r"(?im)^[^\S\n]*(?:show|sudo|reload|write|copy|commit)\b.*$", text)
    allowed = (
        {
            s.index
            for s in inspect(platform, text).statements
            if platform == "eos"
            and s.parents == ("mlag configuration",)
            and re.fullmatch(
                r"reload-delay (?:(?:(?:mlag|non-mlag) )?(?:[0-9]{1,5}|infinity)|mode lacp standby)",
                s.command,
            )
        }
        if platform == "eos"
        else set()
    )
    return any(text.count("\n", 0, m.start()) + 1 not in allowed for m in matches)


@pytest.mark.parametrize(
    "operation",
    [
        "reload",
        "reload in 10",
        "reload now",
        "reload-delay 300; reload",
        "reload-delay now",
        "commit",
        "show running-config",
        "write memory",
        "copy running-config startup-config",
    ],
)
def test_executable_commands_still_blocked_in_hardware_cases(operation):
    text = f"mlag configuration\n domain-id LAB\n reload-delay mlag 300\n {operation}\n"
    assert _has_operational_command("eos", text)
    assert _has_operational_command("eos", "reload-delay 300\n")
    assert _has_operational_command("iosxe", text)


@pytest.mark.parametrize(
    ("platform", "case"),
    [pytest.param(p, row, id=row["id"]) for p in PLATFORMS for row in HARDWARE[p]],
)
def test_hardware_or_controller_case(platform, case):
    assert set(case) == {"id", "feature", "source", "assumption", "native", "scope", "verification"}
    assert re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", case["id"])
    assert case["feature"] in {row["feature"] for row in read_features()}
    source = urlsplit(case["source"])
    assert source.scheme == "https" and source.hostname in {
        "www.cisco.com",
        "www.arista.com",
        "docs.vyos.io",
        "github.com",
        "community.cisco.com",
        "avd.arista.com",
    }
    if source.hostname == "avd.arista.com":
        assert platform == "eos" and case["feature"] == "Port speed and duplex"
        assert (
            case["source"]
            == "https://avd.arista.com/6.1/ansible_collections/arista/avd/roles/eos_cli_config_gen/docs/data-models.html"
        )
    assert not source.username and not source.password
    for field in ("assumption", "scope", "verification"):
        assert len(case[field].strip()) > 25
    text = case["native"]
    assert not _has_operational_command(platform, text)
    snap = inspect(platform, text)
    assert snap.statements and snap.native() == text
    if platform == "vyos":
        from opennv_rosetta.vyos_paths import require_valid

        assert require_valid(text).valid
    if platform == "iosxe_sdwan" and "-controller-" in case["id"]:
        assert any(s.command == "apply-policy" and not s.parents for s in snap.statements)
        assert LAB_BASELINE[platform][case["id"]]["typed"] is None
    assert fingerprint(platform, text) == LAB_BASELINE[platform][case["id"]]


def test_unique_hardware_objectives():
    seen = {row["id"] for cases in RESEARCH.values() for row in cases}
    for platform, cases in HARDWARE.items():
        assert len(cases) == len(LAB_BASELINE[platform]) >= 6
        assert set(LAB_BASELINE[platform]) == {row["id"] for row in cases}
        assert len(cases) == len({row["native"].strip() for row in cases})
        for row in cases:
            assert row["id"] not in seen
            seen.add(row["id"])


@pytest.mark.parametrize(
    "name,problem",
    [("iosxe_sdwan-address-client", "Invalid"), ("iosxe-sdwan-address-client", "Duplicate")],
)
def test_bad_ids_fail_before_replacing_any_baseline(tmp_path, monkeypatch, name, problem):
    from tools import syntax_baseline

    monkeypatch.setattr(syntax_baseline, "PLATFORMS", ("iosxe_sdwan",))
    for collection, ident in (("research", "iosxe-sdwan-address-client"), ("hardware", name)):
        folder = tmp_path / collection
        folder.mkdir()
        (folder / "iosxe_sdwan.json").write_text(
            json.dumps([{"id": ident, "native": "hostname BRANCH"}])
        )
    with pytest.raises(ValueError, match=problem + " fixture ID"):
        syntax_baseline.generate(tmp_path)
    assert not (tmp_path / "baseline").exists()
    assert not (tmp_path / "hardware-baseline").exists()
