import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


@pytest.mark.parametrize(
    ("source", "target", "text"),
    [
        ("nxos", "iosxe", "ntp server 192.0.2.2 use-vrf management"),
        ("ios", "sonic", "ntp server 192.0.2.2 prefer"),
        ("ios", "vyos", "ntp server 192.0.2.2 version 4 prefer"),
        ("sonic", "eos", '{"NTP_SERVER":{"192.0.2.2":{"admin_state":"down"}}}'),
    ],
)
def test_lossy_time_server_conversion(source, target, text):
    with pytest.raises(ConfigError):
        translate(target, parse(source, text))


@pytest.mark.parametrize(
    ("platform", "bad"),
    [
        ("nxos", "ntp server 192.0.2.1 use-vrf red\nntp server 192.0.2.1 use-vrf blue"),
        ("ios", "ntp server 192.0.2.1 version 5"),
        ("iosxe", "ntp server 192.0.2.1 unknown"),
        ("sonic", '{"NTP_SERVER":{"192.0.2.1":{"server_address":"192.0.2.2"}}}'),
        ("sonic", '{"NTP_SERVER":{"192.0.2.1":{"version":"7"}}}'),
    ],
)
def test_reject_ambiguous_time_servers(platform, bad):
    with pytest.raises(ConfigError):
        parse(platform, bad)


def test_options_must_reference_time_server():
    doc = parse("iosxe", "ntp server 192.0.2.1 prefer")
    doc[ROOT]["system"]["config"]["ntp-server"] = ["192.0.2.2"]
    with pytest.raises(ConfigError):
        validate(doc)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxr", "nxos", "eos", "vyos"])
def test_ntp_preferred_server_conversion(platform):
    model = parse("iosxe", "ntp server 192.0.2.1 prefer\nntp server 192.0.2.2")
    assert parse(platform, translate(platform, model)) == model
