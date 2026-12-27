import pytest

from opennv_rosetta import ConfigError, parse, parse_xr_session, translate


def test_one_iosxr_commit_is_separate_from_the_model():
    text = "interface Loopback10\r\n description lab\r\n commit\r\n"
    with pytest.raises(ConfigError):
        parse("iosxr", text)
    result = parse_xr_session(text)
    assert result.boundary == " commit\r\n"
    assert translate("iosxr", result.candidate) == "interface Loopback10\n description lab\n!\n"


@pytest.mark.parametrize(
    "text",
    [
        "commit",
        "hostname lab",
        "hostname lab\ncommit replace",
        "hostname lab\ncommit confirmed 60",
        "hostname lab\ncommit\ncommit",
        "hostname lab\nend\ncommit",
        "rollback configuration last 1\ncommit",
        "hostname one\ncommit\nhostname two\ncommit",
        "unknown data\ncommit",
    ],
)
def test_reject_unknown_or_multiple_transactions(text):
    with pytest.raises(ConfigError):
        parse_xr_session(text)
