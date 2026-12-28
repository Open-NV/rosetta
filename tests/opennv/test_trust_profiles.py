import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.trust_profiles import Projection, render, validate


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "crypto pki trustpoint LAB-CA\n enrollment terminal\n"),
        (
            "iosxe",
            "crypto pki trustpoint LAB-CA\n enrollment url http://pki.example.invalid/scep\n"
            " revocation-check none\n subject-name CN=router-lab.example.invalid\n",
        ),
        (
            "iosxr",
            "crypto ca trustpoint LAB-CA\n enrollment url http://pki.example.invalid/scep\n"
            " subject-name CN=router-lab.example.invalid\n",
        ),
        (
            "nxos",
            "feature nxapi\nnxapi certificate sudi\nnxapi ssl-protocols TLSv1.2\n",
        ),
        ("eos", "management api http-commands\n   protocol https certificate\n"),
        (
            "vyos",
            "set system syslog remote 192.0.2.45 protocol tcp\n"
            "set system syslog remote 192.0.2.45 tls ca-certificate LAB-CA\n"
            "set system syslog remote 192.0.2.45 tls auth-mode name\n"
            "set system syslog remote 192.0.2.45 tls permitted-peer syslog.lab.example\n",
        ),
    ],
)
def test_documented_native_scopes_round_trip(profile, native):
    data = project(profile, native)
    assert data is not None
    assert project(profile, render(profile, data)) == data


def test_nxapi_accepts_legacy_spelling_and_renders_documented_form():
    data = project("nxos", "feature nxapi\nnxapi ssl-protocols TLSv1.2 TLSv1.3\n")
    assert data == {
        "profile": "nxos",
        "nxapi": {"protocols": ["TLSv1.2", "TLSv1.3"]},
    }
    assert "nxapi ssl protocols TLSv1.2 TLSv1.3\n" in render("nxos", data)


def test_nxapi_sudi_and_tls13_conflict_is_rejected():
    with pytest.raises(ConfigError):
        project(
            "nxos",
            "feature nxapi\nnxapi certificate sudi\nnxapi ssl protocols TLSv1.2 TLSv1.3\n",
        )


def test_non_trustpoint_commands_do_not_create_empty_nxapi_state():
    projection = Projection("nxos")
    statement = inspect("nxos", "hostname LAB\n").statements[0]
    assert projection.consume(statement) is False
    assert projection.data() is None


def test_eos_http_api_header_alone_is_not_tls_policy():
    with pytest.raises(ConfigError):
        project("eos", "management api http-commands\n")


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "crypto pki trustpoint LAB-CA\n enrollment url https://u:p@example.invalid/\n"),
        ("ios", "crypto pki trustpoint LAB-CA\n enrollment url https://example.invalid/?x=1\n"),
        ("ios", "crypto pki trustpoint LAB-CA\n private-key exportable\n"),
        ("ios", "crypto pki enroll LAB-CA\n"),
        (
            "ios",
            "crypto pki trustpoint LAB-CA\n enrollment terminal\n enrollment url https://example.invalid/\n",
        ),
        ("iosxr", "crypto pki trustpoint LAB-CA\n enrollment terminal\n"),
        ("nxos", "nxapi certificate custom\n"),
        ("nxos", "nxapi ssl protocols TLSv1.1\n"),
        ("eos", "protocol https certificate\n"),
        (
            "vyos",
            "set system syslog remote 192.0.2.45 tls auth-mode name\n",
        ),
        (
            "vyos",
            "set system syslog remote 192.0.2.45 protocol udp\n"
            "set system syslog remote 192.0.2.45 tls auth-mode name\n",
        ),
        (
            "vyos",
            "set system syslog remote 192.0.2.45 protocol tcp\n"
            "set system syslog remote 192.0.2.45 tls certificate CLIENT\n",
        ),
        (
            "vyos",
            "set system syslog remote 192.0.2.45 protocol tcp\n"
            "delete system syslog remote 192.0.2.45 tls auth-mode\n",
        ),
    ],
)
def test_unsupported_or_secret_bearing_forms_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "nxos", "nxapi": {"protocols": ["TLSv1.3", "TLSv1.2"]}},
        {
            "profile": "nxos",
            "nxapi": {"certificate": "sudi", "protocols": ["TLSv1.3"]},
        },
        {"profile": "ios", "trustpoint": [{"name": "A", "enrollment": "terminal", "secret": "x"}]},
        {"profile": "eos", "http-commands": {"request-client-certificate": False}},
        {
            "profile": "vyos",
            "remote-syslog": [
                {
                    "address": "192.0.2.1",
                    "protocol": "udp",
                    "tls": {
                        "auth-mode": "name",
                        "ca-certificate": "CA",
                        "permitted-peer": "log.invalid",
                    },
                }
            ],
        },
    ],
)
def test_invalid_model_values_are_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_profile_is_bound_and_names_are_unique():
    data = {"profile": "ios", "trustpoint": [{"name": "A", "enrollment": "terminal"}]}
    with pytest.raises(ConfigError):
        render("iosxe", data)
    with pytest.raises(ConfigError):
        validate({"profile": "ios", "trustpoint": [data["trustpoint"][0], data["trustpoint"][0]]})
