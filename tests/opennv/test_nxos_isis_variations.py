import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate

BASE = (
    "feature isis\nrouter isis FABRIC\n"
    " net 49.0001.0000.0000.0002.00\n"
    " is-type level-1-2\n"
    " address-family ipv4 unicast\n"
    "interface Ethernet1/31\n ip router isis FABRIC\n"
)


@pytest.mark.parametrize(
    ("native", "expected"),
    [
        (" isis hello-interval 20\n", {"hello-interval": 20}),
        (" isis hello-interval 20 level-1\n", {"hello-interval-level-1": 20}),
        (" isis hello-interval 65535 level-2\n", {"hello-interval-level-2": 65535}),
        (" isis hello-multiplier 3\n", {"hello-multiplier": 3}),
        (" isis hello-multiplier 20 level-1\n", {"hello-multiplier-level-1": 20}),
        (" isis hello-multiplier 1000 level-2\n", {"hello-multiplier-level-2": 1000}),
        (
            " isis hello-interval 10\n isis hello-interval 5 level-2\n"
            " isis hello-multiplier 3\n isis hello-multiplier 5 level-2\n",
            {
                "hello-interval": 10,
                "hello-interval-level-2": 5,
                "hello-multiplier": 3,
                "hello-multiplier-level-2": 5,
            },
        ),
    ],
)
def test_nxos_isis_ethernet_hello_tuning_round_trips(native, expected):
    candidate = parse("nxos", BASE + native)
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]
    for key, value in expected.items():
        assert row[key] == value
    for line in native.strip().splitlines():
        assert line in rendered


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("isis hello-interval 0", "hello interval"),
        ("isis hello-interval 65536", "hello interval"),
        ("isis hello-multiplier 2", "hello multiplier"),
        ("isis hello-multiplier 1001 level-2", "hello multiplier"),
        ("isis hello-interval 10 level-3", "outside the typed profile"),
    ],
)
def test_nxos_isis_ethernet_hello_tuning_rejects_invalid_values(command, message):
    with pytest.raises(ConfigError, match=message):
        parse("nxos", BASE + f" {command}\n")


def test_nxos_isis_ethernet_hello_tuning_rejects_duplicate_scope_and_other_profiles():
    with pytest.raises(ConfigError, match="Duplicate IS-IS setting"):
        parse("nxos", BASE + " isis hello-interval 10 level-1\n isis hello-interval 20 level-1\n")

    native = BASE + " isis hello-multiplier 4 level-2\n"
    with pytest.raises(ConfigError):
        translate("eos", parse("nxos", native))

    with pytest.raises(ConfigError):
        parse("iosxe", native.replace("feature isis\n", ""))


@pytest.mark.parametrize(
    "command,value", [("isis hello-padding", True), ("no isis hello-padding", False)]
)
def test_nxos_isis_hello_padding_round_trips(command, value):
    candidate = parse("nxos", BASE + f" {command}\n")
    rendered = translate("nxos", candidate)
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]
    assert row["hello-padding"] is value
    assert command in rendered
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize(
    "commands",
    [
        "isis authentication-type md5 level-2\nisis authentication key-chain ISIS-L2 level-2\n",
        "isis authentication-type cleartext level-1\nisis authentication key-chain ISIS-L1 level-1\n",
        "isis authentication-type md5 level-1\nisis authentication key-chain ISIS-L1 level-1\n"
        "isis authentication-check level-1\n",
    ],
)
def test_nxos_isis_hello_authentication_round_trips_as_external_reference(commands):
    native = BASE + " " + commands.replace("\n", "\n ").rstrip() + "\n"
    candidate = parse("nxos", native)
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate
    assert "key-chain" in rendered or "authentication-check" in rendered
    refs = check_references(candidate)
    if "key-chain" in commands:
        assert [item.code for item in refs] == ["isis-external-hello-key-chain"]
        report = check_device("nxos", native, readback=rendered)
        assert "nxos-isis-hello-authentication-keychain-review-required" in report.candidate.issues
        assert not report.passed_offline_checks


@pytest.mark.parametrize(
    "command",
    [
        "isis authentication-type md5",
        "isis authentication key-chain ISIS-L2",
        "isis authentication-type token level-1",
        "isis authentication-check level-3",
        "isis authentication-check",
        "isis hello-padding extra",
    ],
)
def test_nxos_isis_hello_authentication_and_padding_reject_incomplete_or_invalid_cli(command):
    with pytest.raises(ConfigError):
        parse("nxos", BASE + f" {command}\n")


@pytest.mark.parametrize(
    "commands",
    [
        "isis authentication-type md5 level-2\n",
        "isis authentication key-chain ISIS-L2 level-2\n",
    ],
)
def test_nxos_isis_hello_authentication_requires_type_and_keychain_as_a_pair(commands):
    with pytest.raises(ConfigError):
        parse("nxos", BASE + " " + commands.replace("\n", "\n ").rstrip() + "\n")


def test_nxos_isis_hello_authentication_check_requires_matching_authentication():
    native = BASE + " isis authentication-check level-2\n"
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_nxos_interface_metric_yang_and_cli_enforce_documented_maximum():
    with pytest.raises(ConfigError, match="metric outside wide range"):
        parse("nxos", BASE + " isis metric 16777215\n")

    # Direct candidate validation also uses the YANG bound, not only native parsing.
    candidate = parse("nxos", BASE)
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]
    row["metric"] = 16777215
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


@pytest.mark.parametrize(
    ("native", "key", "value"),
    [
        ("isis csnp-interval 1", "csnp-interval", 1),
        ("isis csnp-interval 65535 level-2", "csnp-interval-level-2", 65535),
        ("isis lsp-interval 10", "lsp-interval", 10),
        ("isis lsp-interval 65535", "lsp-interval", 65535),
    ],
)
def test_nxos_isis_csnp_and_lsp_timers_round_trip(native, key, value):
    candidate = parse("nxos", BASE + f" {native}\n")
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate
    row = candidate["opennv-rosetta:device"]["routing"]["isis-process"][0]["interface"][0]
    assert row[key] == value
    assert native in rendered


@pytest.mark.parametrize(
    "command",
    [
        "isis csnp-interval 0",
        "isis csnp-interval 65536",
        "isis lsp-interval 9",
        "isis lsp-interval 65536",
        "isis lsp-interval 33 level-2",
        "isis hello-interval " + "9" * 10000,
        "isis hello-multiplier " + "9" * 10000,
        "isis csnp-interval " + "9" * 10000,
        "isis lsp-interval " + "9" * 10000,
    ],
)
def test_nxos_isis_interface_timers_reject_out_of_range_or_overlong_values(command):
    with pytest.raises(ConfigError):
        parse("nxos", BASE + f" {command}\n")
