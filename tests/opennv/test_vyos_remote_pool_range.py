from __future__ import annotations

import pytest

from opennv_rosetta import ConfigError, merge, parse, translate, validate


def _pool(name: str, path: str, address: str, server: str | None = None) -> str:
    line = f"set vpn ipsec remote-access pool {name} {path} '{address}'"
    if server:
        line += f"\nset vpn ipsec remote-access pool {name} name-server '{server}'"
    return line


@pytest.mark.parametrize(
    "source,expected",
    [
        (
            _pool("R4", "range start", "203.0.113.10")
            + "\n"
            + _pool("R4", "range stop", "203.0.113.40"),
            ("203.0.113.10", "203.0.113.40", "ipv4"),
        ),
        (
            _pool("R6", "range stop", "2001:db8:200::40")
            + "\n"
            + _pool("R6", "range start", "2001:db8:200::10"),
            ("2001:db8:200::10", "2001:db8:200::40", "ipv6"),
        ),
    ],
)
def test_range_pools_parse_render_and_round_trip(source, expected):
    model = parse("vyos", source)
    pool = model["opennv-rosetta:device"]["vyos-edge-services"]["ipsec-remote-access"]["pool"][0]
    assert (pool["start"], pool["stop"], pool["family"]) == expected
    rendered = translate("vyos", model)
    assert "range start" in rendered and "range stop" in rendered
    assert parse("vyos", rendered) == model


def test_standalone_pools_preserve_dns_and_require_review_for_merge_changes():
    source = "\n".join(
        [
            _pool("CLIENT-4", "prefix", "198.51.100.0/25", "192.0.2.53"),
            _pool("CLIENT-6", "prefix", "2001:db8:100::/64", "2001:db8::53"),
            _pool("RANGE-4", "range start", "203.0.113.10"),
            _pool("RANGE-4", "range stop", "203.0.113.40"),
            _pool("RANGE-6", "range start", "2001:db8:200::10"),
            _pool("RANGE-6", "range stop", "2001:db8:200::40"),
        ]
    )
    model = parse("vyos", source)
    pools = model["opennv-rosetta:device"]["vyos-edge-services"]["ipsec-remote-access"]["pool"]
    assert len(pools) == 4
    assert pools[0]["name-server"] == ["192.0.2.53"]
    assert pools[1]["name-server"] == ["2001:db8::53"]
    assert parse("vyos", translate("vyos", model)) == model
    validate(model)
    original = parse("vyos", _pool("CLIENT-4", "prefix", "198.51.100.0/25"))
    addition = parse(
        "vyos",
        _pool("RANGE-4", "range start", "203.0.113.10")
        + "\n"
        + _pool("RANGE-4", "range stop", "203.0.113.40"),
    )
    with pytest.raises(ConfigError, match="Review changes to vyos-edge-services as a unit"):
        merge(addition, original)
    assert merge(original, original) == original


@pytest.mark.parametrize(
    "source",
    [
        _pool("R", "range start", "203.0.113.10"),
        _pool("R", "range stop", "203.0.113.40"),
        _pool("R", "range start", "2001:db8::40") + "\n" + _pool("R", "range stop", "2001:db8::10"),
        _pool("R", "range start", "203.0.113.10") + "\n" + _pool("R", "range stop", "2001:db8::10"),
        _pool("R", "range start", "203.0.113.10")
        + "\n"
        + _pool("R", "range stop", "203.0.113.40")
        + "\n"
        + _pool("R", "prefix", "203.0.113.0/24"),
        _pool("A", "range start", "203.0.113.10")
        + "\n"
        + _pool("A", "range stop", "203.0.113.40")
        + "\n"
        + _pool("B", "prefix", "203.0.113.32/28"),
        _pool("A", "range start", "203.0.113.10")
        + "\n"
        + _pool("A", "range stop", "203.0.113.40")
        + "\n"
        + _pool("B", "range start", "203.0.113.40")
        + "\n"
        + _pool("B", "range stop", "203.0.113.50"),
        _pool("R", "range start", "203.0.113.10%eth0")
        + "\n"
        + _pool("R", "range stop", "203.0.113.40"),
    ],
)
def test_invalid_range_pools_are_rejected(source):
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_one_address_adjacent_to_prefix_and_pool_only_review():
    from opennv_rosetta import check_device

    single = "\n".join(
        [
            _pool("A", "range stop", "203.0.113.32"),
            _pool("A", "range start", "203.0.113.32"),
            _pool("B", "prefix", "203.0.113.0/27"),
        ]
    )
    model = parse("vyos", single)
    assert parse("vyos", translate("vyos", model)) == model
    remote = model["opennv-rosetta:device"]["vyos-edge-services"]["ipsec-remote-access"]
    assert "connection" not in remote
    report = check_device("vyos", single, readback=single)
    assert "vyos-remote-access-pool-only" in report.candidate.issues
    assert not report.passed_offline_checks


@pytest.mark.parametrize("version", [4, 6])
def test_range_can_supply_a_named_certificate_connection(version):
    import json
    from pathlib import Path

    from opennv_rosetta import ROOT, check_device

    cases = json.loads((Path(__file__).parents[2] / "fixtures/typed/vyos.json").read_bytes())
    model = next(c["expected"] for c in cases if c["id"] == f"x509vpn-ipv{version}")
    remote = model[ROOT]["vyos-edge-services"]["ipsec-remote-access"]
    pool = remote["pool"][0]
    del pool["prefix"]
    prefix = "198.51.100." if version == 4 else "2001:db8:100::"
    pool.update(start=prefix + "10", stop=prefix + "40")
    text = translate("vyos", model)
    assert parse("vyos", text) == model
    assert "vyos-remote-access-pool-only" not in check_device("vyos", text).candidate.issues
    del pool["stop"]
    with pytest.raises(ConfigError):
        validate(model)
