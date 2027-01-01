"""Exercise profile-specific OSPFv2 path ceilings and preserve named VRF scope."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import merge, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.ospf import PATH_LIMITS


def config(os, n):
    cmd = PATH_LIMITS[os][0]
    start = "set protocols ospf " if os == "vyos" else "router ospf 27\n "
    return f"{start}{cmd} {n}\n"


def row(model):
    return model[ROOT]["routing"]["ospfv2-process"][0]


@pytest.mark.parametrize(
    "os,cap", [("ios", 16), ("iosxe", 32), ("nxos", 16), ("iosxr", 64), ("eos", 128), ("vyos", 64)]
)
def test_documented_path_limits_do_not_imply_hardware_or_cross_platform_support(os, cap):
    for n in (1, 4, cap):
        native = config(os, n)
        model = parse(os, native)
        assert row(model)["path-limit"] == {"profile": os, "maximum-paths": n}
        assert parse(os, translate(os, model)) == model
        assert (
            f"{os}-ospf-platform-path-limit-review-required"
            in check_device(os, native).candidate.issues
        )
        with pytest.raises(ConfigError):
            to_openconfig(model, platform=os)
    for other in (set(PATH_LIMITS) | {"iosxe_sdwan", "sonic"}) - {os}:
        with pytest.raises(ConfigError):
            translate(other, model)
    for n in (0, -1, cap + 1, "01", "4.0", "2 extra"):
        with pytest.raises(ConfigError):
            parse(os, config(os, n))
    for n in (True, 0, cap + 1):
        row(model)["path-limit"]["maximum-paths"] = n
        with pytest.raises(ConfigError):
            validate(model)


@pytest.mark.parametrize("os", ["nxos", "iosxr"])
def test_vrf_limits_do_not_overwrite_each_other_or_global(os):
    cmd = PATH_LIMITS[os][0]
    raw = (
        f"router ospf CORE\n {cmd} 8\n vrf EDGE\n  router-id 192.0.2.27\n  {cmd} 1\n"
        f" vrf WAN\n  {cmd} 4\n"
    )
    original = parse(os, raw)
    change = parse(os, f"router ospf CORE\n vrf WAN\n  {cmd} 2\n")
    model = merge(change, original)
    assert parse(os, translate(os, model)) == model
    assert row(model)["path-limit"]["maximum-paths"] == 8
    contexts = {r["name"]: r for r in row(model)["ospf-path-vrf"]}
    assert contexts["EDGE"]["router-id"] == "192.0.2.27"
    assert [contexts[k]["path-limit"]["maximum-paths"] for k in ("EDGE", "WAN")] == [1, 2]
    contexts["WAN"]["path-limit"]["profile"] = "iosxr" if os == "nxos" else "nxos"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "os,text",
    [
        ("iosxe_sdwan", "router ospf 27 vrf RED\n maximum-paths 2"),
        ("iosxe_sdwan", "router ospf 27\n maximum paths 2"),
        ("nxos", "router ospf LAB\n maximum paths 2"),
        ("iosxr", "router ospf LAB\n maximum-paths 2"),
        ("ios", "router ospf 1\n maximum paths 4"),
        ("iosxe", "router ospf 1\n maximum paths 4\n maximum-paths 2"),
        ("eos", "router ospf 1\n maximum-paths 2\n maximum-paths 3"),
        ("nxos", "router ospf LAB\n vrf A\n  router-id 192.0.2.1"),
        ("nxos", "router ospf LAB\n vrf A\n  maximum-paths 1\n vrf A\n  maximum-paths 2"),
        ("iosxr", "router ospf CORE\n vrf B\n  maximum paths 3\n  maximum paths 4"),
        ("vyos", "set protocols ospf parameters maximum-paths 4"),
        ("vyos", "set protocols ospf maximum-paths 4\nset protocols ospf maximum-paths 5"),
    ],
)
def test_unqualified_duplicate_and_wrong_dialect_rejected(os, text):
    with pytest.raises(ConfigError):
        parse(os, text + "\n")
