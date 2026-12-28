import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.aaa_servers import render as render_aaa_servers


def _device(candidate):
    return candidate["opennv-rosetta:device"]


def _aaa(candidate):
    return _device(candidate)["aaa-servers"]


def test_explicit_tacacs_feature_is_retained_and_rendered_before_aaa():
    native = (
        "feature grpc\n"
        "feature tacacs+\n"
        "tacacs-server host 192.0.2.21\n"
        "aaa group server tacacs+ LAB-TAC\n"
        " server 192.0.2.21\n"
        "aaa authentication login default group LAB-TAC\n"
    )
    candidate = parse("nxos", native)
    assert _device(candidate)["system"]["config"]["nxos-feature"] == ["tacacs+"]
    rendered = translate("nxos", candidate)
    assert rendered.count("feature tacacs+") == 1
    assert rendered.index("feature tacacs+") < rendered.index("tacacs-server host")
    assert rendered.index("feature tacacs+") < rendered.index("aaa group server")
    assert rendered.index("feature tacacs+") < rendered.index("aaa authentication login")
    assert parse("nxos", rendered) == candidate


def test_split_nxos_host_port_and_timeout_declarations_merge_and_round_trip():
    native = (
        "feature tacacs+\n"
        "tacacs-server host 192.0.2.22 port 5049\n"
        "tacacs-server host 192.0.2.22 timeout 8\n"
        "aaa group server tacacs+ LAB-TAC\n"
        " server 192.0.2.22\n"
        " use-vrf management\n"
    )
    candidate = parse("nxos", native)
    server = _aaa(candidate)["server"][0]
    assert server == {
        "protocol": "tacacs-plus",
        "address": "192.0.2.22",
        "port": 5049,
        "timeout": 8,
    }
    assert _aaa(candidate)["group"][0]["vrf"] == "management"
    rendered = translate("nxos", candidate)
    assert "tacacs-server host 192.0.2.22 port 5049" in rendered
    assert "tacacs-server host 192.0.2.22 timeout 8" in rendered
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "feature tacacs+\ntacacs-server host 192.0.2.1\ntacacs-server host 192.0.2.1\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1 port 5049\ntacacs-server host 192.0.2.1 port 5049\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1 timeout 8\ntacacs-server host 192.0.2.1 timeout 9\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1\naaa group server tacacs+ LAB\n server 192.0.2.1\n server 192.0.2.1\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1\naaa group server tacacs+ LAB\n server 192.0.2.1\n!\naaa group server tacacs+ LAB\n server 192.0.2.1\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1\naaa group server tacacs+ LAB\n server 192.0.2.1\n use-vrf management\n use-vrf default\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1 timeout 0\n",
        "feature tacacs+\ntacacs-server host 192.0.2.1 port 0\n",
    ],
)
def test_invalid_duplicate_or_out_of_range_nxos_tacacs_native_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_nxos_tacacs_group_method_list_rejects_local_suffix():
    native = (
        "feature tacacs+\n"
        "tacacs-server host 192.0.2.1\n"
        "aaa group server tacacs+ LAB-TAC\n"
        " server 192.0.2.1\n"
        "aaa authentication login default group LAB-TAC local\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", native)


@pytest.mark.parametrize(
    "aaa_data",
    [
        {
            "server": [
                {"protocol": "tacacs-plus", "address": "192.0.2.1", "port": 49},
                {"protocol": "tacacs-plus", "address": "192.0.2.1", "port": 49},
            ]
        },
        {"server": [{"protocol": "tacacs-plus", "address": "192.0.2.1", "timeout": True}]},
        {
            "server": [{"protocol": "tacacs-plus", "address": "192.0.2.1"}],
            "group": [
                {"protocol": "tacacs-plus", "name": "LAB", "member": ["192.0.2.1", "192.0.2.1"]}
            ],
        },
        {
            "server": [{"protocol": "tacacs-plus", "address": "192.0.2.1"}],
            "group": [
                {
                    "protocol": "tacacs-plus",
                    "name": "LAB",
                    "member": ["192.0.2.1"],
                    "vrf": "bad vrf",
                }
            ],
        },
        {"server": [{"protocol": "tacacs-plus", "address": "192.0.2.1", "shared-secret": "never"}]},
    ],
)
def test_invalid_nxos_tacacs_model_data_is_rejected(aaa_data):
    with pytest.raises(ConfigError):
        render_aaa_servers("nxos", aaa_data)
