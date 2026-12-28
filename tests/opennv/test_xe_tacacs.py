import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

AUTONOMOUS = (
    "tacacs server LAB-A\n"
    " address ipv4 192.0.2.11\n"
    " port 49\n"
    " timeout 5\n"
    " single-connection\n"
    "!\n"
    "tacacs server LAB-B\n"
    " address ipv6 2001:db8::12\n"
    "!\n"
    "aaa group server tacacs+ LAB-TAC\n"
    " server name LAB-B\n"
    " server name LAB-A\n"
    "!\n"
)

MANAGED = (
    "aaa group server tacacs+ LAB-TAC\n"
    " server-private 192.0.2.21 port 1 timeout 1\n"
    " server-private 2001:db8::22 port 65535 timeout 1000\n"
    "!\n"
)


def _xe_tacacs(profile, value):
    return {ROOT: {"aaa-servers": {"xe-tacacs": {"profile": profile, **value}}}}


def test_autonomous_named_servers_preserve_options_ipv6_and_group_order():
    candidate = parse("iosxe", AUTONOMOUS)
    extension = candidate[ROOT]["aaa-servers"]["xe-tacacs"]
    assert extension["named-server"] == [
        {
            "name": "LAB-A",
            "syntax": "stanza",
            "address": "192.0.2.11",
            "port": 49,
            "timeout": 5,
            "single-connection": True,
        },
        {"name": "LAB-B", "syntax": "stanza", "address": "2001:db8::12"},
    ]
    assert extension["server-group"] == [{"name": "LAB-TAC", "server-name": ["LAB-B", "LAB-A"]}]
    rendered = translate("iosxe", candidate)
    assert rendered.index(" server name LAB-B") < rendered.index(" server name LAB-A")
    assert parse("iosxe", rendered) == candidate


def test_managed_private_members_keep_ipv4_ipv6_order_and_inclusive_bounds():
    candidate = parse("iosxe_sdwan", MANAGED)
    assert candidate[ROOT]["aaa-servers"]["xe-tacacs"] == {
        "profile": "iosxe_sdwan",
        "server-group": [
            {
                "name": "LAB-TAC",
                "private-server": [
                    {"address": "192.0.2.21", "port": 1, "timeout": 1},
                    {"address": "2001:db8::22", "port": 65535, "timeout": 1000},
                ],
            }
        ],
    }
    rendered = translate("iosxe_sdwan", candidate)
    assert "server-private 192.0.2.21 port 1 timeout 1" in rendered
    assert "server-private 2001:db8::22 port 65535 timeout 1000" in rendered
    assert parse("iosxe_sdwan", rendered) == candidate


@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
@pytest.mark.parametrize(
    "field,value", [("port", 1), ("port", 65535), ("timeout", 1), ("timeout", 1000)]
)
def test_native_option_inclusive_bounds(profile, field, value):
    if profile == "iosxe":
        native = f"tacacs server LAB\n address ipv4 192.0.2.1\n {field} {value}\n"
    else:
        native = f"aaa group server tacacs+ LAB\n server-private 192.0.2.1 {field} {value}\n"
    candidate = parse(profile, native)
    assert field in translate(profile, candidate)


