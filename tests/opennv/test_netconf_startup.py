"""Keep NETCONF storage, availability and request evidence separate."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab.sonic.netconf_schema import CASES
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.netconf_readback import check_readback

REPO = Path(__file__).parents[2]
FIXTURES = REPO / "fixtures"
XML = FIXTURES / "netconf"


def test_six_netconf_startup_variants_round_trip_and_require_service_review():
    plan = json.loads((REPO / "lab/sonic/campaign-netconf-startup-6.json").read_bytes())
    captures = FIXTURES / "captures/sonic/campaigns" / plan["campaign_id"]
    manifest = json.loads((captures / "manifest.json").read_bytes())
    inputs = {
        row["id"]: row["native"]
        for row in json.loads((FIXTURES / "research/sonic.json").read_bytes())
    }
    assert manifest["passed"] == 6 and manifest["failed"] == 0
    assert [case["case_id"] for case in manifest["cases"]] == plan["source_fixture_ids"]
    for case in manifest["cases"]:
        key = case["case_id"]
        saved = json.loads((captures / f"{key}.json").read_bytes())
        raw = inputs[key]
        assert (
            hashlib.sha256(raw.encode()).hexdigest()
            == saved["input_sha256"]
            == case["input_sha256"]
        )
        assert saved["artifact"]["config_id"] == plan["image_config_id"]
        assert saved["status"] == case["status"] == "passed"
        observed = saved["sanitized_readback_config"]
        assert json.loads(translate("sonic", parse("sonic", raw))) == observed == json.loads(raw)
        result = check_device("sonic", raw, readback=json.dumps(observed))
        assert result.candidate.round_trip and not result.passed_offline_checks
        assert (
            "sonic-netconf-optional-build-and-capabilities-review-required"
            in result.candidate.issues
        )


def test_unmodeled_proposal_is_not_treated_as_verified_configuration():
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(CASES["netconf-server-default-port-proposal"]))


def test_cli_distinguishes_success_mismatch_and_invalid_reply(tmp_path, monkeypatch, capsys):
    reply = tmp_path / "reply.xml"
    argv = [
        "rosetta",
        "check-netconf-read",
        "eos",
        XML / "eos.cfg",
        "--hello",
        XML / "hello.xml",
        "--request",
        XML / "request.xml",
        "--reply",
        reply,
    ]
    monkeypatch.setattr(sys, "argv", list(map(str, argv)))
    template = (XML / "reply.xml").read_text()
    reply.write_text(template)
    main()
    assert json.loads(capsys.readouterr().out)["passed"]
    reply.write_text(template.replace("LAB-UPLINK", "PRIVATE-VALUE"))
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    output = capsys.readouterr()
    assert not json.loads(output.out)["passed"]
    assert "PRIVATE-VALUE" not in output.out + output.err
    for bad in ("<PRIVATE-VALUE>", "X" * 1048577):
        reply.write_text(bad)
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 2
        assert "PRIVATE-VALUE" not in capsys.readouterr().err


@pytest.mark.parametrize(
    "doc,old,new",
    [
        ("hello", "101", "4294967296"),
        ("request", "<interfaces ", "<sonic-port "),
        ("request", "<interfaces ", "unexpected<interfaces "),
        ("request", "<description/>", "<name/><description/>"),
        ("reply", "</config>", "<enabled>true</enabled></config>"),
        ("reply", "</interfaces>", "</interfaces>unexpected"),
    ],
)
def test_wrong_namespace_or_unrequested_data_rejected(doc, old, new):
    parts = {name: (XML / f"{name}.xml").read_text() for name in ("hello", "request", "reply")}
    parts[doc] = parts[doc].replace(old, new)
    if old == "<interfaces " and new.startswith("<sonic"):
        parts[doc] = parts[doc].replace("</interfaces>", "</sonic-port>")
    with pytest.raises(ConfigError):
        check_readback("eos", (XML / "eos.cfg").read_text(), **parts)


def test_sonic_port_speed_and_admin_status_use_distinct_native_values():
    native = '{"PORT":{"Ethernet1":{"speed":"25000","admin_status":"up"}}}'
    hello = (XML / "hello.xml").read_text()
    request = (
        (XML / "sonic-request.xml").read_text().replace("<description/>", "<speed/><admin_status/>")
    )
    reply = (
        (XML / "sonic-reply.xml")
        .read_text()
        .replace(
            "<description>LAB-UPLINK</description>",
            "<speed>25000</speed><admin_status>up</admin_status>",
        )
    )
    assert check_readback("sonic", native, hello, request, reply)["passed"]
    result = check_readback("sonic", native, hello, request, reply.replace("25000", "10000"))
    assert result["issues"] == [{"code": "value_mismatch", "leaf": "speed"}]
