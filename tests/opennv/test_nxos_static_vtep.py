import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate

NATIVE = (
    "feature nv overlay\n"
    "interface nve1\n"
    " source-interface loopback1\n"
    " member vni 50120\n"
    "  ingress-replication protocol static\n"
    "   peer-ip 192.0.2.10\n"
    "   peer-ip 192.0.2.11\n"
)


def test_static_vtep_peers_parse_and_translate_from_root():
    candidate = parse("nxos", NATIVE)
    rendered = translate("nxos", candidate)
    nve = candidate["opennv-rosetta:device"]["cisco-nve"]["nve-interface"][0]
    assert "host-reachability" not in nve
    assert nve["member-vni"] == [
        {
            "vni": 50120,
            "replication": "ingress-static",
            "peer-ip": ["192.0.2.10", "192.0.2.11"],
        }
    ]
    assert "host-reachability protocol bgp" not in rendered
    assert (
        "  ingress-replication protocol static\n   peer-ip 192.0.2.10\n   peer-ip 192.0.2.11\n"
        in rendered
    )
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize(
    "native",
    [
        NATIVE.replace("   peer-ip 192.0.2.10\n   peer-ip 192.0.2.11\n", ""),
        NATIVE + "   peer-ip 192.0.2.10\n",
        NATIVE.replace("192.0.2.10", "2001:db8::10"),
        NATIVE.replace("192.0.2.10", "192.0.2.999"),
        NATIVE.replace(" ingress-replication protocol static", " ingress-replication protocol bgp"),
        NATIVE.replace("feature nv overlay\n", ""),
    ],
)
def test_static_vtep_rejects_bad_or_ambiguous_peer_configuration(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_static_and_bgp_vni_replication_cannot_be_mixed_on_one_nve():
    native = NATIVE + (
        " member vni 50121\n  ingress-replication protocol bgp\n host-reachability protocol bgp\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", native)
