import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_host import (
    RadiusNssConfig,
    RadiusPrivilegeMapping,
    ZtpServiceConfig,
    parse_radius_nss,
    parse_ztp_cfg,
    render_radius_nss,
    render_ztp_cfg,
    validate_radius_nss,
    validate_ztp_cfg,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "host" / "sonic"


def _fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_synthetic_host_file_fixtures_parse_and_round_trip():
    radius = _fixture("radius-nss.json")
    ztp = _fixture("ztp-service.json")
    assert radius["file"] == "/etc/radius_nss.conf"
    assert parse_radius_nss(radius["contents"]) == parse_radius_nss(
        render_radius_nss(parse_radius_nss(radius["contents"]))
    )
    assert ztp["file"] == "/host/ztp/ztp_cfg.json"
    parsed_ztp = parse_ztp_cfg(ztp["contents"])
    assert parsed_ztp == ZtpServiceConfig(feat_inband=False)
    assert parse_ztp_cfg(render_ztp_cfg(parsed_ztp)) == parsed_ztp


def test_radius_nss_rejects_unknown_fields_and_bad_line_shapes():
    for text in (
        "user_priv=15;pw_info=lab;gid=1000;group=docker;shell=/bin/sh;token=x\n",
        "user_priv=15;pw_info=lab;gid=1000;group=docker\n",
        "user_priv=15;user_priv=1;gid=1000;group=docker;shell=/bin/sh\n",
        " user_priv=15;pw_info=lab;gid=1000;group=docker;shell=/bin/sh\n",
        "user_priv=16;pw_info=lab;gid=1000;group=docker;shell=/bin/sh\n",
        "user_priv=0;pw_info=lab;gid=1000;group=docker;shell=/bin/sh\n",
        "user_priv=15;pw_info=lab;gid=0;group=docker;shell=/bin/sh\n",
        "user_priv=15;pw_info=lab;gid=1000;group=docker;shell=relative-shell\n",
        "user_priv=15;pw_info=lab;gid=1000;group=docker,,admin;shell=/bin/sh\n",
        "\n",
    ):
        with pytest.raises(ConfigError):
            parse_radius_nss(text)


def test_radius_nss_rejects_duplicate_privilege_levels():
    text = (
        "user_priv=15;pw_info=lab_admin;gid=1000;group=admin;shell=/bin/sh\n"
        "user_priv=15;pw_info=lab_operator;gid=1001;group=docker;shell=/bin/sh\n"
    )
    with pytest.raises(ConfigError):
        parse_radius_nss(text)


@pytest.mark.parametrize(
    "mapping",
    [
        RadiusPrivilegeMapping(0, "lab", 1000, ("docker",), "/bin/sh"),
        RadiusPrivilegeMapping(16, "lab", 1000, ("docker",), "/bin/sh"),
        RadiusPrivilegeMapping(7, "bad user", 1000, ("docker",), "/bin/sh"),
        RadiusPrivilegeMapping(7, "lab", -1, ("docker",), "/bin/sh"),
        RadiusPrivilegeMapping(7, "lab", 1000, (), "/bin/sh"),
        RadiusPrivilegeMapping(7, "lab", 1000, ("docker", "docker"), "/bin/sh"),
        RadiusPrivilegeMapping(7, "lab", 1000, ("docker",), "/bin/../sh"),
    ],
)
def test_radius_nss_typed_boundaries(mapping):
    with pytest.raises(ConfigError):
        validate_radius_nss(RadiusNssConfig((mapping,)))


def test_ztp_cfg_rejects_unknown_shape_and_non_boolean_flag():
    for text in (
        '{"feat-inband":"false"}',
        '{"feat-inband":false,"logging-level":"DEBUG"}',
        '{"ztp":{"feat-inband":false}}',
        '{"feat-inband":false,"feat-inband":true}',
        '{"feat-inband":NaN}',
        "[]",
    ):
        with pytest.raises(ConfigError):
            parse_ztp_cfg(text)


def test_ztp_typed_value_requires_real_boolean():
    with pytest.raises(ConfigError):
        validate_ztp_cfg(ZtpServiceConfig(0))
