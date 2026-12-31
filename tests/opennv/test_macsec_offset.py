import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate


@pytest.mark.parametrize("os,header", [("nxos", "macsec policy P"), ("iosxr", "macsec-policy P")])
@pytest.mark.parametrize("offset", [0, 30, 50])
def test_confidentiality_offset_roundtrip(os, header, offset):
    doc = parse(os, f"{header}\n conf-offset CONF-OFFSET-{offset}")
    config = doc[ROOT]["macsec"]["policy"][0]["config"]
    assert config["confidentiality-offset-bytes"] == offset
    assert "confidentiality-offset" not in config
    assert parse(os, translate(os, doc)) == doc
    assert parse("nxos", translate("nxos", doc)) == doc
    assert parse("iosxr", translate("iosxr", doc)) == doc


@pytest.mark.parametrize("offset", ["10", "20", "40", "60", "-1", "LAB_SECRET"])
@pytest.mark.parametrize("os,header", [("nxos", "macsec policy P"), ("iosxr", "macsec-policy P")])
def test_invalid_offsets_reject_without_echoing_value(os, header, offset):
    with pytest.raises(ConfigError) as exc:
        parse(os, f"{header}\n conf-offset CONF-OFFSET-{offset}")
    assert "LAB_SECRET" not in str(exc.value)


@pytest.mark.parametrize(
    "os,header",
    [("ios", "mka policy P"), ("iosxe", "mka policy P"), ("eos", "mac security\n profile P")],
)
def test_offset_rejected_on_other_os(os, header):
    with pytest.raises(ConfigError):
        parse(os, f"{header}\n conf-offset CONF-OFFSET-30")


@pytest.mark.parametrize(
    "os,header,commands",
    [
        (
            "nxos",
            "macsec policy P",
            [
                "conf-offset CONF-OFFSET-30\n conf-offset CONF-OFFSET-50",
                "conf-offset CONF-OFFSET-30\n confidentiality-offset",
            ],
        ),
        (
            "iosxr",
            "macsec-policy P",
            [
                "conf-offset CONF-OFFSET-30\n conf-offset CONF-OFFSET-50",
                "vlan-tags-in-clear 1\n vlan-tags-in-clear 2",
                "allow lldp-in-clear\n no allow lldp-in-clear",
            ],
        ),
    ],
)
def test_conflicting_or_mixed_policy_values_reject(os, header, commands):
    for body in commands:
        with pytest.raises(ConfigError):
            parse(os, f"{header}\n {body}")


@pytest.mark.parametrize(
    "os,header,body",
    [
        ("nxos", "macsec policy P", "conf-offset"),
        ("iosxr", "macsec-policy P", "conf-offset"),
        ("iosxr", "macsec-policy P", "vlan-tags-in-clear"),
        ("iosxr", "macsec-policy P", "allow"),
    ],
)
def test_missing_policy_values_reject(os, header, body):
    with pytest.raises(ConfigError):
        parse(os, f"{header}\n {body}")


@pytest.mark.parametrize(
    "command",
    [
        "vlan-tags-in-clear 1",
        "vlan-tags-in-clear 2",
        "allow lacp-in-clear",
        "allow pause-frames-in-clear",
        "allow lldp-in-clear",
    ],
)
def test_iosxr_clear_controls_roundtrip(command):
    doc = parse("iosxr", f"macsec-policy P\n {command}")
    config = doc[ROOT]["macsec"]["policy"][0]["config"]
    key = (
        "xr-vlan-tags-in-clear" if command.startswith("vlan-") else "xr-allow-" + command.split()[1]
    )
    assert config[key] == (int(command.rsplit(" ", 1)[1]) if command.startswith("vlan-") else True)
    assert parse("iosxr", translate("iosxr", doc)) == doc


@pytest.mark.parametrize(
    "body",
    [
        "vlan-tags-in-clear 0",
        "vlan-tags-in-clear 3",
        "allow lldp-in-clear false",
        "no allow lacp-in-clear",
    ],
)
def test_invalid_iosxr_clear_controls_reject(body):
    with pytest.raises(ConfigError):
        parse("iosxr", f"macsec-policy P\n {body}")


def test_invalid_typed_offset_and_merge_fail_closed():
    doc = parse("nxos", "macsec policy P\n conf-offset CONF-OFFSET-30")
    doc[ROOT]["macsec"]["policy"][0]["config"]["confidentiality-offset-bytes"] = 31
    with pytest.raises(ConfigError):
        translate("nxos", doc)
    with pytest.raises(ConfigError):
        merge(doc, parse("iosxr", "macsec-policy P\n conf-offset CONF-OFFSET-50"))


@pytest.mark.parametrize("flag", [False, True])
def test_managed_flag_and_numeric_offset_cannot_coexist(flag):
    doc = parse("nxos", "macsec policy P\n conf-offset CONF-OFFSET-0")
    doc[ROOT]["macsec"]["policy"][0]["config"]["confidentiality-offset"] = flag
    with pytest.raises(ConfigError):
        merge(doc, doc)
