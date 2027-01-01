"""SONiC outbound gNMI and gRPC TLS file-reference projections."""

import json

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate


def native(table: str, row: str, fields: dict) -> str:
    return json.dumps({table: {row: fields}})


def test_gnmi_client_certificate_paths_round_trip():
    payload = native(
        "GNMI_CLIENT",
        "certs",
        {
            "ca_crt": "/etc/sonic/credentials/gnmi_root.cer",
            "client_crt": "/etc/sonic/credentials/gnmi_client.cer",
            "client_key": "/etc/sonic/credentials/gnmi_client.key",
        },
    )
    model = parse("sonic", payload)
    assert model["opennv-rosetta:device"]["sonic-management"]["gnmi-client-certificates"] == {
        "ca-crt": "/etc/sonic/credentials/gnmi_root.cer",
        "client-crt": "/etc/sonic/credentials/gnmi_client.cer",
        "client-key": "/etc/sonic/credentials/gnmi_client.key",
    }
    assert json.loads(translate("sonic", model)) == json.loads(payload)
    assert (
        "sonic-certificate-files-and-permissions-unverified"
        in check_device("sonic", payload).candidate.issues
    )


def test_grpc_client_mutual_tls_path_references_round_trip():
    payload_obj = {
        "GRPCCLIENT": {
            "config": {"type": "secure", "auth_level": "mutual", "log_level": "info"},
            "certs": {
                "client_crt": "/etc/sonic/credentials/client.cer",
                "client_key": "/etc/sonic/credentials/client.key",
                "ca_crt": "/etc/sonic/credentials/root.cer",
                "grpc_ssl_credential": "soc.lab.example",
            },
        }
    }
    payload = json.dumps(payload_obj)
    model = parse("sonic", payload)
    management = model["opennv-rosetta:device"]["sonic-management"]
    assert management["grpc-client"]["auth-level"] == "mutual"
    assert management["grpc-client-certificates"]["tls-server-name"] == "soc.lab.example"
    assert json.loads(translate("sonic", model)) == payload_obj


@pytest.mark.parametrize(
    "table,row,fields",
    [
        ("GNMI_CLIENT", "certs", {"client_key": "INLINE_LAB_MARKER"}),
        ("GNMI_CLIENT", "certs", {"client_key": "/etc/sonic/credentials/key.pem"}),
        ("GNMI_CLIENT", "certs", {"client_crt": "/etc/sonic/credentials/client.crt"}),
        ("GRPCCLIENT", "certs", {"client_key": "inline-secret"}),
        ("GRPCCLIENT", "certs", {"grpc_ssl_credential": "/etc/sonic/lab/bundle.pem"}),
        ("GRPCCLIENT", "certs", {"grpc_ssl_credential": "soc..example"}),
        ("GRPCCLIENT", "config", {"auth_level": "password"}),
        ("GRPCCLIENT", "certs", {"unknown": "/etc/sonic/credentials/unknown.cer"}),
    ],
)
def test_inline_credentials_bad_paths_and_unknown_fields_are_rejected(table, row, fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(table, row, fields))


def test_duplicate_client_certificate_rows_are_rejected():
    payload = {
        "GNMI_CLIENT": {
            "certs": {"ca_crt": "/etc/sonic/credentials/root.cer"},
            "other": {"ca_crt": "/etc/sonic/credentials/other.cer"},
        }
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(payload))
