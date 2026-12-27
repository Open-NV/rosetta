"""Native BGP prefix limits and iBGP reflection retain their command scopes."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, parse, translate

BASE = Path(__file__).parents[2]
CASES = [
    (p, c)
    for p in PLATFORMS
    for c in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
    if c["feature"] in {"prefix-limits", "route-reflection"}
]
PARTIAL = {"iosxe-bgp-prefix-limit", "iosxr-bgp-max-prefix"}


@pytest.mark.parametrize("p,case", CASES, ids=[c["id"] for p, c in CASES])
def test_bgp_limits(p, case):
    if case["id"] in PARTIAL:
        with pytest.raises(ConfigError):
            parse(p, case["native"])
        return
    model = parse(p, case["native"])
    rendered = translate(p, model)
    assert parse(p, rendered) == model
    if p == "sonic":
        assert json.loads(rendered) == json.loads(case["native"])
    else:
        original = [
            line.strip().replace("'", "")
            for line in case["native"].splitlines()
            if "maximum-" in line or "route-reflector-client" in line
        ]
        assert original and all(
            item in [line.strip() for line in rendered.splitlines()] for item in original
        )


def test_scope_and_units():
    cli = "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 maximum-prefix 800 80 restart 5\n"
    model = parse("ios", cli)
    options = model[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["peer-controls"]
    assert options["restart-minutes"] == 5
    for target in ("eos", "iosxe_sdwan", "nxos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)
    options["restart-seconds"] = options.pop("restart-minutes")
    with pytest.raises(ConfigError):
        translate("ios", model)


@pytest.mark.parametrize(
    "line",
    [
        "maximum-prefix 0",
        "maximum-prefix 01",
        "maximum-prefix 10 0",
        "maximum-prefix 10 101",
        "maximum-prefix 10 restart 0",
        "maximum-prefix 10 restart 65536",
        "maximum-prefix 10 restart 2 warning-only",
        "maximum-prefix 1 75 warning-only extra",
        "maximum-routes 500",
        "route-reflector-client",
        "maximum-prefix 10\n neighbor 192.0.2.2 maximum-prefix 10",
    ],
)
def test_bad_ios_controls(line):
    with pytest.raises(ConfigError):
        parse(
            "ios",
            "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 "
            + line
            + "\n",
        )


@pytest.mark.parametrize(
    "os,source",
    [
        (
            "iosxe_sdwan",
            "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n address-family ipv4\n  neighbor 192.0.2.1 maximum-prefix 500 warning-only",
        ),
        (
            "nxos",
            "router bgp 64512\n neighbor 192.0.2.1\n  remote-as 64513\n  address-family ipv4 unicast\n   maximum-prefix 300001",
        ),
        (
            "iosxr",
            "router bgp 64512\n neighbor 192.0.2.1\n  remote-as 64513\n  address-family ipv4 unicast\n   route-reflector-client",
        ),
        (
            "eos",
            "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n neighbor 192.0.2.1 maximum-routes 4294967295",
        ),
        (
            "vyos",
            "set protocols bgp system-as 64512\nset protocols bgp neighbor 192.0.2.2 address-family ipv4-unicast maximum-prefix 2",
        ),
        (
            "sonic",
            '{"BGP_GLOBALS":{"default":{"local_asn":"64512"}},"BGP_NEIGHBOR_AF":{"default|192.0.2.1|ipv4_unicast":{"admin_status":"up","rrclient":"true"}}}',
        ),
    ],
)
def test_reject_wrong_scope_or_missing_session(os, source):
    with pytest.raises(ConfigError):
        parse(os, source + "\n")


def test_live_peer_policy_bindings_preserve_direction():
    commands = (BASE / "fixtures/captures/eos/policy/candidate.txt").read_text().splitlines()
    start = commands.index("router bgp 64512")
    config = (
        "\n".join(
            [
                commands[start],
                *(
                    " " + s
                    for s in commands[start + 1 :]
                    if s.startswith("neighbor ") and " activate" not in s
                ),
            ]
        )
        + "\n"
    )
    candidate = parse("eos", config)
    controls = candidate[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["peer-controls"]
    assert controls["route-map-in"] == "LAB-PEER-IN" and controls["route-map-out"] == "LAB-EOS-OUT"
    assert parse("eos", translate("eos", candidate)) == candidate
