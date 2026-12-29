import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate

BASE = (
    "feature isis\nrouter isis LAB\n net 49.0001.0000.0000.0002.00\n address-family ipv4 unicast\n"
)


def round_trip(settings):
    candidate = parse("nxos", BASE + settings)
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate
    return candidate["opennv-rosetta:device"]["routing"]["isis-process"][0], rendered


@pytest.mark.parametrize("paths", [1, 4, 64])
def test_nxos_isis_maximum_paths_round_trip(paths):
    process, rendered = round_trip(f" maximum-paths {paths}\n")
    assert process["nxos-maximum-paths"] == paths
    assert f"maximum-paths {paths}" in rendered


@pytest.mark.parametrize("paths", [0, 65, 999])
def test_nxos_isis_maximum_paths_rejects_out_of_range(paths):
    with pytest.raises(ConfigError, match="maximum-paths"):
        parse("nxos", BASE + f" maximum-paths {paths}\n")


@pytest.mark.parametrize(
    ("native", "expected"),
    [
        (
            " set-overload-bit on-startup wait-for bgp 64512\n",
            {"nxos-overload-wait-for-bgp-as": 64512},
        ),
        (
            " set-overload-bit on-startup wait-for bgp 4294967295 suppress\n",
            {"nxos-overload-wait-for-bgp-as": 4294967295, "nxos-overload-suppress": "all"},
        ),
        (
            " set-overload-bit on-startup wait-for bgp 64512 suppress interlevel\n",
            {"nxos-overload-wait-for-bgp-as": 64512, "nxos-overload-suppress": "interlevel"},
        ),
        (" set-overload-bit always suppress external\n", {"nxos-overload-suppress": "external"}),
    ],
)
def test_nxos_isis_overload_extensions_round_trip(native, expected):
    process, rendered = round_trip(native)
    assert process["overload-mode"] == ("always" if "always" in native else "on-startup")
    for key, value in expected.items():
        assert process[key] == value
    assert native.strip() in rendered


@pytest.mark.parametrize(
    "native",
    [
        " set-overload-bit on-startup wait-for bgp 0\n",
        " set-overload-bit on-startup wait-for bgp 4294967296\n",
        " set-overload-bit on-startup wait-for bgp 64512 suppress bogus\n",
        " set-overload-bit on-startup 60 wait-for bgp 64512\n",
        " set-overload-bit on-startup\n",
    ],
)
def test_nxos_isis_overload_extensions_reject_invalid_or_ambiguous_forms(native):
    with pytest.raises(ConfigError):
        parse("nxos", BASE + native)
