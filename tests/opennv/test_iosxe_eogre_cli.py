"""Independent expected IOS XE EoGRE models for service-provider tunnel examples."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, cli, parse, translate
from opennv_rosetta import iosxe_eogre as eogre

FIXTURE = Path(__file__).parents[2] / "fixtures/supplements/iosxe-eogre.json"


@pytest.mark.parametrize(
    "row",
    json.loads(FIXTURE.read_text())["cases"],
    ids=lambda r: r["id"],
)
def test_eogre_expected_model_and_cli_round_trip(row, tmp_path, monkeypatch, capsys):
    device = parse("iosxe", row["native"])
    (interface,) = device[ROOT]["interfaces"]["interface"]
    assert "ip-tunnel" not in interface["config"]
    assert eogre.from_interface(interface["config"]) == row["expected"]
    assert translate("iosxe", device) == row["native"] + "!\n"
    assert parse("iosxe", translate("iosxe", device)) == device
    assert eogre.parse(row["native"]) == row["expected"]
    source = tmp_path / "tunnel.cfg"
    source.write_text(row["native"])
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse-iosxe-eogre", str(source)])
    cli.main()
    result = capsys.readouterr()
    assert not result.err and json.loads(result.out) == row["expected"]
    source.write_text(result.out)
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate-iosxe-eogre", str(source)])
    cli.main()
    output = capsys.readouterr()
    assert not output.err
    assert output.out == row["native"]
    assert eogre.parse(output.out) == row["expected"]


@pytest.mark.parametrize("action", ["parse-iosxe-eogre", "translate-iosxe-eogre"])
@pytest.mark.parametrize(
    "bad", [b"PRIVATE-TOKEN", b"\xffPRIVATE-TOKEN", b"PRIVATE-TOKEN" + b"x" * 65536]
)
def test_eogre_cli_errors_are_bounded(action, bad, tmp_path, monkeypatch, capsys):
    path = tmp_path / "bad.cfg"
    path.write_bytes(bad)
    monkeypatch.setattr(sys, "argv", ["rosetta", action, str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "PRIVATE-TOKEN" not in result.err


def test_iosxe_ipv6_readback_spelling_does_not_change_the_endpoint():
    case = next(
        r
        for r in json.loads(FIXTURE.read_text())["cases"]
        if "ipv6-literal-static-implicit" in r["id"]
    )
    for form in ("2001:DB8:1::18", "2001:0DB8:0001:0000:0000:0000:0000:0018"):
        assert eogre.parse(case["native"].replace("2001:db8:1::18", form)) == case["expected"]


@pytest.mark.parametrize("tid,key,vlan", [(1, 1, 1), (65535, 4294967295, 4094), (71, 17, 301)])
def test_tunnel_identifiers_have_independent_bounds(tid, key, vlan):
    case = json.loads(FIXTURE.read_text())["cases"][0]
    candidate = case["expected"]
    candidate[eogre.ROOT].update({"tunnel-id": tid, "tunnel-key": key, "vlan-id": vlan})
    assert eogre.parse(eogre.render(candidate)) == candidate


@pytest.mark.parametrize(
    "field, bad",
    [
        ("tunnel-key", 0),
        ("tunnel-key", 4294967296),
        ("tunnel-id", 0),
        ("tunnel-id", 65536),
        ("vlan-id", 0),
        ("vlan-id", 4095),
    ],
)
def test_invalid_model_boundaries(field, bad):
    candidate = json.loads(FIXTURE.read_text())["cases"][0]["expected"]
    candidate[eogre.ROOT][field] = bad
    with pytest.raises(ConfigError):
        eogre.render(candidate)


def test_supplemental_cross_product_checks():
    from tools.eogre_variants import check

    report = check([*range(1, 17), 4094])
    assert report["checks"] == 85
    assert report["round_trips"] == 34
    assert report["rejected"] == 51
    assert len(report["by_form"]) == 5
    assert all(count == 17 for count in report["by_form"].values())
    with pytest.raises(ValueError):
        check([True])