@pytest.mark.parametrize(
    ("profile", "command"),
    [
        ("iosxe", "port 0"),
        ("iosxe", "port 65536"),
        ("iosxe", "timeout 0"),
        ("iosxe", "timeout 1001"),
        ("iosxe_sdwan", "port 0"),
        ("iosxe_sdwan", "port 65536"),
        ("iosxe_sdwan", "timeout 0"),
        ("iosxe_sdwan", "timeout 1001"),
        ("iosxe_sdwan", "timeout 0001"),
    ],
)
def test_rejects_out_of_range_or_noncanonical_native_options(profile, command):
    if profile == "iosxe":
        native = f"tacacs server LAB\n address ipv4 192.0.2.1\n {command}\n"
    else:
        native = f"aaa group server tacacs+ LAB\n server-private 192.0.2.1 {command}\n"
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("iosxe", "tacacs server LAB\n address ipv4 192.0.2.1\n port 49\n port 50\n"),
        (
            "iosxe",
            "tacacs server LAB\n address ipv4 192.0.2.1\n!\n"
            "aaa group server tacacs+ G\n server name LAB\n server name LAB\n",
        ),
        (
            "iosxe_sdwan",
            "aaa group server tacacs+ G\n"
            " server-private 192.0.2.1 port 49\n"
            " server-private 192.0.2.1 port 50\n",
        ),
        (
            "iosxe_sdwan",
            "aaa group server tacacs+ G\n server-private 192.0.2.1 timeout 5 timeout 6\n",
        ),
    ],
)
def test_rejects_duplicate_endpoint_options_or_group_members(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("iosxe", "address ipv4 192.0.2.1\n"),
        ("iosxe", "tacacs server LAB\nserver name OTHER\n"),
        ("iosxe", "aaa group server tacacs+ G\n server LAB\n"),
        ("iosxe", "aaa group server tacacs+ G\n server name MISSING\n"),
        ("iosxe_sdwan", "server-private 192.0.2.1\n"),
        ("iosxe_sdwan", "aaa group server tacacs+ G\n server name LAB\n"),
        (
            "iosxe_sdwan",
            "aaa group server tacacs+ G\n server-private 192.0.2.1 single-connection\n",
        ),
        ("iosxe", "aaa group server tacacs+ G\n server-private 192.0.2.1\n"),
    ],
)
def test_rejects_incorrect_command_scope_or_profile_dialect(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "native",
    [
        "tacacs server LAB address ipv4 192.0.2.1\n",
        "tacacs server LAB address ipv4 192.0.2.1 port 49\n",
    ],
)
def test_autonomous_rejects_managed_inline_named_server_syntax(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize("name", ["-bad", "has space", "", "x" * 65])
def test_rejects_invalid_server_and_group_names(name):
    with pytest.raises(ConfigError):
        parse("iosxe", f"tacacs server {name}\n address ipv4 192.0.2.1\n")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", f"aaa group server tacacs+ {name}\n server-private 192.0.2.1\n")


@pytest.mark.parametrize(
    "native",
    [
        "tacacs server LAB\n address ipv4 192.0.2.1\n key secret-value\n",
        "tacacs server LAB\n address ipv4 192.0.2.1\n key 0 secret-value\n",
        "aaa group server tacacs+ G\n server-private 192.0.2.1 key secret-value\n",
        "aaa group server tacacs+ G\n server-private 192.0.2.1 key 0 secret-value\n",
    ],
)
def test_rejects_secret_bearing_native_commands(native):
    profile = "iosxe_sdwan" if "server-private" in native else "iosxe"
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "extension",
    [
        {
            "named-server": [
                {"name": "LAB", "syntax": "stanza", "address": "192.0.2.1", "port": True}
            ]
        },
        {
            "named-server": [
                {"name": "LAB", "syntax": "stanza", "address": "192.0.2.1", "timeout": 1001}
            ]
        },
        {
            "named-server": [
                {"name": "LAB", "syntax": "stanza", "address": "192.0.2.1", "key": "secret"}
            ]
        },
        {
            "named-server": [
                {"name": "LAB", "syntax": "stanza", "address": "192.0.2.1"},
                {"name": "LAB", "syntax": "stanza", "address": "192.0.2.2"},
            ]
        },
        {"server-group": [{"name": "G", "server-name": ["MISSING"]}]},
        {
            "server-group": [
                {"name": "G", "private-server": [{"address": "192.0.2.1", "timeout": True}]}
            ]
        },
        {
            "server-group": [
                {"name": "G", "private-server": [{"address": "192.0.2.1", "secret": "x"}]}
            ]
        },
    ],
)
def test_translate_revalidates_malformed_direct_model_fields(extension):
    with pytest.raises(ConfigError):
        translate("iosxe", _xe_tacacs("iosxe", extension))


@pytest.mark.parametrize(
    "extension",
    [
        {
            "server-group": [
                {"name": "G", "private-server": [{"address": "192.0.2.1", "port": True}]}
            ]
        },
        {
            "server-group": [
                {"name": "G", "private-server": [{"address": "192.0.2.1", "timeout": 1001}]}
            ]
        },
        {
            "server-group": [
                {"name": "G", "private-server": [{"address": "192.0.2.1", "key": "secret"}]}
            ]
        },
        {
            "server-group": [
                {
                    "name": "G",
                    "private-server": [
                        {"address": "192.0.2.1"},
                        {"address": "192.0.2.1"},
                    ],
                }
            ]
        },
    ],
)
def test_translate_revalidates_malformed_managed_direct_model_fields(extension):
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", _xe_tacacs("iosxe_sdwan", extension))


def test_rejects_managed_ipv6_named_server_and_autonomous_single_connection_in_group():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "tacacs server LAB address ipv6 2001:db8::1\n")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "tacacs server LAB single-connection\n")


def test_profile_binding_rejects_cross_platform_translation():
    candidate = parse("iosxe", AUTONOMOUS)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", candidate)
    with pytest.raises(ConfigError):
        translate("ios", candidate)
    with pytest.raises(ConfigError):
        parse("ios", "tacacs server LAB\n address ipv4 192.0.2.1\n")


def test_check_device_round_trips_candidates_and_rejects_secrets_without_echoing_input():
    report = check_device("iosxe", AUTONOMOUS)
    assert report.candidate.round_trip
    assert set(report.candidate.issues) == {
        "aaa-external-credentials-review-required",
        "iosxe-aaa-new-model-prerequisite-unverified",
    }
    assert "LAB-A" not in repr(report)

    secret = "tacacs server LAB\n address ipv4 192.0.2.1\n key unmistakable-secret\n"
    rejected = check_device("iosxe", secret)
    assert not rejected.passed_offline_checks
    assert rejected.candidate.issues == ("invalid-or-unsupported-configuration",)
    assert "unmistakable-secret" not in repr(rejected)
